"""Thin async client for LM Studio's OpenAI-compatible local API."""

import re
from dataclasses import dataclass
from logging import getLogger
from typing import Any

import httpx

from app.config import settings

logger = getLogger(__name__)

_CHAT_ENDPOINT = "/chat/completions"
_MODELS_ENDPOINT = "/models"

# Reasoning models put their thoughts in the answer. The block is not closed when the
# model ran out of tokens while thinking.
_REASONING = re.compile(r"<think>.*?(?:</think>|\Z)", re.DOTALL)


class LMStudioError(Exception):
    """LM Studio gave no usable answer. The message is safe to show to API clients."""


@dataclass(frozen=True)
class ChatReply:
    text: str
    model: str
    # The model hit LM_STUDIO_MAX_TOKENS before it was done
    truncated: bool


async def _request(client: httpx.AsyncClient, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
    try:
        response = await client.request(method, path, **kwargs)
        response.raise_for_status()
        body = response.json()
    except httpx.TimeoutException as exc:
        raise LMStudioError("LM Studio did not answer in time.") from exc
    except httpx.HTTPStatusError as exc:
        logger.warning("LM Studio error | status=%s body=%s", exc.response.status_code, exc.response.text[:500])
        raise LMStudioError(f"LM Studio answered with status {exc.response.status_code}.") from exc
    except httpx.HTTPError as exc:
        raise LMStudioError("Could not reach LM Studio. Is its local server running?") from exc
    except ValueError as exc:
        raise LMStudioError("LM Studio sent an answer that is not JSON.") from exc

    # LM Studio reports some errors with status 200
    if not isinstance(body, dict) or body.get("error"):
        logger.warning("LM Studio error | body=%s", str(body)[:500])
        raise LMStudioError("LM Studio reported an error. See the backend log.")
    return body


async def _get_model(client: httpx.AsyncClient) -> str:
    """Return the configured model name, or auto-detect the first one that can chat."""
    if settings.lm_studio_model:
        return settings.lm_studio_model

    body = await _request(client, "GET", _MODELS_ENDPOINT, timeout=5)
    names = [model["id"] for model in body.get("data") or [] if isinstance(model, dict) and model.get("id")]
    # Embedding models are in the same list but cannot answer
    chat_models = [name for name in names if "embed" not in name.lower()]
    if not chat_models:
        raise LMStudioError("LM Studio has no model that can chat. Load one first.")
    return chat_models[0]


def _read_reply(body: dict[str, Any], requested_model: str) -> ChatReply:
    try:
        choice = body["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LMStudioError("LM Studio sent an answer without a message.") from exc

    truncated = choice.get("finish_reason") == "length"
    # PostgreSQL cannot store null characters
    text = _REASONING.sub("", content or "").replace("\x00", "").strip()
    if not text:
        if truncated:
            raise LMStudioError("The model used all its tokens before it answered. Raise LM_STUDIO_MAX_TOKENS.")
        raise LMStudioError("The model returned no text.")
    return ChatReply(text=text, model=body.get("model") or requested_model, truncated=truncated)


async def chat(system_prompt: str, user_message: str) -> ChatReply:
    """Send a chat request to LM Studio. Raises LMStudioError when there is no usable answer."""
    base_url = settings.lm_studio_base_url.rstrip("/")

    async with httpx.AsyncClient(base_url=base_url) as client:
        model = await _get_model(client)
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "max_tokens": settings.lm_studio_max_tokens,
            "temperature": 0.7,
        }
        logger.debug("LM Studio request | model=%s", model)
        body = await _request(client, "POST", _CHAT_ENDPOINT, json=payload, timeout=settings.lm_studio_timeout_seconds)
        logger.debug("LM Studio response received | tokens=%s", body.get("usage"))
        return _read_reply(body, model)
