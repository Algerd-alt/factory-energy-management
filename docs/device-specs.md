# 电表协议规格

> 版本: 1.1.0 | 最后更新: 2026-05-08
> 支持的协议: DL/T645-2007、Modbus TCP、OPC DA

## 1. DL/T645-2007 协议

### 1.1 协议概述

DL/T645-2007 是中国电力行业多功能电能表通信协议标准，采用主-从结构的半双工通信方式。

### 1.2 帧格式

```
┌──────┬────────┬────────┬──────┬──────────┬──────┬──────┐
│ 起始符 │ 地址域  │ 控制码  │ 数据域 │  校验码    │ 结束符 │
│ 68H  │ 6 Bytes │ 1 Byte │ 变长  │  1 Byte   │ 16H  │
└──────┴────────┴────────┴──────┴──────────┴──────┴──────┘
```

### 1.3 地址域（A0-A5）

- 6 字节 BCD 码，每字节 2 位十进制数
- 不足 12 位时高位补 0
- 广播地址: `999999999999`

### 1.4 控制码（C）

| 控制码 | 功能 |
|--------|------|
| 11H | 读数据（主站请求） |
| 91H | 读数据（从站正常应答） |
| D1H | 读数据（从站异常应答） |

### 1.5 常用数据标识（DI）

#### 正向有功电能

| DI3 | DI2 | DI1 | DI0 | 数据项 | 格式 |
|-----|-----|-----|-----|--------|------|
| 00 | 01 | 00 | 00 | 正向有功总电能 | XXXXXX.XX kWh |
| 00 | 01 | 01 | 00 | 正向有功尖费率电能 | XXXXXX.XX kWh |
| 00 | 01 | 02 | 00 | 正向有功峰费率电能 | XXXXXX.XX kWh |
| 00 | 01 | 03 | 00 | 正向有功平费率电能 | XXXXXX.XX kWh |
| 00 | 01 | 04 | 00 | 正向有功谷费率电能 | XXXXXX.XX kWh |

#### 电压/电流/功率

| DI3 | DI2 | DI1 | DI0 | 数据项 | 格式 |
|-----|-----|-----|-----|--------|------|
| 02 | 01 | 01 | 00 | A 相电压 | XXX.X V |
| 02 | 01 | 02 | 00 | B 相电压 | XXX.X V |
| 02 | 01 | 03 | 00 | C 相电压 | XXX.X V |
| 02 | 02 | 01 | 00 | A 相电流 | XXX.XXX A |
| 02 | 03 | 01 | 00 | 瞬时有功功率 | XX.XXXX kW |
| 02 | 06 | 01 | 00 | 总功率因数 | X.XXX |

### 1.6 通信参数

| 参数 | 默认值 |
|------|--------|
| 波特率 | 2400 bps |
| 数据位 | 8 |
| 校验位 | 偶校验 |
| 停止位 | 1 |
| 通信方式 | RS-485 半双工 |

## 2. Modbus TCP 协议

### 2.1 协议概述

Modbus TCP 是基于 TCP/IP 的工业通信协议，用于部分老旧或非标电表设备。

### 2.2 帧格式（MBAP 头）

```
┌──────────┬──────────┬──────────┬──────────┬──────────┐
│ 事务标识   │ 协议标识   │ 长度      │ 单元标识   │  PDU     │
│ 2 Bytes  │ 2 Bytes  │ 2 Bytes  │ 1 Byte   │  变长    │
│ 0000H    │ 0000H    │          │ 01H      │          │
└──────────┴──────────┴──────────┴──────────┴──────────┘
```

### 2.3 功能码

| 功能码 | 功能 | 说明 |
|--------|------|------|
| 03H | 读保持寄存器 | 读取电表数据 |
| 04H | 读输入寄存器 | 读取模拟量 |
| 06H | 写单个寄存器 | 参数配置 |
| 10H | 写多个寄存器 | 批量参数配置 |

### 2.4 常用寄存器映射

| 寄存器地址 | 数据类型 | 数据项 | 倍率 |
|------------|----------|--------|------|
| 40001 | UINT32 | 正向有功总电能 | ×0.01 kWh |
| 40003 | UINT32 | 正向有功尖费率电能 | ×0.01 kWh |
| 40005 | UINT32 | 正向有功峰费率电能 | ×0.01 kWh |
| 40007 | UINT32 | 正向有功平费率电能 | ×0.01 kWh |
| 40009 | UINT32 | 正向有功谷费率电能 | ×0.01 kWh |
| 40011 | UINT16 | A 相电压 | ×0.1 V |
| 40012 | UINT16 | B 相电压 | ×0.1 V |
| 40013 | UINT16 | C 相电压 | ×0.1 V |
| 40014 | UINT32 | A 相电流 | ×0.001 A |
| 40016 | INT32 | 瞬时有功功率 | ×0.001 kW |
| 40018 | INT16 | 总功率因数 | ×0.001 |

### 2.5 通信参数

