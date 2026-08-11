"""Rate card generation.

The point of this is commercial, not technical: he already sells ads for the
newspaper on commission. He can only sell his own inventory once it has names
and prices. Rendered at pamphlet size so he can send it on WhatsApp.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from app.config import settings
from app.render.browser import pool
from app.render.models import Reporter
from app.render.pamphlet import STATIC_DIR, _env


@dataclass(slots=True)
class RateCardSlot:
    name: str
    description: str
    rate: int
    period: str


# Default inventory, matching the slots in CLAUDE.md §"Ad system".
#
# PLACEHOLDER PRICES. The client sets rates, not us — he knows the local market.
# The slot *names and descriptions* are the real product definition; the numbers
# are there so the card renders. Do not treat them as researched figures.
DEFAULT_SLOTS = [
    RateCardSlot(
        name="फुटर विज्ञापन",
        description="हर पम्फलेट के नीचे आपका ब्लॉक — पूरे महीने, प्रतिदिन",
        rate=1500,
        period="प्रति माह",
    ),
    RateCardSlot(
        name="पूर्ण प्रायोजक",
        description="एक दिन या किसी आयोजन का पूरा पम्फलेट आपके नाम",
        rate=800,
        period="प्रति दिन",
    ),
    RateCardSlot(
        name="श्रद्धांजलि कार्ड",
        description="फोटो सहित श्रद्धांजलि, आपके परिवार के नाम से",
        rate=300,
        period="प्रति कार्ड",
    ),
    RateCardSlot(
        name="बधाई कार्ड",
        description="जन्मदिन, वर्षगांठ, चयन या उपलब्धि की बधाई",
        rate=300,
        period="प्रति कार्ड",
    ),
    RateCardSlot(
        name="जनप्रतिनिधि पैकेज",
        description="विकास कार्यों का कवरेज — मासिक अनुबंध",
        rate=5000,
        period="प्रति माह",
    ),
]


def describe_reach() -> str:
    """Only the channels that actually publish today. An advertiser told they're
    getting Instagram must actually get Instagram."""
    names = ["व्हाट्सएप चैनल और ग्रुप"]
    if settings.enable_facebook:
        names.append("फेसबुक")
    if settings.enable_instagram:
        names.append("इंस्टाग्राम")
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} और {names[-1]}"


def render_ratecard_html(reporter: Reporter, slots: list[RateCardSlot] | None = None) -> str:
    template = _env.get_template("ratecard.html")
    return template.render(
        reporter=reporter,
        slots=slots or DEFAULT_SLOTS,
        reach=describe_reach(),
        static=STATIC_DIR.as_uri(),
    )


async def render_ratecard(
    reporter: Reporter,
    slots: list[RateCardSlot] | None = None,
    out_path: Path | None = None,
) -> bytes:
    html = render_ratecard_html(reporter, slots)

    with tempfile.TemporaryDirectory() as tmp:
        page_file = Path(tmp) / "ratecard.html"
        page_file.write_text(html, encoding="utf-8")

        async with pool.page() as page:
            await page.goto(page_file.as_uri(), wait_until="load")
            await page.evaluate("() => document.fonts.ready")
            element = await page.query_selector("#pamphlet")
            assert element is not None
            png = await element.screenshot(type="png")

    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(png)
    return png
