"""应用配置模块，使用 pydantic-settings 读取环境变量."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
  """应用配置类，从环境变量或 .env 文件加载."""

  database_url: str = "sqlite:///./factory_energy.db"
  jwt_secret_key: str = ""
  jwt_algorithm: str = "HS256"
  jwt_expire_minutes: int = 480

  # 需量预警
  contract_demand_kw: str = "5000"

  # 32-bit OPC 桥接脚本使用的 Python 解释器路径
  opc32_python_path: str = r"D:\Python39_32\python.exe"

  class Config:
    env_file = ".env"
    env_file_encoding = "utf-8"


settings = Settings()
