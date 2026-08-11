"""Instagram publishing via the Meta Graph API.

Two steps, not one: create a media container, then publish it. The container is
processed asynchronously — Instagram fetches the image from `image_url` on its
own servers — so between the two calls we poll until it reports FINISHED.

Publishing requires an Instagram Business/Creator account linked to a Facebook
Page. Personal profiles have no publishing API at all (CLAUDE.md §3).
"""

from __future__ import annotations

import asyncio
import logging

import httpx

from app.config import settings
from app.publish.base import Platform, PublishError

log = logging.getLogger(__name__)

GRAPH = "https://graph.facebook.com"

CONTAINER_POLL_INTERVAL = 2.0
CONTAINER_POLL_ATTEMPTS = 15  # ~30s; container processing is usually a few seconds


class InstagramPublisher:
    platform = Platform.INSTAGRAM

    def __init__(self, ig_user_id: str, token: str, api_version: str = "v21.0") -> None:
        self._ig = ig_user_id
        self._token = token
        self._base = f"{GRAPH}/{api_version}"

    async def publish(self, image_url: str, caption: str) -> str:
        async with httpx.AsyncClient(timeout=90) as client:
            container_id = await self._create_container(client, image_url, caption)
            await self._await_container(client, container_id)
            return await self._publish_container(client, container_id)

    async def _create_container(
        self, client: httpx.AsyncClient, image_url: str, caption: str
    ) -> str:
        response = await client.post(
            f"{self._base}/{self._ig}/media",
            data={"image_url": image_url, "caption": caption, "access_token": self._token},
        )
        _raise_for_graph(response)
        return response.json()["id"]

    async def _await_container(self, client: httpx.AsyncClient, container_id: str) -> None:
        for _ in range(CONTAINER_POLL_ATTEMPTS):
            response = await client.get(
                f"{self._base}/{container_id}",
                params={"fields": "status_code,status", "access_token": self._token},
            )
            _raise_for_graph(response)
            payload = response.json()
            status = payload.get("status_code")

            if status == "FINISHED":
                return
            if status in ("ERROR", "EXPIRED"):
                raise PublishError(
                    f"container {container_id} became {status}: {payload.get('status')}"
                )
            await asyncio.sleep(CONTAINER_POLL_INTERVAL)

        raise PublishError(f"container {container_id} not ready in time", transient=True)

    async def _publish_container(self, client: httpx.AsyncClient, container_id: str) -> str:
        response = await client.post(
            f"{self._base}/{self._ig}/media_publish",
            data={"creation_id": container_id, "access_token": self._token},
        )
        _raise_for_graph(response)
        return response.json()["id"]


class FakeInstagramPublisher:
    platform = Platform.INSTAGRAM

    def __init__(self, fail_times: int = 0) -> None:
        self.calls: list[tuple[str, str]] = []
        self._fail_times = fail_times

    async def publish(self, image_url: str, caption: str) -> str:
        self.calls.append((image_url, caption))
        if self._fail_times > 0:
            self._fail_times -= 1
            raise PublishError("simulated rate limit", transient=True)
        return f"ig_{len(self.calls)}"


def _raise_for_graph(response: httpx.Response) -> None:
    """Graph API returns 200 with an `error` object about as often as a 4xx."""
    transient = response.status_code >= 500 or response.status_code == 429
    try:
        payload = response.json()
    except ValueError:
        payload = {}

    if error := payload.get("error"):
        # 4 = app rate limit, 17 = user rate limit, 2 = transient Graph failure.
        code = error.get("code")
        raise PublishError(
            f"{error.get('type')}: {error.get('message')} (code {code})",
            transient=transient or code in (1, 2, 4, 17, 341),
        )
    if response.status_code >= 400:
        raise PublishError(f"HTTP {response.status_code}: {response.text[:200]}",
                           transient=transient)


def get_instagram_publisher() -> InstagramPublisher | FakeInstagramPublisher:
    if settings.use_fake_instagram:
        return FakeInstagramPublisher()
    return InstagramPublisher(
        settings.meta_ig_user_id, settings.meta_page_token, settings.wa_api_version
    )
