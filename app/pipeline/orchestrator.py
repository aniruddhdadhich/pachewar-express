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

from app.ads.repository import AdvertiserRepository, repository as default_repository
from app.pipeline.glossary import Glossary, TermType, glossary as default_glossary
from app.pipeline.llm import CleanedNews, NewsCleaner, get_cleaner
from app.pipeline.session import MAX_PHOTOS, Draft, DraftState, InMemorySessionStore, SessionStore
from app.pipeline.stt import Transcriber, get_transcriber
from app.publish.base import Platform, PublishReport, PublishStatus
from app.publish.publisher import PublishService
from app.render.models import (
    NEWS_CATEGORIES,
    Advertiser,
    Category,
    NewsItem,
    Pamphlet,
    Photo,
    Reporter,
)
from app.render.pamphlet import render_pamphlet
from app.reporters import DEFAULT_REPORTER
from app.store import media
from app.whatsapp.client import Button, WhatsAppClient, get_client
from app.whatsapp.types import InboundMessage, MessageKind

log = logging.getLogger(__name__)

BTN_APPROVE = "approve"
BTN_EDIT = "edit"
BTN_CANCEL = "cancel"
BTN_CONFIRM = "confirm"

APPROVAL_BUTTONS = [
    Button(BTN_APPROVE, "✅ पोस्ट करें"),
    Button(BTN_EDIT, "✏️ बदलाव"),
    Button(BTN_CANCEL, "🗑️ रद्द"),
]

CONFIRM_BUTTONS = [
    Button(BTN_CONFIRM, "✅ हां, पुष्ट है"),
    Button(BTN_EDIT, "✏️ बदलाव"),
    Button(BTN_CANCEL, "🗑️ रद्द"),
]

# Every Gemini model refused. Honest about what to resend: asking for the photos
# again would be wrong, because the draft keeps them.
NEWS_UNAVAILABLE = "⏳ अभी खबर तैयार नहीं हो पा रही। थोड़ी देर बाद खबर दोबारा भेजें। फोटो दोबारा भेजने की ज़रूरत नहीं।"

# A body that still overflows at the floor font size goes back to the LLM.
TIGHTEN_TARGET_WORDS = 55


# Roles and institutions the LLM habitually returns as "names". Adding these to
# the glossary would teach it that a job title is a person.
GENERIC_TERMS = {
    "मंत्री", "एसडीएम", "एसपी", "थानाधिकारी", "सरपंच", "प्रधान", "विधायक", "सांसद",
    "कलेक्टर", "तहसीलदार", "पटवारी", "ग्राम पंचायत", "पंचायत समिति", "मंडल अध्यक्ष",
    "महामंत्री", "अध्यक्ष", "उपाध्यक्ष", "सचिव", "पुलिस", "प्रशासन", "जिला परिषद",
}


def _looks_like_a_proper_noun(name: str) -> bool:
    name = name.strip()
    if not name or name in GENERIC_TERMS:
        return False
    # A bare role word carries no identifying information on its own; a real
    # name paired with a title ("सरपंच रामलाल") does.
    return not any(name == term for term in GENERIC_TERMS)


def _publish_summary(report: PublishReport) -> str:
    """One short Hindi line per platform. He should be able to see at a glance
    that it went out, without reading anything resembling a log."""
    label = {
        Platform.INSTAGRAM: "इंस्टाग्राम",
        Platform.FACEBOOK: "फेसबुक",
        Platform.CHANNEL: "व्हाट्सएप ग्रुप",
        Platform.WEB: "वेबसाइट",
    }
    icon = {
        PublishStatus.PUBLISHED: "✅",
        PublishStatus.FAILED: "❌",
        PublishStatus.MANUAL: "📤",
        PublishStatus.PENDING: "⏳",
    }
    lines = []
    for result in report.results:
        suffix = " — आप खुद फॉरवर्ड करें" if result.status is PublishStatus.MANUAL else ""
        if result.status is PublishStatus.FAILED:
            suffix = " — बाद में दोबारा कोशिश करें"
        lines.append(f"{icon[result.status]} {label[result.platform]}{suffix}")
    return "\n".join(lines)


