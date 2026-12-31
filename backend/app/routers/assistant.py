"""AI 智能问答（app/assistant.py）和派工推荐（app/dispatch.py）的接口。"""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import ai_changes, ai_terms, assistant, dispatch, llm_config, outbound, permissions, task_service
from ..db import begin_sqlite_write, get_db
from ..departments import get_dept
from ..models import AiQuestion, User, Worker, utcnow
from ..schedule_service import load_schedule, local_now
from ..schemas import Lang, UTCDateTime
from ..security import get_current_user

router = APIRouter(prefix="/api", tags=["assistant"])
PER_HOUR = 60  # 每人每小时最多问这么多次（防止误操作刷 AI 费用）


class Turn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    lang: Lang = "zh"
    history: list[Turn] = Field(default_factory=list, max_length=20)
    company: bool = False  # 公司级问答（查全部班组），只给系统管理员


class AskOut(BaseModel):
    id: int
    answer: str
    tools: list[str]
    sources: list[dict] = Field(default_factory=list)
    proposal: dict | None = None  # AI 提出、等人确认的改动


class QuestionOut(BaseModel):
    id: int
    user: str
    question: str
    answer: str
    status: str
    error: str | None
    tools: list[str]
    rating: int | None
    proposal: dict | None
    created_at: UTCDateTime


class RatingIn(BaseModel):
    rating: int = Field(ge=-1, le=1)  # 1 有用 / -1 没用 / 0 取消


def _require_ask(db: Session, user: User) -> permissions.Who:
    w = permissions.who(db, user)
    permissions.require(w.has("ai.ask"), "no permission to use AI assistant")
    return w


@router.post("/assistant/ask", response_model=AskOut)
def ask(body: AskIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
        dept: int | None = Depends(get_dept)):
    w = _require_ask(db, user)
    # 问答会把工单、人员、设备、网络资料交给模型：默认只给本地模型（用户 2026-12-31）
    if not (outbound.is_local(llm_config.current().base_url) or outbound.external_qa_allowed(db)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "AI assistant is closed for external AI services")
    if body.company:
        permissions.require(w.is_admin, "admin only")
        dept = None
    recent = db.scalar(select(func.count()).select_from(AiQuestion).where(
        AiQuestion.user_id == user.id, AiQuestion.created_at >= utcnow() - timedelta(hours=1)))
    if recent >= PER_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many questions, try again later")
    ctx = assistant.Ctx(db=db, user=user, who=w, dept=dept, lang=body.lang, company=body.company)
    q = body.question.strip()
    row = AiQuestion(user_id=user.id, department_id=dept, question=q, lang=body.lang)
    try:
        answer, tokens = assistant.ask(ctx, q, [t.model_dump() for t in body.history])
        row.answer, row.tokens = answer, tokens
    except assistant.AssistantError as e:
        row.status, row.error = "failed", str(e)[:500]
    row.tools = ctx.used[:20]
    row.proposal = ctx.proposal if row.status != "failed" else None
    db.add(row)
    db.commit()
    if row.status != "ok":
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"assistant: {row.error}")
    return AskOut(id=row.id, answer=row.answer, sources=list(ctx.sources.values())[:60], tools=[t["name"] for t in row.tools],
                  proposal=_public(row.proposal))


@router.get("/assistant/history", response_model=list[QuestionOut])
def history(all_users: bool = False, only_bad: bool = False, limit: int = Query(default=50, le=200),
            db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """自己问过的；系统管理员 all_users=true 看所有人的（以后改进回答用）。"""
    _require_ask(db, user)
    q = select(AiQuestion, User).join(User, User.id == AiQuestion.user_id)
    if not (all_users and user.role == "admin"):
        q = q.where(AiQuestion.user_id == user.id)
    if only_bad:
        q = q.where((AiQuestion.rating == -1) | (AiQuestion.status == "failed"))
    rows = db.execute(q.order_by(AiQuestion.created_at.desc()).limit(limit)).all()
    names = {w.id: w.name for w in db.scalars(select(Worker).where(
        Worker.id.in_({u.worker_id for _, u in rows if u.worker_id} or {-1})))}
    return [QuestionOut(id=a.id, user=names.get(u.worker_id) or u.username, question=a.question,
                        answer=ai_terms.answer(a.answer, a.lang, a.tools),
                        status=a.status, error=a.error, tools=[t.get("name", "") for t in (a.tools or [])],
                        rating=a.rating, proposal=_public(a.proposal) if a.user_id == user.id else None,
                        created_at=a.created_at) for a, u in rows]


@router.post("/assistant/{qid}/rating", status_code=204)
def rate(qid: int, body: RatingIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.get(AiQuestion, qid)
    if row is None or row.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    row.rating = body.rating or None
    db.commit()


class DecideIn(BaseModel):
    accept: bool  # true = 确认修改，false = 取消


def _public(p: dict | None) -> dict | None:
    return {k: v for k, v in p.items() if k not in ("ops", "day")} if p else None


@router.post("/assistant/{qid}/proposal")
def decide(qid: int, body: DecideIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """确认 / 取消 AI 提出的改动：只有提问的人能点，确认时再查一次权限。"""
    w = _require_ask(db, user)
    begin_sqlite_write(db)
    row = db.scalar(select(AiQuestion).where(AiQuestion.id == qid).with_for_update())
    if row is None or row.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return _public(ai_changes.decide(db, w, row, body.accept))


# ---------------- 派工推荐 ----------------
class RecOut(BaseModel):
    worker_id: int
    name: str
    team_id: int | None
    score: float
    equipment: int
    part: int
    similar: int
    kind: int
    total: int
    avg_hours: float | None
    last_date: str | None
    busy: bool
    assigned: int


class RecPage(BaseModel):
    shift_date: str
    shift_kind: str
    items: list[RecOut]


@router.get("/dispatch/recommend", response_model=RecPage)
def recommend(task_id: int | None = None, team_id: int | None = None, equipment_id: int | None = None,
              part_id: int | None = None, kind: str | None = None, text: str = Query(default="", max_length=2000),
              team_chosen: bool = False, shift_date: date | None = None, shift_kind: str | None = None,
              db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """新建 / 编辑任务时「推荐人员」：只在这条任务那个班次能分配的人里排（同 GET /api/assignable）。"""
    from .tasks import assignment_options

    sched = load_schedule(db)
    who = permissions.who(db, user, sched=sched)
    exclude = None
    if task_id:
        task = task_service.get_task_or_404(db, task_id)
        permissions.require(who.task_ok("task.view", task) or who.task_ok("task.edit", task))
        exclude = task.id
        equipment_id = equipment_id if equipment_id is not None else task.equipment_id
        if part_id is None:
            from .. import task_equipment

            first = next(iter(task_equipment.rows(db, [task])[task.id]), None)
            part_id = first.equipment_part_id if first and first.equipment_id == equipment_id else None
        kind = kind or task.kind
        text = text or (getattr(task, f"content_{task.source_lang}") or "")
    slot = assignment_options(db, who, team_id, task_id, team_chosen=team_chosen,
                              shift_date=shift_date, shift_kind=shift_kind)
    now = local_now()
    items = dispatch.recommend(db, set(slot.worker_ids), today=now.date(), sched=sched, now=task_service.to_utc(now),
                               equipment_id=equipment_id, part_id=part_id, kind=kind, text=text, exclude_task_id=exclude)
    return RecPage(shift_date=slot.shift_date.isoformat(), shift_kind=slot.shift_kind,
                   items=[RecOut(**r) for r in items])
