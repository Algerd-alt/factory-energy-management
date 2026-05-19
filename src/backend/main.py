"""FastAPI 应用入口，包含 CORS、路由注册、启动初始化."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine
from models import User  # noqa: F401 - 确保模型注册
from models.hierarchy import Factory, Workshop, Section, Meter  # noqa: F401
from models.tariff import TariffRule  # noqa: F401
from models.audit import AuditLog  # noqa: F401
from services.auth import get_password_hash


def init_admin_user():
  """初始化默认超级管理员账号，密码从环境变量 ADMIN_PASSWORD 读取."""
  import os
  admin_password = os.getenv("ADMIN_PASSWORD")
  if not admin_password:
    print("[init] ADMIN_PASSWORD not set, skip default admin")
    return

  db: Session = SessionLocal()
  try:
    existing = db.query(User).filter(User.username == "admin").first()
    if not existing:
      admin = User(
        username="admin",
        password_hash=get_password_hash(admin_password),
        role="super_admin",
        is_active=True,
      )
      db.add(admin)
      db.commit()
  finally:
    db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
  """应用生命周期管理：启动时创建表、初始化数据、启动采集引擎."""
  import sys
  from config import settings as s

  if not s.jwt_secret_key:
    print("FATAL: JWT_SECRET_KEY not set")
    sys.exit(1)

  Base.metadata.create_all(bind=engine)
  init_admin_user()

  from services.collector import collector
  collector.start()

  yield

  collector.stop()


app = FastAPI(
  title="工厂能源管理系统",
  description="工厂能源（电能）管理优化系统后端 API",
  version="0.1.0",
  lifespan=lifespan,
)

# CORS 中间件 - 开发阶段允许所有来源
app.add_middleware(
  CORSMiddleware,
  allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
  allow_methods=["*"],
  allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
  """健康检查接口."""
  return {"code": 0, "data": {"status": "ok"}, "message": "success"}


# 注册路由
from api.auth import router as auth_router  # noqa: E402
from api.hierarchy import router as hierarchy_router  # noqa: E402
from api.opc import router as opc_router  # noqa: E402
from api.points import router as points_router  # noqa: E402
from api.dashboard import router as dashboard_router  # noqa: E402
from api.tariff import router as tariff_router  # noqa: E402
from api.audit import router as audit_router  # noqa: E402
from api.users import router as users_router  # noqa: E402

app.include_router(auth_router)
app.include_router(hierarchy_router)
app.include_router(opc_router)
app.include_router(points_router)
app.include_router(dashboard_router)
app.include_router(tariff_router)
app.include_router(audit_router)
app.include_router(users_router)
