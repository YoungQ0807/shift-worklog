"""异常提醒的「问题出在哪里」和「只重查这一条」。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import spare_issue_explain, spare_issue_service as service, spare_service
from ..db import get_db
from ..departments import get_dept
from ..models import SpareIssue, User
from ..security import get_current_user
from .spare_issues import IssueRoute, _who

router = APIRouter(prefix="/api/spares", tags=["spare-issues"], route_class=IssueRoute)


def _issue(db, user, dept, issue_id, lock=False):
    query = service.visible_query(user, dept).where(SpareIssue.id == issue_id)
    row = db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404)
    return row


@router.get("/issues/{issue_id:int}/explain")
def explain_issue(issue_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                  dept: int | None = Depends(get_dept)):
    who = _who(db, user, dept, "spare.view")
    return spare_issue_explain.explain(db, _issue(db, user, dept, issue_id), who)


@router.post("/issues/{issue_id:int}/recheck")
def recheck_issue(issue_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                  dept: int | None = Depends(get_dept)):
    """改完资料后只重查这一条：问题没了自动关闭，还在就更新。"""
    _who(db, user, dept, "spare.manage")
    row = _issue(db, user, dept, issue_id, lock=True)
    if not service.single_check(row):
        raise HTTPException(400, "spare issue needs full check")
    present = service.recheck(db, user, dept, row)
    db.commit()
    return {"present": present, "issue": service.outputs(db, [row], user)[0],
            "open_count": service.open_count(db, user, dept)}


@router.get("/{spare_id:int}/equipment-links")
def equipment_links(spare_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                    dept: int | None = Depends(get_dept)):
    """备件的适用设备现在各是什么情况（修改备件时列出已经失效的）。"""
    _who(db, user, dept, "spare.view")
    return spare_issue_explain.equipment_links(db, spare_service.get_part(db, spare_id, dept))
