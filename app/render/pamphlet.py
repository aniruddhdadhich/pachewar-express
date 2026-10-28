"""Pamphlet rendering: Jinja2 -> Chromium -> element.screenshot().

A real browser engine is non-negotiable here — Devanagari needs proper text
shaping (matra repositioning, conjuncts, shirorekha joins) and Chromium's
HarfBuzz is what gets it right. See CLAUDE.md §3 for the rejected alternatives.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.config import settings
from app.render.browser import pool
from app.render.models import NEWS_CATEGORIES, Pamphlet

TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "templates"
STATIC_DIR = TEMPLATE_DIR / "static"

_env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(["html"]),
)


@dataclass(slots=True)
class RenderResult:
    png: bytes
    path: Path | None
    # False means the text still overflowed at the minimum font size, and the
    # prose must go back to the LLM to be tightened. Never crop, never break.
    body_fits: bool
    headline_fits: bool
    body_px: float
    headline_px: float

    @property
    def needs_tightening(self) -> bool:
        return not (self.body_fits and self.headline_fits)


def template_for(p: Pamphlet) -> str:
    """News stories go through the configured theme; cards and tables (which a
    theme doesn't lay out) keep their category's own template."""
    if p.item.category in NEWS_CATEGORIES:
        return f"themes/{settings.pamphlet_theme}.html"
    return f"pamphlet/{p.item.category.value}.html"


def render_html(p: Pamphlet, template: str | None = None) -> str:
    """`template` overrides the choice — used to render one story through every
    theme for side-by-side comparison."""
    name = template or template_for(p)
    return _env.get_template(name).render(p=p, static=STATIC_DIR.as_uri())


async def render_pamphlet(
    p: Pamphlet, out_path: Path | None = None, template: str | None = None
) -> RenderResult:
    html = render_html(p, template)

    # Served from a real file:// URL rather than set_content, so that the
    # file:// font and photo subresources resolve under the same scheme.
    with tempfile.TemporaryDirectory() as tmp:
        page_file = Path(tmp) / "pamphlet.html"
        page_file.write_text(html, encoding="utf-8")

        async with pool.page() as page:
            await page.goto(page_file.as_uri(), wait_until="load")
            await page.evaluate("() => document.fonts.ready")
            fit = await page.evaluate("() => window.__fit()")

            element = await page.query_selector("#pamphlet")
            assert element is not None, "#pamphlet missing from template"
            png = await element.screenshot(type="png")

    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(png)

    return RenderResult(
        png=png,
        path=out_path,
        body_fits=bool(fit["body"]),
        headline_fits=bool(fit["headline"]),
        body_px=float(fit["body_px"]),
        headline_px=float(fit["headline_px"]),
    )