| 参数 | 默认值 |
|------|--------|
| 端口 | 502 |
| 超时 | 3000 ms |
| 重试次数 | 3 |
| 单元标识 | 1 |

## 3. OPC DA 协议

### 3.1 协议概述

OPC (OLE for Process Control) DA (Data Access) 是工业自动化领域用于数据访问的开放标准协议。本系统支持 OPC DA 3.0 规范，用于 GE Fanuc GES OPC Server（版本 5.80.4541）。

### 3.2 连接配置

| 配置项 | 说明 | 本项目示例值 |
|--------|------|--------------|
| opc_server | OPC 服务器地址 | 192.168.1.100 |
| prog_id | OPC 服务器程序标识符 | `GEFanuc.GES.OPCServer.1` |
| channel_name | 通道名（OPC 树顶级分支） | Boil, Boil1, Oil, Package, ... |
| device_name | 设备名（通道下的子分支，GE 服务器固定为 `1`） | 1 |

### 3.3 实际设备拓扑（2026-05-10 扫描结果）

```
GEFanuc.GES.OPCServer.1 (v5.80.4541)
├── Boil              (30,005 标签)
│   └── 1             (#REM_ACT, #REM_RDY, $SYSALARM, ...)
├── Boil1             (7,726 标签)
│   └── 1             ($SCL_HI, $SCL_LOW, $SysACK, ...)
├── Oil               (30 标签)
│   └── 1             (%AI..., %AQ..., %G..., ...)
├── Package           (13,777 标签)
│   └── 1             ($SysACK, $SysBuzzer, $T00005, ...)
├── Preext            (54,016 标签)
│   └── 1             ($SCL_HI, $SCL_LOW, $SysACK, ...)
├── Ref               (34,217 标签)
│   └── 1             ($PowerFail, $SysACK, $SysBuzzer, ...)
├── Rice              (12,892 标签)
│   └── 1             ($SYSAcknowledge, $SYSCLKR, ...)
├── Sp                (8,684 标签)
│   └── 1             ($System_alm_clear, $system_fault_count, ...)
└── Configured Aliases (0 标签, 空配置)
```

**总计: 9 个设备通道, ~161,347 个标签。**

### 3.4 标签命名规范

GE Fanuc OPC 标签为扁平结构（无层级前缀），常见格式：

| 前缀 | 含义 | 示例 |
|------|------|------|
| `#` | 系统变量 | `#REM_ACT`, `#REM_RDY` |
| `$` | 系统状态/报警 | `$SYSALARM`, `$SysACK`, `$SysBuzzer` |
| `%AI` | 模拟输入寄存器 | `%AIxxxxx[REAL\|INT\|...].xxxxx` |
| `%AQ` | 模拟输出寄存器 | `%AQxxxxx[REAL\|INT\|...].xxxxx` |
| `%G` | 全局寄存器 | `%Gxxxxx[:n]` |
| `%I` | 输入寄存器 | `%Ixxxxx[:n]` |
| `%M` | 内部寄存器 | `%Mxxxxx[:n]` |

### 3.5 连接参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| 连接超时 | 连接建立超时 | 5000 ms |
| 读取超时 | 单次读取超时 | 3000 ms |
| 重连间隔 | 连接失败重连间隔 | 10000 ms |
| 最大重连次数 | 失败后最大重试次数 | 10 |

### 3.6 实现说明

OPC DA 通过 COM/DCOM 协议通信，主进程（64-bit Python）通过子进程调用 32-bit Python 桥接脚本 `_opc_bridge.py` 完成连接的建立和操作。
桥接脚本使用 `Matrikon.OPC.Automation.1` COM 组件进行拓扑浏览和读值。

**拓扑扫描策略**：使用**每次递归新建浏览器、从根节点按路径导航**的方式（而非共享浏览器 MoveDown/MoveUp）。共享浏览器在 GE OPC 服务器上会出现状态丢失，导致只扫描到第一个通道。

连接配置格式（在电表的 `connection_config` 字段中）：

```json
{
  "opc_server": "192.168.1.100",
  "prog_id": "GEFanuc.GES.OPCServer.1",
  "channel_name": "Boil",
  "device_name": "1"
}
```

**后台自动采集引擎**：`services/collector.py` 随应用启动，独立线程每 15 秒轮询所有 OPC DA 电表的启用点位，批量读取实时值并更新 `last_value` / `last_read_at`。电表在线状态（`active`/`inactive`）由任一点位是否有 `last_value` 动态判定。

前置条件：
- 32-bit Python 解释器（`opc32_python_path` 配置项，当前为 `D:\Python39_32\python.exe`）
- `pywin32` + `pywintypes` 已安装
- Matrikon OPC Automation 组件已注册
- 目标 OPC 服务器进程正在运行

### 2.6 本系统实现说明

**采集引擎**：`services/collector.py` 中 Modbus TCP 段使用 pymodbus 3.x，每个电表一次 TCP 连接批量读取所有到期寄存器的连续地址段。

