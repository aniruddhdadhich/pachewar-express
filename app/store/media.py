"""Media ingest and local storage.

Supabase Storage replaces the filesystem later; the call sites shouldn't change.

Phone photos arrive rotated — orientation lives in EXIF, and Chromium honours it
inconsistently once the image is scaled inside a CSS grid cell. So we bake the
rotation into the pixels on ingest and strip EXIF (pitfall #4).
"""

from __future__ import annotations

import io
import uuid
from pathlib import Path

from PIL import Image, ImageOps

from app.config import settings

# Source photos never need more than this on the long edge — the largest collage
# cell is ~1060x980 CSS px at 2x. Keeps storage and render time down.
MAX_EDGE = 2000


def _ensure(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def normalise_photo(data: bytes) -> bytes:
    """Apply EXIF rotation, drop metadata, downscale, re-encode as JPEG."""
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im)  # rotation baked into pixels
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        im.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)

        out = io.BytesIO()
        im.save(out, format="JPEG", quality=88, optimize=True)
        return out.getvalue()


def save_photo(data: bytes, sender: str) -> Path:
    directory = _ensure(settings.media_dir / sender)
    path = directory / f"{uuid.uuid4().hex}.jpg"
    path.write_bytes(normalise_photo(data))
    return path


def save_render(png: bytes, sender: str) -> Path:
    directory = _ensure(settings.render_dir / sender)
    path = directory / f"{uuid.uuid4().hex}.png"
    path.write_bytes(png)
    return path
