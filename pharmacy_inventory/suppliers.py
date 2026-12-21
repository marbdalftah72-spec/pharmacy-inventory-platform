"""Supplier directory with ratings and lead-time tracking."""
from __future__ import annotations

from .errors import ConflictError, NotFoundError, ValidationError
from .models import Supplier
from .utils import clamp, new_id
from .validation import (optional_text, require_non_negative_int, require_text,
                         validate_email, validate_phone)


class SupplierDirectory:
    def __init__(self):
        self._suppliers: dict[str, Supplier] = {}

    def add(self, *, name, email="", phone="", lead_time_days=7,
            notes="") -> Supplier:
        name = require_text(name, "name")
        if any(s.name.lower() == name.lower() for s in self._suppliers.values()):
            raise ConflictError(f"supplier already exists: {name}")
        supplier = Supplier(
            supplier_id=new_id("sup"), name=name,
            email=validate_email(email) if email else "",
            phone=validate_phone(phone) if phone else "",
            lead_time_days=require_non_negative_int(lead_time_days,
                                                    "lead_time_days"),
            notes=optional_text(notes, "notes"))
        self._suppliers[supplier.supplier_id] = supplier
        return supplier

    def get(self, supplier_id: str) -> Supplier:
        supplier = self._suppliers.get(supplier_id)
        if supplier is None:
            raise NotFoundError(f"supplier not found: {supplier_id}")
        return supplier

    def rate(self, supplier_id: str, score: float) -> Supplier:
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise ValidationError("score must be numeric")
        if score < 0 or score > 5:
            raise ValidationError("score must be between 0 and 5")
        supplier = self.get(supplier_id)
        total = supplier.rating * supplier.ratings_count + float(score)
        supplier.ratings_count += 1
        supplier.rating = round(clamp(total / supplier.ratings_count, 0, 5), 3)
        return supplier

    def deactivate(self, supplier_id: str) -> Supplier:
        supplier = self.get(supplier_id)
        supplier.active = False
        return supplier

    def search(self, query: str = "", *, active_only: bool = True) -> list[Supplier]:
        needle = str(query).strip().lower()
        rows = [s for s in self._suppliers.values()
                if (s.active or not active_only)
                and (not needle or needle in s.name.lower()
                     or needle in s.email.lower())]
        return sorted(rows, key=lambda s: (-s.rating, s.name))

    def best(self, *, max_lead_time_days: int | None = None) -> Supplier | None:
        rows = self.search()
        if max_lead_time_days is not None:
            rows = [s for s in rows if s.lead_time_days <= max_lead_time_days]
        return rows[0] if rows else None

    def to_list(self) -> list[dict]:
        return [s.to_dict() for s in self._suppliers.values()]

    def load(self, rows: list[dict]) -> None:
        self._suppliers = {r["supplier_id"]: Supplier.from_dict(r) for r in rows}
