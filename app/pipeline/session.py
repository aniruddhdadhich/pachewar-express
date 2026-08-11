"""Per-sender draft state.

In-memory for Milestone 1 — a restart loses in-flight drafts, which at 5-8
items/day is an acceptable trade for not standing up a store yet. This becomes
the `news_items` table (status draft|approved|published) in Milestone 2.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from app.pipeline.llm import CleanedNews

MAX_PHOTOS = 4


class DraftState(StrEnum):
    IDLE = "idle"
    COLLECTING = "collecting"          # photos received, waiting on the voice note
    AWAITING_APPROVAL = "awaiting_approval"
    AWAITING_CORRECTION = "awaiting_correction"
    AWAITING_CONFIRM = "awaiting_confirm"    # crime story naming an individual


@dataclass
class Draft:
    sender: str
    state: DraftState = DraftState.IDLE
    photos: list[Path] = field(default_factory=list)
    transcript: str | None = None
    news: CleanedNews | None = None
    png: bytes | None = None
    render_path: Path | None = None

    def add_photo(self, path: Path) -> bool:
        """Returns False when the photo was dropped because the pamphlet is full."""
        if len(self.photos) >= MAX_PHOTOS:
            return False
        self.photos.append(path)
        return True

    def reset(self) -> None:
        self.state = DraftState.IDLE
        self.photos.clear()
        self.transcript = None
        self.news = None
        self.png = None
        self.render_path = None


class SessionStore(Protocol):
    def get(self, sender: str) -> Draft: ...
    def clear(self, sender: str) -> None: ...


class InMemorySessionStore:
    def __init__(self) -> None:
        self._drafts: dict[str, Draft] = {}

    def get(self, sender: str) -> Draft:
        return self._drafts.setdefault(sender, Draft(sender=sender))

    def clear(self, sender: str) -> None:
        self._drafts.pop(sender, None)
