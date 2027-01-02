"""add-battles

Revision ID: d1e4b7a9c2f6
Revises: c5f8a1d2e6b4
Create Date: 2027-01-02 15:00:00

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d1e4b7a9c2f6"
down_revision: str | None = "c5f8a1d2e6b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "battles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("world_id", sa.Integer(), nullable=False),
        sa.Column("q", sa.Integer(), nullable=False),
        sa.Column("r", sa.Integer(), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("next_round_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("log", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["world_id"], ["worlds.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_battles_world_id"), "battles", ["world_id"])
    op.create_index(op.f("ix_battles_next_round_at"), "battles", ["next_round_at"])
    op.create_table(
        "battle_participants",
        sa.Column("battle_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("seen", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["battle_id"], ["battles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("battle_id", "player_id"),
    )
    op.create_index(op.f("ix_battle_participants_player_id"), "battle_participants", ["player_id"])
    with op.batch_alter_table("armies", schema=None) as batch_op:
        batch_op.add_column(sa.Column("battle_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("wounds", sa.JSON(), server_default=sa.text("'{}'"), nullable=False))
        batch_op.create_index(batch_op.f("ix_armies_battle_id"), ["battle_id"])
        batch_op.create_foreign_key(
            "fk_armies_battle_id_battles", "battles", ["battle_id"], ["id"], ondelete="SET NULL"
        )


def downgrade() -> None:
    with op.batch_alter_table("armies", schema=None) as batch_op:
        batch_op.drop_constraint("fk_armies_battle_id_battles", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_armies_battle_id"))
        batch_op.drop_column("wounds")
        batch_op.drop_column("battle_id")
    op.drop_table("battle_participants")
    op.drop_table("battles")
