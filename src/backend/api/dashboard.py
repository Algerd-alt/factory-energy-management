"""仪表板聚合 API：实时总览、能量统计、趋势排行."""
import os
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from api.hierarchy import _is_meter_online
from database import SessionLocal
from dependencies import get_current_user, get_db
from models.hierarchy import Factory, Meter, Point, PointHistory, Section, Workshop
from models.tariff import TariffRule
from models.user import User

router = APIRouter(prefix="/api", tags=["仪表板"])


def ok(data=None, message="success"):
  """统一成功响应."""
  return {"code": 0, "data": data, "message": message}


@router.get("/dashboard/summary")
def get_dashboard_summary(
  trend_range: str = Query("1h", pattern="^(1h|1d|1w|1m)$"),
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """仪表板数据聚合：总功率、能耗、趋势、排行."""
  now = datetime.now(timezone(timedelta(hours=8)))
  today_start = _factory_day_start(now)
  month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

  # 1. 实时总功率：所有启用的 power 点位 last_value 之和
  total_power = (
    db.query(func.coalesce(func.sum(Point.last_value), 0.0))
    .filter(
      Point.measure_type == "power",
      Point.enabled.is_(True),
    )
    .scalar()
  )

  # 2. 今日总能耗 (kWh)：严格模式，无基线跳过
  today_energy = _calc_energy(db, today_start, now, allow_fallback=False)

  # 3. 本月总能耗：允许 fallback，包含开通采集以来的累计
  month_energy = _calc_energy(db, month_start, now, allow_fallback=True)

  # 4. 在线/离线电表数（有 quality=Good 且 2 分钟内刷新过）
  online_meter_ids = set()
  all_meters = db.query(Meter).options(selectinload(Meter.points)).all()
  for m in all_meters:
    if _is_meter_online(m):
      online_meter_ids.add(m.id)
  online_meters = len(online_meter_ids)
  total_meters = db.query(func.count(Meter.id)).scalar() or 0
  offline_meters = total_meters - online_meters

  # 5. 功率趋势（1h/1d/1w/1m）
  power_trend = _get_power_trend(db, now, trend_range)

  # 6. 本月峰值功率
  peak_power = _get_peak_power(db, month_start, now)

  # 7. 车间能耗排行
  workshop_ranking = _get_workshop_ranking(db, today_start, now)

  return ok({
    "total_power": round(float(total_power), 2),
    "today_energy": round(today_energy, 2),
    "month_energy": round(month_energy, 2),
    "online_meters": online_meters,
    "offline_meters": offline_meters,
    "total_meters": total_meters,
    "peak_power": round(peak_power, 2),
    "power_trend": power_trend,
    "workshop_ranking": workshop_ranking,
  })


def _factory_day_start(dt: datetime) -> datetime:
  """工厂日起始时间：当日 7:00，dt.hour<7 则返回前一日 7:00."""
  if dt.hour >= 7:
    return dt.replace(hour=7, minute=0, second=0, microsecond=0)
  else:
    return (dt - timedelta(days=1)).replace(hour=7, minute=0, second=0, microsecond=0)


def _calc_energy(db: Session, start: datetime, end: datetime, allow_fallback: bool = False) -> float:
  """计算能耗 (kWh)，energy 点位末值减初值。allow_fallback=True 时无基线取时段内首条."""
  total = 0.0
  energy_points = (
    db.query(Point.id)
    .filter(Point.measure_type == "energy", Point.enabled.is_(True))
    .all()
  )
  if not energy_points:
    return 0.0
  for ep in energy_points:
    eid = ep[0]
    first = (
      db.query(PointHistory.value)
      .filter(PointHistory.point_id == eid, PointHistory.read_at <= start)
      .order_by(PointHistory.read_at.desc())
      .first()
    )
    if not first and allow_fallback:
      first = (
        db.query(PointHistory.value)
        .filter(PointHistory.point_id == eid, PointHistory.read_at >= start, PointHistory.read_at <= end)
        .order_by(PointHistory.read_at.asc())
        .first()
      )
    if not first:
      continue
    last = (
      db.query(PointHistory.value)
      .filter(PointHistory.point_id == eid, PointHistory.read_at <= end)
      .order_by(PointHistory.read_at.desc())
      .first()
    )
    if first and last:
      total += max(0, last[0] - first[0])
  return total


def _get_power_trend(db: Session, now: datetime, trange: str) -> list[dict]:
  """获取功率趋势：1h(1分钟), 1d(15分钟), 1w(1小时), 1m(4小时)."""
  if trange == "1h":
    start = now - timedelta(hours=1)
    time_fmt = "%Y-%m-%dT%H:%M"
  elif trange == "1d":
    start = now - timedelta(days=1)
    time_fmt = "%Y-%m-%dT%H:%M"  # 先按分钟取，再合并为 15 分钟桶
  elif trange == "1w":
    start = now - timedelta(weeks=1)
    time_fmt = "%Y-%m-%dT%H:00"
  else:  # 1m
    start = now - timedelta(days=30)
    time_fmt = "%Y-%m-%dT%H:00"

  power_point_ids = [
    row[0] for row in (
      db.query(Point.id).filter(Point.measure_type == "power", Point.enabled.is_(True)).all()
    )
  ]
  if not power_point_ids:
    return []

  rows = (
    db.query(PointHistory.point_id, PointHistory.value, PointHistory.read_at)
    .filter(
      PointHistory.point_id.in_(power_point_ids),
      PointHistory.read_at >= start,
      PointHistory.read_at <= now,
    )
    .order_by(PointHistory.read_at.asc())
    .all()
  )

  # 按时间桶 + 点位分组，取最新值后跨点位求和（值已含倍率，无需再乘）
  bucket_point: dict[str, dict[int, float]] = {}
  for pid, val, ts in rows:
    key = ts.strftime(time_fmt)
    if key not in bucket_point:
      bucket_point[key] = {}
    bucket_point[key][pid] = val

  result = []
  for k in sorted(bucket_point.keys()):
    sv = sum(bucket_point[k].values())
    result.append({"time": k, "total": sv})

  # 1d 合并为 15 分钟桶
  if trange == "1d" and result:
    merged: dict[str, list[float]] = {}
    for r in result:
      t = r["time"]
      minute = int(t[14:16]) if len(t) >= 16 else 0
      bucket_min = (minute // 15) * 15
      key = t[:14] + f"{bucket_min:02d}"
      if key not in merged:
        merged[key] = []
      merged[key].append(r["total"])
    return [{"time": k + ":00", "value": round(sum(v) / len(v), 2)} for k in sorted(merged.keys())]

  return [{"time": k + (":00" if trange == "1h" else ""), "value": round(r["total"], 2)} for k, r in [(r["time"], r) for r in result]]


def _get_peak_power(db: Session, month_start: datetime, now: datetime) -> float:
  """本月峰值功率 (kW)."""
  power_point_ids = [
    row[0] for row in (
      db.query(Point.id).filter(Point.measure_type == "power", Point.enabled.is_(True)).all()
    )
  ]
  if not power_point_ids:
    return 0.0

  multiplier_map = {
    row[0]: row[1] for row in (
      db.query(Point.id, Point.data_multiplier).filter(Point.id.in_(power_point_ids)).all()
    )
  }

  rows = (
    db.query(PointHistory.point_id, PointHistory.value, PointHistory.read_at)
    .filter(
      PointHistory.point_id.in_(power_point_ids),
      PointHistory.read_at >= month_start,
      PointHistory.read_at <= now,
    )
    .order_by(PointHistory.read_at.asc())
    .all()
  )

  # 按 (分钟, 点位) 去重取最新值，再跨点位求和，最后取最大值
  bucket_point: dict[str, dict[int, float]] = {}
  for pid, val, ts in rows:
    key = ts.strftime("%Y-%m-%dT%H:%M")
    if key not in bucket_point:
      bucket_point[key] = {}
    bucket_point[key][pid] = val

  return max(sum(pv.values()) for pv in bucket_point.values()) if bucket_point else 0.0


def _get_workshop_ranking(db: Session, start: datetime, end: datetime) -> list[dict]:
  """计算车间能耗排行（本日），用 energy 点位末值减初值."""
  # 获取所有 energy 点位 + 所属车间
  points = (
    db.query(Point.id, Point.meter_id, Workshop.name)
    .join(Meter, Meter.id == Point.meter_id)
    .join(Section, Section.id == Meter.section_id)
    .join(Workshop, Workshop.id == Section.workshop_id)
    .filter(Point.measure_type == "energy", Point.enabled.is_(True))
    .all()
  )

  workshop_energy: dict[str, float] = {}
  for pid, meter_id, wname in points:
    # 初值：时段开始前最近一条
    first = db.query(PointHistory.value).filter(
      PointHistory.point_id == pid, PointHistory.read_at <= start
    ).order_by(PointHistory.read_at.desc()).first()
    if not first:
      continue
    # 末值
    last = db.query(PointHistory.value).filter(
      PointHistory.point_id == pid, PointHistory.read_at <= end
    ).order_by(PointHistory.read_at.desc()).first()
    if first and last:
      delta = max(0, last[0] - first[0])
      workshop_energy[wname] = workshop_energy.get(wname, 0) + delta

  # 如果没有历史数据，用 last_value 作为替代
  if not workshop_energy:
    rows_last = (
      db.query(Workshop.name, func.coalesce(func.sum(Point.last_value), 0.0))
      .join(Section, Section.workshop_id == Workshop.id)
      .join(Meter, Meter.section_id == Section.id)
      .join(Point, Point.meter_id == Meter.id)
      .filter(Point.measure_type == "energy", Point.enabled.is_(True))
      .group_by(Workshop.id)
      .order_by(func.sum(Point.last_value).desc())
      .all()
    )
    return [{"workshop": name, "energy": round(float(val), 2)} for name, val in rows_last]

  return [{"workshop": k, "energy": round(v, 2)} for k, v in sorted(workshop_energy.items(), key=lambda x: -x[1])]


# ------------------------------------------------------------
# 错峰用电建议
# ------------------------------------------------------------


@router.get("/dashboard/peak-shift")
def peak_shift_advice(
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """错峰用电建议：高电价时段负荷移到低电价时段可省金额."""
  from models.tariff import TariffRule

  rules = db.query(TariffRule).filter(TariffRule.enabled.is_(True)).all()
  if len(rules) < 2:
    return ok({"suggestions": []}, "需要至少 2 条分时电价规则")

  # 获取当前总功率（所有 power 点位 last_value 之和）
  total_kw = float(
    db.query(func.coalesce(func.sum(Point.last_value), 0.0))
    .filter(Point.measure_type == "power", Point.enabled.is_(True))
    .scalar()
    or 0.0
  )

  # 按电价排序
  sorted_rules = sorted(rules, key=lambda r: r.price, reverse=True)
  suggestions = []
  for i in range(min(3, len(sorted_rules))):
    high = sorted_rules[i]
    low = sorted_rules[-(i + 1)]
    if high.price <= low.price:
      break
    # 假设可将 30% 峰值负荷转移
    shiftable = round(total_kw * 0.3, 1)
    savings = round(shiftable * (high.price - low.price) * 12, 2)
    suggestions.append({
      "from_period": high.name,
      "to_period": low.name,
      "from_price": high.price,
      "to_price": low.price,
      "shiftable_kw": shiftable,
      "daily_savings": savings,
    })
  return ok({"suggestions": suggestions})


# ------------------------------------------------------------
# 需量预警
# ------------------------------------------------------------

from config import settings
CONTRACT_DEMAND_KW = float(settings.contract_demand_kw)


@router.get("/dashboard/demand-alert")
def demand_alert(
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """需量预警：当前月最大需量 vs 合同需量."""
  now = datetime.now(timezone(timedelta(hours=8)))
  month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
  peak = _get_peak_power(db, month_start, now)
  usage_pct = round(peak / CONTRACT_DEMAND_KW * 100, 1) if CONTRACT_DEMAND_KW > 0 else 0
  if usage_pct >= 95:
    level = "danger"
  elif usage_pct >= 80:
    level = "warning"
  else:
    level = "normal"
  return ok({
    "current_peak": round(peak, 2),
    "contract_limit": CONTRACT_DEMAND_KW,
    "usage_pct": usage_pct,
    "level": level,
  })


# ------------------------------------------------------------
# 空载检测
# ------------------------------------------------------------


@router.get("/dashboard/idle-check")
def idle_check(
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """空载检测：功率大于阈值且连续 N 分钟波动小于 5% 视为空载."""
  IDLE_KW_THRESHOLD = float(os.getenv("IDLE_KW_THRESHOLD", "10"))
  IDLE_MINUTES = int(os.getenv("IDLE_MINUTES", "30"))

  power_points = (
    db.query(Point)
    .filter(Point.measure_type == "power", Point.enabled.is_(True))
    .all()
  )
  now = datetime.now(timezone(timedelta(hours=8)))
  cutoff = now - timedelta(minutes=IDLE_MINUTES)

  idle_points = []
  for pt in power_points:
    rows = (
      db.query(PointHistory.value)
      .filter(
        PointHistory.point_id == pt.id,
        PointHistory.read_at >= cutoff,
        PointHistory.read_at <= now,
      )
      .order_by(PointHistory.read_at.asc())
      .all()
    )
    if not rows:
      continue
    vals = [r[0] for r in rows]
    avg = sum(vals) / len(vals)
    if avg < IDLE_KW_THRESHOLD:
      continue
    # 检查波动
    if len(vals) >= 3:
      min_v, max_v = min(vals), max(vals)
      fluctuation = (max_v - min_v) / avg * 100 if avg > 0 else 0
      if fluctuation < 5:
        wasted = round(avg * IDLE_MINUTES / 60, 2)  # kWh wasted
        idle_points.append({
          "point_name": pt.name,
          "avg_power": round(avg, 2),
          "duration_minutes": IDLE_MINUTES,
          "wasted_kwh": wasted,
        })
  return ok({"idle_points": idle_points})


# ------------------------------------------------------------
# 电表日读数明细
# ------------------------------------------------------------


@router.get("/dashboard/meter-readings")
def get_meter_readings(
  date: str | None = Query(None),
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """返回各电表按工厂日（7:00 界）的日读数明细，含分时电价时段能耗分解.

  查询参数:
    date - 目标日期 YYYY-MM-DD，默认当天
  """
  CHINA_TZ = timezone(timedelta(hours=8))
  now = datetime.now(CHINA_TZ)

  # 1. 解析目标日期
  if date:
    target_date_dt = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=CHINA_TZ)
  else:
    target_date_dt = now
    date = now.strftime("%Y-%m-%d")

  # 2. 计算「昨日」工厂日窗口：[yesterday_start, yesterday_end)
  #    关键：末值时刻必须固定在过去，不能随 now 漂移，否则用电量会一直涨
  today_factory_start = _factory_day_start(now)
  if date == now.strftime("%Y-%m-%d"):
    # 默认（今日）：取最近一个已完成的工厂日 = [昨天7:00, 今天7:00)，末值时刻已封存
    yesterday_end = today_factory_start
    yesterday_start = yesterday_end - timedelta(days=1)
  else:
    # 指定历史日期：取该日期对应的工厂日，末值时刻为次日 7:00（也在过去）
    target_ref = target_date_dt.replace(hour=10, minute=0, second=0, microsecond=0)
    target_factory_start = _factory_day_start(target_ref)
    yesterday_start = target_factory_start
    yesterday_end = target_factory_start + timedelta(days=1)

  day_before_start = yesterday_start - timedelta(days=1)
  day_before_end = yesterday_start

  month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

  # 3. 预取所有电表（含点位和层级关系）
  meters = (
    db.query(Meter)
    .options(
      selectinload(Meter.points),
      selectinload(Meter.section).selectinload(Section.workshop),
    )
    .order_by(Meter.id)
    .all()
  )

  # 4. 获取分时电价规则
  tariff_rules = db.query(TariffRule).filter(TariffRule.enabled.is_(True)).all()

  # 5. 全局 power 点位 ID 列表（用于峰值 / 均值计算）
  all_power_point_ids = [
    row[0] for row in (
      db.query(Point.id).filter(Point.measure_type == "power", Point.enabled.is_(True)).all()
    )
  ]

  # --------------------------------------------------------
  # 5b. 分时时段能耗分解（period_breakdown）
  # --------------------------------------------------------
  all_energy_point_ids = [
    row[0] for row in (
      db.query(Point.id).filter(Point.measure_type == "energy", Point.enabled.is_(True)).all()
    )
  ]

  period_breakdown = []
  for rule in tariff_rules:
    start_h, start_m = int(rule.start_time[:2]), int(rule.start_time[3:])
    end_h, end_m = int(rule.end_time[:2]), int(rule.end_time[3:])

    p_start = yesterday_start.replace(hour=start_h, minute=start_m, second=0)
    p_end = yesterday_start.replace(hour=end_h, minute=end_m, second=0)

    # 跨午夜时段：结束时间加一天
    if p_end <= p_start:
      p_end += timedelta(days=1)

    # 裁剪到 [yesterday_start, yesterday_end) 范围内
    if p_start < yesterday_start:
      p_start = yesterday_start
    if p_end > yesterday_end:
      p_end = yesterday_end

    if p_start >= p_end:
      # 该时段无重叠
      continue

    # 时段内能耗：所有 energy 点位末值减初值
    energy_kwh = 0.0
    for eid in all_energy_point_ids:
      first = (
        db.query(PointHistory.value)
        .filter(PointHistory.point_id == eid, PointHistory.read_at <= p_start)
        .order_by(PointHistory.read_at.desc())
        .first()
      )
      if not first:
        continue
      last = (
        db.query(PointHistory.value)
        .filter(PointHistory.point_id == eid, PointHistory.read_at <= p_end)
        .order_by(PointHistory.read_at.desc())
        .first()
      )
      if first and last:
        energy_kwh += max(0, last[0] - first[0])

    cost_yuan = energy_kwh * rule.price

    # 时段内最大需量：当月范围内该时段所有日期的 1 分钟桶峰值
    peak_demand_kw = 0.0
    if all_power_point_ids:
      power_rows = (
        db.query(PointHistory.point_id, PointHistory.value, PointHistory.read_at)
        .filter(
          PointHistory.point_id.in_(all_power_point_ids),
          PointHistory.read_at >= month_start,
          PointHistory.read_at <= now,
        )
        .order_by(PointHistory.read_at.asc())
        .all()
      )
      # 筛选落在该时段规则内的时间点
      bucket: dict[str, dict[int, float]] = {}
      for pid, val, ts in power_rows:
        t = ts.time()
        rule_start = rule.start_time  # "HH:MM"
        rule_end = rule.end_time
        if rule_end <= rule_start:
          # 跨午夜时段
          in_period = t >= datetime.strptime(rule_start, "%H:%M").time() or t <= datetime.strptime(rule_end, "%H:%M").time()
        else:
          in_period = datetime.strptime(rule_start, "%H:%M").time() <= t <= datetime.strptime(rule_end, "%H:%M").time()
        if not in_period:
          continue
        key = ts.strftime("%Y-%m-%dT%H:%M")
        if key not in bucket:
          bucket[key] = {}
        bucket[key][pid] = val
      if bucket:
        peak_demand_kw = max(sum(pv.values()) for pv in bucket.values())

    period_breakdown.append({
      "name": rule.name,
      "energy_kwh": round(energy_kwh, 2),
      "cost_yuan": round(cost_yuan, 2),
      "peak_demand_kw": round(peak_demand_kw, 2),
    })

  # --------------------------------------------------------
  # 6. 逐电表计算读数明细
  # --------------------------------------------------------
  meters_data = []
  total_energy_kwh = 0.0

  for meter in meters:
    # 该电表下启用的 energy 点位
    energy_points = [p for p in meter.points if p.measure_type == "energy" and p.enabled]

    if not energy_points:
      # 无能量点位
      yesterday_init = 0.0
      yesterday_end_val = 0.0
      yesterday_energy = 0.0
      day_before_energy = 0.0
      quality = "No Data"
      current_reading = 0.0
      current_read_at = None
    else:
      # yesterday 初值（各 energy 点位 <= yesterday_start 的最近值之和）
      yesterday_init = 0.0
      for ep in energy_points:
        row = (
          db.query(PointHistory.value)
          .filter(PointHistory.point_id == ep.id, PointHistory.read_at <= yesterday_start)
          .order_by(PointHistory.read_at.desc())
          .first()
        )
        if row:
          yesterday_init += row[0]

      # yesterday 末值
      yesterday_end_val = 0.0
      for ep in energy_points:
        row = (
          db.query(PointHistory.value)
          .filter(PointHistory.point_id == ep.id, PointHistory.read_at <= yesterday_end)
          .order_by(PointHistory.read_at.desc())
          .first()
        )
        if row:
          yesterday_end_val += row[0]

      yesterday_energy = max(0, yesterday_end_val - yesterday_init)

      # day_before 能耗（[day_before_start, day_before_end)）
      day_before_init = 0.0
      for ep in energy_points:
        row = (
          db.query(PointHistory.value)
          .filter(PointHistory.point_id == ep.id, PointHistory.read_at <= day_before_start)
          .order_by(PointHistory.read_at.desc())
          .first()
        )
        if row:
          day_before_init += row[0]

      day_before_end_val = 0.0
      for ep in energy_points:
        row = (
          db.query(PointHistory.value)
          .filter(PointHistory.point_id == ep.id, PointHistory.read_at <= day_before_end)
          .order_by(PointHistory.read_at.desc())
          .first()
        )
        if row:
          day_before_end_val += row[0]

      day_before_energy = max(0, day_before_end_val - day_before_init)

      # 当前瞬时读数
      current_reading = sum(ep.last_value or 0.0 for ep in energy_points)

      # 最近读取时间（取所有 energy 点位中最大的 last_read_at）
      read_times = [ep.last_read_at for ep in energy_points if ep.last_read_at]
      current_read_at = max(read_times).isoformat() if read_times else None

      # 数据质量
      qualities = [ep.last_quality for ep in energy_points if ep.last_quality]
      if not qualities:
        quality = "No Data"
      elif all(q == "Good" for q in qualities):
        quality = "Good"
      else:
        quality = "Bad"

    # 层级名称
    workshop_name = meter.section.workshop.name if (meter.section and meter.section.workshop) else ""
    section_name = meter.section.name if meter.section else ""

    # 环比变化率
    change_pct = None
    if day_before_energy > 0:
      change_pct = round((yesterday_energy - day_before_energy) / day_before_energy * 100, 2)

    total_energy_kwh += yesterday_energy

    meters_data.append({
      "meter_id": meter.id,
      "meter_name": meter.name,
      "workshop_name": workshop_name,
      "section_name": section_name,
      "status": meter.status,
      "yesterday_init_value": round(yesterday_init, 2),
      "yesterday_end_value": round(yesterday_end_val, 2),
      "yesterday_energy_kwh": round(yesterday_energy, 2),
      "current_reading": round(current_reading, 2),
      "current_read_at": current_read_at,
      "quality": quality,
      "day_before_energy_kwh": round(day_before_energy, 2),
      "change_pct": change_pct,
    })

  # --------------------------------------------------------
  # 7. 汇总统计
  # --------------------------------------------------------

  # 总电度电费 = 各分时时段电度电费之和
  total_cost_yuan = sum(pb["cost_yuan"] for pb in period_breakdown)

  # 当月最大需量（与仪表盘保持一致，跨整月）
  peak_demand_kw = _get_peak_power(db, month_start, now)

  # 平均功率：取各 power 点位当前 last_value 之和作为近似
  avg_power_kw = float(
    db.query(func.coalesce(func.sum(Point.last_value), 0.0))
    .filter(Point.measure_type == "power", Point.enabled.is_(True))
    .scalar()
    or 0.0
  )

  load_factor_pct = round(avg_power_kw / peak_demand_kw * 100, 2) if peak_demand_kw > 0 else 0.0

  return ok({
    "date": date,
    "day_boundary": "7:00",
    "summary": {
      "total_energy_kwh": round(total_energy_kwh, 2),
      "total_cost_yuan": round(total_cost_yuan, 2),
      "peak_demand_kw": round(peak_demand_kw, 2),
      "avg_power_kw": round(avg_power_kw, 2),
      "load_factor_pct": load_factor_pct,
    },
    "period_breakdown": period_breakdown,
    "meters": meters_data,
  })
