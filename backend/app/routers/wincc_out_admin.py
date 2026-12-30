"""管理 WinCC 只读接口和推送。明文令牌仅在创建、轮换时返回一次。"""

import hashlib
import secrets
from ipaddress import IPv4Network
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, StrictBool, StrictInt, StringConstraints, field_validator
from sqlalchemy import func, select, text

from .. import audit, secretbox
from ..db import begin_sqlite_write
from ..models import WinccOutClient, WinccOutPush
from ..wincc import push
from ..wincc.receiver import millis
from .wincc import Admin, DB, _get

router = APIRouter(prefix="/api/wincc/out", tags=["wincc"])
Scope = Literal["status", "points", "latest", "history", "faults", "events"]
Code = Annotated[str, StringConstraints(pattern="^[A-Z]$")]
Point = Annotated[StrictInt, Field(ge=1, le=2147483647)]


class Selection(BaseModel, extra="forbid"):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00]+$")]
    enabled: StrictBool = False
    all_points: StrictBool = False
    point_ids: list[Point] = Field(default_factory=list, max_length=5000)
    sources: list[Code] = Field(default_factory=list, max_length=26)

    @field_validator("point_ids", "sources")
    @classmethod
    def distinct(cls, value):
        return list(dict.fromkeys(value))


class Client(Selection):
    enabled: StrictBool = True
    scopes: list[Scope] = Field(min_length=1, max_length=6)
    allowed_ips: list[Annotated[str, Field(pattern=r"^[0-9.]+(/[0-9]{1,2})?$")]] = Field(
        default_factory=list, max_length=256)
    expires_at: StrictInt | None = Field(None, ge=0, le=2**63 - 1)

    @field_validator("allowed_ips")
    @classmethod
    def networks(cls, ips):
        for ip in ips:
            IPv4Network(ip, strict=False)
        return list(dict.fromkeys(ips))

    @field_validator("scopes")
    @classmethod
    def unique_scopes(cls, value):
        return list(dict.fromkeys(value))


class Push(Selection):
    url: str = Field(min_length=1, max_length=4096)
    secret: str = Field("", max_length=4096)
    interval_s: StrictInt = Field(60, ge=5, le=3600)


def _capacity(db, model):
    begin_sqlite_write(db)
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text(f"LOCK TABLE {model.__tablename__} IN SHARE ROW EXCLUSIVE MODE"))
    if db.scalar(select(func.count()).select_from(model)) >= 20:
        raise HTTPException(409, "too many wincc output configurations")


def _client(row):
    return {k: getattr(row, k) for k in (*Client.model_fields, "id", "hint", "created_at", "last_used_at", "last_ip")}


def _issue(db, row, admin, response, action):
    token = "mwo_" + secrets.token_urlsafe(32)
    row.digest = hashlib.sha256(token.encode()).hexdigest()
    row.hint = token[-4:]
    db.flush()
    audit.log(db, user_id=admin.id, entity="wincc_out_client", entity_id=row.id, action=action,
              new={k: getattr(row, k) for k in Client.model_fields} if action == "create" else None)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return _client(row) | dict(token=token)


@router.get("/clients")
def clients(db: DB, admin: Admin):
    return [_client(r) for r in db.scalars(select(WinccOutClient).order_by(WinccOutClient.id))]


@router.post("/clients")
def create_client(body: Client, db: DB, admin: Admin, response: Response):
    _capacity(db, WinccOutClient)
    row = WinccOutClient(created_at=millis(), **body.model_dump())
    db.add(row)
    return _issue(db, row, admin, response, "create")


@router.put("/clients/{id}")
def update_client(id: int, body: Client, db: DB, admin: Admin):
    row = _get(db, WinccOutClient, id, True)
    audit.log_changes(db, row, body.model_dump(), user_id=admin.id, entity="wincc_out_client", entity_id=id)
    db.commit()
    return _client(row)


@router.post("/clients/{id}/rotate")
def rotate(id: int, db: DB, admin: Admin, response: Response):
    return _issue(db, _get(db, WinccOutClient, id, True), admin, response, "rotate")


@router.delete("/clients/{id}", status_code=204)
def delete_client(id: int, db: DB, admin: Admin):
    row = _get(db, WinccOutClient, id, True)
    audit.log(db, user_id=admin.id, entity="wincc_out_client", entity_id=id, action="delete", old=dict(name=row.name))
    db.delete(row)
    db.commit()


def _push(row):
    fields = {k: getattr(row, k) for k in (*Selection.model_fields, "interval_s", "id",
                                          "last_try_at", "last_ok_at", "last_error")}
    return fields | dict(url=secretbox.decrypt(row.url_enc), has_secret=bool(row.secret_enc))


def _save_push(db, admin, body, ident=None):
    try:
        push.validate_url(body.url)
    except ValueError:
        raise HTTPException(422, "invalid wincc push url") from None
    fields = body.model_dump(exclude={"url", "secret"})
    if ident is None:
        _capacity(db, WinccOutPush)
        row = WinccOutPush(**fields)
        db.add(row)
    else:
        row = _get(db, WinccOutPush, ident, True)
        audit.log_changes(db, row, fields, user_id=admin.id, entity="wincc_out_push", entity_id=ident)
    url_changed = ident is None or secretbox.decrypt(row.url_enc) != body.url
    if url_changed:
        row.last_ok_at = row.last_try_at = row.last_error = None
    row.url_enc = secretbox.encrypt(body.url)
    changed = "secret" in body.model_fields_set
    if changed:
        row.secret_enc = secretbox.encrypt(body.secret) if body.secret else None
    db.flush()
    if url_changed or changed:
        audit.log(db, user_id=admin.id, entity="wincc_out_push", entity_id=row.id,
                  action="create" if ident is None else "update", new=fields if ident is None else None,
                  extra=dict(url_changed=url_changed, secret_changed=changed))
    db.commit()
    push.refresh(row.id)
    return _push(row)


@router.get("/pushes")
def pushes(db: DB, admin: Admin):
    return [_push(r) for r in db.scalars(select(WinccOutPush).order_by(WinccOutPush.id))]


@router.post("/pushes")
def create_push(body: Push, db: DB, admin: Admin):
    return _save_push(db, admin, body)


@router.put("/pushes/{id}")
def update_push(id: int, body: Push, db: DB, admin: Admin):
    return _save_push(db, admin, body, id)


@router.delete("/pushes/{id}", status_code=204)
def delete_push(id: int, db: DB, admin: Admin):
    row = _get(db, WinccOutPush, id, True)
    audit.log(db, user_id=admin.id, entity="wincc_out_push", entity_id=id, action="delete", old=dict(name=row.name))
    db.delete(row)
    db.commit()
    push.refresh(id)


@router.post("/pushes/{id}/test")
def test_push(id: int, db: DB, admin: Admin):
    _get(db, WinccOutPush, id)
    db.commit()
    error = push.run(id, admin.id)
    return dict(ok=error is None, error=error)
