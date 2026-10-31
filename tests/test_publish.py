"""Publishing tests: retries, permanent failures, and the hard dependency on
public storage. No network."""

from __future__ import annotations

import pytest

from app.publish.base import Platform, PublishError, PublishStatus
from app.publish.facebook import FakeFacebookPublisher
from app.publish.instagram import FakeInstagramPublisher, _raise_for_graph
from app.publish.publisher import PublishService, build_caption
from app.publish.storage import FakePublicStorage
from app.render.samples import sample_pamphlet


def service(**kw) -> PublishService:
    return PublishService(
        storage=kw.get("storage") or FakePublicStorage(),
        publishers=kw.get("publishers")
        or [FakeInstagramPublisher(), FakeFacebookPublisher()],
        base_delay=0,
        max_attempts=kw.get("max_attempts", 3),
    )


async def test_happy_path_publishes_to_both_and_flags_channel_manual():
    svc = service()
    report = await svc.publish(b"png", sample_pamphlet(), news_key="n1")

    assert report.ok
    assert report.by_platform(Platform.INSTAGRAM).status is PublishStatus.PUBLISHED
    assert report.by_platform(Platform.FACEBOOK).status is PublishStatus.PUBLISHED
    # Channels have no publishing API — recorded, never "published".
    assert report.by_platform(Platform.CHANNEL).status is PublishStatus.MANUAL
    assert len(svc.log.for_item("n1")) == 3


async def test_transient_failure_is_retried_then_succeeds():
    ig = FakeInstagramPublisher(fail_times=2)
    report = await service(publishers=[ig]).publish(b"png", sample_pamphlet(), news_key="n1")

    result = report.by_platform(Platform.INSTAGRAM)
    assert result.status is PublishStatus.PUBLISHED
    assert result.attempts == 3
    assert result.error is None, "error should clear once the retry succeeds"


async def test_transient_failure_gives_up_after_max_attempts():
    ig = FakeInstagramPublisher(fail_times=99)
    report = await service(publishers=[ig], max_attempts=3).publish(
        b"png", sample_pamphlet(), news_key="n1"
    )

    result = report.by_platform(Platform.INSTAGRAM)
    assert result.status is PublishStatus.FAILED
    assert result.attempts == 3
    assert not report.ok


async def test_permanent_error_is_not_retried():
    class Forbidden(FakeInstagramPublisher):
        async def publish(self, image_url: str, caption: str) -> str:
            self.calls.append((image_url, caption))
            raise PublishError("permission denied", transient=False)

    ig = Forbidden()
    report = await service(publishers=[ig]).publish(b"png", sample_pamphlet(), news_key="n1")

    assert report.by_platform(Platform.INSTAGRAM).status is PublishStatus.FAILED
    assert len(ig.calls) == 1, "a permission error must not be retried"


async def test_one_platform_failing_does_not_block_the_other():
    class Broken(FakeInstagramPublisher):
        async def publish(self, image_url: str, caption: str) -> str:
            raise PublishError("nope", transient=False)

    report = await service(publishers=[Broken(), FakeFacebookPublisher()]).publish(
        b"png", sample_pamphlet(), news_key="n1"
    )

    assert report.by_platform(Platform.INSTAGRAM).status is PublishStatus.FAILED
    assert report.by_platform(Platform.FACEBOOK).status is PublishStatus.PUBLISHED


async def test_storage_failure_fails_every_platform_with_one_reason():
    """Instagram takes only a public URL, so no upload means nothing publishes."""

    class BrokenStorage:
        async def upload_render(self, png: bytes, name: str | None = None) -> str:
            raise RuntimeError("bucket missing")

    report = await service(storage=BrokenStorage()).publish(
        b"png", sample_pamphlet(), news_key="n1"
    )

    assert report.image_url is None
    assert not report.ok
    for platform in (Platform.INSTAGRAM, Platform.FACEBOOK):
        result = report.by_platform(platform)
        assert result.status is PublishStatus.FAILED
        assert "public upload failed" in result.error


