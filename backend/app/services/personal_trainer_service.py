"""Personal trainer service: generates training plans and workout reviews via LM Studio."""

import json
from datetime import datetime, timezone
from logging import getLogger
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.lm_studio import chat
from app.models.training_plan import TrainingPlan
from app.models.workout_review import WorkoutReview
from app.schemas.personal_trainer import (
    TrainerListResponse,
    TrainingPlanRequest,
    TrainingPlanResponse,
    WorkoutReviewRequest,
    WorkoutReviewResponse,
)

logger = getLogger(__name__)

# ── System prompts ─────────────────────────────────────────────────────────────

_PLAN_SYSTEM_PROMPT = """You are an expert personal trainer and sports scientist.
You create structured, evidence-based training plans that are clear, safe, and motivating.
Format your response with Markdown so it renders well in a web application.
Include weekly structure, session types, rest days, and brief coaching cues for each session."""

_REVIEW_SYSTEM_PROMPT = """You are an expert personal trainer and sports scientist.
You analyse workout data and provide constructive, data-driven feedback.
Be specific about what went well, what could be improved, and what the athlete should focus on next session.
Format your response using Markdown."""


def _build_plan_prompt(req: TrainingPlanRequest, personal_info: str) -> str:
    lines = [
        f"Create a {req.duration_weeks}-week training plan with {req.sessions_per_week} sessions per week.",
        f"Primary goal: {req.goal}.",
    ]
    if personal_info:
        lines.append(f"Athlete profile: {personal_info}")
    if req.notes:
        lines.append(f"Additional context: {req.notes}")
    return "\n".join(lines)


def _build_review_prompt(req: WorkoutReviewRequest) -> tuple[str, str]:
    """Return (prompt_for_ai, metrics_snapshot_str)."""
    metrics: dict = {}
    if req.workout_type:
        metrics["type"] = req.workout_type
    if req.duration_seconds is not None:
        metrics["duration_seconds"] = req.duration_seconds
    if req.distance_meters is not None:
        metrics["distance_meters"] = req.distance_meters
    if req.avg_heart_rate is not None:
        metrics["avg_heart_rate_bpm"] = req.avg_heart_rate
    if req.max_heart_rate is not None:
        metrics["max_heart_rate_bpm"] = req.max_heart_rate
    if req.energy_burned_kcal is not None:
        metrics["energy_burned_kcal"] = req.energy_burned_kcal
    if req.avg_speed_ms is not None:
        metrics["avg_speed_ms"] = req.avg_speed_ms
    if req.total_elevation_gain_m is not None:
        metrics["elevation_gain_m"] = req.total_elevation_gain_m
    if req.average_watts is not None:
        metrics["average_watts"] = req.average_watts

    snapshot = json.dumps(metrics, indent=2)

    lines = ["Review this completed workout and provide coaching feedback.", f"Workout data:\n{snapshot}"]
    if req.notes:
        lines.append(f"Athlete notes: {req.notes}")

    return "\n".join(lines), snapshot


class PersonalTrainerService:
    # ── Training Plans ─────────────────────────────────────────────────────────

    async def generate_training_plan(
        self,
        db: Session,
        user_id: UUID,
        req: TrainingPlanRequest,
    ) -> TrainingPlanResponse:
        """Generate and persist an AI training plan for the given user."""
        personal_info = self._get_personal_info(db, user_id)
        prompt = _build_plan_prompt(req, personal_info)
        content, model = await chat(_PLAN_SYSTEM_PROMPT, prompt)

        plan = TrainingPlan(
            id=uuid4(),
            user_id=user_id,
            created_at=datetime.now(tz=timezone.utc),
            goal=req.goal[:50],
            duration_weeks=req.duration_weeks,
            sessions_per_week=req.sessions_per_week,
            content=content,
            prompt_context=prompt,
            ai_model=model[:50],
        )
        db.add(plan)
        db.commit()
        db.refresh(plan)
        logger.info("Training plan created | user=%s plan=%s model=%s", user_id, plan.id, model)
        return TrainingPlanResponse.model_validate(plan)

    def list_training_plans(
        self,
        db: Session,
        user_id: UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> TrainerListResponse[TrainingPlanResponse]:
        stmt = (
            select(TrainingPlan)
            .where(TrainingPlan.user_id == user_id)
            .order_by(TrainingPlan.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        items = list(db.scalars(stmt))
        return TrainerListResponse(
            items=[TrainingPlanResponse.model_validate(p) for p in items],
            total=len(items),
        )

    def get_training_plan(self, db: Session, user_id: UUID, plan_id: UUID) -> TrainingPlanResponse | None:
        stmt = select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == user_id,
        )
        plan = db.scalars(stmt).first()
        if plan is None:
            return None
        return TrainingPlanResponse.model_validate(plan)

    # ── Workout Reviews ────────────────────────────────────────────────────────

    async def generate_workout_review(
        self,
        db: Session,
        user_id: UUID,
        req: WorkoutReviewRequest,
    ) -> WorkoutReviewResponse:
        """Generate and persist an AI workout review for the given user."""
        prompt, snapshot = _build_review_prompt(req)
        content, model = await chat(_REVIEW_SYSTEM_PROMPT, prompt)

        review = WorkoutReview(
            id=uuid4(),
            user_id=user_id,
            created_at=datetime.now(tz=timezone.utc),
            workout_external_id=req.workout_external_id,
            workout_type=req.workout_type,
            metrics_snapshot=snapshot,
            content=content,
            ai_model=model[:50],
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        logger.info("Workout review created | user=%s review=%s model=%s", user_id, review.id, model)
        return WorkoutReviewResponse.model_validate(review)

    def list_workout_reviews(
        self,
        db: Session,
        user_id: UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> TrainerListResponse[WorkoutReviewResponse]:
        stmt = (
            select(WorkoutReview)
            .where(WorkoutReview.user_id == user_id)
            .order_by(WorkoutReview.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        items = list(db.scalars(stmt))
        return TrainerListResponse(
            items=[WorkoutReviewResponse.model_validate(r) for r in items],
            total=len(items),
        )

    def get_workout_review(self, db: Session, user_id: UUID, review_id: UUID) -> WorkoutReviewResponse | None:
        stmt = select(WorkoutReview).where(
            WorkoutReview.id == review_id,
            WorkoutReview.user_id == user_id,
        )
        review = db.scalars(stmt).first()
        if review is None:
            return None
        return WorkoutReviewResponse.model_validate(review)

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _get_personal_info(self, db: Session, user_id: UUID) -> str:
        """Build a brief text summary of the user's personal record for AI context."""
        from app.models.personal_record import PersonalRecord

        stmt = select(PersonalRecord).where(PersonalRecord.user_id == user_id)
        record = db.scalars(stmt).first()
        if record is None:
            return ""
        parts: list[str] = []
        if record.birth_date:
            from datetime import date

            age = (date.today() - record.birth_date).days // 365
            parts.append(f"age {age}")
        if record.gender:
            parts.append(f"gender {record.gender}")
        return ", ".join(parts)


personal_trainer_service = PersonalTrainerService()
