"""公共依赖模块，提供数据库会话和 JWT 认证依赖."""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from database import get_db as _get_db
from models.user import User
from services.auth import verify_token

# HTTP Bearer 安全方案
bearer_scheme = HTTPBearer()


def get_db():
  """获取数据库会话依赖."""
  yield from _get_db()


def get_current_user(
  credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
  db: Session = Depends(get_db),
) -> User:
  """JWT 认证依赖，从 Authorization header 提取并验证 token，返回当前用户."""
  token = credentials.credentials
  payload = verify_token(token)
  if payload is None:
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail="无效或过期的令牌",
      headers={"WWW-Authenticate": "Bearer"},
    )

  user_id_str: str | None = payload.get("sub")
  if user_id_str is None:
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail="令牌中缺少用户标识",
      headers={"WWW-Authenticate": "Bearer"},
    )

  try:
    user_id = int(user_id_str)
  except (ValueError, TypeError):
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail="令牌中缺少用户标识",
      headers={"WWW-Authenticate": "Bearer"},
    )

  user = db.query(User).filter(User.id == user_id).first()
  if user is None or not user.is_active:
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail="用户不存在或已禁用",
      headers={"WWW-Authenticate": "Bearer"},
    )

  return user


def require_role(*roles: str):
  """角色权限依赖注入，调用时传入允许的角色列表."""
  def checker(current_user: User = Depends(get_current_user)):
    if current_user.role not in roles:
      raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="权限不足")
    return current_user
  return checker
