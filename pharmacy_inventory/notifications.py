"""In-app notification queue for stock and expiry alerts."""
from __future__ import annotations

from dataclasses import dataclass, asdict

from .errors import NotFoundError, ValidationError
from .utils import new_id, now_iso

SEVERITIES = {"info", "warning", "critical"}


@dataclass
class Notification:
    notification_id: str
    kind: str
    title: str
    message: str
    severity: str = "info"
    entity_id: str = ""
    read: bool = False
    created_at: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class NotificationCenter:
    def __init__(self):
        self._items: dict[str, Notification] = {}

    def notify(self, kind: str, title: str, message: str,
               severity: str = "info", entity_id: str = "") -> Notification:
        if severity not in SEVERITIES:
            raise ValidationError(f"severity must be one of {sorted(SEVERITIES)}")
        item = Notification(notification_id=new_id("ntf"), kind=kind,
                            title=title, message=message, severity=severity,
                            entity_id=entity_id, created_at=now_iso())
        self._items[item.notification_id] = item
        return item

    def list(self, *, unread_only: bool = False,
             severity: str | None = None) -> list[dict]:
        items = list(self._items.values())
        if unread_only:
            items = [i for i in items if not i.read]
        if severity:
            items = [i for i in items if i.severity == severity]
        return [i.to_dict() for i in items]

    def mark_read(self, notification_id: str) -> dict:
        item = self._items.get(notification_id)
        if item is None:
            raise NotFoundError(f"notification not found: {notification_id}")
        item.read = True
        return item.to_dict()

    def mark_all_read(self) -> int:
        count = 0
        for item in self._items.values():
            if not item.read:
                item.read = True
                count += 1
        return count

    def unread_count(self) -> int:
        return sum(1 for i in self._items.values() if not i.read)

    def to_list(self) -> list[dict]:
        return [i.to_dict() for i in self._items.values()]

    def load(self, rows: list[dict]) -> None:
        self._items = {}
        for row in rows:
            item = Notification(**{k: row[k] for k in Notification.__dataclass_fields__
                                   if k in row})
            self._items[item.notification_id] = item
