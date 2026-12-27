"""Tests for the LM Studio client, against a fake HTTP server."""

import json
from collections.abc import Callable
from functools import partial
from typing import Any

import pytest
from httpx import AsyncClient, ConnectError, MockTransport, ReadTimeout, Request, Response

from app.config import settings
from app.integrations import lm_studio
from app.integrations.lm_studio import LMStudioError

Handler = Callable[[Request], Response]


def _completion(content: str | None, finish_reason: str = "stop", **extra: Any) -> dict[str, Any]:
    message = {"role": "assistant", "content": content}
    return {"model": "test-model", "choices": [{"message": message, "finish_reason": finish_reason}], **extra}


@pytest.fixture
def lm_studio_answers(monkeypatch: pytest.MonkeyPatch, mock_external_apis: dict) -> Callable[[Handler], None]:
    """Let the given handler play LM Studio. No request leaves the process."""
    monkeypatch.setattr(settings, "lm_studio_model", "test-model")

    def install(handler: Handler) -> None:
        monkeypatch.setattr("httpx.AsyncClient", partial(AsyncClient, transport=MockTransport(handler)))

    return install


class TestChat:
    async def test_returns_text_and_model(self, lm_studio_answers: Callable[[Handler], None]) -> None:
        sent: list[Request] = []

        def handler(request: Request) -> Response:
            sent.append(request)
            return Response(200, json=_completion("  Run easy.  "))

        lm_studio_answers(handler)
        reply = await lm_studio.chat("system", "user")

        assert (reply.text, reply.model, reply.truncated) == ("Run easy.", "test-model", False)
        assert str(sent[0].url) == f"{settings.lm_studio_base_url}/chat/completions"
        assert [m["role"] for m in json.loads(sent[0].content)["messages"]] == ["system", "user"]

    async def test_reasoning_and_null_characters_are_removed(
        self,
        lm_studio_answers: Callable[[Handler], None],
    ) -> None:
        text = "<think>\nThe athlete is 40.\n</think>\n\n## Week 1\x00\nRun"
        lm_studio_answers(lambda _: Response(200, json=_completion(text)))
        assert (await lm_studio.chat("s", "u")).text == "## Week 1\nRun"

    async def test_answer_cut_off_at_the_token_limit_is_marked(
        self,
        lm_studio_answers: Callable[[Handler], None],
    ) -> None:
        lm_studio_answers(lambda _: Response(200, json=_completion("## Week 1", finish_reason="length")))
        assert (await lm_studio.chat("s", "u")).truncated is True

    async def test_missing_model_name_falls_back_to_the_requested_one(
        self,
        lm_studio_answers: Callable[[Handler], None],
    ) -> None:
        lm_studio_answers(lambda _: Response(200, json=_completion("Run") | {"model": None}))
        assert (await lm_studio.chat("s", "u")).model == "test-model"

    @pytest.mark.parametrize(
        "body",
        [
            {"error": "Model crashed: /home/someone/models/secret.gguf"},
            {"choices": []},
            {"choices": [{"message": {}}]},
            _completion(None),
            _completion("   "),
            _completion("<think>only thoughts</think>"),
            _completion("<think>never finished", finish_reason="length"),
            ["not", "an", "object"],
        ],
    )
    async def test_unusable_answers_raise(self, lm_studio_answers: Callable[[Handler], None], body: Any) -> None:
        lm_studio_answers(lambda _: Response(200, json=body))
        with pytest.raises(LMStudioError) as error:
            await lm_studio.chat("s", "u")
        assert "secret.gguf" not in str(error.value)

    @pytest.mark.parametrize("response", [Response(500, text="boom"), Response(200, text="<html>")])
    async def test_http_errors_and_invalid_json_raise(
        self,
        lm_studio_answers: Callable[[Handler], None],
        response: Response,
    ) -> None:
        lm_studio_answers(lambda _: response)
        with pytest.raises(LMStudioError):
            await lm_studio.chat("s", "u")

    @pytest.mark.parametrize(
        ("exception", "message"),
        [(ConnectError("refused"), "Could not reach"), (ReadTimeout("slow"), "in time")],
    )
    async def test_connection_problems_raise(
        self,
        lm_studio_answers: Callable[[Handler], None],
        exception: Exception,
        message: str,
    ) -> None:
        def handler(_: Request) -> Response:
            raise exception

        lm_studio_answers(handler)
        with pytest.raises(LMStudioError, match=message):
            await lm_studio.chat("s", "u")


class TestModelDetection:
    @pytest.fixture(autouse=True)
    def _no_configured_model(self, monkeypatch: pytest.MonkeyPatch, lm_studio_answers: None) -> None:
        monkeypatch.setattr(settings, "lm_studio_model", "")

    async def test_embedding_models_are_skipped(self, lm_studio_answers: Callable[[Handler], None]) -> None:
        models = {"data": [{"id": "text-embedding-nomic-embed-text-v1.5"}, {"id": "qwen3-8b"}]}
        asked: list[str] = []

        def handler(request: Request) -> Response:
            if request.url.path.endswith("/models"):
                return Response(200, json=models)
            asked.append(json.loads(request.content)["model"])
            return Response(200, json=_completion("Run"))

        lm_studio_answers(handler)
        await lm_studio.chat("s", "u")
        assert asked == ["qwen3-8b"]

    @pytest.mark.parametrize("models", [{"data": []}, {}, {"data": [{"id": "text-embedding-x"}]}])
    async def test_no_usable_model_raises(self, lm_studio_answers: Callable[[Handler], None], models: dict) -> None:
        lm_studio_answers(lambda _: Response(200, json=models))
        with pytest.raises(LMStudioError, match="no model"):
            await lm_studio.chat("s", "u")
