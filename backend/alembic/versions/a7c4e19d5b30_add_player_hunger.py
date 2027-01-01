"""add-player-hunger

Revision ID: a7c4e19d5b30
Revises: e3a1c7b9f204
Create Date: 2027-01-02 12:00:00

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a7c4e19d5b30"
down_revision: str | None = "e3a1c7b9f204"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("players", schema=None) as batch_op:
        batch_op.add_column(sa.Column("hunger", sa.Float(), server_default="0", nullable=False))


def downgrade() -> None:
    with op.batch_alter_table("players", schema=None) as batch_op:
        batch_op.drop_column("hunger")
