"""JWT 鉴权服务模块，提供 token 创建/验证和密码哈希."""

from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from config import settings

# bcrypt 密码上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def get_password_hash(password: str) -> str:
  """对明文密码进行 bcrypt 哈希."""
  return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
  """验证明文密码与哈希是否匹配."""
  return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict) -> str:
  """创建 JWT 访问令牌，包含过期时间."""
  to_encode = data.copy()
  expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
  to_encode.update({"exp": expire})
  return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def verify_token(token: str) -> dict | None:
  """验证 JWT 令牌，解码成功返回 payload，失败返回 None."""
  try:
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    return payload
  except JWTError:
    return None
