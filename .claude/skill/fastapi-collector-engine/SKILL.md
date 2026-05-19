---
name: fastapi-collector-engine
description: "Implement a background data collection engine for FastAPI applications. Covers threading daemon pattern, file-lock singleton (prevents --reload multi-instance), per-point interval scheduling, multi-protocol extension (OPC DA + Modbus TCP), timezone handling (SQLite naive vs aware), and auto-start via lifespan. Triggered when users need background polling, scheduled data collection, or multi-protocol sensor reading loops."
agent_created: true
---

# FastAPI 后台采集引擎

## 架构

```
uvicorn lifespan → collector.start() → daemon thread
    └─ 每 5s: _collect_all()
        ├─ OPC DA meters → _call_opc_bridge (32-bit 子进程)
        └─ Modbus TCP meters → pymodbus 批量读
```

## CollectorEngine 模板

```python
import threading, time, os
from datetime import datetime, timezone, timedelta

class CollectorEngine:
    def __init__(self, scan_interval: int = 5):
        self._scan_interval = scan_interval
        self._thread = None
        self._running = False

    def start(self):
        # 文件锁防 --reload 多实例
        self._lock_file = os.path.join(os.path.dirname(__file__), "..", "collector.lock")
        if os.path.exists(self._lock_file):
            try:
                with open(self._lock_file) as f:
                    old_pid = int(f.read().strip())
                os.kill(old_pid, 0)  # 检查旧进程是否存活
                print(f"[collector] locked by pid={old_pid}, skip")
                return
            except (OSError, ValueError):
                os.remove(self._lock_file)
        with open(self._lock_file, "w") as f:
            f.write(str(os.getpid()))
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True, name="collector")
        self._thread.start()
        print(f"[collector] started pid={os.getpid()}, interval={self._scan_interval}s")

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=10)
        if os.path.exists(self._lock_file):
            os.remove(self._lock_file)

    def _loop(self):
        while self._running:
            try:
                self._collect_all()
            except Exception as e:
                print(f"[collector] cycle error: {e}")
            for _ in range(self._scan_interval):
                if not self._running:
                    break
                time.sleep(1)

    def _collect_all(self):
        # 子类或扩展点：在此实现具体采集逻辑
        pass

# 模块级单例
collector = CollectorEngine(scan_interval=5)
```

## FastAPI 集成

```python
# main.py
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    init_admin_user()
    from services.collector import collector
    collector.start()
    yield
    collector.stop()

app = FastAPI(lifespan=lifespan)
```

## 采集间隔调度

不是所有点位统一间隔。每个点有独立的 `collect_interval`，采集引擎 5 秒巡检一次，逐个检查到期：

```python
now = datetime.now(timezone(timedelta(hours=8)))
for p in points:
    if p.last_read_at is None:
        due.append(p)  # 新点位立即读
    else:
        last = p.last_read_at
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone(timedelta(hours=8)))
        if (now - last).total_seconds() >= (p.collect_interval or 15):
            due.append(p)
```

## 时区处理（SQLite 关键坑）

SQLite 存 `DateTime(timezone=True)` 时会把 aware datetime → naive UTC。读回来也是 naive。

**规则**：统一使用 `datetime.now(timezone(timedelta(hours=8)))`（中国时间）写入，比较前对 naive 值补时区：

```python
if last.tzinfo is None:
    last = last.replace(tzinfo=timezone(timedelta(hours=8)))
elapsed = (now - last).total_seconds()
```

**禁止**：混用 aware 和 naive 做减法会抛 TypeError。

## 实时数据标记

每次采集必须更新 `last_read_at` + `last_quality`，不管成功与否：

| 情况 | last_quality | last_value |
|------|-------------|-----------|
| 读取成功 | "Good" | 实际值×倍率 |
| 设备无响应 | "No Response" | 不变 |
| 标签/寄存器不存在 | "Not Found" | 不变 |
| 解析异常 | "Bad" | 不变 |

## 多协议扩展

在 `_collect_all` 中按 `meter.protocol` 分支：

```
for meter in db.query(Meter).filter(Meter.protocol == "opc_da").all():
    # OPC DA 采集逻辑

for meter in db.query(Meter).filter(Meter.protocol == "modbus_tcp").all():
    # Modbus TCP 采集逻辑
```

三种协议共享同一个采集循环、到期筛选、历史写入逻辑。

## 统一辅助函数（v2 精简架构）

```python
def _is_due(point, now) -> bool:
    """新点位、上次异常(fail_count>0)、或间隔已过."""
    if point.last_read_at is None: return True
    if point.last_quality != "Good" or point.fail_count > 0: return True
    last = point.last_read_at
    if last.tzinfo is None: last = last.replace(tzinfo=timezone(timedelta(hours=8)))
    return (now - last).total_seconds() >= (point.collect_interval or 15)

def _mark_success(p, val, now, db):
    """成功：写入值+清fail_count+写PointHistory."""
    final_val = val * (p.data_multiplier or 1.0)
    p.last_value = final_val; p.last_quality = "Good"
    p.last_read_at = now; p.fail_count = 0
    db.add(PointHistory(point_id=p.id, value=final_val, quality="Good", read_at=now))

def _mark_failure(p, quality_label, now):
    """失败：累加 fail_count，连续 3 次才改质量（防抖动）."""
    p.fail_count += 1
    if p.fail_count >= 3: p.last_quality = quality_label; p.last_read_at = now
```

## 在线判定（统一）

```python
def _is_meter_online(meter) -> bool:
    """有启用的点位 quality=Good 且 2 分钟内刷新过."""
    now = datetime.now(timezone(timedelta(hours=8)))
    cutoff = now - timedelta(minutes=2)
    for p in meter.points:
        if p.enabled and p.last_quality == "Good" and p.last_read_at:
            t = p.last_read_at
            if t.tzinfo is None: t = t.replace(tzinfo=timezone(timedelta(hours=8)))
            if t >= cutoff: return True
    return False
```

## 质量状态机

```
Good → 连续 3 次失败(15s) → No Response/Bad/Not Found
异常 → 1 次成功(5s) → Good（快速恢复）
```

## 倍率架构（关键）

**写入口统一乘倍率**，消费者直接用：
- `PointHistory.value` = raw × multiplier（写入时）
- `Point.last_value` = raw × multiplier（写入时）
- Dashboard / Tariff / History API 直接用存储值，不再乘倍率
