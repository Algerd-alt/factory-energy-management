"""认证相关 API 路由：登录、获取当前用户信息."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dependencies import get_current_user, get_db
from models.user import User
from services.auth import create_access_token, get_password_hash, verify_password

router = APIRouter(prefix="/api/auth", tags=["认证"])


class LoginRequest(BaseModel):
  """登录请求体."""
  username: str
  password: str


class LoginResponse(BaseModel):
  """登录响应体."""
  access_token: str
  token_type: str = "bearer"


class UserInfo(BaseModel):
  """用户信息响应体."""
  id: int
  username: str
  role: str
  is_active: bool

  class Config:
    from_attributes = True


@router.post("/login", response_model=dict)
def login(req: LoginRequest, db: Session = Depends(get_db)):
  """用户登录，验证凭证并返回 JWT 令牌."""
  # 校验输入
  if not req.username.strip() or not req.password.strip():
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="用户名和密码不能为空",
    )

  # 查找用户
  user = db.query(User).filter(User.username == req.username.strip()).first()
  if not user or not verify_password(req.password, user.password_hash):
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail="用户名或密码错误",
    )

  if not user.is_active:
    raise HTTPException(
      status_code=status.HTTP_403_FORBIDDEN,
      detail="用户已被禁用",
    )

  # 创建令牌
  token = create_access_token({"sub": str(user.id), "role": user.role})
  return {"code": 0, "data": {"access_token": token, "token_type": "bearer"}, "message": "success"}


@router.get("/me", response_model=dict)
def get_me(current_user: User = Depends(get_current_user)):
  """获取当前登录用户信息."""
  return {
    "code": 0,
    "data": {
      "id": current_user.id,
      "username": current_user.username,
      "role": current_user.role,
      "is_active": current_user.is_active,
    },
    "message": "success",
  }
