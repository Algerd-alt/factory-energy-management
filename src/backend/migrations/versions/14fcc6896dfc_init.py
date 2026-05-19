"""init

Revision ID: 14fcc6896dfc
Revises:
Create Date: 2026-05-08 10:34:13.389067

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "14fcc6896dfc"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
  """Create initial tables: users, factories, workshops, sections, meters."""

  # 创建枚举类型
  sa.Enum("super_admin", "energy_admin", "workshop_director", "visitor", name="user_role").create(op.get_bind())
  sa.Enum("modbus_tcp", "opc_da", name="meter_protocol").create(op.get_bind())
  sa.Enum("active", "inactive", "fault", name="meter_status").create(op.get_bind())

  # 用户表
  op.create_table(
    "users",
    sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("username", sa.String(length=50), nullable=False),
    sa.Column("password_hash", sa.String(length=255), nullable=False),
    sa.Column(
      "role",
      sa.Enum("super_admin", "energy_admin", "workshop_director", "visitor", name="user_role"),
      nullable=False,
      server_default="visitor",
    ),
    sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.PrimaryKeyConstraint("id"),
    sa.UniqueConstraint("username"),
  )

  # 工厂表
  op.create_table(
    "factories",
    sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("name", sa.String(length=100), nullable=False),
    sa.Column("address", sa.String(length=255), nullable=True),
    sa.Column("remarks", sa.String(length=500), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.PrimaryKeyConstraint("id"),
  )

  # 车间表
  op.create_table(
    "workshops",
    sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("factory_id", sa.Integer(), nullable=False),
    sa.Column("name", sa.String(length=100), nullable=False),
    sa.Column("code", sa.String(length=50), nullable=False),
    sa.Column("area", sa.Float(), nullable=True),
    sa.Column("remarks", sa.String(length=500), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.PrimaryKeyConstraint("id"),
    sa.UniqueConstraint("code"),
    sa.ForeignKeyConstraint(["factory_id"], ["factories.id"], ondelete="CASCADE"),
  )

  # 工段表
  op.create_table(
    "sections",
    sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("workshop_id", sa.Integer(), nullable=False),
    sa.Column("name", sa.String(length=100), nullable=False),
    sa.Column("code", sa.String(length=50), nullable=False),
    sa.Column("remarks", sa.String(length=500), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.PrimaryKeyConstraint("id"),
    sa.UniqueConstraint("code"),
    sa.ForeignKeyConstraint(["workshop_id"], ["workshops.id"], ondelete="CASCADE"),
  )

  # 电表表
  op.create_table(
    "meters",
    sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("section_id", sa.Integer(), nullable=False),
    sa.Column("name", sa.String(length=100), nullable=False),
    sa.Column("code", sa.String(length=50), nullable=False),
    sa.Column("model", sa.String(length=100), nullable=True),
    sa.Column(
      "protocol",
      sa.Enum("modbus_tcp", "opc_da", name="meter_protocol"),
      nullable=False,
    ),
    sa.Column("connection_config", sa.JSON(), nullable=True),
    sa.Column("rated_voltage", sa.Float(), nullable=True),
    sa.Column("rated_current", sa.Float(), nullable=True),
    sa.Column("install_location", sa.String(length=255), nullable=True),
    sa.Column(
      "status",
      sa.Enum("active", "inactive", "fault", name="meter_status"),
      nullable=False,
      server_default="active",
    ),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.PrimaryKeyConstraint("id"),
    sa.UniqueConstraint("code"),
    sa.ForeignKeyConstraint(["section_id"], ["sections.id"], ondelete="CASCADE"),
  )


def downgrade() -> None:
  """Drop all tables and enum types."""
  op.drop_table("meters")
  op.drop_table("sections")
  op.drop_table("workshops")
  op.drop_table("factories")
  op.drop_table("users")

  sa.Enum("active", "inactive", "fault", name="meter_status").drop(op.get_bind())
  sa.Enum("modbus_tcp", "opc_da", name="meter_protocol").drop(op.get_bind())
  sa.Enum("super_admin", "energy_admin", "workshop_director", "visitor", name="user_role").drop(op.get_bind())
