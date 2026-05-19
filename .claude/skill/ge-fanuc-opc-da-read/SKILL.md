---
name: ge-fanuc-opc-da-read
description: "This skill should be used when reading tag values from a GE Fanuc GES OPC DA Server on Windows. Covers diagnosing 32/64-bit COM compatibility, registering OPCAuto.dll via regsvr32, installing 32-bit Python, and reading OPC DA tags via Matrikon.OPC.Automation.1 using pywin32. Triggered when users read OPC tags, connect to GE Fanuc OPC Server, or debug COM errors like class-not-registered or interface-not-supported."
agent_created: true
---

# GE Fanuc GES OPC DA 标签读取

## 环境约束（关键）

| 项 | 说明 |
|---|---|
| OPC Server ProgID | `GEFanuc.GES.OPCServer.1`（注意大小写，**非**全大写 GEFANUC） |
| Server 可执行文件 | `C:\GESOPCSERVER\OPCGETcpipSA.exe`（**32位**进程） |
| OPC Automation Wrapper | `C:\GESOPCSERVER\OPCAuto.dll`（Matrikon OPC Automation 2.0，**32位** DLL） |
| 注册位置 | WOW6432Node（32位注册表），ProgID 为 `Matrikon.OPC.Automation.1` |
| Python 版本要求 | 必须用 **32位 Python**，64位 Python 无法加载 32位 InprocServer32 DLL |
| 推荐 Python 路径 | `D:\Python39_32\python.exe`（Python 3.9.13 32bit） |

> **为什么必须 32 位？**  
> GES OPC Server 是 32 位 COM LocalServer，OPCAuto.dll 也是 32 位 InprocServer。
> 64 位进程调用 32 位 InprocServer32 DLL 会报 `E_NOINTERFACE(-2147467262)` 或 `REGDB_E_CLASSNOTREG(-2147221164)`。

---

## 快速诊断

遇到 COM 错误时，按以下步骤排查：

### 1. 检查 OPC Server 进程是否运行
```powershell
Get-Process -Name "OPCGETcpipSA" -ErrorAction SilentlyContinue
```
若无输出，手动启动 `C:\GESOPCSERVER\OPCGETcpipSA.exe`。

### 2. 检查 OPCAuto.dll 是否已注册（32位注册表）
```powershell
$key32 = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
    [Microsoft.Win32.RegistryHive]::LocalMachine,
    [Microsoft.Win32.RegistryView]::Registry32
)
$k = $key32.OpenSubKey("SOFTWARE\Classes\Matrikon.OPC.Automation.1\CLSID")
if ($k) { Write-Host "已注册: $($k.GetValue(''))" } else { Write-Host "未注册，需要 regsvr32" }
```

### 3. 若未注册，用 32位 regsvr32 注册
```powershell
Start-Process "C:\Windows\SysWOW64\regsvr32.exe" -ArgumentList "/s `"C:\GESOPCSERVER\OPCAuto.dll`"" -Wait
```

### 4. 验证 32位 Python 可用
```
D:\Python39_32\python.exe C:\Temp\check_arch.py
# 应输出: 32 bit
```

若 `D:\Python39_32\python.exe` 不存在，参考下方"初次安装"步骤。

---

## 初次安装（32位 Python 环境）

仅在 `D:\Python39_32\python.exe` 不存在时执行：

```powershell
# 1. 下载 Python 3.9.13 32位安装包
Invoke-WebRequest -Uri "https://www.python.org/ftp/python/3.9.13/python-3.9.13.exe" `
    -OutFile "D:\python-3.9.13-x86.exe" -UseBasicParsing

# 2. 静默安装到 D:\Python39_32（不影响系统 PATH）
Start-Process "D:\python-3.9.13-x86.exe" `
    -ArgumentList "/quiet InstallAllUsers=0 TargetDir=D:\Python39_32 Include_pip=1 Include_test=0 PrependPath=0" `
    -Wait

# 3. 安装 pywin32
Start-Process "D:\Python39_32\python.exe" -ArgumentList "-m pip install pywin32 --quiet" -Wait -NoNewWindow

# 4. 运行 pywin32 postinstall（注册 COM 支持文件）
Start-Process "D:\Python39_32\python.exe" `
    -ArgumentList "D:\Python39_32\Scripts\pywin32_postinstall.py -install" -Wait -NoNewWindow
```

---

## 读取 OPC 标签

使用 `scripts/read_opc_gefanuc.py` 脚本（已包含在本 skill 中）。

### 运行方式
```
D:\Python39_32\python.exe <path-to-skill>/scripts/read_opc_gefanuc.py
```

或直接使用保存在项目中的脚本：
```
D:\Python39_32\python.exe "D:\WorkBuddy项目\.workbuddy\opc\read_opc_gefanuc.py"
```

### 修改标签列表
编辑脚本顶部的 `TAGS` 列表：
```python
TAGS = [
    "Boil.1.FN2210.Motor_run",
    # 在此添加更多标签...
]
```

### 理解返回值
- `Motor_run = False` → 电机停止
- `Motor_run = True`  → 电机运行中
- 质量 `Good (0xc0)` → 数据有效；`Bad (0x00)` → 通讯故障

---

## 常见错误码

| HRESULT | 含义 | 解决方法 |
|---------|------|----------|
| `0x80040154` (-2147221164) | 没有注册类 | 用 32位 regsvr32 重新注册 OPCAuto.dll |
| `0x80004002` (-2147467262) | 不支持此接口 | 用 32位 Python，不能用 64位 |
| `0x800706BA` | RPC 服务器不可用 | OPC Server 进程未运行 |
| `0x80070005` | 拒绝访问 | 以管理员权限运行 |
| `0x80020009` | DISP_E_EXCEPTION | 标签路径有误，检查 Item ID 拼写 |

---

## 注意事项

1. Win32 exception releasing IUnknown 的 stderr 警告可忽略，是 Matrikon Automation Wrapper 的已知问题，不影响读值
2. 读取源 `item.Read(2)` 中 `2 = OPCDevice`（直接从设备读），`1 = OPCCache`（从缓存读，更快但可能不是最新值）
3. OPC Server 版本为 5.80.4541，支持 OPC DA 2.0 规范