@dataclass
class Bot:
    wa: WhatsAppClient
    transcriber: Transcriber
    cleaner: NewsCleaner
    sessions: SessionStore
    glossary: Glossary
    reporter: Reporter
    publisher: PublishService
    ads: AdvertiserRepository | None = None
    advertiser: Advertiser | None = None

    @classmethod
    def build(cls, wa: WhatsAppClient | None = None, **overrides) -> Bot:
        return cls(
            wa=wa or get_client(),
            transcriber=overrides.get("transcriber") or get_transcriber(),
            cleaner=overrides.get("cleaner") or get_cleaner(),
            sessions=overrides.get("sessions") or InMemorySessionStore(),
            glossary=overrides.get("glossary") or default_glossary,
            reporter=overrides.get("reporter") or DEFAULT_REPORTER,
            publisher=overrides.get("publisher") or PublishService.build(),
            ads=overrides.get("ads") or default_repository,
            advertiser=overrides.get("advertiser"),
        )

    def _advertiser_for(self, day: date) -> Advertiser | None:
        """A scheduled advertiser wins. `self.advertiser` is an explicit override
        only; days with nothing sold get NO footer, because a placeholder ad in a
        real pamphlet is worse than an honest blank (client, 2026-10-29)."""
        if self.ads is not None and (creative := self.ads.creative_for(day)):
            return creative
        return self.advertiser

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

        # A photo arriving while a finished pamphlet is waiting means he has
        # moved on to the next story. Without this the new photos are appended
        # to the old draft, and at 5-10 items a day that is a daily annoyance.
        if draft.state in (DraftState.AWAITING_APPROVAL, DraftState.AWAITING_CONFIRM):
            draft.reset()
            await self.wa.send_text(msg.sender, "🆕 नई खबर शुरू की।")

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

        # Also the wake-up reply. On a spun-down free tier he greets the bot,
        # waits for this, and only then starts the story — so it has to read as
        # "ready", not as a telling-off.
        await self.wa.send_text(
            msg.sender, "नमस्ते! 🙏 तैयार हूँ।\n📸 पहले फोटो भेजें, फिर खबर बोलकर भेजें।"
        )

    async def _on_button(self, draft: Draft, msg: InboundMessage) -> None:
        if msg.button_id == BTN_APPROVE:
            await self._approve(draft, msg.sender)
        elif msg.button_id == BTN_CONFIRM:
            await self._approve(draft, msg.sender, confirmed=True)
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
        await self._compose_and_send(draft, sender, combined, learn=True)
        # Only once it worked: if Gemini refuses he resends the correction, and
        # it must not end up in the transcript twice.
        draft.transcript = combined

    async def _compose_and_send(
        self, draft: Draft, sender: str, transcript: str, learn: bool = False
    ) -> None:
        news = await self.cleaner.clean(transcript)
        if learn:
            self._learn_names(news)

        png, news = await self._render_with_retry(news, draft)

        draft.news = news
        draft.png = png
        draft.render_path = media.save_render(png, sender)
        draft.state = DraftState.AWAITING_APPROVAL

        await self.wa.send_image(sender, png, caption=self._pamphlet(news, draft).whatsapp_caption)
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

    def _pamphlet(self, news: CleanedNews, draft: Draft, day: date | None = None) -> Pamphlet:
        day = day or date.today()
        # Card and table categories need structured data a voice note can't
        # carry, so anything outside the news set falls back rather than
        # failing validation mid-conversation.
        category = news.category if news.category in NEWS_CATEGORIES else Category.GENERAL

        return Pamphlet(
            reporter=self.reporter,
            item=NewsItem(
                headline=news.headline,
                body=news.body,
                location_tag=news.location_tag,
                category=category,
                published_on=day,
                photos=[Photo(src=str(p)) for p in draft.photos],
            ),
            advertiser=self._advertiser_for(day),
        )

    def _learn_names(self, news: CleanedNews) -> None:
        """Learn only from a correction — a name he actively fixed is worth
        remembering. Learning every name in every story instead fills the
        glossary with job titles (मंत्री, एसडीएम) inside a week, and those then
        get injected into the prompt as if they were proper nouns."""
        for name in news.names_used:
            if _looks_like_a_proper_noun(name):
                self.glossary.add(name, TermType.PERSON)
        if news.location_tag:
            self.glossary.add(news.location_tag, TermType.PLACE)

    # ── approval ─────────────────────────────────────────────────────────────

    async def _approve(self, draft: Draft, sender: str, confirmed: bool = False) -> None:
        if draft.png is None:
            await self.wa.send_text(sender, "पहले खबर भेजें।")
            return

        # He owns defamation risk as the publisher. A crime story naming an
        # individual gets one deliberate confirmation before it goes out — the
        # cost of a wrong name here is his reputation (CLAUDE.md §8).
        if draft.news and draft.news.category is Category.CRIME and not confirmed:
            draft.state = DraftState.AWAITING_CONFIRM
            await self.wa.send_buttons(
                sender,
                "⚠️ यह अपराध से जुड़ी खबर है। क्या यह पुष्ट है? "
                "नाम और तथ्य एक बार जांच लें।",
                CONFIRM_BUTTONS,
            )
            return

        report = await self.publisher.publish(
            draft.png, self._pamphlet(draft.news, draft), news_key=sender
        )

        # He forwards the image to his groups himself — there is no API for it.
        # The caption travels with a forward, so it must be the reader-facing
        # one; the instruction to him goes in its own message.
        await self.wa.send_image(
            sender, draft.png, caption=self._pamphlet(draft.news, draft).whatsapp_caption
        )
        await self.wa.send_text(sender, "✅ तैयार है। ऊपर वाली तस्वीर अपने ग्रुप में फॉरवर्ड करें।")
        await self.wa.send_text(sender, _publish_summary(report))
        self.sessions.clear(sender)
