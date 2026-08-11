"""Reporter identities.

The product is meant to work for any reporter, so nothing here is hardcoded into
templates or the pipeline — this is seed data, and `reporter_for()` is the seam
where a real lookup goes when a second town comes on board.
"""

from __future__ import annotations

import logging
from pathlib import Path

from app.render.models import Reporter

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
REPORTER_DIR = ROOT / "asset" / "reporter"
FALLBACK_PHOTO = ROOT / "asset" / "reference" / "photos" / "reporter.jpg"

# PNG first: a cut-out with real transparency is what this slot wants, and it
# beats any rectangular crop sitting on the navy strip.
PHOTO_EXTENSIONS = (".png", ".webp", ".jpg", ".jpeg")


def _photo(stem: str = "rakesh-vyas") -> str:
    """Find the reporter cut-out by stem, whatever extension it was saved with.
    Falls back loudly rather than rendering a broken image box."""
    for extension in PHOTO_EXTENSIONS:
        candidate = REPORTER_DIR / f"{stem}{extension}"
        if candidate.exists():
            return str(candidate)

    log.warning(
        "no reporter photo at %s/%s.{png,webp,jpg} — using the sample crop",
        REPORTER_DIR,
        stem,
    )
    return str(FALLBACK_PHOTO)


# Confirmed by the client, 2026-08-12.
PACHEWAR_EXPRESS = Reporter(
    brand_name="पचेवर एक्सप्रेस",
    brand_suffix="NEWS",
    name="राकेश व्यास",
    designation="पत्रकार",
    place="पचेवर",
    badge_text="पचेवर एक्सप्रेस",
    photo=_photo(),
    # ── still placeholders, awaiting the client ──────────────────────────────
    tagline="पचेवर और आसपास की हर खबर, सबसे पहले",
    phone="90000 00000",
    channel_link="whatsapp.com/channel/example",
)

DEFAULT_REPORTER = PACHEWAR_EXPRESS


def reporter_for(wa_id: str) -> Reporter:
    """Which reporter a message belongs to. One reporter today; this becomes a
    `reporters` table lookup keyed on WhatsApp id when the franchise happens."""
    return DEFAULT_REPORTER
