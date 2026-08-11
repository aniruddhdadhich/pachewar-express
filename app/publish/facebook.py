"""Facebook Page publishing via the Meta Graph API.

Simpler than Instagram: a Page photo post is one call. Note it needs a *Page*
access token, not the WhatsApp token and not a user token.
"""

from __future__ import annotations

import httpx

from app.config import settings
from app.publish.base import Platform, PublishError
from app.publish.instagram import GRAPH, _raise_for_graph


class FacebookPublisher:
    platform = Platform.FACEBOOK

    def __init__(self, page_id: str, token: str, api_version: str = "v21.0") -> None:
        self._page = page_id
        self._token = token
        self._base = f"{GRAPH}/{api_version}"

    async def publish(self, image_url: str, caption: str) -> str:
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                f"{self._base}/{self._page}/photos",
                data={
                    "url": image_url,
                    "caption": caption,
                    "published": "true",
                    "access_token": self._token,
                },
            )
            _raise_for_graph(response)
            payload = response.json()
            # post_id is the addressable feed story; id is the photo object.
            return payload.get("post_id") or payload["id"]


class FakeFacebookPublisher:
    platform = Platform.FACEBOOK

    def __init__(self, fail_times: int = 0) -> None:
        self.calls: list[tuple[str, str]] = []
        self._fail_times = fail_times

    async def publish(self, image_url: str, caption: str) -> str:
        self.calls.append((image_url, caption))
        if self._fail_times > 0:
            self._fail_times -= 1
            raise PublishError("simulated 500", transient=True)
        return f"fb_{len(self.calls)}"


def get_facebook_publisher() -> FacebookPublisher | FakeFacebookPublisher:
    if settings.use_fake_facebook:
        return FakeFacebookPublisher()
    return FacebookPublisher(
        settings.meta_page_id, settings.meta_page_token, settings.wa_api_version
    )
