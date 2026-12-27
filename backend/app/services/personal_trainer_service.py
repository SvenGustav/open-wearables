"""Personal trainer service: generates training plans and workout reviews via LM Studio."""

import json
from datetime import date, datetime, timezone
from logging import getLogger
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.integrations.lm_studio import ChatReply, chat
from app.models import PersonalRecord, TrainingPlan, WorkoutReview
from app.schemas.personal_trainer import (
    TrainerListResponse,
    TrainingPlanRequest,
    TrainingPlanResponse,
    WorkoutReviewRequest,
    WorkoutReviewResponse,
)
from app.services.user_service import user_service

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

_CUT_OFF_NOTE = "\n\n*The answer was cut off here because the model reached its length limit.*"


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
    metrics: dict[str, str | float] = {"type": req.workout_type} if req.workout_type else {}
    snapshot = json.dumps(metrics | req.metrics(), indent=2, ensure_ascii=False)

    lines = ["Review this completed workout and provide coaching feedback.", f"Workout data:\n{snapshot}"]
    if req.notes:
        lines.append(f"Athlete notes: {req.notes}")

    return "\n".join(lines), snapshot


def _content(reply: ChatReply) -> str:
    return reply.text + _CUT_OFF_NOTE if reply.truncated else reply.text


def _age(birth_date: date, today: date) -> int:
    had_birthday = (today.month, today.day) >= (birth_date.month, birth_date.day)
    return today.year - birth_date.year - (not had_birthday)


class PersonalTrainerService:
    # ── Training Plans ─────────────────────────────────────────────────────────

    async def generate_training_plan(
        self,
        db: Session,
        user_id: UUID,
        req: TrainingPlanRequest,
    ) -> TrainingPlanResponse:
        """Generate and persist an AI training plan for the given user."""
        user_service.get(db, user_id, raise_404=True)
        prompt = _build_plan_prompt(req, self._get_personal_info(db, user_id))
        db.commit()  # give the connection back: the model may need minutes
        reply = await chat(_PLAN_SYSTEM_PROMPT, prompt)

        plan = TrainingPlan(
            id=uuid4(),
            user_id=user_id,
            created_at=datetime.now(tz=timezone.utc),
            goal=req.goal,
            duration_weeks=req.duration_weeks,
            sessions_per_week=req.sessions_per_week,
            content=_content(reply),
            prompt_context=prompt,
            ai_model=reply.model[:50],
        )
        db.add(plan)
        db.commit()
        db.refresh(plan)
        logger.info("Training plan created | user=%s plan=%s model=%s", user_id, plan.id, reply.model)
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
            .order_by(TrainingPlan.created_at.desc(), TrainingPlan.id)
            .offset(offset)
            .limit(limit)
        )
        total = select(func.count()).select_from(TrainingPlan).where(TrainingPlan.user_id == user_id)
        return TrainerListResponse(
            items=[TrainingPlanResponse.model_validate(p) for p in db.scalars(stmt)],
            total=db.scalar(total) or 0,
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
        user_service.get(db, user_id, raise_404=True)
        db.commit()  # give the connection back: the model may need minutes
        prompt, snapshot = _build_review_prompt(req)
        reply = await chat(_REVIEW_SYSTEM_PROMPT, prompt)

        review = WorkoutReview(
            id=uuid4(),
            user_id=user_id,
            created_at=datetime.now(tz=timezone.utc),
            workout_external_id=req.workout_external_id,
            workout_type=req.workout_type,
            metrics_snapshot=snapshot,
            content=_content(reply),
            ai_model=reply.model[:50],
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        logger.info("Workout review created | user=%s review=%s model=%s", user_id, review.id, reply.model)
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
            .order_by(WorkoutReview.created_at.desc(), WorkoutReview.id)
            .offset(offset)
            .limit(limit)
        )
        total = select(func.count()).select_from(WorkoutReview).where(WorkoutReview.user_id == user_id)
        return TrainerListResponse(
            items=[WorkoutReviewResponse.model_validate(r) for r in db.scalars(stmt)],
            total=db.scalar(total) or 0,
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
        stmt = select(PersonalRecord).where(PersonalRecord.user_id == user_id)
        record = db.scalars(stmt).first()
        if record is None:
            return ""
        parts: list[str] = []
        if record.birth_date:
            parts.append(f"age {_age(record.birth_date, date.today())}")
        if record.gender:
            parts.append(f"gender {record.gender}")
        return ", ".join(parts)


personal_trainer_service = PersonalTrainerService()
