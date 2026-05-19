"""分时电价模型."""

from sqlalchemy import Boolean, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class TariffRule(Base):
  """分时电价规则."""

  __tablename__ = "tariff_rules"

  id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  name: Mapped[str] = mapped_column(String(20), nullable=False, comment="时段名：尖峰/高峰/平段/低谷")
  start_time: Mapped[str] = mapped_column(String(5), nullable=False, comment="开始时间 HH:MM")
  end_time: Mapped[str] = mapped_column(String(5), nullable=False, comment="结束时间 HH:MM")
  price: Mapped[float] = mapped_column(Float, nullable=False, comment="电度电价 元/kWh")
  demand_price: Mapped[float] = mapped_column(Float, nullable=False, default=0, comment="需量电价 元/kW/月")
  enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, comment="是否启用")

  def __repr__(self) -> str:
    return f"<TariffRule(id={self.id}, name='{self.name}', price={self.price})>"
