"""顶栏和车间栏的固定按钮（运营总览、AI问答、系统管理、MPP MES、全厂）：系统管理员改名、隐藏、调位置（用户 2026-12-30）。

只改按钮本身，不改权限：隐藏的页面有权限的人仍能从地址进。系统管理不能隐藏（否则进不去了）。
名称全空 = 用系统默认名；index = 插在这一排的第几个位置，空 = 默认位置。
"""

import threading

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import audit, translation_service
from ..db import get_db
from ..models import AppSetting, User
from ..security import require_admin

KEY = "nav_fixed"
BUTTONS = ("overview", "ask", "admin", "mes", "whole")
_lock = threading.Lock()

router = APIRouter(prefix="/api/nav-fixed", tags=["departments"])


class Button(BaseModel):
    name_zh: str = Field("", max_length=30)
    name_sr: str = Field("", max_length=30)
    name_en: str = Field("", max_length=30)
    hidden: bool = False
    index: int | None = Field(None, ge=0, le=9999)


def load(db: Session) -> dict[str, Button]:
    row = db.get(AppSetting, KEY)
    saved = row.value if row is not None and isinstance(row.value, dict) else {}
    return {k: Button(**saved.get(k, {})) for k in BUTTONS}


@router.put("", response_model=dict[str, Button])
def save(body: dict[str, Button], db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """只传要改的按钮。"""
    before = load(db)
    changes = {}
    for key, b in body.items():
        if key not in BUTTONS:
            continue
        names = {f: getattr(b, f).strip() for f in ("name_zh", "name_sr", "name_en")}
        if any(names.values()) and names != {f: getattr(before[key], f) for f in names}:
            names = translation_service.fill_names(names)  # 只填了一种语言：翻译其他的
        changes[key] = b.model_copy(update={**names, "hidden": b.hidden and key != "admin"})
    # 整排按钮存在一行里：锁住「重读 → 合并 → 提交」，两个管理员同时改不会互相覆盖（只支持单进程）
    with _lock:
        row = db.get(AppSetting, KEY, populate_existing=True)
        old = load(db)
        new = {**old, **changes}
        value = {k: v.model_dump() for k, v in new.items()}
        if row is None:
            db.add(AppSetting(key=KEY, value=value))
        else:
            row.value = value
        if new != old:
            audit.log(db, user_id=admin.id, action="update", entity="app_setting", entity_id=0,
                      old={KEY: {k: v.model_dump() for k, v in old.items()}}, new={KEY: value})
        db.commit()
    return new
