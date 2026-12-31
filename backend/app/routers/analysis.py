"""AI 工作量分析：系统管理员（全厂）、有「AI 工作量分析」权限的车间管理员（本车间）。"""

from datetime import date, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import ai_terms, analysis, audit, departments, feishu, llm_config, permissions, report_schedule
from ..analysis_html import CSP, render_html
from ..config import get_settings
from ..departments import get_dept
from ..db import get_db
from ..models import AiReport, Department, Team, User, WinccBot
from ..schemas import UTCDateTime
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/api/analysis", tags=["analysis"])
MAX_DAYS = 93


class ReportIn(BaseModel):
    start: date
    end: date
    team_id: int | None = None
    lang: str = Field(default="zh", pattern="^(zh|sr|en)$")


class ReportBrief(BaseModel):
    id: int
    created_at: UTCDateTime
    created_by_name: str
    start: date
    end: date
    team_id: int | None
    department_id: int | None = None
    lang: str
    status: str
    model: str
    finished_at: UTCDateTime | None
    kind: str = "manual"  # manual / daily / weekly / monthly
    feishu_status: str | None = None


class ReportOut(ReportBrief):
    has_html: bool = False
    stats: dict | None
    report_md: str | None
    error: str | None
    usage: dict | None


def _brief(r: AiReport, names: dict) -> dict:
    return dict(id=r.id, created_at=r.created_at, created_by_name=names.get(r.created_by, ""), start=r.start,
                end=r.end, team_id=r.team_id, department_id=r.department_id, lang=r.lang, status=r.status, model=r.model,
                finished_at=r.finished_at, kind=r.kind or "manual", feishu_status=r.feishu_status)


def _names(db: Session) -> dict:
    return dict(db.execute(select(User.id, User.full_name)).all())


def _who_ok(db: Session, user: User, dept: int | None) -> None:
    permissions.require(permissions.who(db, user).dept_ok("analysis", dept))


def _get(db: Session, user: User, report_id: int) -> AiReport:
    r = db.get(AiReport, report_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    dept = r.department_id or departments.dept_of_team(db, r.team_id)
    _who_ok(db, user, dept)
    return r


@router.post("", response_model=ReportOut, status_code=201)
def create_report(body: ReportIn, db: Session = Depends(get_db), admin: User = Depends(get_current_user),
                  dept: int | None = Depends(get_dept)):
    """分析当前车间（选了班组就只分析这个班组）。"""
    if body.end < body.start or (body.end - body.start).days >= MAX_DAYS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"range must be 1..{MAX_DAYS} days")
    team = db.get(Team, body.team_id) if body.team_id is not None else None
    if body.team_id is not None and team is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "team not found")
    dept = team.department_id if team else dept
    _who_ok(db, admin, dept)
    if not llm_config.current().configured:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "AI API not configured")
    if db.scalar(select(AiReport.id).where(AiReport.status.in_(("pending", "running")))):
        raise HTTPException(status.HTTP_409_CONFLICT, "another analysis is running")
    r = AiReport(created_by=admin.id, start=body.start, end=body.end, team_id=body.team_id, department_id=dept,
                 lang=body.lang,
                 status="pending", model=llm_config.current().use("analysis")[0])
    db.add(r)
    db.flush()
    audit.log(db, user_id=admin.id, action="create", entity="ai_report", entity_id=r.id,
              new=body.model_dump(mode="json"))
    db.commit()
    analysis.start_in_background(r.id)
    return ReportOut(**_brief(r, _names(db)), stats=None, report_md=None, error=None, usage=None)


