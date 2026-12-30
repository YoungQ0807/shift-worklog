"""看板上的现有数据：每个单位的在岗、任务、故障、备件个数。只给「运营总览：查看」的人，只返回个数。"""

from collections import defaultdict

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import departments, equipment_stats, permissions, roster
from ..db import get_db
from ..models import Equipment, SparePart, SpareUsage, Task, Team, User
from ..schedule_service import load_schedule, local_now
from ..security import get_current_user
from ..task_service import OPEN, overdue_clause, visible_now

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


class UnitCounts(BaseModel):
    id: int
    on_duty: int = 0
    in_progress: int = 0
    not_started: int = 0
    overdue: int = 0
    faults_month: int = 0
    spare_pending: int = 0
    low_stock: int = 0


class DashboardOut(BaseModel):
    shift_kind: str
    units: list[UnitCounts]


def _count_tasks(db: Session, *conditions) -> dict[int, int]:
    query = (select(Team.department_id, func.count()).select_from(Task).join(Team, Team.id == Task.team_id)
             .where(Task.status.in_(OPEN), visible_now(), *conditions).group_by(Team.department_id))
    return dict(db.execute(query).all())


@router.get("", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    permissions.require(permissions.who(db, user).has("overview.view"))
    sched = load_schedule(db)
    now = local_now()
    day, kind = sched.shift_at(now)
    out = {d.id: UnitCounts(id=d.id) for d in departments.all_departments(db, active_only=True)}

    for dept, row in out.items():
        row.on_duty = len(roster.on_duty(db, sched, day, kind, dept, now))
    for field, conditions in (("in_progress", [Task.status == "in_progress"]),
                              ("not_started", [Task.status == "not_started"]),
                              ("overdue", [overdue_clause(db, now)])):
        for dept, n in _count_tasks(db, *conditions).items():
            if dept in out:
                setattr(out[dept], field, n)

    # 本月故障：口径和「设备统计」一样，一条移交链算一次（一条链关联几台设备也只算一次）
    equipment = list(db.scalars(select(Equipment.id)))
    teams = dict(db.execute(select(Team.id, Team.department_id)).all())
    faults = defaultdict(set)
    for chain_list in equipment_stats.chains(db, equipment, day.replace(day=1), day).values():
        for c in chain_list:
            if c.fault:
                faults[teams.get(c.root.team_id)].add(c.root.id)

    pending = dict(db.execute(select(SpareUsage.department_id, func.count()).where(SpareUsage.status == "pending")
                              .group_by(SpareUsage.department_id)).all())
    low = defaultdict(int)
    for part in db.scalars(select(SparePart).where(SparePart.is_active.is_(True), SparePart.minimum_qty > 0)):
        if sum(b.quantity - b.reserved_qty for b in part.balances) < part.minimum_qty:
            low[part.department_id] += 1
    for dept, row in out.items():
        row.faults_month, row.spare_pending, row.low_stock = len(faults[dept]), pending.get(dept, 0), low[dept]
    return DashboardOut(shift_kind=kind, units=list(out.values()))
