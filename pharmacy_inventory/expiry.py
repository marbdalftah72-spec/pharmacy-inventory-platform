"""Expiry classification, sweeps, and near-expiry reporting."""
from __future__ import annotations

from datetime import date

from .utils import money_str, today


def classify(days_to_expiry: int, *, warning_days: int = 90,
             critical_days: int = 30) -> str:
    if days_to_expiry < 0:
        return "expired"
    if days_to_expiry <= critical_days:
        return "critical"
    if days_to_expiry <= warning_days:
        return "warning"
    return "ok"


class ExpiryEngine:
    def __init__(self, inventory, config=None):
        self.inventory = inventory
        self.config = config

    @property
    def warning_days(self) -> int:
        return getattr(self.config, "expiry_warning_days", 90)

    @property
    def critical_days(self) -> int:
        return getattr(self.config, "expiry_critical_days", 30)

    def report(self, reference: date | None = None,
               within_days: int | None = None) -> list[dict]:
        reference = reference or today()
        rows = []
        for batch in self.inventory.batches.values():
            days = batch.days_to_expiry(reference)
            if within_days is not None and days > within_days:
                continue
            status = classify(days, warning_days=self.warning_days,
                              critical_days=self.critical_days)
            if within_days is None and status == "ok":
                continue
            rows.append({
                "batch_id": batch.batch_id, "sku": batch.sku, "lot": batch.lot,
                "quantity": batch.quantity,
                "expiry_date": batch.expiry_date.isoformat(),
                "days_to_expiry": days, "status": status,
                "quarantined": batch.quarantined,
                "value_at_cost": money_str(batch.unit_cost * batch.quantity),
            })
        return sorted(rows, key=lambda r: (r["days_to_expiry"], r["sku"]))

    def expired(self, reference: date | None = None) -> list[dict]:
        return [r for r in self.report(reference) if r["status"] == "expired"]

    def quarantine_expired(self, reference: date | None = None) -> list[dict]:
        reference = reference or today()
        swept = []
        for batch in self.inventory.batches.values():
            if batch.is_expired(reference) and not batch.quarantined \
                    and batch.quantity > 0:
                batch.quarantined = True
                swept.append(batch.to_dict())
        return swept

    def write_off_expired(self, reference: date | None = None) -> dict:
        """Zero out expired quantities; returns units and value written off."""
        reference = reference or today()
        units, value = 0, money_str(0)
        from decimal import Decimal
        total = Decimal("0.00")
        batches = 0
        for batch in self.inventory.batches.values():
            if batch.is_expired(reference) and batch.quantity > 0:
                units += batch.quantity
                total += batch.unit_cost * batch.quantity
                batch.quantity = 0
                batch.reserved = 0
                batch.quarantined = True
                batches += 1
        value = money_str(total)
        return {"batches": batches, "units": units, "value_at_cost": value}

    def summary(self, reference: date | None = None) -> dict:
        reference = reference or today()
        counts = {"expired": 0, "critical": 0, "warning": 0, "ok": 0}
        units = {"expired": 0, "critical": 0, "warning": 0, "ok": 0}
        for batch in self.inventory.batches.values():
            status = classify(batch.days_to_expiry(reference),
                              warning_days=self.warning_days,
                              critical_days=self.critical_days)
            counts[status] += 1
            units[status] += batch.quantity
        return {"batches": counts, "units": units}
