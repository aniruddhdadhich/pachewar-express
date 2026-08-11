"""The Milestone 1 loop.

    photos -> voice note -> transcribe -> LLM cleanup -> render -> reply
    reply -> ✅ post | ✏️ correct (re-render) | 🗑️ discard

All bot copy is Hindi and every prompt is at most three buttons — he knows
WhatsApp and nothing else, so there are no commands to memorise.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

from app.pipeline.glossary import Glossary, TermType, glossary as default_glossary
from app.pipeline.llm import CleanedNews, NewsCleaner, get_cleaner
from app.pipeline.session import MAX_PHOTOS, Draft, DraftState, InMemorySessionStore, SessionStore
from app.pipeline.stt import Transcriber, get_transcriber
from app.render.models import Advertiser, NewsItem, Pamphlet, Photo, Reporter
from app.render.pamphlet import render_pamphlet
from app.render.samples import SAMPLE_ADVERTISER, SAMPLE_REPORTER
from app.store import media
from app.whatsapp.client import Button, WhatsAppClient, get_client
from app.whatsapp.types import InboundMessage, MessageKind

log = logging.getLogger(__name__)

BTN_APPROVE = "approve"
BTN_EDIT = "edit"
BTN_CANCEL = "cancel"

APPROVAL_BUTTONS = [
    Button(BTN_APPROVE, "✅ पोस्ट करें"),
    Button(BTN_EDIT, "✏️ बदलाव"),
    Button(BTN_CANCEL, "🗑️ रद्द"),
]

# A body that still overflows at the floor font size goes back to the LLM.
TIGHTEN_TARGET_WORDS = 55


@dataclass
class Bot:
    wa: WhatsAppClient
    transcriber: Transcriber
    cleaner: NewsCleaner
    sessions: SessionStore
    glossary: Glossary
    reporter: Reporter
    advertiser: Advertiser | None = None

    @classmethod
    def build(cls, wa: WhatsAppClient | None = None, **overrides) -> Bot:
        return cls(
            wa=wa or get_client(),
            transcriber=overrides.get("transcriber") or get_transcriber(),
            cleaner=overrides.get("cleaner") or get_cleaner(),
            sessions=overrides.get("sessions") or InMemorySessionStore(),
            glossary=overrides.get("glossary") or default_glossary,
            reporter=overrides.get("reporter") or SAMPLE_REPORTER,
            advertiser=overrides.get("advertiser", SAMPLE_ADVERTISER),
        )

    # ── entry point ──────────────────────────────────────────────────────────

    async def handle(self, msg: InboundMessage) -> None:
        draft = self.sessions.get(msg.sender)

        if msg.kind is MessageKind.IMAGE:
            await self._on_photo(draft, msg)
        elif msg.kind is MessageKind.AUDIO:
            await self._on_voice(draft, msg)
        elif msg.kind is MessageKind.TEXT:
            await self._on_text(draft, msg)
        elif msg.kind is MessageKind.BUTTON:
            await self._on_button(draft, msg)
        else:
            await self.wa.send_text(
                msg.sender, "फोटो और वॉइस नोट भेजें। बाकी मैं संभाल लूंगा।"
            )

    # ── inputs ───────────────────────────────────────────────────────────────

    async def _on_photo(self, draft: Draft, msg: InboundMessage) -> None:
        assert msg.media_id
        raw = await self.wa.download_media(msg.media_id)
        path = media.save_photo(raw, msg.sender)  # EXIF rotation baked in here

        if draft.state is DraftState.IDLE:
            draft.state = DraftState.COLLECTING

        if not draft.add_photo(path):
            await self.wa.send_text(
                msg.sender, f"⚠️ केवल {MAX_PHOTOS} फोटो लगेंगी। बाकी छोड़ दी गईं।"
            )
            return

        await self.wa.send_text(msg.sender, f"📸 {len(draft.photos)} फोटो मिलीं")

    async def _on_voice(self, draft: Draft, msg: InboundMessage) -> None:
        assert msg.media_id
        if not draft.photos:
            await self.wa.send_text(msg.sender, "पहले फोटो भेजें, फिर खबर बोलकर भेजें।")
            return

        audio = await self.wa.download_media(msg.media_id)
        transcript = await self.transcriber.transcribe(audio)

        if draft.state is DraftState.AWAITING_CORRECTION:
            await self._apply_correction(draft, msg.sender, transcript)
            return

        draft.transcript = transcript
        await self._compose_and_send(draft, msg.sender, transcript)

    async def _on_text(self, draft: Draft, msg: InboundMessage) -> None:
        text = (msg.text or "").strip()
        if not text:
            return

        if draft.state is DraftState.AWAITING_CORRECTION:
            await self._apply_correction(draft, msg.sender, text)
            return

        if draft.photos:
            # Gboard fallback: he typed the story instead of speaking it.
            draft.transcript = text
            await self._compose_and_send(draft, msg.sender, text)
            return

        await self.wa.send_text(msg.sender, "खबर बनाने के लिए पहले फोटो भेजें। 📸")

    async def _on_button(self, draft: Draft, msg: InboundMessage) -> None:
        if msg.button_id == BTN_APPROVE:
            await self._approve(draft, msg.sender)
        elif msg.button_id == BTN_EDIT:
            draft.state = DraftState.AWAITING_CORRECTION
            await self.wa.send_text(
                msg.sender, "✏️ क्या बदलना है? बोलकर या लिखकर भेजें।"
            )
        elif msg.button_id == BTN_CANCEL:
            self.sessions.clear(msg.sender)
            await self.wa.send_text(msg.sender, "🗑️ रद्द कर दिया। नई खबर के लिए फोटो भेजें।")

    # ── compose ──────────────────────────────────────────────────────────────

    async def _apply_correction(self, draft: Draft, sender: str, correction: str) -> None:
        base = draft.transcript or ""
        combined = f"{base}\n\nसुधार: {correction}"
        draft.transcript = combined
        await self._compose_and_send(draft, sender, combined)

    async def _compose_and_send(self, draft: Draft, sender: str, transcript: str) -> None:
        news = await self.cleaner.clean(transcript)
        self._learn_names(news)

        png, news = await self._render_with_retry(news, draft)

        draft.news = news
        draft.png = png
        draft.render_path = media.save_render(png, sender)
        draft.state = DraftState.AWAITING_APPROVAL

        await self.wa.send_image(sender, png, caption=news.headline)
        await self.wa.send_buttons(sender, "आगे क्या करें?", APPROVAL_BUTTONS)

    async def _render_with_retry(self, news: CleanedNews, draft: Draft) -> tuple[bytes, CleanedNews]:
        """Render; if the text overflows even at the floor font size, send the
        prose back to the LLM to tighten and render once more. The layout never
        breaks — the words give way."""
        result = await render_pamphlet(self._pamphlet(news, draft))

        if result.needs_tightening and hasattr(self.cleaner, "tighten"):
            log.info("body overflowed at floor; tightening prose")
            news = news.model_copy(
                update={"body": await self.cleaner.tighten(news.body, TIGHTEN_TARGET_WORDS)}
            )
            result = await render_pamphlet(self._pamphlet(news, draft))

        return result.png, news

    def _pamphlet(self, news: CleanedNews, draft: Draft) -> Pamphlet:
        return Pamphlet(
            reporter=self.reporter,
            item=NewsItem(
                headline=news.headline,
                body=news.body,
                location_tag=news.location_tag,
                category=news.category,
                published_on=date.today(),
                photos=[Photo(src=str(p)) for p in draft.photos],
            ),
            advertiser=self.advertiser,
        )

    def _learn_names(self, news: CleanedNews) -> None:
        """Every name he lets through is a name worth remembering."""
        for name in news.names_used:
            self.glossary.add(name, TermType.PERSON)
        if news.location_tag:
            self.glossary.add(news.location_tag, TermType.PLACE)

    # ── approval ─────────────────────────────────────────────────────────────

    async def _approve(self, draft: Draft, sender: str) -> None:
        if draft.png is None:
            await self.wa.send_text(sender, "पहले खबर भेजें।")
            return

        # Milestone 3 wires IG + FB here. WhatsApp Channels have no publishing
        # API, so he forwards the image himself — one tap, a gesture he knows.
        await self.wa.send_image(
            sender,
            draft.png,
            caption="✅ तैयार है। इसे अपने व्हाट्सएप चैनल और ग्रुप में फॉरवर्ड करें।",
        )
        self.sessions.clear(sender)
