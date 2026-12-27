"""Schemas for the personal trainer feature (training plans + workout reviews)."""

from datetime import datetime
from typing import Annotated, Generic, Self, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

T = TypeVar("T")

# The columns these end up in hold 50 characters
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Metric = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Count = Annotated[int, Field(ge=0)]


class TrainerListResponse(BaseModel, Generic[T]):
    """Simple paginated list for personal trainer resources."""

    items: list[T]
    total: int = Field(description="Number of items on all pages together.")


# ── Training Plan Schemas ──────────────────────────────────────────────────────


class TrainingPlanRequest(BaseModel):
    """Input for generating a new AI training plan."""

    goal: Label = Field(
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

    workout_external_id: Label | None = Field(
        default=None,
        description="The provider-assigned workout / activity ID (optional).",
    )
    workout_type: Label | None = Field(
        default=None,
        description="Sport / type label (e.g. 'running', 'cycling').",
    )

    # Workout metrics to analyse - any subset, but at least one
    duration_seconds: Count | None = None
    distance_meters: Metric | None = None
    avg_heart_rate: Metric | None = None
    max_heart_rate: Count | None = None
    energy_burned_kcal: Metric | None = None
    avg_speed_ms: Metric | None = None
    total_elevation_gain_m: Metric | None = None
    average_watts: Metric | None = None

    # Optional extra context
    notes: str | None = Field(
        default=None,
        max_length=1000,
        description="Any extra context the user wants considered in the review.",
    )

    def metrics(self) -> dict[str, float]:
        """The metrics that were filled in, under the names the model sees."""
        values = {
            "duration_seconds": self.duration_seconds,
            "distance_meters": self.distance_meters,
            "avg_heart_rate_bpm": self.avg_heart_rate,
            "max_heart_rate_bpm": self.max_heart_rate,
            "energy_burned_kcal": self.energy_burned_kcal,
            "avg_speed_ms": self.avg_speed_ms,
            "elevation_gain_m": self.total_elevation_gain_m,
            "average_watts": self.average_watts,
        }
        return {name: value for name, value in values.items() if value is not None}

    @model_validator(mode="after")
    def _needs_a_metric(self) -> Self:
        if not self.metrics():
            raise PydanticCustomError("no_metrics", "Fill in at least one workout metric.")
        return self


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
