"""分时电价 API：规则 CRUD + 电费计算."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dependencies import get_current_user, get_db, require_role
from models.tariff import TariffRule
from models.user import User

router = APIRouter(prefix="/api", tags=["分时电价"])


def ok(data=None, message="success"):
  return {"code": 0, "data": data, "message": message}


def _write_audit(db: Session, user: User, action: str, target_type: str, target_id: int | None = None, detail: str | None = None):
  """写入操作审计日志."""
  from models.audit import AuditLog
  entry = AuditLog(
    user_id=user.id, username=user.username, action=action,
    target_type=target_type, target_id=target_id, detail=detail,
  )
  db.add(entry)


class TariffRuleCreate(BaseModel):
  name: str
  start_time: str  # HH:MM
  end_time: str    # HH:MM
  price: float
  demand_price: float = 0
  enabled: bool = True


class TariffRuleUpdate(BaseModel):
  name: str | None = None
  start_time: str | None = None
  end_time: str | None = None
  price: float | None = None
  demand_price: float | None = None
  enabled: bool | None = None


def _rule_to_dict(r: TariffRule) -> dict:
  return {
    "id": r.id,
    "name": r.name,
    "start_time": r.start_time,
    "end_time": r.end_time,
    "price": r.price,
    "demand_price": r.demand_price,
    "enabled": r.enabled,
  }


@router.get("/tariff/rules")
def list_rules(
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  items = db.query(TariffRule).order_by(TariffRule.start_time).all()
  return ok([_rule_to_dict(r) for r in items])


@router.post("/tariff/rules")
def create_rule(
  body: TariffRuleCreate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  rule = TariffRule(
    name=body.name,
    start_time=body.start_time,
    end_time=body.end_time,
    price=body.price,
    demand_price=body.demand_price,
    enabled=body.enabled,
  )
  db.add(rule)
  db.commit()
  db.refresh(rule)
  _write_audit(db, _current_user, "create", "rule", rule.id)
  return ok(_rule_to_dict(rule))


@router.put("/tariff/rules/{rule_id}")
def update_rule(
  rule_id: int,
  body: TariffRuleUpdate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  rule = db.query(TariffRule).filter(TariffRule.id == rule_id).first()
  if not rule:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="规则不存在")
  if body.name is not None: rule.name = body.name
  if body.start_time is not None: rule.start_time = body.start_time
  if body.end_time is not None: rule.end_time = body.end_time
  if body.price is not None: rule.price = body.price
  if body.demand_price is not None: rule.demand_price = body.demand_price
  if body.enabled is not None: rule.enabled = body.enabled
  db.commit()
  db.refresh(rule)
  _write_audit(db, _current_user, "update", "rule", rule_id)
  return ok(_rule_to_dict(rule))


@router.delete("/tariff/rules/{rule_id}")
def delete_rule(
  rule_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  rule = db.query(TariffRule).filter(TariffRule.id == rule_id).first()
  if not rule:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="规则不存在")
  db.delete(rule)
  db.commit()
  _write_audit(db, _current_user, "delete", "rule", rule_id)
  return ok()


@router.get("/tariff/calculate")
def calculate_cost(
  from_: str | None = Query(None, alias="from"),
  to: str | None = Query(None),
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """两部制电费计算：电度电费 + 最大需量基本电费."""
  from datetime import datetime, timezone, timedelta

  from models.hierarchy import Point, PointHistory

  rules = db.query(TariffRule).filter(TariffRule.enabled.is_(True)).all()
  if not rules:
    return ok({"total_cost": 0, "total_energy": 0, "total_demand_cost": 0, "details": []}, "暂未配置分时电价规则")

  CHINA_TZ = timezone(timedelta(hours=8))
  now = datetime.now(CHINA_TZ)
  if from_:
    start = datetime.fromisoformat(from_)
    if start.tzinfo is not None:
      start = start.astimezone(CHINA_TZ).replace(tzinfo=None)
  else:
    start = now.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
  if to:
    end = datetime.fromisoformat(to)
    if end.tzinfo is not None:
      end = end.astimezone(CHINA_TZ).replace(tzinfo=None)
  else:
    end = now.replace(tzinfo=None)

  # 获取 power 点位（用于最大需量计算）
  power_points = db.query(Point.id, Point.data_multiplier).filter(
    Point.measure_type == "power", Point.enabled.is_(True)
  ).all()
  power_ids = [p[0] for p in power_points]
  mult_map = {p[0]: p[1] or 1.0 for p in power_points}

  # 获取 energy 点位（用于电度计算，值已含倍率无需再乘）
  energy_points = db.query(Point.id).filter(
    Point.measure_type == "energy", Point.enabled.is_(True)
  ).all()
  energy_ids = [e[0] for e in energy_points]

  CHINA_TZ = timezone(timedelta(hours=8))
  details: dict[str, dict] = {}
  total_energy_cost = 0.0
  total_energy = 0.0
  total_demand_cost = 0.0

  # 遍历查询范围内的每一天
  current = start.replace(hour=0, minute=0, second=0, microsecond=0)
  while current <= end:
    day_start = current
    day_end = current.replace(hour=23, minute=59, second=59)

    for r in rules:
      rkey = f"{r.name}-{r.start_time}-{r.end_time}"
      if rkey not in details:
        details[rkey] = {"name": r.name, "time_range": f"{r.start_time}-{r.end_time}",
                          "price": r.price, "demand_price": r.demand_price,
                          "energy": 0.0, "energy_cost": 0.0, "peak_demand": 0.0, "demand_cost": 0.0}

      start_h, start_m = int(r.start_time[:2]), int(r.start_time[3:])
      end_h, end_m = int(r.end_time[:2]), int(r.end_time[3:])
      p_start = current.replace(hour=start_h, minute=start_m, second=0)
      p_end = current.replace(hour=end_h, minute=end_m, second=59)

      # 电度电费 = 该日该时段 energy 增量 × 电价
      day_energy = 0.0
      if energy_ids:
        for eid in energy_ids:
          first = db.query(PointHistory.value).filter(
            PointHistory.point_id == eid, PointHistory.read_at <= p_start
          ).order_by(PointHistory.read_at.desc()).first()
          # 无基线时跳过（无法确定时段初值）
          if not first:
            continue
          last = db.query(PointHistory.value).filter(
            PointHistory.point_id == eid, PointHistory.read_at <= p_end
          ).order_by(PointHistory.read_at.desc()).first()
          if first and last:
            day_energy += max(0, last[0] - first[0])

      details[rkey]["energy"] += day_energy
      details[rkey]["energy_cost"] += day_energy * r.price
      total_energy += day_energy
      total_energy_cost += day_energy * r.price

      # 最大需量（跨天取最大值）
      if power_ids:
        rows = db.query(PointHistory.point_id, PointHistory.value, PointHistory.read_at).filter(
          PointHistory.point_id.in_(power_ids),
          PointHistory.read_at >= p_start,
          PointHistory.read_at <= p_end,
        ).order_by(PointHistory.read_at.asc()).all()
        bucket_point: dict[str, dict[int, float]] = {}
        for pid, val, ts in rows:
          h = ts.hour
          key = f"{h:02d}:{ts.minute:02d}"
          if key not in bucket_point:
            bucket_point[key] = {}
          bucket_point[key][pid] = val * mult_map.get(pid, 1.0)
        if bucket_point:
          dp = max(sum(pv.values()) for pv in bucket_point.values())
          if dp > details[rkey]["peak_demand"]:
            details[rkey]["peak_demand"] = dp

    current += timedelta(days=1)

  # 计算需量电费（需量电价 元/kW/月，按查询天数比例折算）
  import calendar
  days_in_month = calendar.monthrange(start.year, start.month)[1]
  query_days = max(1, (end - start).days + 1)
  demand_ratio = query_days / days_in_month

  for rkey, d in details.items():
    d["demand_cost"] = d["peak_demand"] * d["demand_price"] * demand_ratio
    total_demand_cost += d["demand_cost"]
    d["energy"] = round(d["energy"], 2)
    d["energy_cost"] = round(d["energy_cost"], 2)
    d["peak_demand"] = round(d["peak_demand"], 2)
    d["demand_cost"] = round(d["demand_cost"], 2)

  return ok({
    "total_energy": round(total_energy, 2),
    "total_energy_cost": round(total_energy_cost, 2),
    "total_demand_cost": round(total_demand_cost, 2),
    "total_cost": round(total_energy_cost + total_demand_cost, 2),
    "details": list(details.values()),
  })


# ------------------------------------------------------------
# 削峰填谷模拟
# ------------------------------------------------------------


@router.post("/tariff/simulate-shift")
def simulate_shift(
  body: dict,
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """削峰填谷模拟：计算将指定功率从高电价时段转移到低电价时段可省电费."""
  shift_kw = body.get("shift_kw", 0)
  from_name = body.get("from_period", "")
  to_name = body.get("to_period", "")

  from_rule = (
    db.query(TariffRule)
    .filter(TariffRule.name == from_name, TariffRule.enabled.is_(True))
    .first()
  )
  to_rule = (
    db.query(TariffRule)
    .filter(TariffRule.name == to_name, TariffRule.enabled.is_(True))
    .first()
  )
  if not from_rule or not to_rule:
    return ok({"daily_savings": 0, "monthly_savings": 0, "demand_reduction": 0}, "时段不存在")

  price_diff = from_rule.price - to_rule.price
  if price_diff <= 0:
    return ok({"daily_savings": 0, "monthly_savings": 0, "demand_reduction": 0}, "目标电价不低于源电价")

  daily_savings = round(shift_kw * price_diff * 12, 2)  # 假设日均 12 小时
  monthly_savings = round(daily_savings * 30, 2)
  demand_reduction = shift_kw  # 转移到低谷后最大需量降低

  return ok({
    "daily_savings": daily_savings,
    "monthly_savings": monthly_savings,
    "demand_reduction": demand_reduction,
  })
