"""add google auth

Revision ID: 9c1b9f6d3a2e
Revises: 081a9ea95b35
Create Date: 2026-07-16 00:00:00.000000

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
import sqlmodel  # noqa: F401


# revision identifiers, used by Alembic.
revision: str = "9c1b9f6d3a2e"
down_revision: str | None = "081a9ea95b35"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.alter_column(
            "hashed_password",
            existing_type=sqlmodel.sql.sqltypes.AutoString(length=255),
            nullable=True,
        )
        batch_op.add_column(sa.Column("google_sub", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True))
        batch_op.create_index(batch_op.f("ix_users_google_sub"), ["google_sub"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_users_google_sub"))
        batch_op.drop_column("google_sub")
        batch_op.alter_column(
            "hashed_password",
            existing_type=sqlmodel.sql.sqltypes.AutoString(length=255),
            nullable=False,
        )