**地址转换**：前端/API 存储 Modbus 编号，采集时自动识别寄存器类型并转换偏移：
| 地址范围 | 类型 | 功能码 | 偏移公式 |
|----------|------|--------|----------|
| 00001-09999 | 线圈(Coil) | 01 | addr - 1 |
| 10001-19999 | 离散输入(Discrete) | 02 | addr - 10001 |
| 30001-39999 | 输入寄存器(Input) | 04 | addr - 30001 |
| 40001-49999 | 保持寄存器(Holding) | 03 | addr - 40001 |
6 位扩展地址同理（如 400001 → offset=0）。

**数据类型映射**：
| data_type | 寄存器数 | 说明 |
|-----------|---------|------|
| int16 | 1 | 16 位有符号 |
| uint16 | 1 | 16 位无符号 |
| int32 | 2 | 32 位有符号（按 byte_order 拼字节） |
| uint32 | 2 | 32 位无符号 |
| float32 | 2 | 32 位浮点（IEEE 754） |

**字节序**：big_endian / little_endian / middle_endian

**data_multiplier**：采集引擎写 `last_value`、大屏 KPI/趋势、历史曲线 API 全部乘倍率。PointHistory 存原始值，查询时实时换算。

**测试设备**：`10.228.125.24:502 slave=2`，寄存器 40057-40080（温度数据，uint16，值范围 270-296）。

## 3. S7 PLC 协议

### 3.1 协议概述

S7comm (S7 Communication) 是西门子 S7-300/400/1200/1500 系列 PLC 的专有通信协议，基于 TCP/IP。本系统使用 `python-snap7` 库实现数据采集。

### 3.2 连接配置

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| ip | PLC IP 地址 | — |
| rack | 机架号 | 0 |
| slot | 槽位号 | 1 (S7-1200/1500) / 2 (S7-300/400) |

### 3.3 点位寻址

| 字段 | 说明 | 示例 |
|------|------|------|
| db_number | Data Block 编号 | 1 |
| byte_offset | 字节偏移 | 0 |
| bit_offset | 位偏移（可选） | null |
| data_type | 数据类型 | int16/uint16/int32/uint32/float32 |
| byte_order | 字节序 | big_endian |

### 3.4 采集方式

- `snap7.client.Client().connect(ip, rack, slot)` 建立连接
- 按 DB 号分组 → `client.db_read(db, start, length)` 批量读字节
- 字节解析复用 Modbus 的 byte_order 逻辑
- 每电表一次连接，读完后 `disconnect()` + `destroy()`

## 4. 数据适配层设计

### 4.1 适配器模式

```typescript
interface MeterProtocolAdapter {
  connect(address: string): Promise<void>;
  disconnect(): Promise<void>;
  readEnergy(address: string): Promise<EnergyData>;
  readRealtime(address: string): Promise<RealtimeData>;
  isConnected(): boolean;
}

class DL645Adapter implements MeterProtocolAdapter { /* ... */ }
class ModbusTCPAdapter implements MeterProtocolAdapter { /* ... */ }
class OpcDaAdapter implements MeterProtocolAdapter { /* ... */ }
```

### 4.2 数据统一模型

```typescript
interface EnergyData {
  totalActive: number;      // 正向有功总电能 (kWh)
  peak: number;             // 尖费率电能 (kWh)
  flat: number;             // 峰费率电能 (kWh)
  valley: number;           // 谷费率电能 (kWh)
  meterId: string;
  timestamp: Date;
}

interface RealtimeData {
  voltageA: number;         // A 相电压 (V)
  voltageB: number;         // B 相电压 (V)
  voltageC: number;         // C 相电压 (V)
  currentA: number;         // A 相电流 (A)
  currentB: number;         // B 相电流 (A)
  currentC: number;         // C 相电流 (A)
  activePower: number;      // 瞬时有功功率 (kW)
  powerFactor: number;      // 功率因数
  meterId: string;
  timestamp: Date;
}
```

### 4.3 CT/PT 变比处理

电表实际读数 = 表计读数 × CT 变比 × PT 变比

| 参数 | 说明 | 典型值 |
|------|------|--------|
| CT 变比 | 电流互感器变比 | 100/5 = 20 |
| PT 变比 | 电压互感器变比 | 10000/100 = 100 |

变比参数在每个电表注册时配置，适配器层自动计算。

## 5. 异常处理

| 异常类型 | DL/T645 处理 | Modbus TCP 处理 | OPC DA 处理 |
|----------|--------------|-----------------|------------|
| 通信超时 | 重试 3 次 → 标记离线 | 重试 3 次 → 标记离线 | 重试 3 次 → 标记离线 |
| 校验失败 | 丢弃 → 重试 | 丢弃 → 重试 | 读取错误项 → 继续 |
| 数据异常 | 记录告警日志 | 记录告警日志 | 记录告警日志 |
| 从站忙 | 延迟 30s 重试 | N/A | 重连后重试 |
| 标签不存在 | N/A | N/A | 记录告警并禁用该点位 |
