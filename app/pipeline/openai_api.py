"""OpenAI calls, used as the first fallback when Gemini's free quota runs out.

Any failure here raises ModelUnavailable, including a bad key or spent credits:
a fallback that fails must hand on to the next one, not take the story down.
"""

from __future__ import annotations

import logging

import httpx

from app.pipeline.gemini import ModelUnavailable

log = logging.getLogger(__name__)

BASE = "https://api.openai.com/v1"

# OpenAI infers the audio format from the filename, not the content type.
EXTENSIONS = {
    "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/mpeg": "mp3",
    "audio/wav": "wav", "audio/webm": "webm", "audio/flac": "flac",
}


def _client(timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout)


async def post(path: str, api_key: str, timeout: float, **kwargs) -> dict:
    try:
        async with _client(timeout) as client:
            response = await client.post(
                f"{BASE}{path}", headers={"Authorization": f"Bearer {api_key}"}, **kwargs
            )
    except httpx.TransportError as exc:
        log.warning("openai %s unreachable (%s)", path, type(exc).__name__)
        raise ModelUnavailable(f"openai: {type(exc).__name__}") from exc
    if response.is_error:
        log.warning("openai %s returned %s: %s", path, response.status_code, response.text[:300])
        raise ModelUnavailable(f"openai: {response.status_code}")
    return response.json()


async def transcribe(api_key: str, model: str, audio: bytes, mime_type: str) -> str:
    extension = EXTENSIONS.get(mime_type.split(";")[0].strip(), "ogg")
    data = await post(
        "/audio/transcriptions",
        api_key,
        timeout=120,
        files={"file": (f"note.{extension}", audio, mime_type)},
        data={"model": model, "language": "hi"},
    )
    return data["text"].strip()


async def complete_json(api_key: str, model: str, system: str, user: str, schema: dict) -> str:
    data = await post(
        "/chat/completions",
        api_key,
        timeout=60,
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "news", "strict": True, "schema": schema},
            },
        },
    )
    return data["choices"][0]["message"]["content"]
