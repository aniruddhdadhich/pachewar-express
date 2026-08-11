"""Bot loop, webhook parsing and ingest tests. No network, no credentials."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from app.pipeline.glossary import Glossary, Term, TermType
from app.pipeline.llm import CleanedNews, FakeCleaner
from app.pipeline.orchestrator import BTN_APPROVE, BTN_CANCEL, BTN_EDIT, Bot
from app.pipeline.session import DraftState, InMemorySessionStore
from app.pipeline.stt import FakeTranscriber
from app.render.browser import pool
from app.render.samples import REF, SAMPLE_ADVERTISER, SAMPLE_REPORTER
from app.store.media import normalise_photo
from app.whatsapp.client import FakeWhatsAppClient, verify_signature
from app.whatsapp.types import MessageKind, parse_webhook

SENDER = "919999900000"


@pytest.fixture(autouse=True)
async def browser():
    await pool.start()
    yield
    await pool.stop()


@pytest.fixture
def client() -> FakeWhatsAppClient:
    media = {f"photo_{i}": (REF / f"photo_{i}.jpg").read_bytes() for i in (1, 2, 3)}
    media["voice"] = b"\x00" * 256
    return FakeWhatsAppClient(media=media)


@pytest.fixture
def bot(client: FakeWhatsAppClient) -> Bot:
    return Bot(
        wa=client,
        transcriber=FakeTranscriber(),
        cleaner=FakeCleaner(Glossary()),
        sessions=InMemorySessionStore(),
        glossary=Glossary(),
        reporter=SAMPLE_REPORTER,
        advertiser=SAMPLE_ADVERTISER,
    )


def inbound(kind: MessageKind, **kw):
    from app.whatsapp.types import InboundMessage

    return InboundMessage(kw.pop("mid", "m1"), SENDER, kind, **kw)


async def send_photos(bot: Bot, n: int) -> None:
    for i in range(1, n + 1):
        await bot.handle(inbound(MessageKind.IMAGE, mid=f"p{i}", media_id=f"photo_{i}"))


# ── the loop ─────────────────────────────────────────────────────────────────


async def test_photos_then_voice_produces_a_pamphlet(bot: Bot, client: FakeWhatsAppClient):
    await send_photos(bot, 3)
    await bot.handle(inbound(MessageKind.AUDIO, mid="v", media_id="voice"))

    kinds = [s.kind for s in client.sent]
    assert kinds == ["text", "text", "text", "image", "buttons"]

    image = next(s for s in client.sent if s.kind == "image")
    assert Image.open(io.BytesIO(image.image)).size == (2160, 3840)

    draft = bot.sessions.get(SENDER)
    assert draft.state is DraftState.AWAITING_APPROVAL
    assert draft.news.location_tag == "पचेवर"


async def test_voice_without_photos_asks_for_photos(bot: Bot, client: FakeWhatsAppClient):
    await bot.handle(inbound(MessageKind.AUDIO, media_id="voice"))
    assert "फोटो" in client.sent[-1].body
    assert bot.sessions.get(SENDER).state is DraftState.IDLE


async def test_fifth_photo_is_refused(bot: Bot, client: FakeWhatsAppClient):
    await send_photos(bot, 3)
    for i in (1, 2):  # 4th and 5th
        await bot.handle(inbound(MessageKind.IMAGE, mid=f"x{i}", media_id=f"photo_{i}"))

    assert len(bot.sessions.get(SENDER).photos) == 4
    assert "⚠️" in client.sent[-1].body


async def test_typed_story_bypasses_stt(bot: Bot, client: FakeWhatsAppClient):
    """Gboard is the fallback path — short typed input still renders."""
    await send_photos(bot, 1)
    await bot.handle(inbound(MessageKind.TEXT, mid="t", text="गाँव में कार्यक्रम हुआ"))

    assert any(s.kind == "image" for s in client.sent)
    assert bot.sessions.get(SENDER).state is DraftState.AWAITING_APPROVAL


async def test_edit_then_correction_rerenders(bot: Bot, client: FakeWhatsAppClient):
    await send_photos(bot, 2)
    await bot.handle(inbound(MessageKind.AUDIO, mid="v", media_id="voice"))
    await bot.handle(inbound(MessageKind.BUTTON, mid="b", button_id=BTN_EDIT))
    assert bot.sessions.get(SENDER).state is DraftState.AWAITING_CORRECTION

    await bot.handle(inbound(MessageKind.TEXT, mid="c", text="दस हजार पौधे"))

    draft = bot.sessions.get(SENDER)
    assert draft.state is DraftState.AWAITING_APPROVAL
    assert "सुधार:" in draft.transcript
    assert len([s for s in client.sent if s.kind == "image"]) == 2


async def test_approve_sends_final_image_and_clears_session(bot: Bot, client: FakeWhatsAppClient):
    await send_photos(bot, 1)
    await bot.handle(inbound(MessageKind.AUDIO, mid="v", media_id="voice"))
    await bot.handle(inbound(MessageKind.BUTTON, mid="b", button_id=BTN_APPROVE))

    assert "फॉरवर्ड" in client.sent[-1].body  # he forwards to the Channel himself
    assert bot.sessions.get(SENDER).state is DraftState.IDLE


async def test_cancel_discards(bot: Bot, client: FakeWhatsAppClient):
    await send_photos(bot, 2)
    await bot.handle(inbound(MessageKind.BUTTON, mid="b", button_id=BTN_CANCEL))
    assert bot.sessions.get(SENDER).photos == []


async def test_overflowing_body_is_sent_back_to_the_llm(bot: Bot, client: FakeWhatsAppClient):
    """Layout never breaks — the prose gives way."""
    calls: list[int] = []

    class Overflowing(FakeCleaner):
        async def clean(self, transcript: str, max_words: int = 120) -> CleanedNews:
            calls.append(max_words)
            base = await super().clean(transcript, max_words)
            if max_words >= 120:  # first pass: absurdly long
                return base.model_copy(update={"body": base.body * 6})
            return base

    bot.cleaner = Overflowing(Glossary())
    await send_photos(bot, 1)
    await bot.handle(inbound(MessageKind.AUDIO, mid="v", media_id="voice"))

    assert len(calls) == 2 and calls[1] < calls[0], "tighten() retry did not fire"
    assert any(s.kind == "image" for s in client.sent)


async def test_corrected_names_enter_the_glossary(bot: Bot):
    await send_photos(bot, 1)
    await bot.handle(inbound(MessageKind.AUDIO, mid="v", media_id="voice"))
    assert "पचेवर" in bot.glossary.as_prompt_block()


# ── glossary ─────────────────────────────────────────────────────────────────


def test_glossary_prompt_lists_mishearings():
    g = Glossary([Term("पचेवर", TermType.PLACE, ["पचावर"])])
    block = g.as_prompt_block()
    assert "पचेवर" in block and "पचावर" in block


def test_glossary_add_is_idempotent():
    g = Glossary([])
    g.add("रामलाल", TermType.PERSON, alias="रामलाल जी")
    g.add("रामलाल", TermType.PERSON, alias="रामलाल जी")
    assert len(g) == 1


# ── webhook ──────────────────────────────────────────────────────────────────


def test_parse_webhook_handles_each_message_type():
    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {"id": "1", "from": "91", "type": "text",
                                 "text": {"body": "नमस्ते"}},
                                {"id": "2", "from": "91", "type": "image",
                                 "image": {"id": "MID1", "caption": "फोटो"}},
                                {"id": "3", "from": "91", "type": "audio",
                                 "audio": {"id": "MID2"}},
                                {"id": "4", "from": "91", "type": "interactive",
                                 "interactive": {"type": "button_reply",
                                                 "button_reply": {"id": "approve",
                                                                  "title": "✅"}}},
                            ]
                        }
                    }
                ]
            }
        ]
    }
    msgs = parse_webhook(payload)
    assert [m.kind for m in msgs] == [
        MessageKind.TEXT, MessageKind.IMAGE, MessageKind.AUDIO, MessageKind.BUTTON
    ]
    assert msgs[1].media_id == "MID1"
    assert msgs[3].button_id == "approve"


def test_parse_webhook_ignores_status_callbacks():
    assert parse_webhook({"entry": [{"changes": [{"value": {"statuses": [{"id": "x"}]}}]}]}) == []


def test_signature_rejects_tampering():
    secret = "s3cret"
    import hashlib
    import hmac

    body = b'{"entry":[]}'
    good = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    assert verify_signature(body, good, secret)
    assert not verify_signature(b'{"entry":[1]}', good, secret)
    assert not verify_signature(body, None, secret)
    assert verify_signature(body, None, "")  # not provisioned yet


# ── ingest ───────────────────────────────────────────────────────────────────


def test_exif_rotation_is_baked_into_pixels():
    """Phone photos arrive rotated; Chromium honours EXIF inconsistently once
    the image is scaled inside a grid cell, so we bake it in on ingest."""
    im = Image.new("RGB", (100, 50), "red")
    exif = im.getexif()
    exif[274] = 6  # orientation: rotate 90° CW
    buf = io.BytesIO()
    im.save(buf, format="JPEG", exif=exif)

    out = Image.open(io.BytesIO(normalise_photo(buf.getvalue())))
    assert out.size == (50, 100), "rotation was not applied"
    assert not out.getexif().get(274), "EXIF orientation should be stripped"
