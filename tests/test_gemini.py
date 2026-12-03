"""Fallback across Gemini models. The free tier's 20-a-day limit is per model, and
hitting it took the bot down for whoever sent the next message (2026-11-05)."""

from __future__ import annotations

import json

import httpx
import pytest

from app.pipeline import gemini, openai_api
from app.pipeline.gemini import ModelUnavailable, generate
from app.pipeline.glossary import Glossary
from app.pipeline.llm import GeminiCleaner
from app.pipeline.stt import FallbackTranscriber

MODELS = ["primary", "fallback"]
OK = {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}


def route(monkeypatch, statuses: dict[str, int | Exception]) -> list[str]:
    """Answer each model with its status; returns the models called, in order."""
    called: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = request.url.path.rsplit("/", 1)[1].split(":")[0]
        called.append(model)
        outcome = statuses[model]
        if isinstance(outcome, Exception):
            raise outcome
        return httpx.Response(outcome, json=OK)

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        gemini, "_client", lambda timeout: httpx.AsyncClient(timeout=timeout, transport=transport)
    )
    return called


async def test_primary_is_used_when_it_works(monkeypatch):
    called = route(monkeypatch, {"primary": 200, "fallback": 200})
    assert await generate("k", MODELS, {}, 5) == OK
    assert called == ["primary"]


@pytest.mark.parametrize(
    "failure", [429, 500, 503, httpx.ReadTimeout("slow"), httpx.ConnectError("down")]
)
async def test_quota_and_overload_move_to_the_next_model(monkeypatch, failure):
    called = route(monkeypatch, {"primary": failure, "fallback": 200})
    assert await generate("k", MODELS, {}, 5) == OK
    assert called == MODELS


async def test_every_model_refusing_raises_unavailable(monkeypatch):
    route(monkeypatch, {"primary": 429, "fallback": 503})
    with pytest.raises(ModelUnavailable, match="primary: 429; fallback: 503"):
        await generate("k", MODELS, {}, 5)


@pytest.mark.parametrize("status", [400, 401, 403])
async def test_a_bad_request_does_not_burn_the_fallback(monkeypatch, status):
    called = route(monkeypatch, {"primary": status, "fallback": 200})
    with pytest.raises(httpx.HTTPStatusError):
        await generate("k", MODELS, {}, 5)
    assert called == ["primary"]


async def test_cleaner_survives_the_primary_running_out(monkeypatch):
    news = {"headline": "शीर्षक", "body": "खबर", "category": "general"}
    text = {"candidates": [{"content": {"parts": [{"text": json.dumps(news)}]}}]}

    def handler(request: httpx.Request) -> httpx.Response:
        if "primary" in request.url.path:
            return httpx.Response(429, json={})
        return httpx.Response(200, json=text)

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        gemini, "_client", lambda timeout: httpx.AsyncClient(timeout=timeout, transport=transport)
    )
    result = await GeminiCleaner("k", MODELS, Glossary()).clean("मसौदा")
    assert result.headline == "शीर्षक"


class Stub:
    def __init__(self, result=None) -> None:
        self.result = result
        self.calls = 0

    async def transcribe(self, audio: bytes, mime_type: str = "audio/ogg") -> str:
        self.calls += 1
        if self.result is None:
            raise ModelUnavailable("stub: 429")
        return self.result


async def test_chain_stops_at_the_first_model_that_answers():
    down, openai, lite = Stub(), Stub("खबर"), Stub("नहीं")
    assert await FallbackTranscriber([down, openai, lite]).transcribe(b"") == "खबर"
    assert (down.calls, openai.calls, lite.calls) == (1, 1, 0)


async def test_chain_reports_when_everything_is_down():
    with pytest.raises(ModelUnavailable, match="stub: 429; stub: 429"):
        await FallbackTranscriber([Stub(), Stub()]).transcribe(b"")


@pytest.mark.parametrize("status", [401, 429, 500])
async def test_a_failing_openai_hands_on_instead_of_raising_http_errors(monkeypatch, status):
    transport = httpx.MockTransport(lambda r: httpx.Response(status, json={}))
    monkeypatch.setattr(
        openai_api, "_client", lambda timeout: httpx.AsyncClient(timeout=timeout, transport=transport)
    )
    with pytest.raises(ModelUnavailable, match=f"openai: {status}"):
        await openai_api.transcribe("k", "m", b"audio", "audio/ogg")


async def test_openai_is_told_the_format_by_filename(monkeypatch):
    bodies: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(request.content)
        return httpx.Response(200, json={"text": " नमस्ते "})

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        openai_api, "_client", lambda timeout: httpx.AsyncClient(timeout=timeout, transport=transport)
    )
    text = await openai_api.transcribe("k", "m", b"a", "audio/ogg; codecs=opus")
    assert text == "नमस्ते"
    assert b'filename="note.ogg"' in bodies[0]


async def test_google_refusing_the_location_hands_on_to_the_next_model(monkeypatch):
    """Production, 2026-12-03: every Gemini call from Render got this 400, and
    because a 400 raised at once, the OpenAI fallback was never tried."""
    refused = {"error": {"code": 400, "status": "FAILED_PRECONDITION",
                         "message": "User location is not supported for the API use."}}

    def handler(request: httpx.Request) -> httpx.Response:
        if "primary" in request.url.path:
            return httpx.Response(400, json=refused)
        return httpx.Response(200, json=OK)

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        gemini, "_client", lambda timeout: httpx.AsyncClient(timeout=timeout, transport=transport)
    )
    assert await generate("k", MODELS, {}, 5) == OK


async def test_an_ordinary_bad_request_still_raises(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"status": "INVALID_ARGUMENT"}})

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        gemini, "_client", lambda timeout: httpx.AsyncClient(timeout=timeout, transport=transport)
    )
    with pytest.raises(httpx.HTTPStatusError):
        await generate("k", MODELS, {}, 5)
