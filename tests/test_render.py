"""Render regression tests.

The visual assertions that matter are in scripts/render_sample.py output; these
guard the invariants that can silently regress.
"""

from __future__ import annotations

import io

import pytest
from PIL import Image

from app.render.browser import pool
from app.render.pamphlet import render_html, render_pamphlet
from app.render.samples import BODY_LONG, BODY_SHORT, CONJUNCT_PROBE, sample_pamphlet


# Function-scoped on purpose: a Playwright browser belongs to the event loop
# that created it, and pytest-asyncio gives each test its own loop. Sharing one
# across the module deadlocks. In production the pool is started once at app
# startup and stays warm — see app/render/browser.py.
@pytest.fixture(autouse=True)
async def browser():
    await pool.start()
    yield
    await pool.stop()


async def test_output_is_1080x1920_at_2x():
    r = await render_pamphlet(sample_pamphlet(3))
    assert Image.open(io.BytesIO(r.png)).size == (2160, 3840)


@pytest.mark.parametrize("count", [1, 2, 3, 4])
async def test_every_collage_variant_renders(count):
    r = await render_pamphlet(sample_pamphlet(count))
    assert Image.open(io.BytesIO(r.png)).size == (2160, 3840)
    assert r.body_fits


async def test_photo_count_is_bounded():
    with pytest.raises(ValueError):
        sample_pamphlet(5)


async def test_long_body_shrinks_but_still_fits():
    """A 60-word and a 180-word story cannot share a font size."""
    short = await render_pamphlet(sample_pamphlet(3, body=BODY_SHORT))
    long_ = await render_pamphlet(sample_pamphlet(3, body=BODY_LONG))

    assert long_.body_px < short.body_px
    assert long_.body_fits and short.body_fits
    assert not long_.needs_tightening


async def test_conjuncts_survive_into_the_markup():
    """Guards against an escaping/normalisation bug mangling Devanagari."""
    html = render_html(sample_pamphlet(3, body=CONJUNCT_PROBE))
    for cluster in ["क्ष", "त्र", "ज्ञ", "द्व", "श्री", "राष्ट्र"]:
        assert cluster in html


async def test_advertiser_block_is_optional():
    r = await render_pamphlet(sample_pamphlet(3, with_ad=False))
    assert Image.open(io.BytesIO(r.png)).size == (2160, 3840)
