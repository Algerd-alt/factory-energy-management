"""审计日志查询 API."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from models.audit import AuditLog
from dependencies import get_current_user, get_db

router = APIRouter(prefix="/api", tags=["审计日志"])


@router.get("/audit/logs")
def list_logs(
  page: int = Query(1, ge=1),
  page_size: int = Query(50, ge=1, le=200),
  db: Session = Depends(get_db),
  _current_user=Depends(get_current_user),
):
  """查询操作审计日志，分页返回，按时间倒序."""
  total = db.query(AuditLog).count()
  items = (
    db.query(AuditLog)
    .order_by(AuditLog.created_at.desc())
    .offset((page - 1) * page_size)
    .limit(page_size)
    .all()
  )
  return {
    "code": 0,
    "data": {
      "items": [
        {
          "id": a.id,
          "username": a.username,
          "action": a.action,
          "target_type": a.target_type,
          "target_id": a.target_id,
          "detail": a.detail,
          "created_at": a.created_at.isoformat(),
        }
        for a in items
      ],
      "total": total,
    },
    "message": "success",
  }
