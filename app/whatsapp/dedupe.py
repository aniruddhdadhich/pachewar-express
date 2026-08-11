"""Webhook idempotency.

Meta retries a webhook when our reply is slow or non-200, and it redelivers the
same `message_id`. Without this, one retried voice note becomes two pamphlets —
he gets a duplicate, and with auto-publish on it would post twice.

Bounded and in-memory: at 5-8 items/day a restart losing this window is
harmless, since Meta's retries arrive within minutes. It becomes a unique index
on `news_items.message_id` when the database lands.
"""

from __future__ import annotations

from collections import OrderedDict


class SeenMessages:
    def __init__(self, capacity: int = 2000) -> None:
        self._seen: OrderedDict[str, None] = OrderedDict()
        self._capacity = capacity

    def check_and_add(self, message_id: str) -> bool:
        """True if this is the first time we've seen the id.

        Marks it seen immediately — before processing, not after — so a retry
        arriving while the first is still rendering is still rejected.
        """
        if not message_id:
            return True  # nothing to dedupe on; let it through
        if message_id in self._seen:
            self._seen.move_to_end(message_id)
            return False

        self._seen[message_id] = None
        if len(self._seen) > self._capacity:
            self._seen.popitem(last=False)
        return True

    def __len__(self) -> int:
        return len(self._seen)


seen_messages = SeenMessages()
