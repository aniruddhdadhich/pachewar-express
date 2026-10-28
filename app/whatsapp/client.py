"""WhatsApp Cloud API client.

Meta's official API, not browser automation — legitimate and free at our volume.
Sending an image is two calls: upload the bytes to /media for an id, then send
that id. There is no way to POST raw image bytes into a message.
"""

from __future__ import annotations

import hashlib
import hmac
import io
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx
from PIL import Image

from app.config import settings

GRAPH = "https://graph.facebook.com"

# Cloud API rejects images over 5MB. A 2160x3840 pamphlet PNG routinely exceeds
# that — four detailed photos, or the newsprint theme's paper grain, which is
# noise and therefore incompressible — so every image goes out as JPEG.
JPEG_QUALITY = 92


def as_jpeg(image: bytes) -> bytes:
    """Re-encode for WhatsApp. It re-encodes every image to JPEG on delivery
    anyway, so sending one costs the reader nothing and cuts the upload ~4x."""
    with Image.open(io.BytesIO(image)) as im:
        if im.format == "JPEG":
            return image
        out = io.BytesIO()
        # 4:4:4 chroma keeps the red headline and the leheriya edges crisp;
        # the default 4:2:0 smears saturated colour against the paper.
        im.convert("RGB").save(out, "JPEG", quality=JPEG_QUALITY, subsampling=0, optimize=True)
        return out.getvalue()


@dataclass(slots=True)
class Button:
    id: str
    title: str  # WhatsApp hard-limits this to 20 characters


class WhatsAppClient(Protocol):
    async def send_text(self, to: str, body: str) -> str: ...
    async def send_image(self, to: str, image: bytes, caption: str | None = None) -> str: ...
    async def send_buttons(self, to: str, body: str, buttons: list[Button]) -> str: ...
    async def download_media(self, media_id: str) -> bytes: ...


class CloudAPIClient:
    def __init__(self, token: str, phone_number_id: str, api_version: str) -> None:
        self._token = token
        self._pnid = phone_number_id
        self._base = f"{GRAPH}/{api_version}"

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token}"}

    async def _post_message(self, payload: dict[str, Any]) -> str:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                f"{self._base}/{self._pnid}/messages",
                headers=self._headers,
                json={"messaging_product": "whatsapp", **payload},
            )
            r.raise_for_status()
            return r.json()["messages"][0]["id"]

    async def send_text(self, to: str, body: str) -> str:
        return await self._post_message(
            {"to": to, "type": "text", "text": {"body": body, "preview_url": False}}
        )

    async def upload_media(self, data: bytes, mime_type: str = "image/jpeg") -> str:
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(
                f"{self._base}/{self._pnid}/media",
                headers=self._headers,
                files={"file": ("pamphlet.jpg", data, mime_type)},
                data={"messaging_product": "whatsapp", "type": mime_type},
            )
            r.raise_for_status()
            return r.json()["id"]

    async def send_image(self, to: str, image: bytes, caption: str | None = None) -> str:
        media_id = await self.upload_media(as_jpeg(image))
        image_payload: dict[str, Any] = {"id": media_id}
        if caption:
            image_payload["caption"] = caption
        return await self._post_message({"to": to, "type": "image", "image": image_payload})

    async def send_buttons(self, to: str, body: str, buttons: list[Button]) -> str:
        return await self._post_message(
            {
                "to": to,
                "type": "interactive",
                "interactive": {
                    "type": "button",
                    "body": {"text": body},
                    "action": {
                        "buttons": [
                            {"type": "reply", "reply": {"id": b.id, "title": b.title[:20]}}
                            for b in buttons
                        ]
                    },
                },
            }
        )

    async def download_media(self, media_id: str) -> bytes:
        """Two hops: resolve the id to a short-lived URL, then fetch it. The
        binary fetch also needs the bearer token."""
        async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
            meta = await client.get(f"{self._base}/{media_id}", headers=self._headers)
            meta.raise_for_status()
            blob = await client.get(meta.json()["url"], headers=self._headers)
            blob.raise_for_status()
            return blob.content


@dataclass
class Sent:
    to: str
    kind: str
    body: str | None = None
    image: bytes | None = None
    buttons: list[Button] = field(default_factory=list)


class FakeWhatsAppClient:
    """Records outbound messages instead of calling Meta, and serves inbound
    media from a dict. Lets the whole loop run with no credentials."""

    def __init__(self, media: dict[str, bytes] | None = None) -> None:
        self.sent: list[Sent] = []
        self.media = media or {}
        self._n = 0

    def _id(self) -> str:
        self._n += 1
        return f"fake.msg.{self._n}"

    async def send_text(self, to: str, body: str) -> str:
        self.sent.append(Sent(to, "text", body=body))
        return self._id()

    async def send_image(self, to: str, image: bytes, caption: str | None = None) -> str:
        self.sent.append(Sent(to, "image", body=caption, image=image))
        return self._id()

    async def send_buttons(self, to: str, body: str, buttons: list[Button]) -> str:
        self.sent.append(Sent(to, "buttons", body=body, buttons=list(buttons)))
        return self._id()

    async def download_media(self, media_id: str) -> bytes:
        if media_id not in self.media:
            raise KeyError(f"no fake media registered for {media_id!r}")
        return self.media[media_id]


def verify_signature(body: bytes, signature_header: str | None, app_secret: str) -> bool:
    """Validate X-Hub-Signature-256. Anyone can POST to a public webhook."""
    if not app_secret:
        return True  # not yet provisioned; see CLAUDE.md §9
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.removeprefix("sha256="))


def get_client() -> WhatsAppClient:
    if settings.use_fake_whatsapp:
        return FakeWhatsAppClient()
    return CloudAPIClient(settings.wa_token, settings.wa_phone_number_id, settings.wa_api_version)
