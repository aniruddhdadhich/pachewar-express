"""Inbound WhatsApp message, normalised out of Meta's nested webhook envelope."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class MessageKind(StrEnum):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    BUTTON = "button"
    OTHER = "other"


@dataclass(slots=True)
class InboundMessage:
    message_id: str
    sender: str  # wa_id, e.g. "919876543210"
    kind: MessageKind
    text: str | None = None
    media_id: str | None = None
    button_id: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


def parse_webhook(payload: dict[str, Any]) -> list[InboundMessage]:
    """Flatten entry[].changes[].value.messages[] into InboundMessage.

    Status callbacks (delivered/read) carry no `messages` key and are ignored.
    """
    messages: list[InboundMessage] = []

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                messages.append(_one(msg))
    return messages


def _one(msg: dict[str, Any]) -> InboundMessage:
    kind_raw = msg.get("type")
    sender = msg.get("from", "")
    mid = msg.get("id", "")

    if kind_raw == "text":
        return InboundMessage(mid, sender, MessageKind.TEXT,
                              text=msg["text"]["body"], raw=msg)

    if kind_raw == "image":
        return InboundMessage(mid, sender, MessageKind.IMAGE,
                              media_id=msg["image"]["id"],
                              text=msg["image"].get("caption"), raw=msg)

    if kind_raw in ("audio", "voice"):
        return InboundMessage(mid, sender, MessageKind.AUDIO,
                              media_id=msg[kind_raw]["id"], raw=msg)

    if kind_raw == "interactive":
        interactive = msg.get("interactive", {})
        reply = interactive.get("button_reply") or interactive.get("list_reply") or {}
        return InboundMessage(mid, sender, MessageKind.BUTTON,
                              button_id=reply.get("id"),
                              text=reply.get("title"), raw=msg)

    # Legacy template-button replies arrive as type "button".
    if kind_raw == "button":
        return InboundMessage(mid, sender, MessageKind.BUTTON,
                              button_id=msg["button"].get("payload"),
                              text=msg["button"].get("text"), raw=msg)

    return InboundMessage(mid, sender, MessageKind.OTHER, raw=msg)
