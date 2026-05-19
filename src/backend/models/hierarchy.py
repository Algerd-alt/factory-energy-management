"""组织架构模型模块，定义工厂-车间-工段-电表四级层级."""

from datetime import datetime, timezone, timedelta

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, JSON, String

CHINA_TZ = timezone(timedelta(hours=8))
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Factory(Base):
  """工厂模型，最顶层组织单位."""

  __tablename__ = "factories"

  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  name: Mapped[str] = mapped_column(String(100), nullable=False)
  address: Mapped[str | None] = mapped_column(String(255), nullable=True)
  remarks: Mapped[str | None] = mapped_column(String(500), nullable=True)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), default=lambda: datetime.now(CHINA_TZ)
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    default=lambda: datetime.now(CHINA_TZ),
    onupdate=lambda: datetime.now(CHINA_TZ),
  )

  # 关系
  workshops: Mapped[list["Workshop"]] = relationship("Workshop", back_populates="factory", cascade="all, delete-orphan")

  def __repr__(self) -> str:
    """返回工厂对象的字符串表示."""
    return f"<Factory(id={self.id}, name='{self.name}')>"


class Workshop(Base):
  """车间模型，隶属于工厂."""

  __tablename__ = "workshops"

  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  factory_id: Mapped[int] = mapped_column(Integer, ForeignKey("factories.id"), nullable=False)
  name: Mapped[str] = mapped_column(String(100), nullable=False)
  code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, comment="自动生成 WS-{序号}")
  area: Mapped[float | None] = mapped_column(Float, nullable=True, comment="面积（平方米）")
  remarks: Mapped[str | None] = mapped_column(String(500), nullable=True)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), default=lambda: datetime.now(CHINA_TZ)
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    default=lambda: datetime.now(CHINA_TZ),
    onupdate=lambda: datetime.now(CHINA_TZ),
  )

  # 关系
  factory: Mapped["Factory"] = relationship("Factory", back_populates="workshops")
  sections: Mapped[list["Section"]] = relationship("Section", back_populates="workshop", cascade="all, delete-orphan")

  def __repr__(self) -> str:
    """返回车间对象的字符串表示."""
    return f"<Workshop(id={self.id}, name='{self.name}', code='{self.code}')>"


class Section(Base):
  """工段模型，隶属于车间."""

  __tablename__ = "sections"

  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  workshop_id: Mapped[int] = mapped_column(Integer, ForeignKey("workshops.id"), nullable=False)
  name: Mapped[str] = mapped_column(String(100), nullable=False)
  code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, comment="自动生成 SC-{序号}")
  remarks: Mapped[str | None] = mapped_column(String(500), nullable=True)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), default=lambda: datetime.now(CHINA_TZ)
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    default=lambda: datetime.now(CHINA_TZ),
    onupdate=lambda: datetime.now(CHINA_TZ),
  )

  # 关系
  workshop: Mapped["Workshop"] = relationship("Workshop", back_populates="sections")
  meters: Mapped[list["Meter"]] = relationship("Meter", back_populates="section", cascade="all, delete-orphan")

  def __repr__(self) -> str:
    """返回工段对象的字符串表示."""
    return f"<Section(id={self.id}, name='{self.name}', code='{self.code}')>"


class Meter(Base):
  """电表模型，隶属于工段."""

  __tablename__ = "meters"

  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  section_id: Mapped[int] = mapped_column(Integer, ForeignKey("sections.id"), nullable=False)
  name: Mapped[str] = mapped_column(String(100), nullable=False)
  code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, comment="电表编号")
  model: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="电表型号")
  protocol: Mapped[str] = mapped_column(
    Enum("modbus_tcp", "opc_da", "s7", name="meter_protocol"),
    nullable=False,
    comment="通信协议: modbus_tcp, opc_da, s7"
  )
  connection_config: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="连接配置 JSON")
  install_location: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="安装位置")
  status: Mapped[str] = mapped_column(
    Enum("active", "inactive", "fault", name="meter_status"),
    nullable=False,
    default="active",
    comment="状态: active, inactive, fault"
  )
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), default=lambda: datetime.now(CHINA_TZ)
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    default=lambda: datetime.now(CHINA_TZ),
    onupdate=lambda: datetime.now(CHINA_TZ),
  )

  # 关系
  section: Mapped["Section"] = relationship("Section", back_populates="meters")
  points: Mapped[list["Point"]] = relationship("Point", back_populates="meter", cascade="all, delete-orphan")

  def __repr__(self) -> str:
    """返回电表对象的字符串表示."""
    return f"<Meter(id={self.id}, name='{self.name}', code='{self.code}')>"


