"""操作审计日志模型."""
from datetime import datetime, timezone, timedelta

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from database import Base

CHINA_TZ = timezone(timedelta(hours=8))


class AuditLog(Base):
  """操作审计日志，记录用户对资源的创建/编辑/删除操作."""

  __tablename__ = "audit_logs"

  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  user_id: Mapped[int] = mapped_column(Integer, nullable=False)
  username: Mapped[str] = mapped_column(String(50), nullable=False)
  action: Mapped[str] = mapped_column(String(20), nullable=False)  # create/update/delete
  target_type: Mapped[str] = mapped_column(String(30), nullable=False)  # factory/workshop/section/meter/point/rule
  target_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
  detail: Mapped[str | None] = mapped_column(String(500), nullable=True)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), default=lambda: datetime.now(CHINA_TZ)
  )
