"""按登录人的单位查所属车间。只限制画面，测点和报表仍共用。"""

from sqlalchemy import select, text

from .. import audit
from ..db import begin_sqlite_write
from ..models import AppSetting, Department, WinccScreen, Worker, Workshop
from . import texts

REV = "wincc_view_rev"


def revision(db, key, *, lock=False):
    # 整份替换必须锁同一行，空列表首次并发创建也不能同时通过版本检查。
    if lock:
        begin_sqlite_write(db)
        db.execute(
            text("INSERT INTO app_settings (key, value) VALUES (:key, '0') ON CONFLICT (key) DO NOTHING"),
            {"key": key},
        )
    row = db.get(AppSetting, key, with_for_update=lock)
    return row.value if row else 0


def items(db):
    row = db.get(AppSetting, "wincc_view")
    return row.value if row else {}


def shop_info(shop):
    return {k: getattr(shop, k) for k in ("id", "name_zh", "name_sr", "name_en")}


def effective(db, w):
    if w.dept_id:
        shop = db.scalar(select(Workshop).join(Department).where(Department.id == w.dept_id))
    else:  # 车间直属人员（0090）不属于任何单位，直接记着车间
        worker = db.get(Worker, w.worker_id) if w.worker_id else None
        shop = db.get(Workshop, worker.workshop_id) if worker and worker.workshop_id else None
    saved = items(db)
    settings = saved.get("default", {}) | (saved.get(str(shop.id), {}) if shop else {})
    return dict(shop=shop_info(shop) if shop else None, settings=settings)


def allowed(db, w):
    return None if w.has("wincc.edit") else effective(db, w)["settings"].get("screens")


def visible(db, w, query, column):
    ids = allowed(db, w)
    return query if ids is None else query.where(column.in_(ids))


def filter_texts(db, w, result):
    ids = allowed(db, w)
    if ids is not None:
        screens = db.scalars(select(WinccScreen).where(WinccScreen.id.in_(ids)))
        used = {s for screen in screens for s in texts.collect(screen)}
        result["items"] = [i for i in result["items"] if i["text"] in used]
        result["pending"] = sum(i["status"] == "pending" for i in result["items"])
    return result


def save(db, uid, rev, new):
    audit.log(db, user_id=uid, entity="wincc_view", entity_id=0, action="update",
              old=items(db), new=new)
    db.merge(AppSetting(key="wincc_view", value=new))
    db.merge(AppSetting(key=REV, value=rev + 1))


def discard(db, uid, *, screen=None, shop=None):
    # 随删除一起清理，防止 SQLite 重用刚删掉的最大编号时新画面继承可见性。
    rev = revision(db, REV, lock=True)
    old = items(db)
    new = {}
    for key, entry in old.items():
        if shop is not None and key == str(shop):
            continue
        if screen is not None and screen in (entry.get("screens") or []):
            entry = entry | {"screens": [i for i in entry["screens"] if i != screen]}
        new[key] = entry
    if old != new:
        save(db, uid, rev, new)
