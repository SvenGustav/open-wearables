"""add_personal_trainer_tables

Revision ID: a1b2c3d4e5f7
Revises: f99ae82f0470

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f7"
down_revision: Union[str, None] = "f99ae82f0470"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "training_plan",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("goal", sa.String(length=50), nullable=False),
        sa.Column("duration_weeks", sa.Integer(), nullable=False),
        sa.Column("sessions_per_week", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("prompt_context", sa.Text(), nullable=False),
        sa.Column("ai_model", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_training_plan_user_id", "training_plan", ["user_id"])

    op.create_table(
        "workout_review",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("workout_external_id", sa.String(length=50), nullable=True),
        sa.Column("workout_type", sa.String(length=50), nullable=True),
        sa.Column("metrics_snapshot", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("ai_model", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workout_review_user_id", "workout_review", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_workout_review_user_id", table_name="workout_review")
    op.drop_table("workout_review")
    op.drop_index("ix_training_plan_user_id", table_name="training_plan")
    op.drop_table("training_plan")