@router.get("", response_model=list[ReportBrief])
def list_reports(limit: int = Query(default=30, le=200), db: Session = Depends(get_db),
                 user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    """当前车间的报告。"""
    _who_ok(db, user, dept)
    names = _names(db)
    rows = db.scalars(select(AiReport).where(AiReport.department_id == dept)
                      .order_by(AiReport.id.desc()).limit(limit)).all()
    return [_brief(r, names) for r in rows]


# ---------- 定期报表（日报 / 周报 / 月报）和飞书：系统管理员 ----------

class ScheduleOne(BaseModel):
    enabled: bool = False
    time: str = Field(default="07:30", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    lang: str = Field(default="zh", pattern="^(zh|sr|en)$")
    feishu: bool = False


class ScheduleIn(BaseModel):
    daily: ScheduleOne
    weekly: ScheduleOne
    monthly: ScheduleOne
    mask_names: bool = False


class FeishuIn(BaseModel):
    url: str | None = Field(default=None, max_length=500)  # None = 不改；"" = 清掉
    secret: str | None = Field(default=None, max_length=200)


class LangIn(BaseModel):
    lang: str = Field(default="zh", pattern="^(zh|sr|en)$")


def _schedule_out(db: Session) -> dict:
    kinds = set(report_schedule.KINDS)
    topics = db.scalars(select(WinccBot.topics).where(WinccBot.enabled))
    hint = feishu.hint(db)
    return {"reports": report_schedule.settings(db), "mask_names": analysis.mask_names(db),
            "feishu_others": sum(not kinds.isdisjoint(t) for t in topics),
            "feishu": {"configured": hint is not None, "hint": hint,
                       "has_secret": feishu.has_secret(db)}}


@router.get("/schedule")
def get_schedule(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return _schedule_out(db)


@router.put("/schedule")
def put_schedule(body: ScheduleIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    from ..models import AppSetting

    old = {"reports": report_schedule.settings(db), "mask_names": analysis.mask_names(db)}
    reports = report_schedule.save(db, body.model_dump(include=set(report_schedule.KINDS)))
    row = db.get(AppSetting, analysis.MASK_NAMES_KEY)
    if row is None:
        db.add(AppSetting(key=analysis.MASK_NAMES_KEY, value=body.mask_names))
    else:
        row.value = body.mask_names
    audit.log(db, user_id=admin.id, action="update", entity="report_schedule", entity_id=0,
              old=old, new={"reports": reports, "mask_names": body.mask_names})
    db.commit()
    return _schedule_out(db)


@router.put("/feishu")
def put_feishu(body: FeishuIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    feishu.bump_revision(db)
    try:
        feishu.save(db, url=body.url, secret=body.secret)
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid feishu webhook") from None
    # 地址和密钥本身不进操作记录
    audit.log(db, user_id=admin.id, action="update", entity="feishu_webhook", entity_id=0,
              new={"url": "cleared" if body.url == "" else ("changed" if body.url else "unchanged"),
                   "secret": "cleared" if body.secret == "" else ("changed" if body.secret else "unchanged")})
    db.commit()
    return _schedule_out(db)


@router.post("/feishu/test", status_code=204)
def test_feishu(body: LangIn, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    try:
        report_schedule.send_test(db, body.lang)
    except feishu.FeishuError as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"feishu: {e}") from None


@router.post("/{report_id}/feishu", response_model=ReportBrief)
def resend_feishu(report_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """把这份报告（再）发到飞书一次。"""
    r = _get(db, admin, report_id)
    if r.status != "done":
        raise HTTPException(status.HTTP_409_CONFLICT, "HTML report unavailable")
    report_schedule.send(db, r)
    audit.log(db, user_id=admin.id, action="feishu", entity="ai_report", entity_id=r.id, new={"result": r.feishu_status})
    db.commit()
    return _brief(r, _names(db))


@router.get("/{report_id}", response_model=ReportOut)
def get_report(report_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = _get(db, user, report_id)
    return ReportOut(**_brief(r, _names(db)), has_html=r.report_json is not None,
                     stats=r.stats, report_md=ai_terms.clean(r.report_md, r.lang), error=r.error, usage=r.usage)


@router.get("/{report_id}/html", response_class=HTMLResponse)
def get_report_html(report_id: int, download: bool = False, sections: str | None = None,
                    db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    r = _get(db, user, report_id)
    if r.status != "done" or r.report_json is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "HTML report unavailable")
    department = db.get(Department, r.department_id) if r.department_id is not None else None
    generated = r.finished_at or r.created_at
    if generated.tzinfo is None:
        generated = generated.replace(tzinfo=timezone.utc)
    html = render_html(ai_terms.report(r.report_json, r.lang), r.stats, r.lang,
                       department_name=getattr(department, f"name_{r.lang}", None),
                       generated_at=generated.astimezone(get_settings().tz).strftime("%Y-%m-%d %H:%M"),
                       sections=[key.strip() for key in sections.split(",")] if sections is not None else None)
    headers = {"Content-Security-Policy": CSP, "Cache-Control": "no-store"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="ai-report-{r.start}-{r.end}.html"'
        audit.log(db, user_id=user.id, action="export", entity="ai_report", entity_id=r.id)
        db.commit()
    return HTMLResponse(html, headers=headers)


@router.post("/{report_id}/retry", response_model=ReportBrief)
def retry_report(report_id: int, db: Session = Depends(get_db), admin: User = Depends(get_current_user)):
    r = _get(db, admin, report_id)
    if r.status != "failed":
        raise HTTPException(status.HTTP_409_CONFLICT, "only failed reports can be retried")
    r.error = None
    audit.log(db, user_id=admin.id, action="retry", entity="ai_report", entity_id=r.id)
    db.commit()
    analysis.start_in_background(r.id)
    return _brief(r, _names(db))
