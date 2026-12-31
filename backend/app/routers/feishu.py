"""系统设置里的飞书群机器人。共用机器人沿用原来的地址和 WinCC 报警设置。"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit, feishu, report_schedule
from ..db import get_db
from ..models import AppSetting, User, WinccBot, WinccReport, WinccSource
from ..security import require_admin
from ..wincc import store
from ..wincc.views import revision

router = APIRouter(prefix="/api/feishu", tags=["feishu"])
DB = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_admin)]


class BotIn(BaseModel):
    rev: int
    name: str | None = Field(min_length=1, max_length=80)  # 只有共用机器人能空着 = 用默认名
    enabled: bool
    lang: Literal["zh", "sr", "en"]
    topics: list[Literal["daily", "weekly", "monthly", "wincc_report"]]
    kinds: list[Literal["limit", "offline", "disk"]]
    sources: list[str]
    url: str | None = None
    secret: str | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        if value is None:
            return None
        if not value.strip() or chr(0) in value:
            raise ValueError("name")
        return value.strip()

    @field_validator("topics", "kinds")
    @classmethod
    def unique(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("duplicate subscription")
        return value


def _item(bot, last):
    return dict(
        id=bot.id, shared=bot.id == 0, name=bot.name, enabled=bot.enabled, lang=bot.lang,
        topics=bot.topics, kinds=bot.kinds, sources=bot.sources,
        url_hint="…" + bot.config[0][-4:] if bot.config else None, has_secret=bot.has_secret, last=last,
    )


@router.get("/bots")
def bots(db: DB, admin: Admin):
    rev = revision(db, feishu.REV)
    items = []
    if common := feishu.shared(db):
        last = db.get(AppSetting, feishu.LAST)
        items.append(_item(common, last.value if last else None))
    for row in db.scalars(select(WinccBot).order_by(WinccBot.id)):
        last = None if row.last_at is None else dict(at=row.last_at, ok=row.last_ok, error=row.last_error)
        items.append(_item(feishu.bot(row), last))
    active = {k: v["enabled"] and v["feishu"] for k, v in report_schedule.settings(db).items()}
    active["wincc_report"] = bool(db.scalar(select(WinccReport.id).where(WinccReport.enabled, WinccReport.feishu).limit(1)))
    sources = db.scalars(select(WinccSource).where(~WinccSource.deleted).order_by(WinccSource.code))
    return dict(rev=rev, max=feishu.MAX_BOTS, items=items,
                sources=[dict(code=s.code, name=s.name) for s in sources], active=active)


def _check_rev(db, rev):
    if feishu.bump_revision(db) != rev:
        raise HTTPException(409, "feishu bots were changed by someone else")


def _get(db, id):
    row = feishu.shared(db) if id == 0 else db.get(WinccBot, id)
    if not row:
        raise HTTPException(404, "feishu bot not found")
    return row


def _entity(id):
    return "feishu_webhook" if id == 0 else "wincc_bot"


def _finish(db, admin):
    # 仍持有版本锁时取整份快照，防止同时保存的下一版版本号搭配本次的旧内容。
    db.flush()
    result = bots(db, admin)
    db.commit()
    return result


def _save(db, admin, body, id=None):
    # 两个页面都先锁 WinCC 设置版本，再锁机器人版本，避免互相等待。
    if id == 0:
        settings_rev = revision(db, "wincc_settings_rev", lock=True)
    _check_rev(db, body.rev)
    if id is None:
        if db.scalar(select(func.count()).select_from(WinccBot)) >= feishu.MAX_BOTS:
            raise HTTPException(422, "too many feishu bots")
    else:
        row = _get(db, id)
    if id != 0 and body.name is None:
        raise HTTPException(422)
    if not body.topics and not body.kinds:
        raise HTTPException(422, "feishu bot has nothing to send")
    # 保留已隐藏的来源。自动删掉最后一个会误变成“全部来源”。
    sources = set(body.sources)
    if len(sources) != len(body.sources) or not sources <= set(db.scalars(select(WinccSource.code))):
        raise HTTPException(422, "invalid feishu bot sources")
    # 长度也在这里校验，避免框架在 422 的 input 里回显地址、密钥。
    if (body.url is not None and (not body.url.strip() or len(body.url) > 500)) or len(body.secret or "") > 200:
        raise HTTPException(422, "invalid feishu webhook")

    fields = body.model_dump(exclude={"rev", "url", "secret"})
    if id == 0:
        options = fields.copy()
        del options["lang"]
        if not body.kinds:
            del options["kinds"]  # 旧设置页重新打开报警时恢复原来的种类
        try:
            feishu.save(db, url=body.url, secret=body.secret, options=options)
        except ValueError:
            raise HTTPException(422, "invalid feishu webhook") from None
        old = store.settings(db)
        new = old | dict(alarm_feishu=bool(body.kinds), alarm_lang=body.lang)
        store.save_settings(db, admin.id, settings_rev, old, new)
    else:
        if id is None:
            row = WinccBot()
            db.add(row)
        for key, value in fields.items():
            setattr(row, key, value)
        try:
            feishu.set_credentials(row, body.url, body.secret)
        except ValueError:
            raise HTTPException(422, "invalid feishu webhook") from None
        db.flush()
    audit.log(
        db, user_id=admin.id, entity=_entity(id), entity_id=0 if id == 0 else row.id,
        action="create" if id is None else "update", new=fields,
        extra=dict(url_changed=body.url is not None, secret_changed=body.secret is not None),
    )
    return _finish(db, admin)


@router.post("/bots", status_code=201)
def create_bot(body: BotIn, db: DB, admin: Admin):
    return _save(db, admin, body)


@router.put("/bots/{id}")
def update_bot(id: int, body: BotIn, db: DB, admin: Admin):
    return _save(db, admin, body, id)


@router.delete("/bots/{id}")
def delete_bot(id: int, rev: int, db: DB, admin: Admin):
    _check_rev(db, rev)
    row = _get(db, id)
    if id == 0:
        feishu.save(db, url="", secret=None)
    else:
        db.delete(row)
    audit.log(db, user_id=admin.id, entity=_entity(id), entity_id=id, action="delete", old=dict(name=row.name))
    return _finish(db, admin)


@router.post("/bots/{id}/test")
def test_bot(id: int, db: DB, admin: Admin):
    row = _get(db, id)
    bot = row if id == 0 else feishu.bot(row)
    uid = admin.id
    db.commit()
    text = {"zh": "飞书机器人测试消息", "sr": "Probna poruka Feishu bota", "en": "Feishu bot test message"}[bot.lang]
    error = feishu.deliver(
        id, bot.config, lambda config: feishu.post_message(*config, "MICA", [[dict(tag="text", text=text)]])
    )
    audit.log(db, user_id=uid, entity=_entity(id), entity_id=id, action="test", new=dict(ok=error is None))
    db.commit()
    if error:
        raise HTTPException(502, f"feishu: {error}")
    return {"ok": True}
