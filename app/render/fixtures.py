"""Synthetic test photos.

The old fixtures were crops of a reference pamphlet. That reference is gone, so
these are generated instead — which is better anyway: the aspect ratios are
chosen to be hostile. A pamphlet must show every photo *complete*, so the
fixtures deliberately include a tall portrait, a wide landscape and a square,
and any cropping bug shows up immediately as a missing number or corner mark.

Written to out/_fixtures/ on first use, not committed.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[2] / "out" / "_fixtures"

# (width, height, base colour). Shapes a real phone camera actually produces,
# plus a panorama that no amount of cropping could survive intact.
SHAPES: list[tuple[int, int, tuple[int, int, int]]] = [
    (1200, 1600, (38, 86, 138)),    # 3:4 portrait — the common phone shot
    (1920, 1080, (142, 72, 38)),    # 16:9 landscape
    (1080, 1080, (46, 112, 70)),    # square
    (1600, 760, (104, 48, 120)),    # wide panorama
]


def _draw(path: Path, w: int, h: int, rgb: tuple[int, int, int], label: str) -> None:
    img = Image.new("RGB", (w, h), rgb)
    d = ImageDraw.Draw(img)

    # A diagonal wash so the image is not a flat colour, and the contain-fit
    # letterbox backdrop has something to blur.
    for i in range(0, w + h, 46):
        d.line([(i, 0), (i - h, h)], fill=tuple(min(255, c + 34) for c in rgb), width=16)

    # Corner marks: if any corner is missing from a render, the photo was cropped.
    arm, pad, edge = min(w, h) // 9, min(w, h) // 22, 11
    for cx, cy, dx, dy in (
        (pad, pad, 1, 1), (w - pad, pad, -1, 1),
        (pad, h - pad, 1, -1), (w - pad, h - pad, -1, -1),
    ):
        d.line([(cx, cy), (cx + dx * arm, cy)], fill=(255, 255, 255), width=edge)
        d.line([(cx, cy), (cx, cy + dy * arm)], fill=(255, 255, 255), width=edge)

    # The label, big enough to read in a thumbnail. Default bitmap font scaled
    # up — no font file needed, so this never depends on the font stack.
    size = min(w, h) // 3
    tile = Image.new("RGB", (len(label) * 6 + 4, 11), rgb)
    ImageDraw.Draw(tile).text((2, 1), label, fill=(255, 255, 255))
    tile = tile.resize((size * len(label) // 2, size), Image.NEAREST)
    img.paste(tile, ((w - tile.width) // 2, (h - tile.height) // 2))

    d.rectangle([0, 0, w - 1, h - 1], outline=(255, 255, 255), width=6)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, quality=90)


def photo_paths(count: int) -> list[Path]:
    """`count` fixture photos, generated on first call and cached on disk."""
    paths = []
    for i in range(count):
        w, h, rgb = SHAPES[i % len(SHAPES)]
        p = OUT / f"fixture_{i + 1}_{w}x{h}.jpg"
        if not p.exists():
            _draw(p, w, h, rgb, str(i + 1))
        paths.append(p)
    return paths


def portrait_path() -> Path:
    """A single portrait for the card templates (shraddhanjali / badhai)."""
    p = OUT / "fixture_portrait.jpg"
    if not p.exists():
        _draw(p, 900, 1200, (74, 74, 86), "P")
    return p
