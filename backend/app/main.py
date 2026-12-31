from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import audit  # noqa: F401  注册 audit_log 的 after_create 触发器
from . import departments as _departments  # noqa: F401  注册员工车间跟班组同步（before_flush）
from .db import SessionLocal, engine, get_db
from . import drawing_translate, migrate, translation_service
from .config import get_settings
from .routers import area_admins, area_roster, nav_fixed, analysis as analysis_router, attendance, departments as departments_router, branding, duty, equipment, equipment_stats, explain as explain_router, task_logs, overtime, inspections, audit_log, auth, export, handover, llm_settings, projects, roles, schedule, server_address as server_address_router, storage, system_update, tasks, translation, users, workers
from .seed import seed, seed_glossary
from .security import require_admin
from .routers import exam_mine, exam_papers, exam_results, exam_scores, exams, team_preview
from .routers import work_planning, spares, spares_excel, spare_issues, spare_issue_explain, change_undo
from .routers import document_reviews, equipment_docs, assistant as assistant_router, topology as topology_router, camera_topology, dashboard, feedback
from .routers import equipment_points, experience, fault_snapshots, feishu, transfers, wincc, wincc_out, wincc_out_admin, wincc_view

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"  # 前端构建产物


@asynccontextmanager
async def lifespan(_: FastAPI):
    # 数据库结构升级到最新版本（Alembic 迁移，数据保留）
    migrate.upgrade(engine)
    with SessionLocal() as db:
        seed(db)
        seed_glossary(db)
        from .permissions import ensure_builtin_roles

        ensure_builtin_roles(db)  # 新版本加的内置角色（例如车间管理员）
        from . import restore_service, update_service

        restore_service.audit_finished(db)  # 刚从备份恢复完（restore.ps1 恢复后启动服务）：把恢复记录补进操作记录
        db.commit()
        update_service.sync_history(db)  # 网页上的在线更新同理，另外把新装的版本记进更新记录
    if get_settings().run_scheduler:
        drawing_translate.start()  # 图纸翻译的后台线程
        translation_service.start_workers()  # 翻译队列的后台线程
        translation_service.start_scheduler()  # 定时把待翻译的任务放进队列
    yield
    translation_service.stop_scheduler()
    translation_service.stop_workers()
    drawing_translate.stop()


app = FastAPI(title="工作记录系统", lifespan=lifespan)
app.add_middleware(exams.NoStore)
app.include_router(exams.router)
app.include_router(exam_papers.router)
app.include_router(exam_results.router)
app.include_router(exam_mine.router)
app.include_router(exam_scores.router)
app.include_router(auth.router)
app.include_router(server_address_router.router)
app.include_router(system_update.router)
app.include_router(departments_router.router)
app.include_router(departments_router.workshop_router)
app.include_router(departments_router.plant_router)
app.include_router(area_admins.router)
app.include_router(area_roster.router)
app.include_router(nav_fixed.router)
app.include_router(branding.router)
app.include_router(overtime.router)
app.include_router(users.router)
app.include_router(roles.router)
app.include_router(projects.router)
app.include_router(work_planning.router)
app.include_router(spares_excel.router)
app.include_router(spare_issues.router)
app.include_router(spare_issue_explain.router)
app.include_router(spares.router)
app.include_router(change_undo.router)
app.include_router(equipment_docs.router)  # 在 equipment 前面：/api/equipment/docs/...
app.include_router(equipment.router)
app.include_router(equipment_points.router)
app.include_router(assistant_router.router)
app.include_router(document_reviews.router)
app.include_router(equipment_stats.router)
app.include_router(storage.router)
app.include_router(schedule.router)
app.include_router(team_preview.router)
app.include_router(audit_log.router)
app.include_router(workers.router)
app.include_router(tasks.router)
app.include_router(task_logs.router)
app.include_router(handover.router)
app.include_router(translation.router)
app.include_router(attendance.router)
app.include_router(explain_router.router)
app.include_router(export.router)
app.include_router(llm_settings.router)
app.include_router(analysis_router.router)
app.include_router(feishu.router)
app.include_router(inspections.router)
app.include_router(duty.router)
app.include_router(transfers.router)
app.include_router(topology_router.router)
app.include_router(camera_topology.router)
app.include_router(wincc.router)
app.include_router(wincc_view.router)
app.include_router(wincc_out_admin.router)
app.include_router(wincc_out.router)
app.include_router(fault_snapshots.router)
app.include_router(experience.router)
app.include_router(feedback.router)
app.include_router(dashboard.router)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/alerts")
def get_alerts(_=Depends(require_admin)):
    """管理员首页的红色提醒：备份失败 / 太久没备份、磁盘快满（见 app/alerts.py）。"""
    from . import alerts
    from .schedule_service import local_now

    return alerts.current(local_now())


# ---------------- 安卓 App（mobile/）----------------
# 安装包由 GitHub 打包，服务器 update.ps1 -Online 下载到 data\app\（workrecord.apk + version.txt）。
# 手机用浏览器打开 http://服务器/app.apk 下载（Caddy 80 端口转到这里，不用证书）；App 里的网页用 /api/app-info 比版本、提示更新。
def _app_dir():
    from .storage_service import data_dir

    return data_dir() / "app"


