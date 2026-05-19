"""add_fk_indexes

Revision ID: 16fcc7898abc
Revises: 15fcc7897abc
Create Date: 2026-05-09 14:00:00.000000

为外键列添加索引，解决 SQLite 层级树查询超时问题。
"""

from typing import Sequence, Union

from alembic import op


revision: str = "16fcc7898abc"
down_revision: Union[str, Sequence[str], None] = "15fcc7897abc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
  """为层级表中的外键列创建索引（IF NOT EXISTS 确保幂等）."""
  op.execute("CREATE INDEX IF NOT EXISTS ix_workshops_factory_id ON workshops(factory_id)")
  op.execute("CREATE INDEX IF NOT EXISTS ix_sections_workshop_id ON sections(workshop_id)")
  op.execute("CREATE INDEX IF NOT EXISTS ix_meters_section_id ON meters(section_id)")
  op.execute("CREATE INDEX IF NOT EXISTS ix_points_meter_id ON points(meter_id)")


def downgrade() -> None:
  """删除索引."""
  op.drop_index("ix_points_meter_id", table_name="points", if_exists=True)
  op.drop_index("ix_meters_section_id", table_name="meters", if_exists=True)
  op.drop_index("ix_sections_workshop_id", table_name="sections", if_exists=True)
  op.drop_index("ix_workshops_factory_id", table_name="workshops", if_exists=True)
