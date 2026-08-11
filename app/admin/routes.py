"""Advertiser admin.

For him (the operator), not for the reporter — the reporter never leaves
WhatsApp. Add an advertiser, set a date range, and the block composes into every
pamphlet in that window automatically.

No auth yet: this must not be exposed publicly as-is.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import HTMLResponse

from app.ads.models import AdvertiserRecord, SlotType
from app.ads.ratecard import render_ratecard
from app.ads.repository import repository
from app.render.samples import SAMPLE_REPORTER

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/advertisers")
async def list_advertisers(include_expired: bool = True) -> list[AdvertiserRecord]:
    return repository.list(include_expired=include_expired)


@router.post("/advertisers", status_code=201)
async def create_advertiser(record: AdvertiserRecord) -> AdvertiserRecord:
    return repository.add(record)


@router.get("/advertisers/{advertiser_id}")
async def get_advertiser(advertiser_id: str) -> AdvertiserRecord:
    if (record := repository.get(advertiser_id)) is None:
        raise HTTPException(404, "advertiser not found")
    return record


@router.patch("/advertisers/{advertiser_id}")
async def update_advertiser(advertiser_id: str, fields: dict) -> AdvertiserRecord:
    try:
        return repository.update(advertiser_id, **fields)
    except KeyError:
        raise HTTPException(404, "advertiser not found") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.delete("/advertisers/{advertiser_id}", status_code=204)
async def delete_advertiser(advertiser_id: str) -> None:
    if not repository.delete(advertiser_id):
        raise HTTPException(404, "advertiser not found")


@router.get("/schedule")
async def schedule(day: date | None = None) -> dict:
    """What runs on a given day, and which creative actually wins the slot."""
    day = day or date.today()
    return {
        "date": day,
        "active": repository.active_on(day),
        "footer_creative": repository.creative_for(day, SlotType.FOOTER),
    }


@router.get("/ratecard.png")
async def ratecard() -> Response:
    png = await render_ratecard(SAMPLE_REPORTER)
    return Response(content=png, media_type="image/png")


@router.get("", response_class=HTMLResponse)
async def index() -> str:
    """Deliberately minimal — enough to see state and add a row, nothing more."""
    rows = "".join(
        f"<tr><td>{r.name}</td><td>{r.slot_type.value}</td>"
        f"<td>{r.active_from} → {r.active_to}</td>"
        f"<td>₹{r.rate:,} {r.rate_period.value}</td>"
        f"<td>{'चालू' if r.runs_on(date.today()) else '—'}</td></tr>"
        for r in repository.list()
    ) or '<tr><td colspan="5">कोई विज्ञापनदाता नहीं</td></tr>'

    return f"""
<h1>विज्ञापनदाता</h1>
<p>आज: {date.today()} · कुल: {len(repository)}</p>
<table border="1" cellpadding="8" cellspacing="0">
<tr><th>नाम</th><th>स्लॉट</th><th>अवधि</th><th>दर</th><th>आज</th></tr>
{rows}
</table>
<p><a href="/admin/ratecard.png">दर सूची (PNG)</a> ·
   <a href="/admin/schedule">आज का शेड्यूल (JSON)</a> ·
   <a href="/docs">API</a></p>
"""
