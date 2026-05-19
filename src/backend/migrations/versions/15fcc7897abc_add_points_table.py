"""add points table

Revision ID: 15fcc7897abc
Revises: 14fcc6896dfc
Create Date: 2026-05-09 09:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "15fcc7897abc"
down_revision: Union[str, Sequence[str], None] = "14fcc6896dfc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
  """Create points table with measure_type enum."""

  # 创建 point_measure_type 枚举类型
  sa.Enum("voltage", "current", "power", "energy", "factor", "frequency", name="point_measure_type").create(op.get_bind())

  # 点位表
  op.create_table(
    "points",
    sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("meter_id", sa.Integer(), nullable=False),
    sa.Column("name", sa.String(length=100), nullable=False),
    sa.Column(
      "measure_type",
      sa.Enum("voltage", "current", "power", "energy", "factor", "frequency", name="point_measure_type"),
      nullable=False,
    ),
    sa.Column("unit", sa.String(length=20), nullable=False, server_default=""),
    sa.Column("collect_interval", sa.Integer(), nullable=False, server_default="15"),
    sa.Column("data_multiplier", sa.Float(), nullable=False, server_default="1.0"),
    sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
    sa.Column("register_address", sa.Integer(), nullable=True),
    sa.Column("data_type", sa.String(length=20), nullable=True),
    sa.Column("byte_order", sa.String(length=20), nullable=True),
    sa.Column("tag_group", sa.String(length=100), nullable=True),
    sa.Column("tag_name", sa.String(length=100), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.PrimaryKeyConstraint("id"),
    sa.ForeignKeyConstraint(["meter_id"], ["meters.id"], ondelete="CASCADE"),
  )


def downgrade() -> None:
  """Drop points table and enum type."""
  op.drop_table("points")
  sa.Enum("voltage", "current", "power", "energy", "factor", "frequency", name="point_measure_type").drop(op.get_bind())
