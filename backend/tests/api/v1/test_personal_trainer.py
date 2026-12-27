"""Tests for the personal trainer endpoints. LM Studio is replaced by a mock."""

from collections.abc import Generator
from datetime import date, datetime, timedelta, timezone
from typing import Any
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from freezegun import freeze_time
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.integrations.lm_studio import ChatReply, LMStudioError
from app.models import ApiKey, TrainingPlan, User, WorkoutReview
from app.services.sdk_token_service import create_sdk_user_token
from tests.factories import PersonalRecordFactory, UserFactory

PLAN = {"goal": "endurance", "duration_weeks": 8, "sessions_per_week": 4}
REVIEW = {"workout_type": "running", "duration_seconds": 3600, "distance_meters": 10000}


@pytest.fixture
def chat() -> Generator[AsyncMock, None, None]:
    reply = ChatReply(text="## Week 1\nRun", model="test-model", truncated=False)
    with patch("app.services.personal_trainer_service.chat", AsyncMock(return_value=reply)) as mock:
        yield mock


def _url(user: User | Any, kind: str = "plans") -> str:
    return f"/api/v1/users/{getattr(user, 'id', user)}/trainer/{kind}"


def _add_plan(db: Session, user: User, age: timedelta = timedelta(0), goal: str = "endurance") -> TrainingPlan:
    plan = TrainingPlan(
        id=uuid4(),
        user_id=user.id,
        created_at=datetime.now(timezone.utc) - age,
        goal=goal,
        duration_weeks=4,
        sessions_per_week=3,
        content="Run",
        prompt_context="",
        ai_model="test-model",
    )
    db.add(plan)
    db.commit()
    return plan


class TestAuthorisation:
    """Same rule as the other /users/{user_id} routes: API keys and developers only."""

    @pytest.mark.parametrize("kind", ["plans", "reviews"])
    def test_requires_credentials(self, client: TestClient, user: User, chat: AsyncMock, kind: str) -> None:
        body = PLAN if kind == "plans" else REVIEW
        assert client.get(_url(user, kind)).status_code == 401
        assert client.get(f"{_url(user, kind)}/{uuid4()}").status_code == 401
        assert client.post(_url(user, kind), json=body).status_code == 401
        chat.assert_not_called()

    @pytest.mark.parametrize("kind", ["plans", "reviews"])
    def test_a_users_own_sdk_token_gives_no_access(self, client: TestClient, user: User, kind: str) -> None:
        token = create_sdk_user_token("app", str(user.id))
        headers = {"Authorization": f"Bearer {token}"}
        assert client.get(_url(user, kind), headers=headers).status_code == 401

    def test_a_plan_is_only_found_under_its_own_user(
        self,
        client: TestClient,
        db: Session,
        user: User,
        api_key_header: dict[str, str],
    ) -> None:
        plan = _add_plan(db, user)
        other = UserFactory()
        assert client.get(f"{_url(user)}/{plan.id}", headers=api_key_header).status_code == 200
        assert client.get(f"{_url(other)}/{plan.id}", headers=api_key_header).status_code == 404
        assert client.get(_url(other), headers=api_key_header).json() == {"items": [], "total": 0}

    def test_a_review_is_only_found_under_its_own_user(
        self,
        client: TestClient,
        user: User,
        chat: AsyncMock,
        api_key_header: dict[str, str],
    ) -> None:
        review_id = client.post(_url(user, "reviews"), json=REVIEW, headers=api_key_header).json()["id"]
        other = UserFactory()
        assert client.get(f"{_url(user, 'reviews')}/{review_id}", headers=api_key_header).status_code == 200
        assert client.get(f"{_url(other, 'reviews')}/{review_id}", headers=api_key_header).status_code == 404


