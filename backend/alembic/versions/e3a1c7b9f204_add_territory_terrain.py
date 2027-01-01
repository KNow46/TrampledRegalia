"""add-territory-terrain

Revision ID: e3a1c7b9f204
Revises: a004841d3577
Create Date: 2027-01-01 12:00:00

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = "e3a1c7b9f204"
down_revision: str | None = "a004841d3577"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("territories", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("terrain", sqlmodel.sql.sqltypes.AutoString(length=32), server_default="plain", nullable=False)
        )


def downgrade() -> None:
    with op.batch_alter_table("territories", schema=None) as batch_op:
        batch_op.drop_column("terrain")
