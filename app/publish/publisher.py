"""Publish a rendered pamphlet across platforms and record what happened.

Auto-publish goes to Instagram and the Facebook Page. WhatsApp Channels have no
publishing API, so that leg is recorded as MANUAL and the image is handed back
to him to forward — one tap, a gesture he already knows (CLAUDE.md §3).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.publish.base import (
    Platform,
    Publication,
    Publisher,
    PublishError,
    PublishReport,
    PublishStatus,
)
from app.publish.facebook import get_facebook_publisher
from app.publish.instagram import get_instagram_publisher
from app.publish.storage import PublicStorage, get_storage
from app.config import settings
from app.render.models import Pamphlet

log = logging.getLogger(__name__)

IG_CAPTION_LIMIT = 2200


def build_caption(p: Pamphlet) -> str:
    """Caption for IG/FB. The pamphlet image already carries the full story, so
    this exists for reach and search, not for reading."""
    parts = [p.item.headline, ""]
    if p.item.body:
        parts += [p.item.body, ""]
    if p.item.location_tag:
        parts.append(f"📍 {p.item.location_tag}")
    if p.reporter.channel_link:
        parts.append(f"📱 व्हाट्सएप चैनल: {p.reporter.channel_link}")
    parts.append(f"— {p.reporter.name}, {p.reporter.place}")

    caption = "\n".join(parts).strip()
    if len(caption) > IG_CAPTION_LIMIT:
        caption = caption[: IG_CAPTION_LIMIT - 1].rstrip() + "…"
    return caption


class PublicationLog:
    """In-memory stand-in for the `publications` table."""

    def __init__(self) -> None:
        self.entries: list[tuple[str, Publication]] = []

    def record(self, news_key: str, publication: Publication) -> None:
        self.entries.append((news_key, publication))

    def for_item(self, news_key: str) -> list[Publication]:
        return [pub for key, pub in self.entries if key == news_key]


@dataclass
class PublishService:
    storage: PublicStorage
    publishers: list[Publisher]
    log: PublicationLog = field(default_factory=PublicationLog)
    max_attempts: int = 3
    base_delay: float = 1.0  # tests set this to 0

    @classmethod
    def build(cls, **overrides) -> PublishService:
        if (publishers := overrides.get("publishers")) is None:
            # Channel-only until these are switched on. The adapters stay
            # written and tested; they just aren't in the list.
            publishers = []
            if settings.enable_instagram:
                publishers.append(get_instagram_publisher())
            if settings.enable_facebook:
                publishers.append(get_facebook_publisher())

        return cls(
            storage=overrides.get("storage") or get_storage(),
            publishers=publishers,
            log=overrides.get("log") or PublicationLog(),
            max_attempts=overrides.get("max_attempts", 3),
            base_delay=overrides.get("base_delay", 1.0),
        )

    async def publish(self, png: bytes, pamphlet: Pamphlet, news_key: str) -> PublishReport:
        report = PublishReport()

        # Channel-only: nothing to upload anywhere, he just forwards the image.
        if not self.publishers:
            report.results.append(self._manual_channel(news_key))
            return report

        caption = build_caption(pamphlet)

        # Instagram can only be handed a public URL, so storage failing means
        # nothing gets published — fail every platform with one clear reason.
        try:
            report.image_url = await self.storage.upload_render(png)
        except Exception as exc:
            log.exception("public upload failed; cannot publish")
            for publisher in self.publishers:
                publication = Publication(
                    platform=publisher.platform,
                    status=PublishStatus.FAILED,
                    error=f"public upload failed: {exc}",
                )
                self.log.record(news_key, publication)
                report.results.append(publication)
            report.results.append(self._manual_channel(news_key))
            return report

        for publisher in self.publishers:
            publication = await self._publish_one(publisher, report.image_url, caption)
            self.log.record(news_key, publication)
            report.results.append(publication)

        report.results.append(self._manual_channel(news_key))
        return report

    async def _publish_one(
        self, publisher: Publisher, image_url: str, caption: str
    ) -> Publication:
        publication = Publication(platform=publisher.platform, status=PublishStatus.PENDING)

        for attempt in range(1, self.max_attempts + 1):
            publication.attempts = attempt
            try:
                external_id = await publisher.publish(image_url, caption)
            except PublishError as exc:
                publication.error = str(exc)
                if not exc.transient or attempt == self.max_attempts:
                    publication.status = PublishStatus.FAILED
                    log.warning("%s failed permanently: %s", publisher.platform, exc)
                    return publication
                delay = self.base_delay * (2 ** (attempt - 1))
                log.info("%s attempt %d failed (%s); retrying in %.1fs",
                         publisher.platform, attempt, exc, delay)
                await asyncio.sleep(delay)
            except Exception as exc:  # noqa: BLE001 — an adapter bug must not lose the draft
                publication.status = PublishStatus.FAILED
                publication.error = f"unexpected: {exc}"
                log.exception("%s raised unexpectedly", publisher.platform)
                return publication
            else:
                publication.status = PublishStatus.PUBLISHED
                publication.external_id = external_id
                publication.error = None
                publication.published_at = datetime.now(UTC)
                return publication

        return publication

    def _manual_channel(self, news_key: str) -> Publication:
        """WhatsApp Channels have no publishing API. Recorded, not automated."""
        publication = Publication(
            platform=Platform.CHANNEL,
            status=PublishStatus.MANUAL,
            error=None,
        )
        self.log.record(news_key, publication)
        return publication
