"""Advertiser scheduling, slot selection and rate card."""

from __future__ import annotations

import io
from datetime import date, timedelta

import pytest
from PIL import Image
from pydantic import ValidationError

from app.ads.models import AdvertiserRecord, SlotType
from app.ads.ratecard import DEFAULT_SLOTS, render_ratecard
from app.ads.repository import AdvertiserRepository
from app.render.browser import pool
from app.render.models import Advertiser
from app.render.samples import SAMPLE_REPORTER

TODAY = date(2026, 8, 11)


def record(name: str, start: date, end: date, **kw) -> AdvertiserRecord:
    return AdvertiserRecord(
        name=name,
        creative=Advertiser(name=name, tagline=f"{name} tagline"),
        active_from=start,
        active_to=end,
        **kw,
    )


# ── scheduling ───────────────────────────────────────────────────────────────


def test_advertiser_runs_only_inside_its_window():
    r = record("A", TODAY, TODAY + timedelta(days=30))
    assert r.runs_on(TODAY)
    assert r.runs_on(TODAY + timedelta(days=30))       # inclusive on both ends
    assert not r.runs_on(TODAY - timedelta(days=1))
    assert not r.runs_on(TODAY + timedelta(days=31))


def test_inactive_advertiser_never_runs():
    r = record("A", TODAY, TODAY + timedelta(days=30), active=False)
    assert not r.runs_on(TODAY)


def test_backwards_date_range_is_rejected():
    with pytest.raises(ValidationError, match="active_to cannot be before active_from"):
        record("A", TODAY, TODAY - timedelta(days=1))


def test_update_revalidates_dates():
    repo = AdvertiserRepository()
    r = repo.add(record("A", TODAY, TODAY + timedelta(days=10)))
    with pytest.raises(ValidationError):
        repo.update(r.id, active_to=TODAY - timedelta(days=5))


# ── selection ────────────────────────────────────────────────────────────────


def test_no_advertiser_scheduled_returns_none():
    assert AdvertiserRepository().creative_for(TODAY) is None


def test_expired_advertiser_is_not_selected():
    repo = AdvertiserRepository([record("Old", TODAY - timedelta(days=60),
                                        TODAY - timedelta(days=30))])
    assert repo.creative_for(TODAY) is None


def test_selection_is_stable_for_the_same_day():
    """A re-render after a correction must not swap the advertiser — that would
    be a billing dispute."""
    repo = AdvertiserRepository([
        record("A", TODAY, TODAY + timedelta(days=30)),
        record("B", TODAY, TODAY + timedelta(days=30)),
        record("C", TODAY, TODAY + timedelta(days=30)),
    ])
    picks = {repo.creative_for(TODAY).name for _ in range(20)}
    assert len(picks) == 1


def test_multiple_advertisers_rotate_across_days():
    repo = AdvertiserRepository([
        record("A", TODAY, TODAY + timedelta(days=30)),
        record("B", TODAY, TODAY + timedelta(days=30)),
        record("C", TODAY, TODAY + timedelta(days=30)),
    ])
    seen = {repo.creative_for(TODAY + timedelta(days=n)).name for n in range(9)}
    assert seen == {"A", "B", "C"}, "all paying advertisers must get days"


def test_slot_types_do_not_leak_into_each_other():
    repo = AdvertiserRepository([
        record("Footer", TODAY, TODAY, slot_type=SlotType.FOOTER),
        record("Sponsor", TODAY, TODAY, slot_type=SlotType.SPONSOR),
    ])
    assert repo.creative_for(TODAY, SlotType.FOOTER).name == "Footer"
    assert repo.creative_for(TODAY, SlotType.SPONSOR).name == "Sponsor"


def test_list_can_exclude_expired():
    repo = AdvertiserRepository([
        record("Old", date(2020, 1, 1), date(2020, 2, 1)),
        record("Live", TODAY, date.today() + timedelta(days=5)),
    ])
    assert len(repo.list()) == 2
    assert [r.name for r in repo.list(include_expired=False)] == ["Live"]


# ── CRUD ─────────────────────────────────────────────────────────────────────


def test_crud_roundtrip():
    repo = AdvertiserRepository()
    r = repo.add(record("A", TODAY, TODAY + timedelta(days=5)))

    assert repo.get(r.id).name == "A"
    assert repo.update(r.id, rate=2500).rate == 2500
    assert repo.delete(r.id)
    assert repo.get(r.id) is None
    assert not repo.delete(r.id)


# ── rate card ────────────────────────────────────────────────────────────────


@pytest.fixture
async def browser():
    await pool.start()
    yield
    await pool.stop()


async def test_ratecard_renders(browser):
    png = await render_ratecard(SAMPLE_REPORTER)
    assert Image.open(io.BytesIO(png)).size == (2160, 3840)


def test_ratecard_lists_every_revenue_slot():
    names = [s.name for s in DEFAULT_SLOTS]
    assert "फुटर विज्ञापन" in names
    assert "श्रद्धांजलि कार्ड" in names
    assert "जनप्रतिनिधि पैकेज" in names


def test_ratecard_only_advertises_live_channels():
    """IG/FB are on hold — the card must not promise them."""
    from app.ads.ratecard import describe_reach, render_ratecard_html
    from app.config import settings

    assert "इंस्टाग्राम" not in describe_reach()
    assert "फेसबुक" not in describe_reach()
    assert "व्हाट्सएप" in describe_reach()

    html = render_ratecard_html(SAMPLE_REPORTER)
    assert "इंस्टाग्राम" not in html

    settings.enable_instagram = True
    try:
        assert "इंस्टाग्राम" in describe_reach()
    finally:
        settings.enable_instagram = False