class Point(Base):
  """采集点位模型，隶属于电表."""

  __tablename__ = "points"

  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  meter_id: Mapped[int] = mapped_column(
    Integer, ForeignKey("meters.id", ondelete="CASCADE"), nullable=False
  )
  name: Mapped[str] = mapped_column(String(100), nullable=False)
  measure_type: Mapped[str] = mapped_column(
    Enum("voltage", "current", "power", "energy", "factor", "frequency",
       name="point_measure_type"),
    nullable=False,
    comment="测量类型: voltage/current/power/energy/factor/frequency",
  )
  unit: Mapped[str] = mapped_column(
    String(20), nullable=False, default="",
    comment="单位，由 measure_type 自动关联",
  )
  collect_interval: Mapped[int] = mapped_column(
    Integer, nullable=False, default=15,
    comment="采集间隔（秒）",
  )
  data_multiplier: Mapped[float] = mapped_column(
    Float, nullable=False, default=1.0,
    comment="数据乘数：原始值 * 乘数 = 实际值",
  )
  enabled: Mapped[bool] = mapped_column(
    Boolean, nullable=False, default=True,
    comment="启用状态",
  )
  # Modbus 专属字段
  register_address: Mapped[int | None] = mapped_column(
    Integer, nullable=True,
    comment="Modbus 寄存器地址",
  )
  data_type: Mapped[str | None] = mapped_column(
    String(20), nullable=True,
    comment="Modbus 数据类型: int16/uint16/int32/float32",
  )
  byte_order: Mapped[str | None] = mapped_column(
    String(20), nullable=True,
    comment="Modbus 字节序: big_endian/little_endian/middle_endian",
  )
  # S7 专属字段
  db_number: Mapped[int | None] = mapped_column(
    Integer, nullable=True,
    comment="S7 DB 块号",
  )
  byte_offset: Mapped[int | None] = mapped_column(
    Integer, nullable=True,
    comment="S7 字节偏移",
  )
  bit_offset: Mapped[int | None] = mapped_column(
    Integer, nullable=True,
    comment="S7 位偏移",
  )
  # OPC 专属字段
  tag_group: Mapped[str | None] = mapped_column(
    String(100), nullable=True,
    comment="OPC 标签组",
  )
  tag_name: Mapped[str | None] = mapped_column(
    String(100), nullable=True,
    comment="OPC 标签名",
  )
  # 实时数据
  last_value: Mapped[float | None] = mapped_column(
    Float, nullable=True,
    comment="最近一次读取的值",
  )
  last_read_at: Mapped[datetime | None] = mapped_column(
    DateTime(timezone=True), nullable=True,
    comment="最近一次读取的时间",
  )
  last_quality: Mapped[str | None] = mapped_column(
    String(20), nullable=True,
    comment="最近一次读取的质量: Good/Bad/Not Found",
  )
  fail_count: Mapped[int] = mapped_column(
    Integer, nullable=False, default=0,
    comment="连续异常次数，Good 时清零",
  )
  # 时间戳
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    default=lambda: datetime.now(CHINA_TZ),
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    default=lambda: datetime.now(CHINA_TZ),
    onupdate=lambda: datetime.now(CHINA_TZ),
  )

  # 关系
  meter: Mapped["Meter"] = relationship("Meter", back_populates="points")
  history: Mapped[list["PointHistory"]] = relationship("PointHistory", back_populates="point", cascade="all, delete-orphan")

  def __repr__(self) -> str:
    """返回点位对象的字符串表示."""
    return f"<Point(id={self.id}, name='{self.name}', type='{self.measure_type}')>"


class PointHistory(Base):
  """点位历史数据，每次采集写入一条."""

  __tablename__ = "point_history"

  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  point_id: Mapped[int] = mapped_column(
    Integer, ForeignKey("points.id", ondelete="CASCADE"), nullable=False
  )
  value: Mapped[float] = mapped_column(Float, nullable=False)
  quality: Mapped[str] = mapped_column(String(20), nullable=False, default="Good")
  read_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), nullable=False, default=lambda: datetime.now(CHINA_TZ)
  )

  # 关系
  point: Mapped["Point"] = relationship("Point", back_populates="history")

  def __repr__(self) -> str:
    """返回历史记录对象的字符串表示."""
    return f"<PointHistory(point_id={self.point_id}, value={self.value}, read_at={self.read_at})>"
