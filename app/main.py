"""FastAPI app.

    .venv/bin/uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.admin.routes import router as admin_router
from app.config import settings
from app.pipeline.orchestrator import Bot
from app.render.browser import pool
from app.whatsapp.webhook import router as webhook_router

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Warm the browser once at startup. Launching Chromium per render costs
    # 1-3s we don't need to spend on free-tier hosting.
    await pool.start()
    app.state.bot = Bot.build()

    if missing := settings.missing_credentials():
        log.warning("running with fakes — not provisioned: %s", "; ".join(missing))

    yield
    await pool.stop()


app = FastAPI(title="Malpura Pamphlet Bot", lifespan=lifespan)
app.include_router(webhook_router)
app.include_router(admin_router)


@app.get("/diagnostics")
async def diagnostics() -> dict[str, object]:
    """Does each credential actually WORK — not merely exist.

    `/health` only ever reported whether a key was present, which is why a
    WhatsApp token that had silently expired looked healthy right up until a
    real message failed with a 401. This makes one cheap authenticated call per
    service so a dead credential is visible before the reporter finds it.
    """
    import httpx

    checks: dict[str, object] = {}

    # ── WhatsApp: read back the phone number the token is scoped to ──
    if settings.wa_token and settings.wa_phone_number_id:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(
                    f"https://graph.facebook.com/{settings.wa_api_version}"
                    f"/{settings.wa_phone_number_id}",
                    params={"fields": "display_phone_number,verified_name"},
                    headers={"Authorization": f"Bearer {settings.wa_token}"},
                )
            if r.status_code == 200:
                checks["whatsapp"] = {"ok": True, **r.json()}
            elif r.status_code == 401:
                checks["whatsapp"] = {
                    "ok": False,
                    "error": "token rejected (401) — expired or revoked. "
                    "Temporary tokens from API Setup last 24h; use a System "
                    "User token that never expires.",
                }
            else:
                checks["whatsapp"] = {"ok": False, "error": r.text[:200]}
        except Exception as exc:  # noqa: BLE001 — diagnostics must never 500
            checks["whatsapp"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    else:
        checks["whatsapp"] = {"ok": False, "error": "not configured (using fake)"}

    # ── Gemini: listing models validates the key without spending tokens ──
    if settings.gemini_api_key:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    headers={"x-goog-api-key": settings.gemini_api_key},
                )
            checks["gemini"] = (
                {"ok": True, "model": settings.gemini_model}
                if r.status_code == 200
                else {"ok": False, "error": r.text[:200]}
            )
        except Exception as exc:  # noqa: BLE001
            checks["gemini"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    else:
        checks["gemini"] = {"ok": False, "error": "not configured (using fake)"}

    # ── OpenAI: the fallback. Reading one model costs nothing and proves the
    # key works from this server — which Gemini's did not, on 2026-12-03. ──
    if settings.openai_api_key:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(
                    f"https://api.openai.com/v1/models/{settings.openai_text_model}",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                )
            checks["openai"] = (
                {"ok": True, "model": settings.openai_text_model}
                if r.status_code == 200
                else {"ok": False, "error": r.text[:200]}
            )
        except Exception as exc:  # noqa: BLE001
            checks["openai"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    return {"ok": all(c.get("ok") for c in checks.values()), "checks": checks}


@app.get("/health")
async def health() -> dict[str, object]:
    return {
        "status": "ok",
        "fakes": {
            "whatsapp": settings.use_fake_whatsapp,
            "stt": settings.use_fake_stt,
            "llm": settings.use_fake_llm,
            "storage": settings.use_fake_storage,
        },
        # Empty means Channel-only: he forwards the image by hand.
        "auto_publish_to": settings.active_platforms,
        "missing_credentials": settings.missing_credentials(),
    }
