"""Replay a full bot conversation with no credentials and no network.

    python scripts/run_pipeline.py

Simulates: 3 photos -> voice note -> pamphlet + buttons -> ✏️ correction ->
re-render -> ✅ approve. Prints both sides of the conversation and writes every
image the bot sent to out/pipeline/.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline.orchestrator import BTN_APPROVE, BTN_EDIT, Bot  # noqa: E402
from app.render.browser import pool  # noqa: E402
from app.whatsapp.client import FakeWhatsAppClient  # noqa: E402
from app.whatsapp.types import InboundMessage, MessageKind  # noqa: E402

SENDER = "919999900000"
PHOTOS = Path(__file__).resolve().parents[1] / "asset" / "reference" / "photos"
OUT = Path(__file__).resolve().parents[1] / "out" / "pipeline"


def build_client() -> FakeWhatsAppClient:
    media = {f"photo_{i}": (PHOTOS / f"photo_{i}.jpg").read_bytes() for i in (1, 2, 3)}
    media["voice_1"] = b"\x00" * 512  # FakeTranscriber ignores the bytes
    media["voice_2"] = b"\x00" * 512
    return FakeWhatsAppClient(media=media)


def show(client: FakeWhatsAppClient, start: int) -> int:
    """Print everything the bot sent since `start`; return the new watermark."""
    for sent in client.sent[start:]:
        if sent.kind == "text":
            print(f"   BOT → {sent.body}")
        elif sent.kind == "image":
            size = len(sent.image or b"") / 1024
            print(f"   BOT → [तस्वीर {size:.0f} KB] {sent.body or ''}")
        elif sent.kind == "buttons":
            titles = "  ".join(b.title for b in sent.buttons)
            print(f"   BOT → {sent.body}   [{titles}]")
    return len(client.sent)


async def main() -> None:
    settings.force_fakes = True
    OUT.mkdir(parents=True, exist_ok=True)

    client = build_client()
    bot = Bot.build(wa=client)
    await pool.start()
    mark = 0

    try:
        print("\n── वह भेजता है: 3 फोटो ──")
        for i in (1, 2, 3):
            await bot.handle(
                InboundMessage(f"m{i}", SENDER, MessageKind.IMAGE, media_id=f"photo_{i}")
            )
        mark = show(client, mark)

        print("\n── वह भेजता है: वॉइस नोट ──")
        await bot.handle(
            InboundMessage("m4", SENDER, MessageKind.AUDIO, media_id="voice_1")
        )
        mark = show(client, mark)

        draft = bot.sessions.get(SENDER)
        print(f"\n   [ट्रांसक्रिप्ट] {draft.transcript}")
        print(f"   [शीर्षक]      {draft.news.headline}")
        print(f"   [स्थान]       {draft.news.location_tag}")
        print(f"   [स्थिति]      {draft.state}")

        print("\n── वह दबाता है: ✏️ बदलाव ──")
        await bot.handle(
            InboundMessage("m5", SENDER, MessageKind.BUTTON, button_id=BTN_EDIT)
        )
        mark = show(client, mark)

        print("\n── वह भेजता है: सुधार (टाइप करके) ──")
        await bot.handle(
            InboundMessage(
                "m6", SENDER, MessageKind.TEXT, text="ग्यारह हजार नहीं, दस हजार पौधे लगाए गए"
            )
        )
        mark = show(client, mark)

        print("\n── वह दबाता है: ✅ पोस्ट करें ──")
        await bot.handle(
            InboundMessage("m7", SENDER, MessageKind.BUTTON, button_id=BTN_APPROVE)
        )
        mark = show(client, mark)

        images = [s for s in client.sent if s.kind == "image"]
        for n, sent in enumerate(images, 1):
            path = OUT / f"step_{n}.png"
            path.write_bytes(sent.image or b"")
        print(f"\n   {len(images)} तस्वीरें लिखीं → {OUT}")
        print(f"   सत्र साफ़: {bot.sessions.get(SENDER).state}")
        print(f"   शब्दकोश में शब्द: {len(bot.glossary)}")

    finally:
        await pool.stop()


if __name__ == "__main__":
    asyncio.run(main())