async def test_an_adapter_raising_unexpectedly_is_contained():
    class Exploding(FakeInstagramPublisher):
        async def publish(self, image_url: str, caption: str) -> str:
            raise ZeroDivisionError("bug in adapter")

    report = await service(publishers=[Exploding(), FakeFacebookPublisher()]).publish(
        b"png", sample_pamphlet(), news_key="n1"
    )

    assert "unexpected" in report.by_platform(Platform.INSTAGRAM).error
    assert report.by_platform(Platform.FACEBOOK).status is PublishStatus.PUBLISHED


async def test_publishers_receive_the_public_url_not_bytes():
    ig = FakeInstagramPublisher()
    report = await service(publishers=[ig]).publish(b"png", sample_pamphlet(), news_key="n1")

    image_url, _ = ig.calls[0]
    assert image_url == report.image_url
    assert image_url.startswith("https://")


# ── captions ─────────────────────────────────────────────────────────────────


def test_caption_carries_headline_location_and_group_link():
    caption = build_caption(sample_pamphlet())
    assert "ग्राम पंचायत में वृक्षारोपण कार्यक्रम" in caption
    assert "पचेवर" in caption
    assert "chat.whatsapp.com/example" in caption


def test_whatsapp_caption_is_headline_then_join_line():
    p = sample_pamphlet()
    assert p.whatsapp_caption == (
        "ग्राम पंचायत में वृक्षारोपण कार्यक्रम\n\n"
        "रोज़ की खबरें पाने के लिए जुड़ें → https://chat.whatsapp.com/example"
    )
    p.reporter = p.reporter.model_copy(update={"group_link": None})
    assert p.whatsapp_caption == "ग्राम पंचायत में वृक्षारोपण कार्यक्रम"


def test_caption_is_truncated_to_instagram_limit():
    p = sample_pamphlet()
    p.item.body = "क" * 5000
    caption = build_caption(p)
    assert len(caption) <= 2200
    assert caption.endswith("…")


# ── Graph API error decoding ─────────────────────────────────────────────────


class _Response:
    def __init__(self, status_code: int, payload: dict) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self) -> dict:
        return self._payload


def test_graph_rate_limit_is_transient():
    with pytest.raises(PublishError) as exc:
        _raise_for_graph(_Response(200, {"error": {"code": 4, "message": "rate limit"}}))
    assert exc.value.transient


def test_graph_permission_error_is_permanent():
    with pytest.raises(PublishError) as exc:
        _raise_for_graph(
            _Response(403, {"error": {"code": 200, "message": "permission denied"}})
        )
    assert not exc.value.transient


def test_graph_200_with_error_body_still_raises():
    """Graph returns 200 with an error object about as often as a 4xx."""
    with pytest.raises(PublishError):
        _raise_for_graph(_Response(200, {"error": {"code": 100, "message": "bad param"}}))


def test_graph_success_passes_through():
    _raise_for_graph(_Response(200, {"id": "123"}))


# ── Channel-only mode ────────────────────────────────────────────────────────


async def test_channel_only_publishes_nowhere_and_uploads_nothing():
    """IG/FB are on hold: with no publishers configured, nothing is uploaded and
    the only record is the manual Channel leg."""
    storage = FakePublicStorage()
    svc = PublishService(storage=storage, publishers=[], base_delay=0)
    report = await svc.publish(b"png", sample_pamphlet(), news_key="n1")

    assert report.ok
    assert report.image_url is None
    assert storage.uploaded == [], "nothing should be uploaded in Channel-only mode"
    assert [r.platform for r in report.results] == [Platform.CHANNEL]
    assert report.by_platform(Platform.CHANNEL).status is PublishStatus.MANUAL


def test_social_publishing_is_off_by_default():
    from app.config import Settings

    assert Settings(_env_file=None).active_platforms == []
