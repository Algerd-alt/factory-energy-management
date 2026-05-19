"""remove rated_voltage and rated_current from meters

Revision ID: 17fcc7899def
Revises: 16fcc7898abc
Create Date: 2026-05-10 10:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "17fcc7899def"
down_revision: Union[str, Sequence[str], None] = "16fcc7898abc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
  """Drop rated_voltage and rated_current columns from meters table."""
  with op.batch_alter_table("meters") as batch_op:
    batch_op.drop_column("rated_voltage")
    batch_op.drop_column("rated_current")


def downgrade() -> None:
  """Re-add rated_voltage and rated_current columns."""
  with op.batch_alter_table("meters") as batch_op:
    batch_op.add_column(sa.Column("rated_voltage", sa.Float(), nullable=True))
    batch_op.add_column(sa.Column("rated_current", sa.Float(), nullable=True))
