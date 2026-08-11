"""Advertiser records and slot scheduling.

`Advertiser` in app/render/models.py is the *creative* — what actually draws on
the pamphlet. This wraps it with the commercial facts: which slot it occupies,
for which dates, at what rate. Design the block once, and it composes into every
pamphlet in its window. He never touches image editing to place an ad.
"""

from __future__ import annotations

import uuid
from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

from app.render.models import Advertiser


class SlotType(StrEnum):
    FOOTER = "footer"      # recurring monthly, the predictable revenue
    FULL = "full"          # full-pamphlet sponsor, single day or event
    SPONSOR = "sponsor"    # "sponsored by" strip


class RatePeriod(StrEnum):
    MONTHLY = "monthly"
    DAILY = "daily"
    EVENT = "event"


class AdvertiserRecord(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str
    creative: Advertiser
    slot_type: SlotType = SlotType.FOOTER
    active_from: date
    active_to: date
    rate: int = 0                      # ₹
    rate_period: RatePeriod = RatePeriod.MONTHLY
    active: bool = True
    contact_phone: str | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def _dates_make_sense(self) -> AdvertiserRecord:
        if self.active_to < self.active_from:
            raise ValueError("active_to cannot be before active_from")
        return self

    def runs_on(self, day: date) -> bool:
        return self.active and self.active_from <= day <= self.active_to

    @property
    def is_expired(self) -> bool:
        return self.active_to < date.today()
