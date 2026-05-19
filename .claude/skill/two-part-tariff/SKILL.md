---
name: two-part-tariff
description: "Implement Chinese two-part electricity pricing (两部制电价): energy charge based on time-of-use consumption plus demand charge based on peak power. Covers TariffRule model (peak/flat/valley periods with energy price and demand price), daily-period iteration, energy delta calculation (first/last value per energy point), per-minute peak demand deduplication, and monthly demand charge prorating. Triggered when implementing electricity cost calculation, time-of-use pricing, or demand-based billing."
agent_created: true
---

# 两部制电价（电度 + 最大需量）

## 公式

```
总电费 = 电度电费 + 需量基本电费

电度电费 = Σ(各时段用电量 × 电度电价)
需量电费 = Σ(各时段最大需量 × 需量电价 × 查询天数 / 当月天数)
```

## 数据模型

```python
class TariffRule(Base):
    __tablename__ = "tariff_rules"
    id: int (PK)
    name: str           # "尖峰"/"高峰"/"平段"/"低谷"
    start_time: str     # "08:00" HH:MM
    end_time: str       # "11:00"
    price: float        # 电度电价 元/kWh
    demand_price: float # 需量电价 元/kW/月
    enabled: bool
```

## 按日分时计算

关键：用户查询 N 天 → 每天每个时段独立计算，结果累加。

```python
import calendar
from datetime import datetime, timezone, timedelta

CHINA_TZ = timezone(timedelta(hours=8))
now = datetime.now(CHINA_TZ)

# 时区处理：前端 DatePicker 传 UTC(Z后缀)，必须转 China 时间
if from_:
    start = datetime.fromisoformat(from_)
    if start.tzinfo is not None:
        start = start.astimezone(CHINA_TZ).replace(tzinfo=None)
end = datetime.fromisoformat(to).astimezone(CHINA_TZ).replace(tzinfo=None) if to else now.replace(tzinfo=None)

# 按日遍历
current = start.replace(hour=0, minute=0, second=0, microsecond=0)
while current <= end:
    for rule in rules:
        p_start = current.replace(hour=int(rule.start_time[:2]), minute=int(rule.start_time[3:]), second=0)
        p_end = current.replace(hour=int(rule.end_time[:2]), minute=int(rule.end_time[3:]), second=59)

        # 1. 电度 = 该日该时段 energy 增量
        for eid in energy_ids:
            first = query_value(eid, <= p_start, desc)  # 初值
            if not first: first = query_value(eid, >= p_start AND <= p_end, asc)  # 退而取时段内第一条
            last = query_value(eid, <= p_end, desc)      # 末值
            day_energy += max(0, last - first)

        # 2. 最大需量 = 该时段每分钟功率和的最大值
        for pid, val, ts in power_history_in_period:
            bucket[minute_key][pid] = val  # 最新值覆盖（去重）
        peak = max(sum(per_point_values) for each minute)

    current += timedelta(days=1)

# 需量折月
days_in_month = calendar.monthrange(start.year, start.month)[1]
query_days = max(1, (end - start).days + 1)
demand_cost = peak_demand × demand_price × query_days / days_in_month
```

## 踩坑记录

| 坑 | 原因 | 修复 |
|----|------|------|
| 用电量始终为 0 | first 查询 `< period_start` 不命中边界记录 | 改 `<=` + 退而取时段内第一条 |
| 需量电费不对 | Pydantic 有 `demand_price` 但 `update_rule` 没赋值 | 补 `if body.demand_price is not None` |
| 一天收整月钱 | `peak × demand_price` 没除月天数 | 加 `× query_days / days_in_month` |
| 峰值虚高 4-7 倍 | 每分钟所有记录直接 sum 未按点位去重 | 改 `bucket[minute][point_id] = val`（覆盖） |
| 时区偏移 8 小时 | `fromisoformat(Z)` → UTC → 查询窗口错位 | `astimezone(CHINA_TZ).replace(tzinfo=None)` |

## 关联

- 采集引擎：OPC/Modbus/S7 三种协议的 `PointHistory.value` 统一存最终值（已乘倍率）
- 大屏：dashboard `_calc_energy` 使用相同的差值法，`_get_peak_power` 使用相同的去重逻辑
