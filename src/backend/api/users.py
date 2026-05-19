"""用户管理 API：CRUD 用户."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dependencies import get_current_user, get_db, require_role
from models.user import User
from services.auth import get_password_hash

router = APIRouter(prefix="/api", tags=["用户管理"])

USER_ROLES = ["super_admin", "energy_admin", "workshop_director", "visitor"]


def ok(data=None, message="success"):
  return {"code": 0, "data": data, "message": message}


class UserCreate(BaseModel):
  username: str
  password: str
  role: str = "visitor"
  is_active: bool = True


class UserUpdate(BaseModel):
  username: str | None = None
  password: str | None = None
  role: str | None = None
  is_active: bool | None = None


@router.get("/users")
def list_users(page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
               db: Session = Depends(get_db), _cu=Depends(get_current_user)):
  """分页获取用户列表."""
  total = db.query(User).count()
  items = db.query(User).order_by(User.id).offset((page - 1) * page_size).limit(page_size).all()
  data = [{"id": u.id, "username": u.username, "role": u.role, "is_active": u.is_active,
           "created_at": u.created_at.isoformat()} for u in items]
  return ok({"items": data, "total": total})


@router.post("/users")
def create_user(body: UserCreate, db: Session = Depends(get_db),
                _cu=Depends(require_role("super_admin"))):
  """创建新用户，仅超级管理员可用."""
  if db.query(User).filter(User.username == body.username.strip()).first():
    raise HTTPException(400, "用户名已存在")
  if body.role not in USER_ROLES:
    raise HTTPException(400, f"无效角色: {body.role}")
  u = User(username=body.username.strip(), password_hash=get_password_hash(body.password),
           role=body.role, is_active=body.is_active)
  db.add(u)
  db.commit()
  db.refresh(u)
  return ok({"id": u.id, "username": u.username, "role": u.role, "is_active": u.is_active})


@router.put("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db),
                _cu=Depends(require_role("super_admin"))):
  """更新用户信息，仅超级管理员可用."""
  u = db.query(User).filter(User.id == user_id).first()
  if not u:
    raise HTTPException(404, "用户不存在")
  if body.username is not None:
    u.username = body.username.strip()
  if body.password is not None:
    u.password_hash = get_password_hash(body.password)
  if body.role is not None:
    if body.role not in USER_ROLES:
      raise HTTPException(400, f"无效角色: {body.role}")
    u.role = body.role
  if body.is_active is not None:
    u.is_active = body.is_active
  db.commit()
  db.refresh(u)
  return ok({"id": u.id, "username": u.username, "role": u.role, "is_active": u.is_active})


@router.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db),
                _cu=Depends(require_role("super_admin"))):
  """删除用户，仅超级管理员可用."""
  u = db.query(User).filter(User.id == user_id).first()
  if not u:
    raise HTTPException(404, "用户不存在")
  db.delete(u)
  db.commit()
  return ok()
