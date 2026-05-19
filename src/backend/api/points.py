"""采集点位 API 路由：点位 CRUD、全局列表、模板导入、批量操作."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dependencies import get_current_user, get_db, require_role
from models.hierarchy import Factory, Meter, Point, PointHistory, Section, Workshop
from models.user import User
from services.point_templates import MEASURE_TYPE_UNITS, VALID_MEASURE_TYPES, get_templates

router = APIRouter(prefix="/api", tags=["采集点位"])

# ------------------------------------------------------------
# Pydantic 模型
# ------------------------------------------------------------


class PointCreate(BaseModel):
  name: str
  measure_type: str
  unit: str | None = None
  collect_interval: int = 15
  data_multiplier: float = 1.0
  enabled: bool = True
  register_address: int | None = None
  data_type: str | None = None
  byte_order: str | None = None
  tag_group: str | None = None
  tag_name: str | None = None
  db_number: int | None = None
  byte_offset: int | None = None
  bit_offset: int | None = None


class PointUpdate(BaseModel):
  name: str | None = None
  measure_type: str | None = None
  unit: str | None = None
  collect_interval: int | None = None
  data_multiplier: float | None = None
  enabled: bool | None = None
  register_address: int | None = None
  data_type: str | None = None
  byte_order: str | None = None
  tag_group: str | None = None
  tag_name: str | None = None
  db_number: int | None = None
  byte_offset: int | None = None
  bit_offset: int | None = None


class PointBatchCreate(BaseModel):
  points: list[PointCreate]


class BatchToggleRequest(BaseModel):
  point_ids: list[int]
  enabled: bool


VALID_MODBUS_DATA_TYPES = {"int16", "uint16", "int32", "uint32", "float32"}
VALID_BYTE_ORDERS = {"big_endian", "little_endian", "middle_endian"}


# ------------------------------------------------------------
# 辅助函数
# ------------------------------------------------------------


def _read_point_opc_value(point, meter, db):
  """立即读取单个 OPC 点位实时值，更新 last_value 并写入历史。成功返回 True."""
  from datetime import datetime, timezone, timedelta

  from api.opc import _call_opc_bridge

  conn = meter.connection_config or {}
  prog_id = conn.get("prog_id")
  if not prog_id:
    return False

  # 构造 ItemID
  if point.tag_group and "." in (point.tag_group or ""):
    item_id = f"{point.tag_group}.{point.tag_name}"
  else:
    channel_name = conn.get("channel_name", "")
    device_name = conn.get("device_name", "")
    if not channel_name or not device_name:
      return False
    item_id = f"{channel_name}.{device_name}.{point.tag_name}"

  try:
    result = _call_opc_bridge("read", prog_id, tags=item_id)
  except Exception:
    return False

  values = result.get("data", {}).get("values", [])
  if not values:
    return False

  entry = values[0]
  quality = entry.get("quality", "Bad")
  raw_value = entry.get("value")
  now = datetime.now(timezone(timedelta(hours=8)))
  point.last_read_at = now
  point.last_quality = quality

  if quality == "Good" and raw_value is not None:
    try:
      val = float(raw_value) * (point.data_multiplier or 1.0)
      point.last_value = val
      db.add(PointHistory(point_id=point.id, value=val, quality=quality, read_at=now))
      return True
    except (ValueError, TypeError):
      return False
  return False


def ok(data=None, message="success"):
  """统一成功响应."""
  return {"code": 0, "data": data, "message": message}


def _write_audit(db: Session, user: User, action: str, target_type: str, target_id: int | None = None, detail: str | None = None):
  """写入操作审计日志."""
  from models.audit import AuditLog
  entry = AuditLog(
    user_id=user.id, username=user.username, action=action,
    target_type=target_type, target_id=target_id, detail=detail,
  )
  db.add(entry)


def _point_to_dict(p: Point) -> dict:
  """序列化 Point 对象."""
  return {
    "id": p.id,
    "meter_id": p.meter_id,
    "name": p.name,
    "measure_type": p.measure_type,
    "unit": p.unit,
    "collect_interval": p.collect_interval,
    "data_multiplier": p.data_multiplier,
    "enabled": p.enabled,
    "register_address": p.register_address,
    "data_type": p.data_type,
    "byte_order": p.byte_order,
    "tag_group": p.tag_group,
    "tag_name": p.tag_name,
    "db_number": p.db_number,
    "byte_offset": p.byte_offset,
    "bit_offset": p.bit_offset,
    "last_value": p.last_value,
    "last_read_at": p.last_read_at.isoformat() if p.last_read_at else None,
    "last_quality": p.last_quality,
    "created_at": p.created_at.isoformat(),
    "updated_at": p.updated_at.isoformat(),
  }


# ------------------------------------------------------------
# 点位 CRUD
# ------------------------------------------------------------


@router.get("/meters/{meter_id}/points")
def list_points(
  meter_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """获取电表下的点位列表."""
  meter = db.query(Meter).filter(Meter.id == meter_id).first()
  if not meter:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="电表不存在")

  items = db.query(Point).filter(Point.meter_id == meter_id).order_by(Point.id).all()
  return ok([_point_to_dict(p) for p in items])


@router.post("/meters/{meter_id}/points")
def create_point(
  meter_id: int,
  body: PointCreate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """创建点位."""
  meter = db.query(Meter).filter(Meter.id == meter_id).first()
  if not meter:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="电表不存在")

  # 校验必填字段
  if not body.name.strip():
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="点位名称不能为空")

  if body.measure_type not in VALID_MEASURE_TYPES:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail=f"无效的测量类型，有效值: {', '.join(sorted(VALID_MEASURE_TYPES))}",
    )

  # Modbus 专属字段校验
  if body.data_type and body.data_type not in VALID_MODBUS_DATA_TYPES:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效的 Modbus 数据类型")
  if body.byte_order and body.byte_order not in VALID_BYTE_ORDERS:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效的 Modbus 字节序")

  # 单位自动关联
  unit = body.unit.strip() if body.unit else MEASURE_TYPE_UNITS.get(body.measure_type, "")

  point = Point(
    meter_id=meter_id,
    name=body.name.strip(),
    measure_type=body.measure_type,
    unit=unit,
    collect_interval=body.collect_interval,
    data_multiplier=body.data_multiplier,
    enabled=body.enabled,
    register_address=body.register_address,
    data_type=body.data_type,
    byte_order=body.byte_order,
    tag_group=body.tag_group,
    tag_name=body.tag_name,
    db_number=body.db_number,
    byte_offset=body.byte_offset,
    bit_offset=body.bit_offset,
  )
  db.add(point)
  db.commit()
  db.refresh(point)
  # 新建点位后立即读取一次 OPC 实时值
  if meter.protocol == "opc_da" and point.tag_name:
    _read_point_opc_value(point, meter, db)
    db.commit()
    db.refresh(point)
  _write_audit(db, _current_user, "create", "point", point.id)
  return ok(_point_to_dict(point))


@router.put("/points/{point_id}")
def update_point(
  point_id: int,
  body: PointUpdate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """编辑点位."""
  point = db.query(Point).filter(Point.id == point_id).first()
  if not point:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="点位不存在")

  if body.name is not None:
    if not body.name.strip():
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="点位名称不能为空")
    point.name = body.name.strip()

  if body.measure_type is not None:
    if body.measure_type not in VALID_MEASURE_TYPES:
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效的测量类型")
    point.measure_type = body.measure_type
    # 如果未显式设置 unit 则自动关联
    if body.unit is None:
      point.unit = MEASURE_TYPE_UNITS.get(body.measure_type, "")

  if body.unit is not None:
    point.unit = body.unit
  if body.collect_interval is not None:
    point.collect_interval = body.collect_interval
  if body.data_multiplier is not None:
    point.data_multiplier = body.data_multiplier
  if body.enabled is not None:
    point.enabled = body.enabled
  if body.register_address is not None:
    point.register_address = body.register_address
  if body.data_type is not None:
    if body.data_type and body.data_type not in VALID_MODBUS_DATA_TYPES:
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效的 Modbus 数据类型")
    point.data_type = body.data_type
  if body.byte_order is not None:
    if body.byte_order and body.byte_order not in VALID_BYTE_ORDERS:
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效的 Modbus 字节序")
    point.byte_order = body.byte_order
  if body.tag_group is not None:
    point.tag_group = body.tag_group
  if body.tag_name is not None:
    point.tag_name = body.tag_name
  if body.db_number is not None:
    point.db_number = body.db_number
  if body.byte_offset is not None:
    point.byte_offset = body.byte_offset
  if body.bit_offset is not None:
    point.bit_offset = body.bit_offset

  db.commit()
  db.refresh(point)
  _write_audit(db, _current_user, "update", "point", point_id)
  return ok(_point_to_dict(point))


@router.delete("/points/{point_id}")
def delete_point(
  point_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """删除点位."""
  point = db.query(Point).filter(Point.id == point_id).first()
  if not point:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="点位不存在")

  db.delete(point)
  db.commit()
  _write_audit(db, _current_user, "delete", "point", point_id)
  return ok()


# ------------------------------------------------------------
# 实时读值
# ------------------------------------------------------------


@router.post("/meters/{meter_id}/read-values")
def read_meter_point_values(
  meter_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """读取电表下所有 OPC DA 点位的实时值，更新 last_value 和 last_read_at."""
  from datetime import datetime, timezone, timedelta

  from api.opc import _call_opc_bridge

  meter = db.query(Meter).filter(Meter.id == meter_id).first()
  if not meter:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="电表不存在")

  if meter.protocol != "opc_da":
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅 OPC DA 协议支持实时读值")

  conn = meter.connection_config or {}
  prog_id = conn.get("prog_id")
  if not prog_id:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="电表未配置 OPC 服务器 ProgID")

  channel_name = conn.get("channel_name", "")
  device_name = conn.get("device_name", "")

  opc_points = db.query(Point).filter(
    Point.meter_id == meter_id,
    Point.tag_name.isnot(None),
    Point.tag_name != "",
  ).all()

  if not opc_points:
    return ok({"values": [], "updated": 0}, "没有可读取的 OPC 点位")

  tag_item_ids = []
  point_by_item_id = {}
  point_item_id_map: dict[int, str] = {}
  for p in opc_points:
    # tag_group 含 "." 时表示完整设备路径（如 "Boil.1"），替代电表配置
    if p.tag_group and "." in (p.tag_group or ""):
      item_id = f"{p.tag_group}.{p.tag_name}"
    else:
      parts = [channel_name, device_name]
      if p.tag_group:
        parts.append(p.tag_group)
      parts.append(p.tag_name)
      item_id = ".".join(parts)
    tag_item_ids.append(item_id)
    point_by_item_id[item_id] = p
    point_item_id_map[id(p)] = item_id

  tags_str = ",".join(tag_item_ids)
  result = _call_opc_bridge("read", prog_id, tags=tags_str)

  # 建立 bridge 返回结果的查找表（按 tag / ItemID）
  returned_by_tag: dict[str, dict] = {}
  if result.get("code") == 0 and result.get("data", {}).get("values"):
    for entry in result["data"]["values"]:
      returned_by_tag[entry.get("tag", "")] = entry

  now = datetime.now(timezone(timedelta(hours=8)))
  updated = 0
  value_results: list[dict] = []

  # 以点位为驱动遍历，确保每个点位都有结果（包括未匹配到的）
  for p in opc_points:
    item_id = point_item_id_map.get(id(p))
    entry = returned_by_tag.get(item_id) if item_id else None

    if entry is None:
      # 点位未在 OPC bridge 返回中出现，可能是标签名不存在于服务器
      value_results.append({
        "point_id": p.id,
        "point_name": p.name,
        "tag": item_id or "",
        "value": p.last_value,
        "quality": "Not Found",
        "last_read_at": p.last_read_at.isoformat() if p.last_read_at else None,
      })
      continue

    raw_value = entry.get("value")
    quality = entry.get("quality", "Bad")
    if quality == "Good" and raw_value is not None:
      try:
        val = float(raw_value) * (p.data_multiplier or 1.0)
        p.last_value = val
        p.last_read_at = now
        # 写入历史记录
        db.add(PointHistory(point_id=p.id, value=val, quality=quality, read_at=now))
        updated += 1
      except (ValueError, TypeError):
        pass
    value_results.append({
      "point_id": p.id,
      "point_name": p.name,
      "tag": item_id or "",
      "value": p.last_value,
      "quality": quality,
      "last_read_at": p.last_read_at.isoformat() if p.last_read_at else None,
    })

  db.commit()
  return ok({"values": value_results, "updated": updated})


# ------------------------------------------------------------
# 全局点位列表（含层级路径）
# ------------------------------------------------------------


@router.get("/points")
def list_points_global(
  meter_id: int | None = Query(None),
  measure_type: str | None = Query(None),
  enabled: bool | None = Query(None),
  keyword: str | None = Query(None),
  page: int = Query(1, ge=1),
  page_size: int = Query(20, ge=1, le=100),
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """全局点位列表，支持按电表、测量类型、启用状态、关键词筛选."""
  query = (
    db.query(Point, Meter, Section, Workshop, Factory)
    .join(Meter, Point.meter_id == Meter.id)
    .join(Section, Meter.section_id == Section.id)
    .join(Workshop, Section.workshop_id == Workshop.id)
    .join(Factory, Workshop.factory_id == Factory.id)
  )

  if meter_id is not None:
    query = query.filter(Point.meter_id == meter_id)
  if measure_type:
    query = query.filter(Point.measure_type == measure_type)
  if enabled is not None:
    query = query.filter(Point.enabled == enabled)
  if keyword:
    query = query.filter(Point.name.ilike(f"%{keyword}%"))

  total = query.count()
  rows = query.order_by(Point.id).offset((page - 1) * page_size).limit(page_size).all()

  items = []
  for p, m, s, w, f in rows:
    items.append({
      **_point_to_dict(p),
      "meter_name": m.name,
      "meter_code": m.code,
      "hierarchy_path": f"{f.name} > {w.name} > {s.name} > {m.name}",
    })

  return ok({"items": items, "total": total, "page": page, "page_size": page_size})


# ------------------------------------------------------------
# 历史查询
# ------------------------------------------------------------


@router.get("/points/{point_id}/history")
def get_point_history(
  point_id: int,
  from_: str | None = Query(None, alias="from"),
  to: str | None = Query(None),
  aggregation: str = Query("raw", pattern="^(raw|hour|day)$"),
  format: str = Query("json", pattern="^(json|csv)$"),
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """查询点位历史数据，支持 raw / hour / day 聚合，支持 CSV 导出."""
  from datetime import datetime, timezone, timedelta

  point = db.query(Point).filter(Point.id == point_id).first()
  if not point:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="点位不存在")

  # 解析时间范围
  from_dt = None
  to_dt = None
  if from_:
    try:
      from_dt = datetime.fromisoformat(from_)
    except ValueError:
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="from 参数日期格式无效")
  if to:
    try:
      to_dt = datetime.fromisoformat(to)
    except ValueError:
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="to 参数日期格式无效")

  # 查询原始数据
  query = db.query(PointHistory).filter(PointHistory.point_id == point_id)
  if from_dt:
    query = query.filter(PointHistory.read_at >= from_dt)
  if to_dt:
    query = query.filter(PointHistory.read_at <= to_dt)

  # CSV 导出
  if format == "csv":
    rows = query.order_by(PointHistory.read_at.asc()).limit(50000).all()
    csv_lines = ["时间,值,单位"]
    for r in rows:
      csv_lines.append(f"{r.read_at.isoformat()},{r.value},{point.unit or ''}")
    from fastapi.responses import StreamingResponse
    import io
    csv_content = "\n".join(csv_lines)
    return StreamingResponse(
      io.BytesIO(csv_content.encode("utf-8-sig")),
      media_type="text/csv",
      headers={"Content-Disposition": f"attachment; filename={point.name}_history.csv"}
    )

  # raw 模式：限制最多 50000 条
  if aggregation == "raw":
    rows = query.order_by(PointHistory.read_at.asc()).limit(50000).all()
    values = [
      {"time": r.read_at.isoformat(), "value": r.value}
      for r in rows
    ]
    return ok({
      "point_name": point.name,
      "unit": point.unit,
      "aggregation": "raw",
      "values": values,
    })

  # hour / day 聚合：Python 层按时间取整 + AVG
  rows = query.order_by(PointHistory.read_at.asc()).all()
  groups: dict[str, list[float]] = {}

  for r in rows:
    if aggregation == "hour":
      key = r.read_at.strftime("%Y-%m-%dT%H:00:00")
    else:
      key = r.read_at.strftime("%Y-%m-%dT00:00:00")
    if key not in groups:
      groups[key] = []
    groups[key].append(r.value)

  values = [
    {"time": k, "value": round(sum(vals) / len(vals), 4)}
    for k, vals in groups.items()
  ]
  values.sort(key=lambda x: x["time"])

  return ok({
    "point_name": point.name,
    "unit": point.unit,
    "aggregation": aggregation,
    "values": values,
  })


# ------------------------------------------------------------
# 默认模板
# ------------------------------------------------------------


@router.get("/point-templates")
def list_point_templates(
  protocol: str = Query(...),
  _current_user: User = Depends(get_current_user),
):
  """获取指定协议的默认点位模板."""
  if protocol not in ("modbus_tcp", "opc_da", "s7"):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效的协议，支持 modbus_tcp / opc_da / s7")
  return ok(get_templates(protocol))


# ------------------------------------------------------------
# 批量操作
# ------------------------------------------------------------


@router.post("/meters/{meter_id}/points/batch")
def batch_create_points(
  meter_id: int,
  body: PointBatchCreate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """批量创建点位（从模板导入）."""
  meter = db.query(Meter).filter(Meter.id == meter_id).first()
  if not meter:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="电表不存在")

  if not body.points:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="点位列表不能为空")

  created = []
  for pt in body.points:
    if not pt.name.strip():
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="点位名称不能为空")
    if pt.measure_type not in VALID_MEASURE_TYPES:
      raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"无效的测量类型 '{pt.measure_type}'",
      )
    unit = pt.unit.strip() if pt.unit else MEASURE_TYPE_UNITS.get(pt.measure_type, "")
    point = Point(
      meter_id=meter_id,
      name=pt.name.strip(),
      measure_type=pt.measure_type,
      unit=unit,
      collect_interval=pt.collect_interval,
      data_multiplier=pt.data_multiplier,
      enabled=pt.enabled,
      register_address=pt.register_address,
      data_type=pt.data_type,
      byte_order=pt.byte_order,
      tag_group=pt.tag_group,
      tag_name=pt.tag_name,
      db_number=pt.db_number,
      byte_offset=pt.byte_offset,
      bit_offset=pt.bit_offset,
    )
    db.add(point)
    created.append(point)

  db.commit()
  for p in created:
    db.refresh(p)
  for p in created:
    _write_audit(db, _current_user, "create", "point", p.id)

  return ok({"created": [_point_to_dict(p) for p in created], "count": len(created)})


@router.put("/points/batch/toggle")
def batch_toggle_points(
  body: BatchToggleRequest,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """批量启用/禁用点位."""
  if not body.point_ids:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="点位 ID 列表不能为空")

  updated = (
    db.query(Point)
    .filter(Point.id.in_(body.point_ids))
    .update({"enabled": body.enabled}, synchronize_session=False)
  )
  db.commit()
  _write_audit(db, _current_user, "update", "point", None, f"批量切换 {updated} 个点位 enabled={body.enabled}")
  return ok({"updated_count": updated})
