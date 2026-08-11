"""Advertiser storage and slot selection.

In-memory for now; this is the `advertisers` table (CLAUDE.md §5).
"""

from __future__ import annotations

from datetime import date

from app.ads.models import AdvertiserRecord, SlotType
from app.render.models import Advertiser


class AdvertiserRepository:
    def __init__(self, records: list[AdvertiserRecord] | None = None) -> None:
        self._records: dict[str, AdvertiserRecord] = {r.id: r for r in (records or [])}

    # ── CRUD ─────────────────────────────────────────────────────────────────

    def add(self, record: AdvertiserRecord) -> AdvertiserRecord:
        self._records[record.id] = record
        return record

    def get(self, advertiser_id: str) -> AdvertiserRecord | None:
        return self._records.get(advertiser_id)

    def update(self, advertiser_id: str, **fields) -> AdvertiserRecord:
        record = self._records.get(advertiser_id)
        if record is None:
            raise KeyError(advertiser_id)
        updated = record.model_copy(update=fields)
        # Re-validate: a bad date range must not slip in through update().
        updated = AdvertiserRecord.model_validate(updated.model_dump())
        self._records[advertiser_id] = updated
        return updated

    def delete(self, advertiser_id: str) -> bool:
        return self._records.pop(advertiser_id, None) is not None

    def list(self, *, include_expired: bool = True) -> list[AdvertiserRecord]:
        records = sorted(self._records.values(), key=lambda r: (r.active_from, r.name))
        if include_expired:
            return records
        return [r for r in records if not r.is_expired]

    # ── selection ────────────────────────────────────────────────────────────

    def active_on(self, day: date, slot_type: SlotType | None = None) -> list[AdvertiserRecord]:
        records = [r for r in self._records.values() if r.runs_on(day)]
        if slot_type is not None:
            records = [r for r in records if r.slot_type is slot_type]
        # Sorted by id so rotation is stable across restarts.
        return sorted(records, key=lambda r: r.id)

    def creative_for(self, day: date, slot_type: SlotType = SlotType.FOOTER) -> Advertiser | None:
        """Pick the creative for a slot on a given day.

        There is one footer slot but there may be several advertisers paying for
        the month, so they rotate by date. Keyed on the date rather than a
        counter, which means re-rendering the same day's pamphlet — after a
        correction, say — always yields the same advertiser. An advertiser
        seeing their block vanish on a re-render would be a billing dispute.
        """
        candidates = self.active_on(day, slot_type)
        if not candidates:
            return None
        return candidates[day.toordinal() % len(candidates)].creative

    def __len__(self) -> int:
        return len(self._records)


repository = AdvertiserRepository()
