"""add-player-relations

Revision ID: c5f8a1d2e6b4
Revises: a7c4e19d5b30
Create Date: 2027-01-02 13:00:00

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = "c5f8a1d2e6b4"
down_revision: str | None = "a7c4e19d5b30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "player_relations",
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("target_id", sa.Integer(), nullable=False),
        sa.Column("stance", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.CheckConstraint("player_id != target_id", name="not_with_self"),
        sa.CheckConstraint("stance IN ('ally', 'enemy')", name="known_stance"),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_id"], ["players.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("player_id", "target_id"),
    )
    op.create_index(op.f("ix_player_relations_target_id"), "player_relations", ["target_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_player_relations_target_id"), table_name="player_relations")
    op.drop_table("player_relations")