@app.get("/api/app-info")
def app_info():
    """服务器上现有的安卓 App 版本（没有 = null）。不用登录：App 登录前也要能提示更新。"""
    d = _app_dir()
    try:
        version = (d / "version.txt").read_text(encoding="utf-8-sig").strip() or None
    except OSError:
        version = None
    return {"version": version if (d / "workrecord.apk").is_file() else None, "url": "/app.apk"}


DISCOVERY_VERSION = 1


def _discover_headers(request: Request):
    headers = {"Cache-Control": "no-store"}
    origin = request.headers.get("origin")
    if origin in ("https://localhost", "http://localhost"):
        headers.update({"Access-Control-Allow-Origin": origin, "Vary": "Origin"})
    return headers


@app.get("/api/discover")
def discover(request: Request, response: Response, db=Depends(get_db)):
    """安卓 App 扫描局域网时识别服务器。不用登录。"""
    response.headers.update(_discover_headers(request))
    return {"system": "workrecord", "name": branding._get(db), "version": DISCOVERY_VERSION}


@app.options("/api/discover", status_code=204)
def discover_options(request: Request):
    headers = _discover_headers(request)
    if "Access-Control-Allow-Origin" in headers:
        headers["Access-Control-Allow-Methods"] = "GET"
    return Response(status_code=204, headers=headers)


@app.get("/app.apk", include_in_schema=False)
def app_apk():
    f = _app_dir() / "workrecord.apk"
    if not f.is_file():
        raise HTTPException(404, "app not downloaded yet; run update.ps1 -Online on the server")
    return FileResponse(f, media_type="application/vnd.android.package-archive", filename="workrecord.apk",
                        headers={"Cache-Control": "no-cache"})


# 缓存策略：带哈希的静态文件永久缓存；index.html / sw.js / manifest 每次都要检查更新（否则新版本推不下去）
NO_CACHE_FILES = {"index.html", "sw.js", "manifest.webmanifest", "registerSW.js"}


class ImmutableStatic(StaticFiles):
    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        if resp.status_code == 200:
            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp


class RevalidateStatic(StaticFiles):
    """文件名不带哈希的静态程序：每次都问服务器有没有新版（没变就是 304），更新系统后不会还用旧的。"""

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


def manifest_with_name(base: dict, name: dict) -> dict:
    """装到桌面 / 主屏幕的应用名称跟着「系统设置 → 系统名称」走（没设 = 构建时写的默认名称）。"""
    zh, sr, en = (str(name.get(k) or "").strip() for k in ("zh", "sr", "en"))
    first = zh or sr or en
    if not first:
        return base
    parts = list(dict.fromkeys(p for p in (zh, sr) if p)) or [first]
    return {**base, "name": " · ".join(parts), "short_name": first}


if STATIC_DIR.exists():
    @app.get("/manifest.webmanifest", include_in_schema=False)
    def manifest(db=Depends(get_db)):
        import json
        from fastapi.responses import JSONResponse
        from .models import AppSetting
        f = STATIC_DIR / "manifest.webmanifest"
        if not f.is_file():
            raise HTTPException(404)
        row = db.get(AppSetting, branding.KEY)
        data = manifest_with_name(json.loads(f.read_text(encoding="utf-8")),
                                  row.value if row and isinstance(row.value, dict) else {})
        return JSONResponse(data, media_type="application/manifest+json", headers={"Cache-Control": "no-cache"})

    app.mount("/assets", ImmutableStatic(directory=STATIC_DIR / "assets"), name="assets")
    app.mount("/wincc-app", RevalidateStatic(directory=STATIC_DIR / "wincc-app", html=True, check_dir=False), name="wincc-app")
    # 网络拓扑图程序（页面地址是 /topology，和这个目录不能同名，否则刷新页面会 404）
    app.mount("/topology-app", RevalidateStatic(directory=STATIC_DIR / "topology-app", html=True, check_dir=False),
              name="topology-app")
    # 监控视频拓扑图程序（页面地址是 /camera-topology）
    app.mount("/camera-app", RevalidateStatic(directory=STATIC_DIR / "camera-app", html=True, check_dir=False), name="camera-app")

    # CAD 阅读的 Worker、LibreDWG 和字体（前端 src/cad.js）：要和页面程序同一版，不能用旧缓存
    app.mount("/cad", RevalidateStatic(directory=STATIC_DIR / "cad", check_dir=False), name="cad")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404)  # 不存在的接口不要返回页面
        f = STATIC_DIR / path
        if not (path and f.is_file() and STATIC_DIR in f.resolve().parents):
            f = STATIC_DIR / "index.html"
        headers = {"Cache-Control": "no-cache"} if f.name in NO_CACHE_FILES or f.name.startswith("workbox-") \
            else {"Cache-Control": "public, max-age=86400"}
        media = "application/manifest+json" if f.suffix == ".webmanifest" else None
        return FileResponse(f, headers=headers, media_type=media)
