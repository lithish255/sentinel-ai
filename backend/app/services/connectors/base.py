from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class InboundMessageEvent:
    platform_key: str
    external_thread_id: str
    external_message_id: str
    sender_handle: str
    sender_display_name: str
    content: str
    attachments: list[dict[str, Any]] = field(default_factory=list)
    raw_payload: dict[str, Any] = field(default_factory=dict)
    is_demo: bool = False


@dataclass
class OutboundResult:
    ok: bool
    external_message_id: str = ""
    delivery_mode: str = "sandbox_bridge"
    error: str = ""


class PlatformConnector:
    platform_key: str = ""
    display_name: str = ""

    def health_check(self) -> dict[str, Any]:
        raise NotImplementedError

    def parse_webhook(self, payload: dict[str, Any]) -> list[InboundMessageEvent]:
        raise NotImplementedError

    async def send_message(self, recipient_id: str, text: str) -> OutboundResult:
        raise NotImplementedError
