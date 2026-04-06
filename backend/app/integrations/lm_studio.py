"""Thin async client for LM Studio's OpenAI-compatible local API."""

from logging import getLogger

import httpx

from app.config import settings

logger = getLogger(__name__)

_CHAT_ENDPOINT = "/chat/completions"
_MODELS_ENDPOINT = "/models"


async def _get_model(client: httpx.AsyncClient) -> str:
    """Return the configured model name, or auto-detect the first available one."""
    if settings.lm_studio_model:
        return settings.lm_studio_model

    resp = await client.get(_MODELS_ENDPOINT, timeout=5)
    resp.raise_for_status()
    data = resp.json().get("data", [])
    if not data:
        raise RuntimeError("LM Studio reported no loaded models. Please load a model first.")
    return data[0]["id"]


async def chat(system_prompt: str, user_message: str) -> tuple[str, str]:
    """Send a chat request to LM Studio and return (reply_text, model_id)."""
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
        resp = await client.post(_CHAT_ENDPOINT, json=payload, timeout=300)
        resp.raise_for_status()
        result = resp.json()
        reply = result["choices"][0]["message"]["content"]
        used_model: str = result.get("model", model)
        logger.debug("LM Studio response received | tokens=%s", result.get("usage"))
        return reply, used_model
