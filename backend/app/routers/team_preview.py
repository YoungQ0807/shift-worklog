"""调班试算。预览无写入；确认时在同一事务中重算，再沿用原写入及留痕路径。"""

from collections import Counter
from dataclasses import replace
from datetime import timedelta, timezone
from hashlib import sha256
import json
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import attendance_service, permissions, roster, worker_history
from ..config import get_settings
from ..db import get_db
from ..departments import get_dept
from ..models import Task, Team, User, Worker
from ..schedule_service import load_schedule, member_days
from ..security import get_current_user
from ..shifts import ORDER, OFF, check_hours, coverage_problems, parse_hours
from .schedule import TeamShiftIn, TeamSwapIn, _apply_team_shift, _check_swap, _range

router = APIRouter(prefix="/api/team-shifts", tags=["schedule"])
_confirm_lock = Lock()  # SQLite 忽略 FOR UPDATE，本站单进程内也要串行确认。


class Confirmation(BaseModel):
    change: TeamShiftIn | TeamSwapIn
    revision: str


def _ids(change):
    if isinstance(change, TeamSwapIn):
        if change.team_a == change.team_b:
            raise HTTPException(400, "need two different teams")
        return (change.team_a, change.team_b)
    return (change.team_id,)


def _candidate(db, before, teams, days, change):
    overrides = before.overrides.copy()
    edits = {}
    if isinstance(change, TeamShiftIn):
        value = change.shift_kind
        if change.hours and change.hours.strip():
            try:
                value = check_hours(change.hours.replace(" ", "").replace("，", ","), before.night_start)
                if not parse_hours(value):
                    raise ValueError("format HH:MM-HH:MM")
            except ValueError as exc:
                raise HTTPException(400, f"bad hours {change.hours!r}: {exc}") from exc
    for d in days:
        for i, t in enumerate(teams):
            if not t.active_on(d):
                raise HTTPException(400, f"preview inactive on {d}")
            entry = before.team_entry(teams[1-i], d) if len(teams) == 2 else value
            edits[t.id, d] = entry
            if entry == before.planned_entry(t, d):
                overrides.pop((t.id, d), None)
            else:
                overrides[t.id, d] = entry
    # 旧 member_fn 闭包仍指向原排班；重建，不能只 replace(overrides=...)。
    own = replace(before, overrides=overrides, member_fn=None, _member_cache={})
    return replace(own, member_fn=lambda d: member_days(db, own, d), _member_cache={}), edits


def _assignment(sched, t, d):
    raw = sched.team_entry(t, d)
    kind = sched.shift_of(t, d)
    result = dict(team=t.id, kind=kind, raw=raw, override=(t.id, d) in sched.overrides)
    if parse_hours(raw):
        result["hours"] = [[v.isoformat(timespec="minutes") for v in pair] for pair in sched.entry_hours(raw, d)]
        day, k = sched.next_shift(d, kind)
        target = sched.main_team_on(day, k, t.dept)
        result["handover"] = dict(day=str(day), kind=k, team=target.id if target else None)
    return result


def _slots(db, sched, workers, days, dept, tl):
    start, end = days[0], days[-1]
    eff = attendance_service.effective(db, workers, start - timedelta(days=1), end + timedelta(days=1), sched)
    issues = {(d, k): issue for d, k, issue, _ in coverage_problems(sched, start, end, dept)}
    slots = {}
    for d in days:
        for k in ORDER:
            teams = [t.id for t in sched.teams_on(d, k, dept)]
            window = sched.shift_window(d, k)
            staff, guests = [], []
            for w in workers:
                p = roster.presence(sched, eff[w.id], w, d, k, *window)
                if p is None or roster.dept_of(sched, p, w) != dept:
                    continue
                staff.append(w.id)
                home = sched.team(tl.on(w.id, d).team_id)
                if (home.dept if home else w.department_id) != dept:
                    guests.append(w.name)
            alerts = [issues[d, k]] if (d, k) in issues else []
            if teams and not staff:
                alerts.append("empty")
            slots[d, k] = dict(teams=teams, count=len(staff), guests=guests, alerts=alerts,
                               staff=staff)
    return eff, slots


