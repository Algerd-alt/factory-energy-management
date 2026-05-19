---
name: modbus-tcp-collector
description: "Use when building Modbus TCP data collection: pymodbus 3.x client, register address conversion (40001→0-based), batch-reading consecutive registers, byte-order handling (big/little/middle endian), data_type parsing (int16/uint16/int32/uint32/float32), and data_multiplier application. Triggered when users connect to Modbus devices, read holding registers, or debug Modbus TCP communication errors."
agent_created: true
---

# Modbus TCP 批量采集 (pymodbus 3.x)

## 依赖

```bash
pip install pymodbus
```

## pymodbus 3.x API 要点

```python
from pymodbus.client import ModbusTcpClient

client = ModbusTcpClient("10.228.125.24", port=502, timeout=5)
client.connect()

# 读保持寄存器 — pymodbus 3.x 用 device_id（不是 slave！）
rr = client.read_holding_registers(address=56, count=24, device_id=2)

if not rr.isError():
    for i, raw in enumerate(rr.registers):
        print(f"register {56+i}: {raw}")

client.close()
```

**关键**：pymodbus 3.x 参数名从 `slave=` 改为 `device_id=`。用错参数名会抛 TypeError。

## 地址转换

## 地址转换（四种寄存器类型）

```python
def _modbus_reg_type(addr: int) -> str:
    """推断类型：coil/discrete/input/holding"""
    if 1 <= addr <= 9999: return "coil"
    if 10001 <= addr <= 19999 or 100001 <= addr <= 165535: return "discrete"
    if 30001 <= addr <= 39999 or 300001 <= addr <= 365535: return "input"
    return "holding"

def _modbus_offset(addr: int) -> int:
    """编号→0-based 协议偏移"""
    if addr >= 400001: return addr - 400001
    if addr >= 300001: return addr - 300001
    if addr >= 100001: return addr - 100001
    if addr >= 40001:  return addr - 40001
    if addr >= 30001:  return addr - 30001
    if addr >= 10001:  return addr - 10001
    return addr - 1  # coil
```

| 地址范围 | 类型 | 功能码 | pymodbus 函数 |
|----------|------|--------|---------------|
| 00001-09999 | Coil | 01 | `read_coils` |
| 10001-19999 | Discrete Input | 02 | `read_discrete_inputs` |
| 30001-39999 | Input Register | 04 | `read_input_registers` |
| 40001-49999 | Holding Register | 03 | `read_holding_registers` |

**pymodbus 3.x 全部用 keyword args**：
```python
client.read_holding_registers(address=56, count=24, device_id=2)  # ✅
client.read_coils(address=0, count=1, device_id=2)                 # ✅
# 禁止位置参数：read_holding_registers(56, 24, device_id=2) → TypeError
```

## 批量读（推荐）

逐条读每次建连接，容易出 "No response after 3 retries"。改成一次批量读连续地址段：

```python
addrs = [p.register_address - 40001 for p in due_points]
min_addr = min(addrs)
max_addr = max(addrs)
count = max_addr - min_addr + 1

rr = client.read_holding_registers(address=min_addr, count=count, device_id=slave)

# 按索引分发
for p in due_points:
    idx = (p.register_address - 40001) - min_addr
    raw = rr.registers[idx]
    # parse raw → val...
```

## 数据类型解析

```python
dt = point.data_type or "uint16"
bo = point.byte_order or "big_endian"

if dt in ("int16", "uint16"):
    val = float(raw)
    if dt == "int16" and val >= 0x8000:
        val -= 65536

elif dt in ("int32", "uint32", "float32"):
    regs = [rr.registers[idx], rr.registers[idx+1]]
    if bo == "big_endian": combined = (regs[0] << 16) | regs[1]
    elif bo == "little_endian": combined = (regs[1] << 16) | regs[0]
    elif bo == "middle_endian": combined = ((regs[0] & 0xFF) << 24) | ((regs[1] & 0xFF) << 16) | ((regs[0] >> 8) << 8) | (regs[1] >> 8)

    if dt == "float32":
        import struct
        val = struct.unpack('!f', struct.pack('!I', combined))[0]
    elif dt == "int32" and combined >= 0x80000000:
        val = float(combined - 0x100000000)
    else:
        val = float(combined)

# 应用倍率
val = val * (point.data_multiplier or 1.0)
```

## 错误处理

| 情况 | last_quality | 说明 |
|------|-------------|------|
| 连接失败 | "Not Found" | IP/端口不通 |
| 读取成功 | "Good" | 正常值 |
| 设备无响应 | "No Response" | rr.isError()=True |
| 寄存器不存在 | "Bad" | 跨边界等解析异常 |

## 前端配合

Modbus 点位表单字段：`register_address`（寄存器地址）、`data_type`（int16/uint16/int32/uint32/float32）、`byte_order`（big/little/middle endian）、`data_multiplier`（倍率）。
