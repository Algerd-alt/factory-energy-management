"""add last_value and last_read_at to points

Revision ID: 18fcc7890ghi
Revises: 17fcc7899def
Create Date: 2026-05-10 10:10:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "18fcc7890ghi"
down_revision: Union[str, Sequence[str], None] = "17fcc7899def"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
  """Add last_value and last_read_at columns to points table."""
  with op.batch_alter_table("points") as batch_op:
    batch_op.add_column(sa.Column("last_value", sa.Float(), nullable=True))
    batch_op.add_column(sa.Column("last_read_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
  """Remove last_value and last_read_at columns."""
  with op.batch_alter_table("points") as batch_op:
    batch_op.drop_column("last_read_at")
    batch_op.drop_column("last_value")
