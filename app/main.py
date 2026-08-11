"""FastAPI app.

    .venv/bin/uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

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


@app.get("/health")
async def health() -> dict[str, object]:
    return {
        "status": "ok",
        "fakes": {
            "whatsapp": settings.use_fake_whatsapp,
            "stt": settings.use_fake_stt,
            "llm": settings.use_fake_llm,
        },
        "missing_credentials": settings.missing_credentials(),
    }
