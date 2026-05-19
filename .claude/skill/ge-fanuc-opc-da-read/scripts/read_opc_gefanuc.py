"""
GE Fanuc GES OPC Server DA 读取工具
===================================
必须使用 32 位 Python 运行: D:\Python39_32\python.exe read_opc_gefanuc.py

环境要求:
  - D:\Python39_32\python.exe  (Python 3.9.13 32bit)
  - pip install pywin32
  - C:\GESOPCSERVER\OPCAuto.dll 已通过 SysWOW64\regsvr32.exe 注册
  - GEFanuc.GES.OPCServer.1 (OPCGETcpipSA.exe) 进程正在运行
"""

import win32com.client
import pythoncom
import pywintypes
from datetime import datetime

SERVER_NAME = "GEFanuc.GES.OPCServer.1"

# ==== 修改此处：填入要读取的标签 ====
TAGS = [
    "Boil.1.FN2210.Motor_run",
    # 在此添加更多标签，例如:
    # "Boil.1.FN2210.PV",
    # "Boil.2.FN2210.Motor_run",
]
# =====================================


def read_opc_tags(server_name: str, tag_list: list) -> dict:
    """
    读取 OPC DA 标签值，返回结果字典。
    
    参数:
        server_name: OPC Server ProgID，如 'GEFanuc.GES.OPCServer.1'
        tag_list:    标签路径列表
    
    返回:
        dict: {tag_name: {"value": ..., "quality": "Good/Bad/Uncertain", "timestamp": ...}}
    """
    pythoncom.CoInitialize()
    results = {}

    try:
        opc = win32com.client.Dispatch("Matrikon.OPC.Automation.1")
        opc.Connect(server_name)

        ts_now = datetime.now().strftime("%H:%M:%S")
        print(f"[{ts_now}] 已连接 {server_name} "
              f"v{opc.MajorVersion}.{opc.MinorVersion}.{opc.BuildNumber}  "
              f"State={opc.ServerState} (1=Running)")

        # 创建临时读取组
        group = opc.OPCGroups.Add("ReadGroup")
        group.IsActive   = True
        group.UpdateRate = 250  # ms

        # 批量添加 Items
        item_objs = [
            group.OPCItems.AddItem(tag, idx + 1)
            for idx, tag in enumerate(tag_list)
        ]

        quality_map = {0xC0: "Good", 0x00: "Bad", 0x40: "Uncertain"}

        print("\n" + "=" * 60)
        for tag, item_obj in zip(tag_list, item_objs):
            try:
                # item.Read(source): 1=Cache, 2=Device
                val, quality, timestamp = item_obj.Read(2)

                q_str = quality_map.get(quality & 0xC0, f"Unknown({quality:#04x})")
                results[tag] = {
                    "value":       val,
                    "quality":     q_str,
                    "quality_raw": quality,
                    "timestamp":   str(timestamp),
                }
                print(f"  {tag}")
                print(f"    值    : {val}")
                print(f"    质量  : {q_str}  ({quality:#04x})")
                print(f"    时间  : {timestamp}")
            except Exception as e:
                results[tag] = {"error": str(e)}
                print(f"  {tag}  ->  ERROR: {e}")

        print("=" * 60)

        opc.OPCGroups.Remove("ReadGroup")
        opc.Disconnect()
        print("\n已断开连接。")

    except pywintypes.com_error as e:
        hr = e.args[0]
        msg = e.args[1]
        print(f"\n[COM 错误] 0x{hr & 0xFFFFFFFF:08X}: {msg}")
        _print_com_hint(hr)
    except Exception as e:
        print(f"\n[错误] {type(e).__name__}: {e}")
    finally:
        pythoncom.CoUninitialize()

    return results


def _print_com_hint(hr: int):
    hints = {
        -2147221164: "OPCAuto.dll 未注册 -> 以管理员运行: regsvr32 /s C:\\GESOPCSERVER\\OPCAuto.dll (用 SysWOW64 版本)",
        -2147467262: "接口不支持 -> 必须用 32位 Python (D:\\Python39_32\\python.exe)",
        -2147023174: "RPC 服务器不可用 -> 启动 OPCGETcpipSA.exe",
        -2147024891: "拒绝访问 -> 以管理员权限运行",
    }
    hint = hints.get(hr)
    if hint:
        print(f"  提示: {hint}")


if __name__ == "__main__":
    read_opc_tags(SERVER_NAME, TAGS)
