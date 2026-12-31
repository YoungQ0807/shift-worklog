"""厂部归属：单位和设备跟着上级走，业务记录只记当时的厂。"""

from collections import defaultdict

from sqlalchemy import event, inspect, select, update
from sqlalchemy.orm import Session

from .models import (
    AiReport, CameraTopology, CameraTopologyVersion, Department, Equipment, Plant, Project,
    SpareMovement, Task, Team, TopologyLedger, TopologyVersion, WinccBot, WinccOutClient,
    WinccOutPush, WinccReport, WinccScreen, WinccSource, Workshop,
)

_SHARED = (TopologyLedger, TopologyVersion, CameraTopology, CameraTopologyVersion,
           WinccSource, WinccScreen, WinccReport, WinccBot, WinccOutClient, WinccOutPush)


def _key(obj):
    return obj.id if obj.id is not None else obj


def _ref(obj, name):
    # 通过关系一起新建时，外键还没写入，父对象也可能还没有编号。
    added = inspect(obj).attrs[name].history.added
    if added:
        return _key(added[0]) if added[0] is not None else None
    return getattr(obj, name + "_id")


def _changed(obj, *fields):
    attrs = inspect(obj).attrs
    return any(attrs[f].history.has_changes() for f in fields)


@event.listens_for(Session, "before_flush")
def _sync_plant(session: Session, _ctx, _instances):
    shops, teams, deps = {}, {}, set()
    by_team, by_dept, shared = {}, {}, []
    pending = session.new
    moved = []
    for obj in list(pending) + list(session.dirty):
        new = obj in pending
        if isinstance(obj, Workshop) and (new or _changed(obj, "plant")):
            shops[_key(obj)] = obj.plant or "concentrator"
            if not new:
                moved.append(obj.id)
        elif isinstance(obj, Department) and (new or _changed(obj, "workshop_id", "workshop", "plant_id")):
            deps.add(obj)
        elif isinstance(obj, Team) and (new or _changed(obj, "department_id", "department")):
            teams[_key(obj)] = _ref(obj, "department")
        elif isinstance(obj, Equipment) and (new or _changed(obj, "department_id", "department", "plant_id")):
            dept = _ref(obj, "department")
            if dept is None:
                shared.append(obj)
            else:
                by_dept[obj] = dept
        elif isinstance(obj, (Task, Project)):
            if (new and obj.plant_id is None) or (not new and _changed(obj, "team_id", "team")):
                by_team[obj] = _ref(obj, "team")
        elif new and isinstance(obj, (SpareMovement, AiReport)) and obj.plant_id is None:
            dept = _ref(obj, "department")
            if dept is None and isinstance(obj, AiReport):
                by_team[obj] = _ref(obj, "team")
            else:
                by_dept[obj] = dept
        elif new and isinstance(obj, _SHARED) and obj.plant_id is None:
            shared.append(obj)

    if not (moved or deps or shared or by_team or by_dept):
        return

    with session.no_autoflush:
        if moved:
            deps.update(session.scalars(select(Department).where(Department.workshop_id.in_(moved))))

        owners = _sync_departments(session, shops, deps, shared)

        # 普通任务批量只查一次；同次新建或调动的班组、单位优先取内存里的值。
        missing = set(by_team.values()) - teams.keys() - {None}
        if missing:
            q = select(Team.id, Team.department_id, Department.plant_id).join(Department).where(Team.id.in_(missing))
            for team, dept, plant in session.execute(q):
                teams[team] = dept
                owners.setdefault(dept, plant)
        for obj, team in by_team.items():
            by_dept[obj] = teams.get(team)
        missing = set(by_dept.values()) - owners.keys() - {None}
        if missing:
            owners.update(session.execute(select(Department.id, Department.plant_id)
                                          .where(Department.id.in_(missing))).all())
        for obj, dept in by_dept.items():
            obj.plant_id = owners.get(dept)


def _sync_departments(session, shops, deps, shared):
    # 先按本次修改算单位，再批量同步设备。旧任务、项目、流水和报告不跟着改。
    if not deps and not shared:
        return {}
    shop_ids = {d: _ref(d, "workshop") for d in deps}
    missing = set(shop_ids.values()) - shops.keys() - {None}
    if missing:
        shops.update(session.execute(select(Workshop.id, Workshop.plant).where(Workshop.id.in_(missing))).all())
    shops[None] = "concentrator"
    owners = {}
    plants = dict(session.execute(select(Plant.code, Plant.id)).all())
    changes = defaultdict(list)
    for dep, shop in shop_ids.items():
        dep.plant_id = owners[_key(dep)] = plants[shops[shop]]
        if inspect(dep).persistent and _changed(dep, "plant_id"):
            changes[dep.plant_id].append(dep.id)
    for plant, ids in changes.items():
        session.execute(update(Equipment).where(Equipment.department_id.in_(ids))
                        .values(plant_id=plant).execution_options(synchronize_session="fetch"))
    # 同批调出单位的设备最后按新归属赋值，避免被上面的批量更新覆盖。
    for obj in shared:
        obj.plant_id = plants["concentrator"]
    return owners
