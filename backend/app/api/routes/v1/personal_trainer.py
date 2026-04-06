"""Personal trainer API routes: training plans and workout reviews via LM Studio."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.database import DbSession
from app.schemas.personal_trainer import (
    TrainerListResponse,
    TrainingPlanRequest,
    TrainingPlanResponse,
    WorkoutReviewRequest,
    WorkoutReviewResponse,
)
from app.services import ApiKeyDep
from app.services.personal_trainer_service import personal_trainer_service

router = APIRouter()


# ── Training Plans ─────────────────────────────────────────────────────────────


@router.post(
    "/users/{user_id}/trainer/plans",
    response_model=TrainingPlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate an AI training plan",
    description=(
        "Calls LM Studio to create a personalized training plan for the user "
        "based on their goal, schedule preference, and optional notes."
    ),
)
async def generate_training_plan(
    user_id: UUID,
    body: TrainingPlanRequest,
    db: DbSession,
    _api_key: ApiKeyDep,
) -> TrainingPlanResponse:
    try:
        return await personal_trainer_service.generate_training_plan(db, user_id, body)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"LM Studio error: {exc}",
        ) from exc


@router.get(
    "/users/{user_id}/trainer/plans",
    response_model=TrainerListResponse[TrainingPlanResponse],
    summary="List training plans for a user",
)
def list_training_plans(
    user_id: UUID,
    db: DbSession,
    _api_key: ApiKeyDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TrainerListResponse[TrainingPlanResponse]:
    return personal_trainer_service.list_training_plans(db, user_id, limit, offset)


@router.get(
    "/users/{user_id}/trainer/plans/{plan_id}",
    response_model=TrainingPlanResponse,
    summary="Get a specific training plan",
)
def get_training_plan(
    user_id: UUID,
    plan_id: UUID,
    db: DbSession,
    _api_key: ApiKeyDep,
) -> TrainingPlanResponse:
    plan = personal_trainer_service.get_training_plan(db, user_id, plan_id)
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training plan not found")
    return plan


# ── Workout Reviews ────────────────────────────────────────────────────────────


@router.post(
    "/users/{user_id}/trainer/reviews",
    response_model=WorkoutReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate an AI workout review",
    description=(
        "Calls LM Studio to analyse the supplied workout metrics and provide "
        "coaching feedback for the user."
    ),
)
async def generate_workout_review(
    user_id: UUID,
    body: WorkoutReviewRequest,
    db: DbSession,
    _api_key: ApiKeyDep,
) -> WorkoutReviewResponse:
    try:
        return await personal_trainer_service.generate_workout_review(db, user_id, body)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"LM Studio error: {exc}",
        ) from exc


@router.get(
    "/users/{user_id}/trainer/reviews",
    response_model=TrainerListResponse[WorkoutReviewResponse],
    summary="List workout reviews for a user",
)
def list_workout_reviews(
    user_id: UUID,
    db: DbSession,
    _api_key: ApiKeyDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TrainerListResponse[WorkoutReviewResponse]:
    return personal_trainer_service.list_workout_reviews(db, user_id, limit, offset)


@router.get(
    "/users/{user_id}/trainer/reviews/{review_id}",
    response_model=WorkoutReviewResponse,
    summary="Get a specific workout review",
)
def get_workout_review(
    user_id: UUID,
    review_id: UUID,
    db: DbSession,
    _api_key: ApiKeyDep,
) -> WorkoutReviewResponse:
    review = personal_trainer_service.get_workout_review(db, user_id, review_id)
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workout review not found")
    return review
