"""Render-layer payload models.

These describe what a template needs, not what the DB stores. The DB rows
(reporters / news_items / media / advertisers) get mapped into these.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field, field_validator, model_validator

# Devanagari month + weekday names for the date line: "11 अगस्त 2026, मंगलवार (मालपुरा)"
HI_MONTHS = [
    "जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून",
    "जुलाई", "अगस्त", "सितम्बर", "अक्टूबर", "नवम्बर", "दिसम्बर",
]
HI_WEEKDAYS = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]


def hindi_date_line(d: date, place: str) -> str:
    return f"{d.day} {HI_MONTHS[d.month - 1]} {d.year}, {HI_WEEKDAYS[d.weekday()]} ({place})"


class Category(StrEnum):
    GENERAL = "general"
    CRIME = "crime"
    POLITICS = "politics"
    SHRADDHANJALI = "shraddhanjali"
    BADHAI = "badhai"
    MANDI_BHAV = "mandi_bhav"
    VACANCY = "vacancy"


def _as_url(v: str) -> str:
    """Local paths become absolute file:// URLs so Chromium can load them."""
    if v.startswith(("http://", "https://", "file://", "data:")):
        return v
    return Path(v).resolve().as_uri()


class Photo(BaseModel):
    src: str
    # Optional per-photo focal point, e.g. "center 30%", for object-position.
    focus: str = "center"

    @field_validator("src")
    @classmethod
    def _resolve(cls, v: str) -> str:
        return _as_url(v)


class Reporter(BaseModel):
    brand_name: str
    brand_suffix: str = "NEWS"
    tagline: str
    name: str
    designation: str
    place: str
    phone: str
    photo: str
    badge_text: str = "अपडेट"  # yellow starburst, bottom right
    channel_link: str | None = None

    @field_validator("photo")
    @classmethod
    def _resolve(cls, v: str) -> str:
        return _as_url(v)


class Advertiser(BaseModel):
    """Footer ad block. Composed from fields so the reporter never edits images."""

    name: str
    name_accent: str | None = None  # second word, rendered in the accent colour
    kicker: str | None = None  # small line above the name
    tagline: str | None = None
    services: list[str] = Field(default_factory=list)  # chips: RS-CIT, TALLY, ...
    offer: str | None = None
    contact_name: str | None = None
    phone: str | None = None
    address: str | None = None
    code: str | None = None


class MandiRow(BaseModel):
    """One crop's price band in the daily mandi bhav table."""

    crop: str
    min_price: int
    max_price: int


class Condolence(BaseModel):
    """shraddhanjali — the most-shared format in rural WhatsApp, and paid."""

    person_name: str
    portrait: str
    age: int | None = None
    passed_on: date | None = None
    submitted_by: str | None = None

    @field_validator("portrait")
    @classmethod
    def _resolve(cls, v: str) -> str:
        return _as_url(v)


class Badhai(BaseModel):
    """badhai — birthday / anniversary / congratulation card. Paid."""

    person_name: str
    occasion: str
    portrait: str | None = None
    from_whom: str | None = None

    @field_validator("portrait")
    @classmethod
    def _resolve(cls, v: str | None) -> str | None:
        return _as_url(v) if v else None


class VacancyDetail(BaseModel):
    """vacancy — job / exam alert. Zero reporting effort, daily habit content."""

    post: str
    department: str | None = None
    seats: str | None = None
    qualification: str | None = None
    last_date: str | None = None
    apply_note: str | None = None


# Categories the voice loop can produce: news-shaped, needing only prose+photos.
# The rest (cards, price tables, job alerts) need structured data a voice note
# doesn't carry, so they come from the admin and scheduled jobs instead.
NEWS_CATEGORIES = [Category.GENERAL, Category.CRIME, Category.POLITICS]

# Categories that are meaningless without at least one photo.
PHOTO_REQUIRED = {Category.GENERAL, Category.CRIME, Category.POLITICS}

MAX_PHOTOS = 4


class NewsItem(BaseModel):
    headline: str
    body: str = ""
    location_tag: str | None = None  # yellow chip over the collage
    category: Category = Category.GENERAL
    published_on: date
    photos: list[Photo] = Field(default_factory=list)

    # Category-specific payloads. Exactly one is relevant per category.
    mandi_rows: list[MandiRow] = Field(default_factory=list)
    condolence: Condolence | None = None
    badhai: Badhai | None = None
    vacancy: VacancyDetail | None = None

    @field_validator("photos")
    @classmethod
    def _cap(cls, v: list[Photo]) -> list[Photo]:
        if len(v) > MAX_PHOTOS:
            raise ValueError(f"pamphlet supports at most {MAX_PHOTOS} photos, got {len(v)}")
        return v

    @model_validator(mode="after")
    def _category_needs_its_payload(self) -> NewsItem:
        if self.category in PHOTO_REQUIRED and not self.photos:
            raise ValueError(f"category {self.category.value} needs at least one photo")
        required = {
            Category.MANDI_BHAV: ("mandi_rows", self.mandi_rows),
            Category.SHRADDHANJALI: ("condolence", self.condolence),
            Category.BADHAI: ("badhai", self.badhai),
            Category.VACANCY: ("vacancy", self.vacancy),
        }.get(self.category)
        if required and not required[1]:
            raise ValueError(f"category {self.category.value} requires `{required[0]}`")
        return self


class Pamphlet(BaseModel):
    reporter: Reporter
    item: NewsItem
    advertiser: Advertiser | None = None

    @property
    def date_line(self) -> str:
        return hindi_date_line(self.item.published_on, self.reporter.place)

    @property
    def photo_count(self) -> int:
        return len(self.item.photos)