def _bookings(db, who, before, after, days, dept):
    # 只返回可见、尚未锁定班组的自动预订数量。固定预订不重派。
    tz = get_settings().tz
    start = before.shift_start(days[0], ORDER[0]).replace(tzinfo=tz).astimezone(timezone.utc)
    end = before.shift_window(days[-1], ORDER[-1])[1].replace(tzinfo=tz).astimezone(timezone.utc)
    visible = who.visible_team_ids()
    ids = [t.id for t in before.teams if t.dept == dept and (visible is None or t.id in visible)]
    times = db.scalars(select(Task.chain_started_at).where(
        Task.team_id.in_(ids), Task.plan_auto.is_(True), Task.status == "not_started",
        Task.handover_count == 0, Task.chain_started_at >= start, Task.chain_started_at < end))
    counts = Counter()
    for at in times:
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        counts[before.shift_at(at.astimezone(tz).replace(tzinfo=None))] += 1
    out = {}
    for (d, k), count in counts.items():
        old, new = (s.main_team_on(d, k, dept) for s in (before, after))
        if old != new:
            out[d, k] = dict(count=count, old=old.id if old else None, new=new.id if new else None)
    return out


def _simulate(db, user, dept, change):
    ids = _ids(change)
    days = _range(change.start, change.end)
    before = load_schedule(db)
    teams = [before.team(tid) for tid in ids]
    if isinstance(change, TeamSwapIn):
        _check_swap(*teams)
    who = permissions.who(db, user, sched=before)
    permissions.require(any(who.team_ok("schedule.team_shift", tid) for tid in ids), "not your team")
    if any(t is None or t.dept != dept for t in teams):
        raise HTTPException(400, "team not found")
    after, edits = _candidate(db, before, teams, days, change)
    workers = list(db.scalars(select(Worker).where(Worker.is_active.is_(True)).order_by(Worker.id)))
    tl = worker_history.Timelines(db, workers)
    old_eff, old = _slots(db, before, workers, days, dept, tl)
    new_eff, new = _slots(db, after, workers, days, dept, tl)
    bookings = _bookings(db, who, before, after, days, dept)
    rows = []
    for d in days:
        people = []
        for w in workers:
            entry = tl.on(w.id, d)
            if entry.team_id not in ids:
                continue
            a, b = old_eff[w.id][d], new_eff[w.id][d]
            reason = "attendance" if a.source != "default" else "personal" if entry.cycle else None
            if reason:
                people.append(dict(id=w.id, name=w.name, team=entry.team_id, reason=reason,
                                   before=a.shift_kind or a.status or OFF, after=b.shift_kind or b.status or OFF))
        slots = []
        for k in ORDER:
            prev, nxt = old[d, k], new[d, k]
            if nxt["count"] < prev["count"]:
                nxt["alerts"].append("reduced")
            slots.append(dict(kind=k, before=prev, after=nxt, booking=bookings.get((d, k))))
        rows.append(dict(day=str(d), before=[_assignment(before, t, d) for t in teams],
                         after=[_assignment(after, t, d) for t in teams], slots=slots, people=people))
    snapshot = [user.id, dept, change.model_dump(mode="json"), rows]
    revision = sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
    for row in rows:
        for slot in row["slots"]:
            for side in ("before", "after"):
                slot[side].pop("staff")  # 把同人数换人纳入版本校验，不返回全员 id。
    return dict(days=rows, revision=revision), edits


@router.post("/preview")
def preview(change: TeamShiftIn | TeamSwapIn, db: Session = Depends(get_db),
            user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    return _simulate(db, user, dept, change)[0]


@router.post("/confirm")
def confirm(body: Confirmation, db: Session = Depends(get_db),
            user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    change = body.change
    ids = _ids(change)
    with _confirm_lock:
        list(db.scalars(select(Team).where(Team.id.in_(ids)).order_by(Team.id)
                        .with_for_update().execution_options(populate_existing=True)))
        result, edits = _simulate(db, user, dept, change)
        if body.revision != result["revision"]:
            raise HTTPException(409, "shift preview changed")
        for tid in ids:
            _apply_team_shift(db, tid, _range(change.start, change.end),
                              lambda d: edits[tid, d], change.note, user.id)
        db.commit()
    return {"saved": True}
