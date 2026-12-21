"""Append-only audit trail."""
from __future__ import annotations

from dataclasses import dataclass, asdict

from .utils import new_id, now_iso


@dataclass
class AuditEvent:
    event_id: str
    action: str
    entity: str
    entity_id: str
    actor: str = "system"
    details: dict | None = None
    created_at: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class AuditLog:
    def __init__(self):
        self._events: list[AuditEvent] = []

    def record(self, action: str, entity: str, entity_id: str,
               actor: str = "system", details: dict | None = None) -> AuditEvent:
        event = AuditEvent(event_id=new_id("evt"), action=action, entity=entity,
                           entity_id=str(entity_id), actor=actor or "system",
                           details=details or {}, created_at=now_iso())
        self._events.append(event)
        return event

    def list(self, *, entity: str | None = None, action: str | None = None,
             actor: str | None = None, limit: int | None = None) -> list[dict]:
        events = self._events
        if entity:
            events = [e for e in events if e.entity == entity]
        if action:
            events = [e for e in events if e.action == action]
        if actor:
            events = [e for e in events if e.actor == actor]
        if limit is not None:
            events = events[-limit:] if limit > 0 else []
        return [e.to_dict() for e in events]

    def count(self) -> int:
        return len(self._events)

    def to_list(self) -> list[dict]:
        return [e.to_dict() for e in self._events]

    def load(self, rows: list[dict]) -> None:
        self._events = [AuditEvent(**{k: r[k] for k in AuditEvent.__dataclass_fields__
                                      if k in r}) for r in rows]
