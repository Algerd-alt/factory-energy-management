"""OPC DA 服务器扫描 API 路由，提供本地 OPC DA 服务器枚举与 GE OPC 桥接功能."""

import json
import platform
import subprocess
import winreg
from pathlib import Path

from pydantic import BaseModel, Field

from fastapi import APIRouter, Depends, HTTPException

from config import settings
from dependencies import get_current_user
from models.user import User

router = APIRouter(prefix="/api/opc", tags=["OPC"])


class ReadTagsRequest(BaseModel):
  """OPC 标签批量读值请求体."""
  tags: list[str] = Field(..., min_length=1, max_length=100, description="标签路径列表")


def _enumerate_via_opcenum() -> list[dict]:
  """通过 OPCEnum COM 服务 (OPC.ServerEnumerator.1) 枚举 OPC DA 服务器."""
  import pythoncom
  import win32com.client

  pythoncom.CoInitialize()
  try:
    opc_enum = win32com.client.Dispatch("OPC.ServerEnumerator.1")
    # GetOPCServers 返回值为 None 或可迭代对象
    raw = opc_enum.GetOPCServers("All")
    prog_ids: list[str] = []
    if raw is not None:
      if isinstance(raw, str):
        prog_ids = [raw]
      else:
        try:
          prog_ids = list(raw)
        except TypeError:
          prog_ids = [str(raw)]

    result = []
    for prog_id in prog_ids:
      pid = str(prog_id).strip()
      if not pid:
        continue
      description = pid
      try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, pid) as key:
          desc_val = winreg.QueryValue(key, "")
          if desc_val:
            description = str(desc_val)
      except OSError:
        pass
      result.append({"prog_id": pid, "description": description})
    return result
  finally:
    pythoncom.CoUninitialize()


def _enumerate_via_registry() -> list[dict]:
  """通过扫描 Windows 注册表 HKEY_CLASSES_ROOT 下包含 'opc' 的 ProgID 枚举 OPC 服务器."""
  result = []
  with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "") as root_key:
    index = 0
    while True:
      try:
        subkey_name = winreg.EnumKey(root_key, index)
        index += 1
        if "opc" not in subkey_name.lower():
          continue
        description = subkey_name
        try:
          with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, subkey_name) as prog_key:
            desc_val = winreg.QueryValue(prog_key, "")
            if desc_val:
              description = str(desc_val)
        except OSError:
          pass
        result.append({"prog_id": subkey_name, "description": description})
      except OSError:
        break
  return result


def _call_opc_bridge(action: str, server: str, device: str | None = None, tags: str | None = None) -> dict:
  """调用 32-bit Python OPC 桥接脚本，返回解析后的 JSON 字典."""
  bridge_path = Path(__file__).resolve().parent.parent / "_opc_bridge.py"

  cmd = [
    settings.opc32_python_path,
    str(bridge_path),
    "--action",
    action,
    "--server",
    server,
  ]
  if device is not None:
    cmd.extend(["--device", device])
  if tags is not None:
    cmd.extend(["--tags", tags])

  # Windows 上隐藏控制台窗口
  is_windows = platform.system() == "Windows"
  if is_windows:
    creationflags = 0x08000000  # CREATE_NO_WINDOW
  else:
    creationflags = 0

  try:
    result = subprocess.run(
      cmd,
      capture_output=True,
      text=True,
      timeout=15,
      creationflags=creationflags,
    )
  except subprocess.TimeoutExpired:
    return {"code": 1, "data": None, "message": "OPC bridge timeout"}

  if result.returncode != 0:
    stderr_msg = result.stderr.strip() if result.stderr.strip() else "桥接脚本返回非零退出码"
    raise HTTPException(
      status_code=500,
      detail={
        "code": 1,
        "data": None,
        "message": f"OPC 桥接脚本执行失败: {stderr_msg}",
      },
    )

  try:
    output = json.loads(result.stdout)
  except json.JSONDecodeError:
    raise HTTPException(
      status_code=500,
      detail={
        "code": 1,
        "data": None,
        "message": "OPC 桥接脚本输出不是有效的 JSON",
      },
    )

  return output


@router.get("/servers")
def list_opc_servers(current_user: User = Depends(get_current_user)):
  """扫描本地 Windows 系统上已安装的 OPC DA 服务器."""
  try:
    servers = _enumerate_via_opcenum()
  except Exception:
    servers = _enumerate_via_registry()
  return {"code": 0, "data": servers, "message": "success"}


@router.get("/servers/{prog_id}/topology")
def get_opc_topology(prog_id: str, current_user: User = Depends(get_current_user)):
  """浏览 OPC 服务器设备拓扑（两层：设备 → PLC），含点位统计和示例标签."""
  return _call_opc_bridge("topology", prog_id)


@router.get("/servers/{prog_id}/devices/{device_path:path}/tags")
def get_opc_tags(prog_id: str, device_path: str, current_user: User = Depends(get_current_user)):
  """浏览 OPC 服务器指定设备路径下所有标签列表."""
  return _call_opc_bridge("tags", prog_id, device=device_path)


@router.post("/servers/{prog_id}/read-tags")
def read_opc_tags(prog_id: str, body: ReadTagsRequest, current_user: User = Depends(get_current_user)):
  """批量读取 OPC 标签实时值（值、质量、时间戳），单次最多 100 个标签."""
  tags_str = ",".join(body.tags)
  return _call_opc_bridge("read", prog_id, tags=tags_str)
