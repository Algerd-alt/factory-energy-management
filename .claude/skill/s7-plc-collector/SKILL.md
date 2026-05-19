---
name: s7-plc-collector
description: "Use when building Siemens S7 PLC data collection via python-snap7. Covers snap7.client.Client() connection, db_read() batch reads grouped by DB number, byte-level parsing for int16/uint16/int32/uint32/float32 with all byte orders (big/little/middle endian), and data_multiplier application. Triggered when connecting to S7-1200/1500/300/400 PLCs, reading Data Blocks, or debugging S7 communication."
agent_created: true
---

# Siemens S7 PLC 批量采集 (python-snap7)

## 依赖

```bash
pip install python-snap7
```

## 连接与读取

```python
import snap7
client = snap7.client.Client()
client.connect("192.168.1.10", rack=0, slot=1)  # S7-1200/1500: slot=1, S7-300/400: slot=2

# 批量读 DB1 的字节 0-99
data = client.db_read(db_number=1, start=0, size=100)

# 用完后断开
client.disconnect()
client.destroy()
```

## 连接配置

| 参数 | 说明 | S7-1200/1500 | S7-300/400 |
|------|------|-------------|-----------|
| ip | PLC IP 地址 | — | — |
| rack | 机架号 | 0 | 0 |
| slot | 槽位号 | 1 | 2 |

## 按 DB 分组批量读

同一电表的点位可能分布在多个 DB 中，按 DB 号分组后每 DB 一次 `db_read`：

```python
# 按 DB 号分组
db_points: dict[int, list] = {}
for p in due_points:
    db_points.setdefault(p.db_number, []).append(p)

for db_num, pts in db_points.items():
    offsets = [p.byte_offset for p in pts]
    min_off = min(offsets)
    max_size = max(4 if p.data_type in ("int32","uint32","float32") else 2 for p in pts)
    data = client.db_read(db_num, min_off, max_off - min_off + max_size)

    for p in pts:
        idx = p.byte_offset - min_off
        # 按 data_type / byte_order 解析 bytes...
```

## 字节解析

与 Modbus 共用同一套解析逻辑，只是数据源从 `rr.registers[idx]` 换成 `data[idx:idx+n]`：

```python
dt = point.data_type or "int16"
bo = point.byte_order or "big_endian"

if dt in ("int16", "uint16"):
    raw = int.from_bytes(data[idx:idx+2], 'big' if bo == 'big_endian' else 'little')
    val = float(raw)
    if dt == "int16" and raw >= 0x8000: val = float(raw - 65536)

elif dt in ("int32", "uint32", "float32"):
    if bo == "big_endian":
        combined = int.from_bytes(data[idx:idx+4], 'big')
    elif bo == "little_endian":
        combined = int.from_bytes(data[idx:idx+4], 'little')
    elif bo == "middle_endian":
        b = data[idx:idx+4]
        combined = (b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3]

    if dt == "float32":
        import struct
        val = struct.unpack('!f', struct.pack('!I', combined))[0]
    elif dt == "int32" and combined >= 0x80000000:
        val = float(combined - 0x100000000)
    else:
        val = float(combined)

# 应用倍率（写入口统一乘）
val = val * (point.data_multiplier or 1.0)
```

## 点位字段

| 字段 | 类型 | 说明 |
|------|------|------|
| db_number | int | DB 块号 |
| byte_offset | int | 字节偏移 |
| bit_offset | int/null | 位偏移（可选） |
| data_type | str | int16/uint16/int32/uint32/float32 |
| byte_order | str | big_endian/little_endian/middle_endian |
| data_multiplier | float | 倍率 |

## 错误处理

| 情况 | last_quality |
|------|-------------|
| 连接失败 | "Not Found" |
| DB 读取成功 | "Good" |
| 字节解析异常 | "Bad" |
