from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "a8c72f1e6d40"
down_revision: Union[str, Sequence[str], None] = "4b01412dd140"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "forward_test_calls",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("symbol", sa.String(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("decision", sa.String(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("price_at_call", sa.Float(), nullable=False),
        sa.Column("call_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("price_bar_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("mode", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["recommendation_id"], ["recommendations.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("recommendation_id"),
    )
    op.create_index(
        op.f("ix_forward_test_calls_call_at"),
        "forward_test_calls",
        ["call_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_forward_test_calls_symbol"),
        "forward_test_calls",
        ["symbol"],
        unique=False,
    )
    op.create_index(
        op.f("ix_forward_test_calls_user_id"),
        "forward_test_calls",
        ["user_id"],
        unique=False,
    )
    op.create_table(
        "forward_test_outcomes",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("call_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("outcome_bar_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome_price", sa.Float(), nullable=False),
        sa.Column("asset_return_pct", sa.Float(), nullable=False),
        sa.Column("signal_return_pct", sa.Float(), nullable=True),
        sa.Column("buy_hold_return_pct", sa.Float(), nullable=False),
        sa.Column("alpha_vs_buy_hold_pct", sa.Float(), nullable=True),
        sa.Column("direction_correct", sa.Boolean(), nullable=True),
        sa.Column("scored_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["call_id"], ["forward_test_calls.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("call_id", "horizon_days"),
    )
    op.create_index(
        op.f("ix_forward_test_outcomes_call_id"),
        "forward_test_outcomes",
        ["call_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_forward_test_outcomes_call_id"), table_name="forward_test_outcomes")
    op.drop_table("forward_test_outcomes")
    op.drop_index(op.f("ix_forward_test_calls_user_id"), table_name="forward_test_calls")
    op.drop_index(op.f("ix_forward_test_calls_symbol"), table_name="forward_test_calls")
    op.drop_index(op.f("ix_forward_test_calls_call_at"), table_name="forward_test_calls")
    op.drop_table("forward_test_calls")
