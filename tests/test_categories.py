"""Category template tests — every variant renders, and each refuses to render
without the structured payload its layout depends on."""

from __future__ import annotations

import io

import pytest
from PIL import Image
from pydantic import ValidationError

from app.render.browser import pool
from app.render.models import Category, MandiRow, NewsItem, Photo
from app.render.pamphlet import render_html, render_pamphlet
from app.render.fixtures import photo_paths
from app.render.samples import CATEGORY_SAMPLES, sample_mandi


@pytest.fixture(autouse=True)
async def browser():
    await pool.start()
    yield
    await pool.stop()


@pytest.mark.parametrize("category", list(Category))
async def test_every_category_renders(category: Category):
    result = await render_pamphlet(CATEGORY_SAMPLES[category]())
    assert Image.open(io.BytesIO(result.png)).size == (2160, 3840)
    assert not result.needs_tightening


@pytest.mark.parametrize("category", list(Category))
def test_every_category_has_a_template_and_theme(category: Category):
    html = render_html(CATEGORY_SAMPLES[category]())
    assert f"theme-{category.value}" in html


def test_photo_categories_reject_empty_photos():
    for category in (Category.GENERAL, Category.CRIME, Category.POLITICS):
        with pytest.raises(ValidationError, match="needs at least one photo"):
            NewsItem(headline="क", category=category, published_on="2026-08-11", photos=[])


def test_structured_categories_require_their_payload():
    from datetime import date

    for category, field in [
        (Category.MANDI_BHAV, "mandi_rows"),
        (Category.SHRADDHANJALI, "condolence"),
        (Category.BADHAI, "badhai"),
        (Category.VACANCY, "vacancy"),
    ]:
        with pytest.raises(ValidationError, match=field):
            NewsItem(headline="क", category=category, published_on=date(2026, 8, 11))


def test_photo_cap_still_applies():
    from datetime import date

    with pytest.raises(ValidationError, match="at most 4 photos"):
        NewsItem(
            headline="क",
            category=Category.GENERAL,
            published_on=date(2026, 8, 11),
            photos=[Photo(src=str(photo_paths(1)[0]))] * 5,
        )


async def test_long_price_table_shrinks_instead_of_overflowing():
    """A 20-crop mandi list must scale down, not spill past the ad block."""
    short = sample_mandi()
    long_ = sample_mandi()
    long_.item.mandi_rows = long_.item.mandi_rows + [
        MandiRow(crop=f"फसल {i}", min_price=1000 + i, max_price=2000 + i) for i in range(11)
    ]

    a = await render_pamphlet(short)
    b = await render_pamphlet(long_)

    assert b.body_px < a.body_px, "table did not shrink"
    assert not b.needs_tightening
