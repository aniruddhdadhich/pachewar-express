"""Shared publishing types."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Protocol


class Platform(StrEnum):
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    CHANNEL = "channel"   # WhatsApp Channel — no API, he forwards by hand
    WEB = "web"           # archive, Milestone 5


class PublishStatus(StrEnum):
    PENDING = "pending"
    PUBLISHED = "published"
    FAILED = "failed"
    MANUAL = "manual"     # nothing to automate; handed to him instead


class PublishError(Exception):
    """`transient` marks errors worth retrying — rate limits, 5xx, timeouts.
    Permission and validation errors are not retried; they need a human."""

    def __init__(self, message: str, *, transient: bool = False) -> None:
        super().__init__(message)
        self.transient = transient


@dataclass(slots=True)
class Publication:
    """One row of the `publications` table (CLAUDE.md §5)."""

    platform: Platform
    status: PublishStatus
    external_id: str | None = None
    error: str | None = None
    attempts: int = 0
    published_at: datetime | None = None


@dataclass(slots=True)
class PublishReport:
    image_url: str | None = None
    results: list[Publication] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(r.status is not PublishStatus.FAILED for r in self.results)

    def by_platform(self, platform: Platform) -> Publication | None:
        return next((r for r in self.results if r.platform is platform), None)


class Publisher(Protocol):
    platform: Platform

    async def publish(self, image_url: str, caption: str) -> str:
        """Publish and return the platform's id for the post."""
        ...
