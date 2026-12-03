"""One Gemini call, falling back across models.

The free tier allows 20 requests a day per project, PER MODEL, and a voice story
spends two (transcribe + cleanup). So the daily quota is a routine event here,
and it is the same for every sender — the first person past the limit gets the
failure. The next model has its own quota, so moving on keeps the bot working.

Quota (429), overload (5xx, timeouts) and FAILED_PRECONDITION move to the next
model. The last one is Google refusing the request itself — "User location is not
supported" hit production on 2026-12-03, when Google stopped serving the Render
server's region — and only another provider can answer it. Anything else (bad
key, bad payload) raises at once: another model would fail the same way.
"""

from __future__ import annotations

import logging

import httpx

log = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TRY_NEXT_MODEL = {429, 500, 502, 503, 504}


def _refused_by_google(response: httpx.Response) -> bool:
    """A 400 that is about where the request came from, not what it asked."""
    if response.status_code != 400:
        return False
    try:
        return response.json().get("error", {}).get("status") == "FAILED_PRECONDITION"
    except ValueError:
        return False


class ModelUnavailable(RuntimeError):
    """Every model refused. The reporter's draft is intact; only the words are missing."""


def _client(timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout)


async def generate(api_key: str, models: list[str], payload: dict, timeout: float) -> dict:
    """POST `payload` to the first model that accepts it; returns the response JSON."""
    failures = []
    async with _client(timeout) as client:
        for model in models:
            try:
                response = await client.post(
                    GEMINI_URL.format(model=model),
                    headers={"x-goog-api-key": api_key},
                    json=payload,
                )
            except httpx.TransportError as exc:
                failures.append(f"{model}: {type(exc).__name__}")
                log.warning("gemini %s unreachable (%s), trying next", model, type(exc).__name__)
                continue
            if response.status_code in TRY_NEXT_MODEL or _refused_by_google(response):
                failures.append(f"{model}: {response.status_code}")
                log.warning("gemini %s returned %s: %s — trying next",
                            model, response.status_code, response.text[:160])
                continue
            response.raise_for_status()
            return response.json()
    raise ModelUnavailable("; ".join(failures))


async def first_available(backends: list, call):
    """`call(backend)` on each in order until one isn't out of quota or down."""
    failures = []
    for backend in backends:
        try:
            return await call(backend)
        except ModelUnavailable as exc:
            failures.append(str(exc))
    raise ModelUnavailable("; ".join(failures))
