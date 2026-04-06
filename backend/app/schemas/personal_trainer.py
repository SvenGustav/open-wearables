"""Schemas for the personal trainer feature (training plans + workout reviews)."""

from datetime import datetime
from typing import Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field

T = TypeVar("T")


class TrainerListResponse(BaseModel, Generic[T]):
    """Simple paginated list for personal trainer resources."""

    items: list[T]
    total: int


# ── Training Plan Schemas ──────────────────────────────────────────────────────


class TrainingPlanRequest(BaseModel):
    """Input for generating a new AI training plan."""

    goal: str = Field(
        description="Training goal",
        examples=["fat_loss", "muscle_gain", "endurance", "general_fitness"],
    )
    duration_weeks: int = Field(ge=1, le=52, default=4)
    sessions_per_week: int = Field(ge=1, le=7, default=3)
    # Optional extra context the user wants the AI to consider
    notes: str | None = Field(
        default=None,
        max_length=1000,
        description="Any extra context (injuries, preferences, available equipment, etc.)",
    )


class TrainingPlanResponse(BaseModel):
    id: UUID
    user_id: UUID
    created_at: datetime
    goal: str
    duration_weeks: int
    sessions_per_week: int
    content: str
    ai_model: str

    model_config = {"from_attributes": True}


# ── Workout Review Schemas ─────────────────────────────────────────────────────


class WorkoutReviewRequest(BaseModel):
    """Input for reviewing a workout with AI."""

    workout_external_id: str | None = Field(
        default=None,
        description="The provider-assigned workout / activity ID (optional).",
    )
    workout_type: str | None = Field(
        default=None,
        description="Sport / type label (e.g. 'running', 'cycling').",
    )

    # Workout metrics to analyse - user may supply any subset
    duration_seconds: int | None = None
    distance_meters: float | None = None
    avg_heart_rate: float | None = None
    max_heart_rate: int | None = None
    energy_burned_kcal: float | None = None
    avg_speed_ms: float | None = None
    total_elevation_gain_m: float | None = None
    average_watts: float | None = None

    # Optional extra context
    notes: str | None = Field(
        default=None,
        max_length=1000,
        description="Any extra context the user wants considered in the review.",
    )


class WorkoutReviewResponse(BaseModel):
    id: UUID
    user_id: UUID
    created_at: datetime
    workout_external_id: str | None
    workout_type: str | None
    metrics_snapshot: str
    content: str
    ai_model: str

    model_config = {"from_attributes": True}
