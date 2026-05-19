"""数据库引擎和会话管理模块，提供 get_db 依赖."""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
  """SQLAlchemy 声明式基类."""
  pass


def get_db():
  """获取数据库会话的依赖生成器，请求结束后自动关闭."""
  db = SessionLocal()
  try:
    yield db
  finally:
    db.close()
