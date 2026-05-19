---
name: time-series-storage
description: "Build time-series data storage and query for IoT/industrial data collection. Covers SQLite PointHistory model design, per-point collect_interval scheduling, collector auto-write, REST history API with raw/hour/day aggregation, ECharts trend visualization, and history data modal table. Triggered when users need to store periodic sensor readings, build history tables, or implement time-range queries with aggregation."
agent_created: true
---

# 时序数据存储与查询

## 数据模型

```python
class PointHistory(Base):
    __tablename__ = "point_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    point_id: Mapped[int] = mapped_column(Integer, ForeignKey("points.id", ondelete="CASCADE"), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    quality: Mapped[str] = mapped_column(String(20), nullable=False, default="Good")
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    point: Mapped["Point"] = relationship("Point", back_populates="history")
```

**索引**：`CREATE INDEX idx_history_point_read ON point_history(point_id, read_at)`

**存储策略**：采集引擎每轮到期写入一条，值不变也写（保留完整时间线）。`last_value` 存实际值（原始值 × data_multiplier），`PointHistory.value` 存原始值。

## 采集引擎写入

```python
# collector _collect_all() 中
if quality == "Good" and raw_value is not None:
    val = float(raw_value) * (point.data_multiplier or 1.0)
    point.last_value = val
    point.last_quality = "Good"
    point.last_read_at = now
    db.add(PointHistory(point_id=point.id, value=val, quality=quality, read_at=now))
```

## 历史查询 API

```
GET /api/points/{point_id}/history?from=2026-05-01T00:00&to=2026-05-02T00:00&aggregation=raw
```

- `raw`: 返回所有记录（最多 10000 条），按时间升序
- `hour`: 按小时聚合（AVG），Key 格式 `2026-05-01T09:00:00`
- `day`: 按天聚合（AVG），Key 格式 `2026-05-01T00:00:00`

**聚合逻辑**：Python 层按时间取整分组 + AVG，SQLite 无 time_bucket 函数。

## 前端历史曲线（ECharts）

```tsx
// xAxis 用 time 类型
xAxis: { type: 'time' },
// yAxis 自适应范围
yAxis: { type: 'value', scale: true },
// formatter 中的 value 是字符串，需 new Date() 转换
axisLabel: {
    formatter: (value: unknown) => {
        const d = new Date(value as string);
        return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`;
    },
},
// 缩放条
dataZoom: [
    { type: 'inside', start: 0, end: 100 },
    { type: 'slider', start: 0, end: 100, height: 20 },
],
```

## 前端历史数据 Modal（表格）

```tsx
<Modal title={`${pointName} - 历史数据`} open={open} footer={null} width={700}>
    <Table
        dataSource={historyData}
        rowKey="time"
        pagination={{ pageSize: 50, showTotal: (t) => `共 ${t} 条` }}
        size="small"
        columns={[
            { title: '时间', dataIndex: 'time', width: 200 },
            { title: '值', dataIndex: 'value', width: 120 },
        ]}
    />
</Modal>
```

## data_multiplier 全局应用

倍增率必须在这 7 处统一乘算，否则 KPI/趋势/历史曲线数值不一致：

1. OPC collector 写 last_value
2. Modbus collector 写 last_value
3. 新建点位立即读
4. 大屏 KPI（sum last_value）
5. 大屏趋势曲线
6. 历史 API raw
7. 历史 API 聚合

## 能耗计算

只用 **energy 点位末值减初值**，废弃 power 积分法（5760 条/天累加虚高 5-10 倍）：

```python
def _calc_energy(db, start, end, allow_fallback=False):
    total = 0.0
    for ep in energy_points:
        first = query_value(<= start, desc)
        if not first and allow_fallback: first = query_value(>= start, asc)  # 月报
        if not first: continue  # 日报严格跳
        last = query_value(<= end, desc)
        if first and last: total += max(0, last - first)
    return total
```

- `allow_fallback=False`：日报（无基线跳过）
- `allow_fallback=True`：月报（无基线取月内首条）

## 功率趋势桶粒度

| 范围 | 桶 | 点数 | 说明 |
|------|-----|------|------|
| 1h | 1分钟 | ~60 | |
| 1d | 15分钟 | ~96 | 先 1 分钟采再合并 |
| 1w | 1小时 | ~168 | |
| 1m | 1小时 | ~180 | |

## 工厂日界

中国工厂交接班时间 7:00，今日=7:00→次日7:00：

```python
if now.hour >= 7:
    today_start = now.replace(hour=7, minute=0, second=0, microsecond=0)
else:
    today_start = (now - timedelta(days=1)).replace(hour=7, minute=0, second=0, microsecond=0)
```

## 历史曲线导出

`GET /api/points/{id}/history?format=csv` → UTF-8 BOM CSV，浏览器直接下载。
