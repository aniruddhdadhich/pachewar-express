"""Public object storage.

This is a hard dependency of Instagram publishing, not a convenience. The
Instagram Graph API accepts only `image_url` — a publicly reachable HTTPS URL
it fetches server-side. There is no endpoint that takes image bytes. A pamphlet
sitting on the app's local disk cannot be published to Instagram at all.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Protocol

import httpx

from app.config import settings


class PublicStorage(Protocol):
    async def upload_render(self, png: bytes, name: str | None = None) -> str:
        """Store the PNG and return a public HTTPS URL."""
        ...


class SupabaseStorage:
    def __init__(self, url: str, service_key: str, bucket: str) -> None:
        self._base = url.rstrip("/")
        self._key = service_key
        self._bucket = bucket

    def _path(self, name: str | None) -> str:
        # Date-partitioned so the bucket stays browsable as volume grows.
        return f"{date.today():%Y/%m}/{name or uuid.uuid4().hex}.png"

    async def upload_render(self, png: bytes, name: str | None = None) -> str:
        path = self._path(name)
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{self._base}/storage/v1/object/{self._bucket}/{path}",
                headers={
                    "Authorization": f"Bearer {self._key}",
                    "Content-Type": "image/png",
                    "x-upsert": "true",
                },
                content=png,
            )
            response.raise_for_status()
        # Requires the bucket to be public; Meta fetches this URL unauthenticated.
        return f"{self._base}/storage/v1/object/public/{self._bucket}/{path}"


class FakePublicStorage:
    """Hands back a plausible URL without uploading. Anything downstream that
    actually dereferences the URL will fail — which is the point: it makes the
    missing bucket visible rather than silently "working"."""

    def __init__(self) -> None:
        self.uploaded: list[bytes] = []

    async def upload_render(self, png: bytes, name: str | None = None) -> str:
        self.uploaded.append(png)
        return f"https://fake.storage.invalid/pamphlets/{name or uuid.uuid4().hex}.png"


def get_storage() -> PublicStorage:
    if settings.use_fake_storage:
        return FakePublicStorage()
    return SupabaseStorage(
        settings.supabase_url, settings.supabase_service_key, settings.supabase_bucket
    )
