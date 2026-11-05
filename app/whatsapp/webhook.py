"""WhatsApp webhook routes."""

from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request, Response

from app.config import settings
from app.pipeline.gemini import ModelUnavailable
from app.pipeline.orchestrator import NEWS_UNAVAILABLE
from app.whatsapp.client import verify_signature
from app.whatsapp.dedupe import seen_messages
from app.whatsapp.types import parse_webhook

log = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook", tags=["whatsapp"])


@router.get("")
async def verify(request: Request) -> Response:
    """Meta's one-time subscription handshake: echo hub.challenge back."""
    params = request.query_params
    if (
        params.get("hub.mode") == "subscribe"
        and params.get("hub.verify_token") == settings.wa_verify_token
    ):
        return Response(content=params.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(status_code=403, detail="verification failed")


@router.post("")
async def receive(
    request: Request,
    background: BackgroundTasks,
    x_hub_signature_256: str | None = Header(default=None),
) -> dict[str, str]:
    body = await request.body()

    if not verify_signature(body, x_hub_signature_256, settings.wa_app_secret):
        raise HTTPException(status_code=401, detail="bad signature")

    messages = parse_webhook(await request.json())

    # Ack immediately and work in the background — Meta retries on slow replies,
    # and a retry would re-process the same voice note.
    bot = request.app.state.bot
    for msg in messages:
        # Meta redelivers on slow replies; the same voice note must not become
        # two pamphlets.
        if not seen_messages.check_and_add(msg.message_id):
            log.info("duplicate %s from %s — ignored", msg.message_id, msg.sender)
            continue
        log.info("inbound %s from %s", msg.kind, msg.sender)
        background.add_task(_safely_handle, bot, msg)

    return {"status": "ok"}


async def _safely_handle(bot, msg) -> None:
    try:
        await bot.handle(msg)
    except ModelUnavailable as exc:
        log.error("no Gemini model available for %s: %s", msg.sender, exc)
        try:
            await bot.wa.send_text(msg.sender, NEWS_UNAVAILABLE)
        except Exception:
            log.exception("could not notify %s of failure", msg.sender)
    except Exception:
        log.exception("failed handling %s from %s", msg.message_id, msg.sender)
        try:
            await bot.wa.send_text(
                msg.sender, "⚠️ कुछ गड़बड़ हो गई। कृपया दोबारा भेजें।"
            )
        except Exception:
            log.exception("could not notify %s of failure", msg.sender)
