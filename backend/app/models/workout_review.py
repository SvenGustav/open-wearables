from datetime import datetime
from uuid import UUID

from sqlalchemy import Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import BaseDbModel
from app.mappings import FKUser, PrimaryKey, str_50


class WorkoutReview(BaseDbModel):
    """AI-generated review of a completed workout for a user."""

    __table_args__ = (Index("ix_workout_review_user_id", "user_id"),)

    __tablename__ = "workout_review"

    id: Mapped[PrimaryKey[UUID]]
    user_id: Mapped[FKUser]
    created_at: Mapped[datetime]

    # The event_record external_id or UUID this review belongs to (optional reference)
    workout_external_id: Mapped[str_50 | None]

    # Workout type / sport (e.g. "running", "cycling")
    workout_type: Mapped[str_50 | None]

    # Summary of workout metrics passed to the AI
    metrics_snapshot: Mapped[str] = mapped_column(Text)

    # AI-generated review text
    content: Mapped[str] = mapped_column(Text)

    # Which model generated this review
    ai_model: Mapped[str_50]
