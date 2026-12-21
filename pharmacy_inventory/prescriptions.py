"""Prescription records: validity windows and refill accounting."""
from __future__ import annotations

from datetime import date

from .errors import ConflictError, NotFoundError, ValidationError
from .models import PrescriptionRecord
from .utils import new_id, normalize_sku, parse_date, today
from .validation import (optional_text, require_non_negative_int,
                         require_positive_int, require_text)


class PrescriptionRegistry:
    def __init__(self, inventory):
        self.inventory = inventory
        self._records: dict[str, PrescriptionRecord] = {}
        self._by_reference: dict[str, str] = {}

    def register(self, *, reference, sku, quantity, issued_date, expiry_date,
                 refills_allowed=0, patient_ref="",
                 prescriber_ref="") -> PrescriptionRecord:
        reference = require_text(reference, "reference", max_len=64)
        if reference in self._by_reference:
            raise ConflictError(f"prescription reference already exists: {reference}")
        drug = self.inventory.get_drug(sku)
        issued, expiry = parse_date(issued_date), parse_date(expiry_date)
        if expiry < issued:
            raise ValidationError("expiry_date must not precede issued_date")
        record = PrescriptionRecord(
            record_id=new_id("rx"), reference=reference, sku=drug.sku,
            quantity=require_positive_int(quantity, "quantity"),
            issued_date=issued, expiry_date=expiry,
            refills_allowed=require_non_negative_int(refills_allowed,
                                                    "refills_allowed"),
            patient_ref=optional_text(patient_ref, "patient_ref", max_len=64),
            prescriber_ref=optional_text(prescriber_ref, "prescriber_ref",
                                         max_len=64))
        self._records[record.record_id] = record
        self._by_reference[reference] = record.record_id
        return record

    def get_by_reference(self, reference: str) -> PrescriptionRecord:
        record_id = self._by_reference.get(reference)
        if record_id is None:
            raise NotFoundError(f"prescription not found: {reference}")
        return self._records[record_id]

    def validate_for_dispense(self, reference: str, sku: str, quantity: int,
                              reference_date: date | None = None,
                              *, is_refill: bool = False) -> PrescriptionRecord:
        record = self.get_by_reference(reference)
        reference_date = reference_date or today()
        if record.sku != normalize_sku(sku):
            raise ValidationError(
                f"prescription {reference} is for {record.sku}, not {sku}")
        if not record.is_valid_on(reference_date):
            raise ValidationError(f"prescription {reference} is not valid on "
                                  f"{reference_date.isoformat()}")
        if quantity > record.quantity:
            raise ValidationError(
                f"quantity {quantity} exceeds prescribed {record.quantity}")
        if is_refill and record.refills_remaining == 0:
            raise ValidationError(f"prescription {reference} has no refills left")
        return record

    def consume_refill(self, reference: str) -> PrescriptionRecord:
        record = self.get_by_reference(reference)
        if record.refills_remaining == 0:
            raise ValidationError(f"prescription {reference} has no refills left")
        record.refills_used += 1
        return record

    def expiring_soon(self, within_days: int = 30,
                      reference_date: date | None = None) -> list[dict]:
        reference_date = reference_date or today()
        rows = []
        for record in self._records.values():
            days = (record.expiry_date - reference_date).days
            if 0 <= days <= within_days:
                row = record.to_dict()
                row["days_to_expiry"] = days
                rows.append(row)
        return sorted(rows, key=lambda r: r["days_to_expiry"])

    def list(self) -> list[dict]:
        return [r.to_dict() for r in self._records.values()]

    def to_list(self) -> list[dict]:
        return self.list()

    def load(self, rows: list[dict]) -> None:
        self._records, self._by_reference = {}, {}
        for row in rows:
            record = PrescriptionRecord.from_dict(row)
            self._records[record.record_id] = record
            self._by_reference[record.reference] = record.record_id
