"""Human-in-the-loop approval queue for sensitive or external actions."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class ApprovalRequest:
    id: str
    action: str
    description: str
    payload: dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ApprovalQueue:
    """Holds actions requiring explicit user approval before execution."""

    def __init__(self) -> None:
        self._items: dict[str, ApprovalRequest] = {}

    def request(self, action: str, description: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        req_id = f"apr_{uuid.uuid4().hex[:8]}"
        item = ApprovalRequest(id=req_id, action=action, description=description, payload=payload or {})
        self._items[req_id] = item
        return self._to_dict(item)

    def resolve(self, approval_id: str, approved: bool) -> dict[str, Any] | None:
        item = self._items.get(approval_id)
        if not item:
            return None
        item.status = "approved" if approved else "denied"
        return self._to_dict(item)

    def list_pending(self) -> list[dict[str, Any]]:
        return [self._to_dict(i) for i in self._items.values() if i.status == "pending"]

    @staticmethod
    def _to_dict(item: ApprovalRequest) -> dict[str, Any]:
        return {
            "id": item.id,
            "action": item.action,
            "description": item.description,
            "payload": item.payload,
            "status": item.status,
            "created_at": item.created_at,
        }
