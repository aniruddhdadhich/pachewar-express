"""Render a pamphlet from YOUR OWN photos and voice note, with no WhatsApp and
no deploy. This is the fast loop for judging the design.

    # photos + a real voice note (transcribed by Gemini, same as production)
    python scripts/try_real.py photo1.jpg photo2.jpg --voice note.ogg

    # photos + typed Hindi, when you don't want to record anything
    python scripts/try_real.py photo1.jpg --text "आज पचेवर में ..."

    # skip the LLM entirely and set the words yourself — pure layout test
    python scripts/try_real.py photo1.jpg --headline "..." --body "..."

Photos go through the same ingest as production (EXIF rotation baked in,
metadata stripped, downscaled), so what you see is what he would get.

Writes out/try/pamphlet.png and prints the transcript and the fitted font sizes.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline.glossary import glossary as default_glossary  # noqa: E402
from app.pipeline.llm import get_cleaner  # noqa: E402
from app.pipeline.stt import get_transcriber  # noqa: E402
from app.render.browser import pool  # noqa: E402
from app.render.models import Category, NewsItem, Pamphlet, Photo  # noqa: E402
from app.render.pamphlet import render_pamphlet  # noqa: E402
from app.reporters import DEFAULT_REPORTER  # noqa: E402
from app.store.media import normalise_photo  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "out" / "try"

# Audio container -> mime type. WhatsApp voice notes arrive as .ogg (opus);
# a note recorded on the phone's own recorder is usually .m4a.
MIME = {
    ".ogg": "audio/ogg", ".oga": "audio/ogg", ".opus": "audio/ogg",
    ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".aac": "audio/aac",
    ".mp3": "audio/mpeg", ".wav": "audio/wav", ".amr": "audio/amr",
}


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("photos", nargs="*", type=Path, help="0-4 image files")
    ap.add_argument("--voice", type=Path, help="voice note to transcribe")
    ap.add_argument("--text", help="typed Hindi instead of a voice note")
    ap.add_argument("--headline", help="set the headline directly, no LLM")
    ap.add_argument("--body", help="set the body directly, no LLM")
    ap.add_argument("--category", default=None, help=f"one of: {[c.value for c in Category]}")
    ap.add_argument("--place", default=None, help="location chip, e.g. पचेवर")
    args = ap.parse_args()

    if len(args.photos) > 4:
        print(f"!! {len(args.photos)} photos — the pamphlet takes at most 4.")
        return 1
    for photo in args.photos:
        if not photo.exists():
            print(f"!! no such file: {photo}")
            return 1

    OUT.mkdir(parents=True, exist_ok=True)

    # ── photos: identical ingest to the live bot ─────────────────────────────
    paths = []
    for i, src in enumerate(args.photos, start=1):
        dst = OUT / f"photo_{i}{src.suffix.lower() or '.jpg'}"
        dst.write_bytes(normalise_photo(src.read_bytes()))
        paths.append(dst)
        print(f"   photo {i}: {src.name} -> {dst.name}")

    # ── words ────────────────────────────────────────────────────────────────
    headline, body, category, place = args.headline, args.body, None, args.place

    if not (headline and body):
        transcript = args.text
        if args.voice:
            if not args.voice.exists():
                print(f"!! no such file: {args.voice}")
                return 1
            mime = MIME.get(args.voice.suffix.lower(), "audio/ogg")
            print(f"\n   transcribing {args.voice.name} ({mime}) ...")
            transcriber = get_transcriber()
            print(f"   transcriber: {type(transcriber).__name__}")
            transcript = await transcriber.transcribe(args.voice.read_bytes(), mime)
            print(f"\n   [ट्रांसक्रिप्ट] {transcript}")

        if not transcript:
            print("!! give me one of --voice, --text, or both --headline and --body")
            return 1

        cleaner = get_cleaner(default_glossary)
        print(f"\n   cleaner: {type(cleaner).__name__}")
        news = await cleaner.clean(transcript)
        headline = headline or news.headline
        body = body or news.body
        category = news.category
        place = place or news.location_tag
        print(f"   [शीर्षक]  {headline}")
        print(f"   [श्रेणी]   {category.value}")
        print(f"   [स्थान]    {place}")

    if args.category:
        category = Category(args.category)
    category = category or Category.GENERAL
    # A photo-less news category would fail validation; fall back rather than
    # blowing up on what is meant to be a quick look at the design.
    if not paths and category in (Category.GENERAL, Category.CRIME, Category.POLITICS):
        print("\n!! no photos given — news categories need at least one. Pass an image.")
        return 1

    pamphlet = Pamphlet(
        reporter=DEFAULT_REPORTER,
        item=NewsItem(
            headline=headline,
            body=body or "",
            location_tag=place,
            category=category,
            published_on=date.today(),
            photos=[Photo(src=str(p)) for p in paths],
        ),
        # No advertiser: the footer is sold inventory, off unless a day is sold.
        advertiser=None,
    )

    result = await render_pamphlet(pamphlet)
    target = OUT / "pamphlet.png"
    target.write_bytes(result.png)
    await pool.stop()

    print(f"\n   headline fitted at {result.headline_px:.1f}px")
    print(f"   body     fitted at {result.body_px:.1f}px")
    if result.needs_tightening:
        print("   !! body still overflows at the floor — live, this goes back to the LLM")
    print(f"\n   {len(result.png) // 1024} KB -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
