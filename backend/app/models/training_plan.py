from datetime import datetime
from uuid import UUID

from sqlalchemy import Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import BaseDbModel
from app.mappings import FKUser, PrimaryKey, str_50


class TrainingPlan(BaseDbModel):
    """AI-generated training plan for a user."""

    __table_args__ = (Index("ix_training_plan_user_id", "user_id"),)

    __tablename__ = "training_plan"

    id: Mapped[PrimaryKey[UUID]]
    user_id: Mapped[FKUser]
    created_at: Mapped[datetime]

    goal: Mapped[str_50]  # e.g. "fat_loss", "muscle_gain", "endurance", "general_fitness"
    duration_weeks: Mapped[int]
    sessions_per_week: Mapped[int]

    # The full plan as markdown / structured text produced by LM Studio
    content: Mapped[str] = mapped_column(Text)

    # The prompt context used (kept for debugging / regeneration)
    prompt_context: Mapped[str] = mapped_column(Text)

    # Which model generated this plan
    ai_model: Mapped[str_50]