class TestGeneratePlan:
    def test_saves_and_returns_the_plan(
        self,
        client: TestClient,
        user: User,
        chat: AsyncMock,
        auth_headers: dict[str, str],
    ) -> None:
        response = client.post(_url(user), json=PLAN | {"notes": "bad knee"}, headers=auth_headers)
        assert response.status_code == 201
        plan = response.json()
        assert plan["content"] == "## Week 1\nRun"
        assert plan["ai_model"] == "test-model"
        assert client.get(f"{_url(user)}/{plan['id']}", headers=auth_headers).json() == plan
        prompt = chat.call_args.args[1]
        assert "8-week" in prompt
        assert "4 sessions" in prompt
        assert "bad knee" in prompt

    @freeze_time("2026-06-15")
    @pytest.mark.parametrize(("birth_date", "age"), [(date(1986, 6, 15), 40), (date(1986, 6, 16), 39)])
    def test_age_changes_on_the_birthday(
        self,
        client: TestClient,
        user: User,
        chat: AsyncMock,
        api_key: ApiKey,
        birth_date: date,
        age: int,
    ) -> None:
        PersonalRecordFactory(user=user, birth_date=birth_date, gender="female")
        headers = {"X-Open-Wearables-API-Key": api_key.id}
        assert client.post(_url(user), json=PLAN, headers=headers).status_code == 201
        assert f"age {age}, gender female" in chat.call_args.args[1]

    def test_unknown_user_is_404_and_the_model_is_not_asked(
        self,
        client: TestClient,
        chat: AsyncMock,
        api_key_header: dict[str, str],
    ) -> None:
        assert client.post(_url(uuid4()), json=PLAN, headers=api_key_header).status_code == 404
        assert client.post(_url(uuid4(), "reviews"), json=REVIEW, headers=api_key_header).status_code == 404
        chat.assert_not_called()

    def test_a_cut_off_answer_says_so(
        self,
        client: TestClient,
        user: User,
        chat: AsyncMock,
        api_key_header: dict[str, str],
    ) -> None:
        chat.return_value = ChatReply(text="## Week 1", model="m" * 80, truncated=True)
        plan = client.post(_url(user), json=PLAN, headers=api_key_header).json()
        assert plan["content"].startswith("## Week 1\n")
        assert "cut off" in plan["content"]
        assert plan["ai_model"] == "m" * 50

    @pytest.mark.parametrize("kind", ["plans", "reviews"])
    def test_model_failure_is_502_and_nothing_is_saved(
        self,
        client: TestClient,
        db: Session,
        user: User,
        chat: AsyncMock,
        api_key_header: dict[str, str],
        kind: str,
    ) -> None:
        chat.side_effect = LMStudioError("The model returned no text.")
        body = PLAN if kind == "plans" else REVIEW
        response = client.post(_url(user, kind), json=body, headers=api_key_header)
        assert response.status_code == 502
        assert response.json()["detail"] == "The model returned no text."
        for model in (TrainingPlan, WorkoutReview):
            assert db.scalar(select(func.count()).select_from(model)) == 0

    @pytest.mark.parametrize(
        "change",
        [
            {"goal": ""},
            {"goal": "   "},
            {"goal": "g" * 51},
            {"duration_weeks": 0},
            {"duration_weeks": 53},
            {"sessions_per_week": 8},
            {"notes": "n" * 1001},
        ],
    )
    def test_invalid_input_never_reaches_the_model(
        self,
        client: TestClient,
        user: User,
        chat: AsyncMock,
        api_key_header: dict[str, str],
        change: dict[str, Any],
    ) -> None:
        assert client.post(_url(user), json=PLAN | change, headers=api_key_header).status_code == 400
        chat.assert_not_called()


class TestGenerateReview:
    def test_only_the_given_metrics_are_sent(
        self,
        client: TestClient,
        user: User,
        chat: AsyncMock,
        api_key_header: dict[str, str],
    ) -> None:
        response = client.post(_url(user, "reviews"), json=REVIEW, headers=api_key_header)
        assert response.status_code == 201
        prompt = chat.call_args.args[1]
        assert '"distance_meters": 10000' in prompt
        assert "heart_rate" not in prompt
        assert response.json()["metrics_snapshot"] in prompt

    @pytest.mark.parametrize(
        "body",
        [
            {},
            {"workout_type": "running"},
            {"notes": "felt good"},
            REVIEW | {"duration_seconds": -1},
            REVIEW | {"avg_heart_rate": -60},
            REVIEW | {"workout_type": "w" * 51},
            REVIEW | {"workout_external_id": "1" * 51},
        ],
    )
    def test_invalid_input_never_reaches_the_model(
        self,
        client: TestClient,
        user: User,
        chat: AsyncMock,
        api_key_header: dict[str, str],
        body: dict[str, Any],
    ) -> None:
        assert client.post(_url(user, "reviews"), json=body, headers=api_key_header).status_code == 400
        chat.assert_not_called()


    def test_the_message_for_a_review_without_metrics_is_readable(
        self,
        client: TestClient,
        user: User,
        api_key_header: dict[str, str],
    ) -> None:
        response = client.post(_url(user, "reviews"), json={"notes": "tired"}, headers=api_key_header)
        assert response.json()["detail"] == "Fill in at least one workout metric."


class TestList:
    def test_newest_first_and_total_counts_every_page(
        self,
        client: TestClient,
        db: Session,
        user: User,
        api_key_header: dict[str, str],
    ) -> None:
        for days in (2, 0, 1):
            _add_plan(db, user, age=timedelta(days=days), goal=f"goal {days}")
        _add_plan(db, UserFactory())

        page = client.get(_url(user), params={"limit": 2}, headers=api_key_header).json()
        assert [plan["goal"] for plan in page["items"]] == ["goal 0", "goal 1"]
        assert page["total"] == 3
        page = client.get(_url(user), params={"limit": 2, "offset": 2}, headers=api_key_header).json()
        assert [plan["goal"] for plan in page["items"]] == ["goal 2"]
        assert page["total"] == 3

    def test_reviews_total(
        self,
        client: TestClient,
        user: User,
        chat: AsyncMock,
        api_key_header: dict[str, str],
    ) -> None:
        for _ in range(2):
            client.post(_url(user, "reviews"), json=REVIEW, headers=api_key_header)
        page = client.get(_url(user, "reviews"), params={"limit": 1}, headers=api_key_header).json()
        assert len(page["items"]) == 1
        assert page["total"] == 2
