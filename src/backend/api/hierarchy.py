"""组织架构 API 路由：工厂、车间、工段、电表的 CRUD 及完整树结构."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from dependencies import get_current_user, get_db, require_role
from models.hierarchy import Factory, Meter, Section, Workshop
from models.user import User

router = APIRouter(prefix="/api", tags=["组织架构"])


def _is_meter_online(meter) -> bool:
  """电表在线 = 有启用的点位 quality=Good 且 2 分钟内刷新过."""
  from datetime import datetime, timezone, timedelta
  now = datetime.now(timezone(timedelta(hours=8)))
  cutoff = now - timedelta(minutes=2)
  for point in meter.points:
    if point.enabled and point.last_quality == "Good" and point.last_read_at:
      t = point.last_read_at
      if t.tzinfo is None:
        t = t.replace(tzinfo=timezone(timedelta(hours=8)))
      if t >= cutoff:
        return True
  return False


# ------------------------------------------------------------
# Pydantic 请求/响应模型
# ------------------------------------------------------------


class FactoryCreate(BaseModel):
  name: str
  address: str | None = None
  remarks: str | None = None


class FactoryUpdate(BaseModel):
  name: str | None = None
  address: str | None = None
  remarks: str | None = None


class WorkshopCreate(BaseModel):
  factory_id: int
  name: str
  area: float | None = None
  remarks: str | None = None


class WorkshopUpdate(BaseModel):
  name: str | None = None
  area: float | None = None
  remarks: str | None = None


class SectionCreate(BaseModel):
  workshop_id: int
  name: str
  remarks: str | None = None


class SectionUpdate(BaseModel):
  name: str | None = None
  remarks: str | None = None


class MeterCreate(BaseModel):
  section_id: int
  name: str
  code: str
  model: str
  protocol: str
  connection_config: dict | None = None
  install_location: str | None = None

  @staticmethod
  def validate_connection_config(protocol: str, cfg: dict | None):
    """校验连接配置：Modbus 需 connect_ip，OPC 需 prog_id."""
    if not cfg:
      return
    if protocol == "modbus_tcp" and not cfg.get("connect_ip"):
      raise ValueError("Modbus TCP 连接配置缺少 connect_ip")
    if protocol == "opc_da" and not cfg.get("prog_id"):
      raise ValueError("OPC DA 连接配置缺少 prog_id")
    if protocol == "s7" and not cfg.get("ip"):
      raise ValueError("S7 连接配置缺少 ip")


class MeterUpdate(BaseModel):
  name: str | None = None
  code: str | None = None
  model: str | None = None
  protocol: str | None = None
  connection_config: dict | None = None
  install_location: str | None = None


# ------------------------------------------------------------
# 辅助函数
# ------------------------------------------------------------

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


def _compute_meter_status(meter) -> str:
  """有任一点位 quality=Good 且 2 分钟内刷新过则在线."""
  return "active" if _is_meter_online(meter) else "inactive"


def _next_code(db: Session, model_cls, prefix: str, field_name: str) -> str:
  """自动生成编号: prefix + 最大序号+1 补零 (如 WS-001)."""
  max_code = (
    db.query(func.max(getattr(model_cls, field_name)))
    .filter(getattr(model_cls, field_name).like(f"{prefix}-%"))
    .scalar()
  )
  if max_code:
    seq = int(max_code.split("-")[1]) + 1
  else:
    seq = 1
  return f"{prefix}-{seq:03d}"


# ------------------------------------------------------------
# 工厂
# ------------------------------------------------------------


@router.get("/factories")
def list_factories(
  keyword: str | None = Query(None),
  page: int = Query(1, ge=1),
  page_size: int = Query(20, ge=1, le=100),
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """工厂列表，支持分页和名称模糊搜索."""
  query = db.query(Factory)
  if keyword:
    query = query.filter(Factory.name.ilike(f"%{keyword}%"))
  total = query.count()
  items = query.order_by(Factory.id).offset((page - 1) * page_size).limit(page_size).all()

  data = []
  for f in items:
    data.append({
      "id": f.id,
      "name": f.name,
      "address": f.address,
      "remarks": f.remarks,
      "workshop_count": len(f.workshops),
      "created_at": f.created_at.isoformat(),
      "updated_at": f.updated_at.isoformat(),
    })

  return ok({"items": data, "total": total, "page": page, "page_size": page_size})


@router.post("/factories")
def create_factory(body: FactoryCreate, db: Session = Depends(get_db), _current_user: User = Depends(require_role("super_admin", "energy_admin"))):
  """创建工厂."""
  if not body.name.strip():
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="工厂名称不能为空")

  factory = Factory(name=body.name.strip(), address=body.address, remarks=body.remarks)
  db.add(factory)
  db.commit()
  db.refresh(factory)
  _write_audit(db, _current_user, "create", "factory", factory.id)
  return ok({
    "id": factory.id,
    "name": factory.name,
    "address": factory.address,
    "remarks": factory.remarks,
    "workshop_count": 0,
    "created_at": factory.created_at.isoformat(),
    "updated_at": factory.updated_at.isoformat(),
  })


@router.get("/factories/{factory_id}")
def get_factory(
  factory_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """获取单个工厂详情."""
  factory = db.query(Factory).filter(Factory.id == factory_id).first()
  if not factory:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工厂不存在")
  return ok({
    "id": factory.id,
    "name": factory.name,
    "address": factory.address,
    "remarks": factory.remarks,
    "workshop_count": len(factory.workshops),
    "created_at": factory.created_at.isoformat(),
    "updated_at": factory.updated_at.isoformat(),
  })


@router.put("/factories/{factory_id}")
def update_factory(
  factory_id: int,
  body: FactoryUpdate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """编辑工厂."""
  factory = db.query(Factory).filter(Factory.id == factory_id).first()
  if not factory:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工厂不存在")

  if body.name is not None:
    if not body.name.strip():
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="工厂名称不能为空")
    factory.name = body.name.strip()
  if body.address is not None:
    factory.address = body.address
  if body.remarks is not None:
    factory.remarks = body.remarks

  db.commit()
  db.refresh(factory)
  _write_audit(db, _current_user, "update", "factory", factory_id)
  return ok({
    "id": factory.id,
    "name": factory.name,
    "address": factory.address,
    "remarks": factory.remarks,
    "workshop_count": len(factory.workshops),
    "created_at": factory.created_at.isoformat(),
    "updated_at": factory.updated_at.isoformat(),
  })


@router.delete("/factories/{factory_id}")
def delete_factory(
  factory_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """删除工厂（存在子车间则拒绝）."""
  factory = db.query(Factory).filter(Factory.id == factory_id).first()
  if not factory:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工厂不存在")

  if factory.workshops:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="存在子车间，无法删除")

  db.delete(factory)
  db.commit()
  _write_audit(db, _current_user, "delete", "factory", factory_id)
  return ok()


# ------------------------------------------------------------
# 车间
# ------------------------------------------------------------


@router.get("/factories/{factory_id}/workshops")
def list_workshops(
  factory_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """获取工厂下的车间列表."""
  factory = db.query(Factory).filter(Factory.id == factory_id).first()
  if not factory:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工厂不存在")

  items = db.query(Workshop).filter(Workshop.factory_id == factory_id).order_by(Workshop.id).all()
  data = []
  for w in items:
    data.append({
      "id": w.id,
      "factory_id": w.factory_id,
      "name": w.name,
      "code": w.code,
      "area": w.area,
      "remarks": w.remarks,
      "section_count": len(w.sections),
      "created_at": w.created_at.isoformat(),
      "updated_at": w.updated_at.isoformat(),
    })
  return ok(data)


@router.post("/workshops")
def create_workshop(
  body: WorkshopCreate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """创建车间（编号自动生成 WS-{序号}）."""
  factory = db.query(Factory).filter(Factory.id == body.factory_id).first()
  if not factory:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="所属工厂不存在")

  if not body.name.strip():
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="车间名称不能为空")

  code = _next_code(db, Workshop, "WS", "code")
  workshop = Workshop(
    factory_id=body.factory_id,
    name=body.name.strip(),
    code=code,
    area=body.area,
    remarks=body.remarks,
  )
  db.add(workshop)
  db.commit()
  db.refresh(workshop)
  _write_audit(db, _current_user, "create", "workshop", workshop.id)
  return ok({
    "id": workshop.id,
    "factory_id": workshop.factory_id,
    "name": workshop.name,
    "code": workshop.code,
    "area": workshop.area,
    "remarks": workshop.remarks,
    "section_count": 0,
    "created_at": workshop.created_at.isoformat(),
    "updated_at": workshop.updated_at.isoformat(),
  })


@router.get("/workshops/{workshop_id}")
def get_workshop(
  workshop_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """获取单个车间详情."""
  workshop = db.query(Workshop).filter(Workshop.id == workshop_id).first()
  if not workshop:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="车间不存在")
  return ok({
    "id": workshop.id,
    "factory_id": workshop.factory_id,
    "name": workshop.name,
    "code": workshop.code,
    "area": workshop.area,
    "remarks": workshop.remarks,
    "section_count": len(workshop.sections),
    "created_at": workshop.created_at.isoformat(),
    "updated_at": workshop.updated_at.isoformat(),
  })


@router.put("/workshops/{workshop_id}")
def update_workshop(
  workshop_id: int,
  body: WorkshopUpdate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """编辑车间（编号不可修改）."""
  workshop = db.query(Workshop).filter(Workshop.id == workshop_id).first()
  if not workshop:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="车间不存在")

  if body.name is not None:
    if not body.name.strip():
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="车间名称不能为空")
    workshop.name = body.name.strip()
  if body.area is not None:
    workshop.area = body.area
  if body.remarks is not None:
    workshop.remarks = body.remarks

  db.commit()
  db.refresh(workshop)
  _write_audit(db, _current_user, "update", "workshop", workshop_id)
  return ok({
    "id": workshop.id,
    "factory_id": workshop.factory_id,
    "name": workshop.name,
    "code": workshop.code,
    "area": workshop.area,
    "remarks": workshop.remarks,
    "section_count": len(workshop.sections),
    "created_at": workshop.created_at.isoformat(),
    "updated_at": workshop.updated_at.isoformat(),
  })


@router.delete("/workshops/{workshop_id}")
def delete_workshop(
  workshop_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """删除车间（存在子工段则拒绝）."""
  workshop = db.query(Workshop).filter(Workshop.id == workshop_id).first()
  if not workshop:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="车间不存在")

  if workshop.sections:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="存在子工段，无法删除")

  db.delete(workshop)
  db.commit()
  _write_audit(db, _current_user, "delete", "workshop", workshop_id)
  return ok()


# ------------------------------------------------------------
# 工段
# ------------------------------------------------------------


@router.get("/workshops/{workshop_id}/sections")
def list_sections(
  workshop_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """获取车间下的工段列表."""
  workshop = db.query(Workshop).filter(Workshop.id == workshop_id).first()
  if not workshop:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="车间不存在")

  items = db.query(Section).filter(Section.workshop_id == workshop_id).order_by(Section.id).all()
  data = []
  for s in items:
    data.append({
      "id": s.id,
      "workshop_id": s.workshop_id,
      "name": s.name,
      "code": s.code,
      "remarks": s.remarks,
      "meter_count": len(s.meters),
      "created_at": s.created_at.isoformat(),
      "updated_at": s.updated_at.isoformat(),
    })
  return ok(data)


@router.post("/sections")
def create_section(
  body: SectionCreate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """创建工段（编号自动生成 SEC-{序号}）."""
  workshop = db.query(Workshop).filter(Workshop.id == body.workshop_id).first()
  if not workshop:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="所属车间不存在")

  if not body.name.strip():
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="工段名称不能为空")

  code = _next_code(db, Section, "SEC", "code")
  section = Section(
    workshop_id=body.workshop_id,
    name=body.name.strip(),
    code=code,
    remarks=body.remarks,
  )
  db.add(section)
  db.commit()
  db.refresh(section)
  _write_audit(db, _current_user, "create", "section", section.id)
  return ok({
    "id": section.id,
    "workshop_id": section.workshop_id,
    "name": section.name,
    "code": section.code,
    "remarks": section.remarks,
    "meter_count": 0,
    "created_at": section.created_at.isoformat(),
    "updated_at": section.updated_at.isoformat(),
  })


@router.put("/sections/{section_id}")
def update_section(
  section_id: int,
  body: SectionUpdate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """编辑工段（编号不可修改）."""
  section = db.query(Section).filter(Section.id == section_id).first()
  if not section:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工段不存在")

  if body.name is not None:
    if not body.name.strip():
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="工段名称不能为空")
    section.name = body.name.strip()
  if body.remarks is not None:
    section.remarks = body.remarks

  db.commit()
  db.refresh(section)
  _write_audit(db, _current_user, "update", "section", section_id)
  return ok({
    "id": section.id,
    "workshop_id": section.workshop_id,
    "name": section.name,
    "code": section.code,
    "remarks": section.remarks,
    "meter_count": len(section.meters),
    "created_at": section.created_at.isoformat(),
    "updated_at": section.updated_at.isoformat(),
  })


@router.delete("/sections/{section_id}")
def delete_section(
  section_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """删除工段（存在子电表则拒绝）."""
  section = db.query(Section).filter(Section.id == section_id).first()
  if not section:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工段不存在")

  if section.meters:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="存在子电表，无法删除")

  db.delete(section)
  db.commit()
  _write_audit(db, _current_user, "delete", "section", section_id)
  return ok()


# ------------------------------------------------------------
# 电表
# ------------------------------------------------------------


@router.get("/sections/{section_id}/meters")
def list_meters(
  section_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """获取工段下的电表列表."""
  section = db.query(Section).filter(Section.id == section_id).first()
  if not section:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工段不存在")

  items = (
    db.query(Meter)
    .options(selectinload(Meter.points))
    .filter(Meter.section_id == section_id)
    .order_by(Meter.id)
    .all()
  )
  data = []
  for m in items:
    data.append({
      "id": m.id,
      "section_id": m.section_id,
      "name": m.name,
      "code": m.code,
      "model": m.model,
      "protocol": m.protocol,
      "connection_config": m.connection_config,
      "install_location": m.install_location,
      "status": _compute_meter_status(m),
      "point_count": len(m.points),
      "created_at": m.created_at.isoformat(),
      "updated_at": m.updated_at.isoformat(),
    })
  return ok(data)


@router.post("/meters")
def create_meter(
  body: MeterCreate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """创建电表."""
  section = db.query(Section).filter(Section.id == body.section_id).first()
  if not section:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="所属工段不存在")

  if not body.name.strip():
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="电表名称不能为空")
  if not body.code.strip():
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="电表编号不能为空")

  existing = db.query(Meter).filter(Meter.code == body.code.strip()).first()
  if existing:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="电表编号已存在")

  if body.protocol not in ("modbus_tcp", "opc_da", "s7"):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不支持的通信协议")

  try:
    MeterCreate.validate_connection_config(body.protocol, body.connection_config)
  except ValueError as e:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

  meter = Meter(
    section_id=body.section_id,
    name=body.name.strip(),
    code=body.code.strip(),
    model=body.model.strip() if body.model else None,
    protocol=body.protocol,
    connection_config=body.connection_config,
    install_location=body.install_location,
    status="inactive",
  )
  db.add(meter)
  db.commit()
  db.refresh(meter)
  _write_audit(db, _current_user, "create", "meter", meter.id)
  return ok({
    "id": meter.id,
    "section_id": meter.section_id,
    "name": meter.name,
    "code": meter.code,
    "model": meter.model,
    "protocol": meter.protocol,
    "connection_config": meter.connection_config,
    "install_location": meter.install_location,
    "status": _compute_meter_status(meter),
    "point_count": len(meter.points),
    "created_at": meter.created_at.isoformat(),
    "updated_at": meter.updated_at.isoformat(),
  })


@router.put("/meters/{meter_id}")
def update_meter(
  meter_id: int,
  body: MeterUpdate,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """编辑电表."""
  meter = db.query(Meter).filter(Meter.id == meter_id).first()
  if not meter:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="电表不存在")

  if body.name is not None:
    if not body.name.strip():
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="电表名称不能为空")
    meter.name = body.name.strip()
  if body.code is not None:
    if not body.code.strip():
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="电表编号不能为空")
    dup = db.query(Meter).filter(Meter.code == body.code.strip(), Meter.id != meter_id).first()
    if dup:
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="电表编号已存在")
    meter.code = body.code.strip()
  if body.model is not None:
    meter.model = body.model if body.model.strip() else None
  if body.protocol is not None:
    if body.protocol not in ("modbus_tcp", "opc_da", "s7"):
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不支持的通信协议")
    meter.protocol = body.protocol
  if body.connection_config is not None:
    meter.connection_config = body.connection_config
  if body.install_location is not None:
    meter.install_location = body.install_location

  db.commit()
  db.refresh(meter)
  _write_audit(db, _current_user, "update", "meter", meter_id)
  return ok({
    "id": meter.id,
    "section_id": meter.section_id,
    "name": meter.name,
    "code": meter.code,
    "model": meter.model,
    "protocol": meter.protocol,
    "connection_config": meter.connection_config,
    "install_location": meter.install_location,
    "status": _compute_meter_status(meter),
    "point_count": len(meter.points),
    "created_at": meter.created_at.isoformat(),
    "updated_at": meter.updated_at.isoformat(),
  })


@router.delete("/meters/{meter_id}")
def delete_meter(
  meter_id: int,
  db: Session = Depends(get_db),
  _current_user: User = Depends(require_role("super_admin", "energy_admin")),
):
  """删除电表."""
  meter = db.query(Meter).filter(Meter.id == meter_id).first()
  if not meter:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="电表不存在")

  db.delete(meter)
  db.commit()
  _write_audit(db, _current_user, "delete", "meter", meter_id)
  return ok()


# ------------------------------------------------------------
# 全局电表列表（供点位管理等页面使用）
# ------------------------------------------------------------


@router.get("/meters/all")
def list_all_meters(
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """返回所有电表的扁平列表，含层级路径."""
  meters = (
    db.query(Meter)
    .join(Section, Meter.section_id == Section.id)
    .join(Workshop, Section.workshop_id == Workshop.id)
    .join(Factory, Workshop.factory_id == Factory.id)
    .order_by(Meter.id)
    .all()
  )
  data = []
  for m in meters:
    data.append({
      "id": m.id,
      "name": m.name,
      "code": m.code,
      "protocol": m.protocol,
      "connection_config": m.connection_config,
      "hierarchy_path": f"{m.section.workshop.factory.name} > {m.section.workshop.name} > {m.section.name} > {m.name}",
      "point_count": len(m.points),
    })
  return ok(data)


# ------------------------------------------------------------
# 组织架构树
# ------------------------------------------------------------


@router.get("/hierarchy/tree")
def get_hierarchy_tree(
  db: Session = Depends(get_db),
  _current_user: User = Depends(get_current_user),
):
  """获取完整的工厂→车间→工段→电表嵌套树结构."""
  factories = (
    db.query(Factory)
    .options(
      selectinload(Factory.workshops)
      .selectinload(Workshop.sections)
      .selectinload(Section.meters)
      .selectinload(Meter.points)
    )
    .order_by(Factory.id)
    .all()
  )

  def build_meter_node(m: Meter) -> dict:
    return {
      "id": m.id,
      "name": m.name,
      "code": m.code,
      "type": "meter",
      "status": _compute_meter_status(m),
      "parent_id": m.section_id,
      "children": [],
    }

  def build_section_node(s: Section) -> dict:
    return {
      "id": s.id,
      "name": s.name,
      "code": s.code,
      "type": "section",
      "parent_id": s.workshop_id,
      "children": [build_meter_node(m) for m in s.meters],
    }

  def build_workshop_node(w: Workshop) -> dict:
    return {
      "id": w.id,
      "name": w.name,
      "code": w.code,
      "type": "workshop",
      "parent_id": w.factory_id,
      "children": [build_section_node(s) for s in w.sections],
    }

  tree = []
  for f in factories:
    tree.append({
      "id": f.id,
      "name": f.name,
      "type": "factory",
      "children": [build_workshop_node(w) for w in f.workshops],
    })

  return ok(tree)
