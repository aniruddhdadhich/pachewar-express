"""Render the same story through every pamphlet theme, side by side.

    python scripts/themes.py                       # your out/try photos + story
    python scripts/themes.py --photos a.jpg b.jpg c.jpg
    python scripts/themes.py --only akhbaar_leheriya

Writes out/themes/<theme>__<story>.png and a contact sheet,
out/themes/_sheet.png: one column per theme, one row per story.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image  # noqa: E402

from app.render.browser import pool  # noqa: E402
from app.render.fixtures import photo_paths  # noqa: E402
from app.render.models import NewsItem, Pamphlet, Photo  # noqa: E402
from app.render.pamphlet import render_pamphlet  # noqa: E402
from app.render.samples import BODY_LONG  # noqa: E402
from app.reporters import DEFAULT_REPORTER  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "themes"
THEMES = sorted(p.stem for p in (ROOT / "app/templates/themes").glob("*.html") if not p.stem.startswith("_"))

# His own test story, as he dictated it.
STORY_SHORT = (
    "बनारस में बाबा आयुषानंद का अवतरण, धरती हुई पावन",
    "श्री श्री १००८ बाबा आयुषानंद का बनारस की धरती पर अवतरण हुआ। उनके आगमन से "
    "बनारस की धरती पावन हो गई। श्रद्धालुओं ने बाबा के दर्शनों को हेली धूमकेतु से भी "
    "अधिक दुर्लभ बताया।",
    "बनारस",
)
# A long, ordinary story — the case that breaks layouts.
STORY_LONG = (
    "ग्राम पंचायत में वृक्षारोपण, ग्यारह हजार पौधे लगाए",
    BODY_LONG,
    "पचेवर",
)


def pamphlet(story, photos: list[Path]) -> Pamphlet:
    headline, body, place = story
    return Pamphlet(
        reporter=DEFAULT_REPORTER,
        item=NewsItem(
            headline=headline, body=body, location_tag=place,
            published_on=date.today(),
            photos=[Photo(src=str(p)) for p in photos],
        ),
    )


def sheet(paths: list[Path], cols: int, target: Path) -> None:
    thumbs = [Image.open(p).resize((540, 960), Image.LANCZOS) for p in paths]
    rows = (len(thumbs) + cols - 1) // cols
    gap = 24
    img = Image.new("RGB", (cols * 540 + (cols + 1) * gap, rows * 960 + (rows + 1) * gap), (200, 200, 200))
    for i, t in enumerate(thumbs):
        r, c = divmod(i, cols)
        img.paste(t, (gap + c * (540 + gap), gap + r * (960 + gap)))
    img.save(target)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", nargs="*", type=Path)
    ap.add_argument("--only", help="render just this theme, e.g. akhbaar_leheriya")
    args = ap.parse_args()

    # The most recent try_real.py run, whatever extension it saved — an older
    # run may have left synthetic fixtures behind under another extension.
    tried = sorted((ROOT / "out/try").glob("photo_*.*"), key=lambda q: q.stat().st_mtime)
    latest = {}
    for q in tried:
        latest[q.stem] = q   # later runs overwrite earlier ones per slot
    mine = args.photos or [latest[k] for k in sorted(latest)]
    if not mine:
        mine = photo_paths(2)
    stories = [("short", STORY_SHORT, mine), ("long3", STORY_LONG, photo_paths(3))]
    themes = [args.only] if args.only else THEMES

    OUT.mkdir(parents=True, exist_ok=True)
    try:
        for theme in themes:
            for tag, story, photos in stories:
                r = await render_pamphlet(
                    pamphlet(story, photos), template=f"themes/{theme}.html")
                path = OUT / f"{theme}__{tag}.png"
                path.write_bytes(r.png)
                flag = "  !! OVERFLOWS" if r.needs_tightening else ""
                print(f"{theme:18} {tag:6} headline {r.headline_px:5.1f}px  body {r.body_px:5.1f}px{flag}")
    finally:
        await pool.stop()

    # One column per theme, one row per story.
    by_story = [OUT / f"{c}__{t}.png" for t, _, _ in stories for c in themes]
    sheet(by_story, cols=len(themes), target=OUT / "_sheet.png")
    print(f"\nsheet -> {OUT / '_sheet.png'}")


if __name__ == "__main__":
    asyncio.run(main())
