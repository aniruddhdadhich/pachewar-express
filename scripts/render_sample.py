"""Local render harness — no WhatsApp, no API keys, no network.

    python scripts/render_sample.py            # the 3-photo reference variant
    python scripts/render_sample.py --all      # every collage + body-length case
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.render.browser import pool  # noqa: E402
from app.reporters import DEFAULT_REPORTER  # noqa: E402
from app.render.pamphlet import render_pamphlet  # noqa: E402
from app.render.samples import (  # noqa: E402
    BODY_LONG,
    BODY_MEDIUM,
    BODY_SHORT,
    CATEGORY_SAMPLES,
    CONJUNCT_PROBE,
    sample_pamphlet,
)

OUT = Path(__file__).resolve().parents[1] / "out"


async def one(name: str, pamphlet, results: list) -> None:
    # Preview the real product, not the test fixture: samples.py keeps
    # placeholder brand values because the tests depend on them, but this script
    # exists to show what actually ships.
    pamphlet.reporter = DEFAULT_REPORTER
    r = await render_pamphlet(pamphlet, OUT / f"{name}.png")
    flag = "  <-- OVERFLOWS AT FLOOR, tighten prose" if r.needs_tightening else ""
    results.append((name, r))
    print(
        f"{name:22s} {len(r.png) / 1024:7.0f} KB   "
        f"headline {r.headline_px:4.1f}px   body {r.body_px:4.1f}px{flag}"
    )


async def main(render_all: bool) -> None:
    await pool.start()
    results: list = []
    try:
        await one("reference_3photo", sample_pamphlet(3), results)

        if render_all:
            for category, build in CATEGORY_SAMPLES.items():
                await one(f"category_{category.value}", build(), results)
            for n in (1, 2, 4):
                await one(f"collage_{n}photo", sample_pamphlet(n), results)
            await one("body_short", sample_pamphlet(3, body=BODY_SHORT), results)
            await one("body_medium", sample_pamphlet(3, body=BODY_MEDIUM), results)
            await one("body_long", sample_pamphlet(3, body=BODY_LONG), results)
            await one("no_advertiser", sample_pamphlet(3, with_ad=False), results)
            await one(
                "conjunct_probe",
                sample_pamphlet(3, body=CONJUNCT_PROBE, headline=CONJUNCT_PROBE),
                results,
            )
    finally:
        await pool.stop()

    print(f"\nWrote {len(results)} PNG(s) to {OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="render every variant")
    args = ap.parse_args()
    asyncio.run(main(args.all))
