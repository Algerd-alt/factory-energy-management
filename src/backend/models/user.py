"""用户模型模块，定义用户认证与角色."""

from datetime import datetime, timezone, timedelta

from sqlalchemy import Boolean, DateTime, Integer, String

CHINA_TZ = timezone(timedelta(hours=8))
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class User(Base):
  """用户模型，存储登录凭证与角色信息."""

  __tablename__ = "users"

  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
  password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
  role: Mapped[str] = mapped_column(
    String(20),
    nullable=False,
    default="visitor",
    comment="角色: super_admin, energy_admin, workshop_director, visitor"
  )
  is_active: Mapped[bool] = mapped_column(Boolean, default=True)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), default=lambda: datetime.now(CHINA_TZ)
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    default=lambda: datetime.now(CHINA_TZ),
    onupdate=lambda: datetime.now(CHINA_TZ),
  )

  def __repr__(self) -> str:
    """返回用户对象的字符串表示."""
    return f"<User(id={self.id}, username='{self.username}', role='{self.role}')>"
