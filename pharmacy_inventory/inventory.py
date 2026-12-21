"""Catalogue and batch inventory with FEFO allocation and reservations."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from .errors import (ConflictError, InsufficientStockError, NotFoundError,
                     ValidationError)
from .models import Batch, Drug
from .utils import new_id, normalize_sku, now_iso, today
from .validation import (DOSAGE_FORMS, STORAGE_CLASSES, optional_text,
                         require_choice, require_money_non_negative,
                         require_non_negative_int, require_positive_int,
                         require_text, validate_barcode, validate_expiry)


class Inventory:
    def __init__(self, config=None):
        self.config = config
        self.drugs: dict[str, Drug] = {}
        self.batches: dict[str, Batch] = {}

    # -- catalogue ---------------------------------------------------------
    def add_drug(self, *, sku, name, generic_name, dosage_form, unit_price,
                 barcode="", manufacturer="", strength="",
                 storage_class="ambient", prescription_required=False,
                 controlled=False, reorder_level=10,
                 reorder_quantity=100) -> Drug:
        sku = normalize_sku(sku)
        if sku in self.drugs:
            raise ConflictError(f"drug already exists: {sku}")
        barcode = validate_barcode(barcode)
        if barcode and any(d.barcode == barcode for d in self.drugs.values()):
            raise ConflictError(f"barcode already exists: {barcode}")
        drug = Drug(
            sku=sku, name=require_text(name, "name"),
            generic_name=require_text(generic_name, "generic_name"),
            dosage_form=require_choice(dosage_form, "dosage_form", DOSAGE_FORMS),
            unit_price=require_money_non_negative(unit_price, "unit_price"),
            barcode=barcode,
            manufacturer=optional_text(manufacturer, "manufacturer"),
            strength=optional_text(strength, "strength", max_len=64),
            storage_class=require_choice(storage_class, "storage_class",
                                         STORAGE_CLASSES),
            prescription_required=bool(prescription_required),
            controlled=bool(controlled),
            reorder_level=require_non_negative_int(reorder_level, "reorder_level"),
            reorder_quantity=require_positive_int(reorder_quantity,
                                                  "reorder_quantity"),
            created_at=now_iso(),
        )
        self.drugs[sku] = drug
        return drug

    def get_drug(self, sku: str) -> Drug:
        sku = normalize_sku(sku)
        drug = self.drugs.get(sku)
        if drug is None:
            raise NotFoundError(f"drug not found: {sku}")
        return drug

    def find_by_barcode(self, barcode: str) -> Drug | None:
        for drug in self.drugs.values():
            if drug.barcode and drug.barcode == barcode:
                return drug
        return None

    def update_price(self, sku: str, unit_price) -> Drug:
        drug = self.get_drug(sku)
        drug.unit_price = require_money_non_negative(unit_price, "unit_price")
        return drug

    def deactivate_drug(self, sku: str) -> Drug:
        drug = self.get_drug(sku)
        drug.active = False
        return drug

    def search_drugs(self, query: str = "", *, dosage_form: str | None = None,
                     active_only: bool = True) -> list[Drug]:
        needle = str(query).strip().lower()
        results = []
        for drug in self.drugs.values():
            if active_only and not drug.active:
                continue
            if dosage_form and drug.dosage_form != dosage_form:
                continue
            haystack = " ".join([drug.sku, drug.name, drug.generic_name,
                                 drug.manufacturer, drug.barcode]).lower()
            if needle and needle not in haystack:
                continue
            results.append(drug)
        return sorted(results, key=lambda d: d.sku)

    # -- batches -----------------------------------------------------------
    def receive_batch(self, *, sku, lot, quantity, expiry_date, unit_cost,
                      manufacture_date=None, supplier_id="",
                      reference: date | None = None) -> Batch:
        drug = self.get_drug(sku)
        if not drug.active:
            raise ValidationError(f"drug is inactive: {drug.sku}")
        lot = require_text(lot, "lot", max_len=64)
        if any(b.sku == drug.sku and b.lot == lot for b in self.batches.values()):
            raise ConflictError(f"lot already exists for {drug.sku}: {lot}")
        allow_past = bool(getattr(self.config, "allow_expired_receipt", False))
        expiry = validate_expiry(expiry_date, manufacture_date,
                                 allow_past=allow_past,
                                 reference=None if allow_past
                                 else (reference or today()))
        batch = Batch(
            batch_id=new_id("bat"), sku=drug.sku, lot=lot,
            quantity=require_positive_int(quantity, "quantity"),
            expiry_date=expiry,
            manufacture_date=None,
            unit_cost=require_money_non_negative(unit_cost, "unit_cost"),
            supplier_id=optional_text(supplier_id, "supplier_id", max_len=64),
            received_at=now_iso(),
        )
        if manufacture_date is not None:
            from .utils import parse_date
            batch.manufacture_date = parse_date(manufacture_date)
        self.batches[batch.batch_id] = batch
        return batch

    def get_batch(self, batch_id: str) -> Batch:
        batch = self.batches.get(batch_id)
        if batch is None:
            raise NotFoundError(f"batch not found: {batch_id}")
        return batch

    def batches_for(self, sku: str) -> list[Batch]:
        sku = normalize_sku(sku)
        return sorted([b for b in self.batches.values() if b.sku == sku],
                      key=lambda b: (b.expiry_date, b.lot))

    def stock_level(self, sku: str, *, reference: date | None = None) -> dict:
        drug = self.get_drug(sku)
        reference = reference or today()
        batches = self.batches_for(sku)
        on_hand = sum(b.quantity for b in batches)
        reserved = sum(b.reserved for b in batches)
        expired = sum(b.quantity for b in batches if b.is_expired(reference))
        quarantined = sum(b.quantity for b in batches if b.quarantined)
        usable = sum(b.available for b in batches
                     if not b.quarantined and not b.is_expired(reference))
        return {"sku": drug.sku, "name": drug.name, "on_hand": on_hand,
                "reserved": reserved, "expired": expired,
                "quarantined": quarantined, "available": usable,
                "reorder_level": drug.reorder_level,
                "below_reorder_level": usable <= drug.reorder_level,
                "batch_count": len(batches)}

    def total_available(self, sku: str, reference: date | None = None) -> int:
        return self.stock_level(sku, reference=reference)["available"]

    def allocate_fefo(self, sku: str, quantity: int,
                      reference: date | None = None) -> list[dict]:
        """Reserve-free FEFO plan: list of {batch_id, lot, quantity}."""
        require_positive_int(quantity, "quantity")
        reference = reference or today()
        plan, remaining = [], quantity
        for batch in self.batches_for(sku):
            if remaining == 0:
                break
            if batch.quarantined or batch.is_expired(reference):
                continue
            take = min(batch.available, remaining)
            if take:
                plan.append({"batch_id": batch.batch_id, "lot": batch.lot,
                             "quantity": take,
                             "expiry_date": batch.expiry_date.isoformat()})
                remaining -= take
        if remaining:
            raise InsufficientStockError(
                f"insufficient usable stock for {normalize_sku(sku)}: "
                f"requested {quantity}, short {remaining}",
                details={"requested": quantity, "short": remaining})
        return plan

    def deduct(self, plan: list[dict]) -> None:
        for entry in plan:
            batch = self.get_batch(entry["batch_id"])
            if batch.quantity < entry["quantity"]:
                raise InsufficientStockError(
                    f"batch {batch.lot} no longer holds enough stock")
            batch.quantity -= entry["quantity"]
            batch.reserved = min(batch.reserved, batch.quantity)

    def reserve(self, sku: str, quantity: int,
                reference: date | None = None) -> list[dict]:
        plan = self.allocate_fefo(sku, quantity, reference)
        for entry in plan:
            self.get_batch(entry["batch_id"]).reserved += entry["quantity"]
        return plan

    def release_reservation(self, plan: list[dict]) -> None:
        for entry in plan:
            batch = self.get_batch(entry["batch_id"])
            batch.reserved = max(0, batch.reserved - entry["quantity"])

    def adjust_batch(self, batch_id: str, delta: int, reason: str = "") -> Batch:
        if isinstance(delta, bool) or not isinstance(delta, int) or delta == 0:
            raise ValidationError("delta must be a non-zero integer")
        require_text(reason, "reason")
        batch = self.get_batch(batch_id)
        new_qty = batch.quantity + delta
        if new_qty < 0:
            raise ValidationError("adjustment would make quantity negative")
        if new_qty < batch.reserved:
            raise ValidationError("adjustment would go below reserved quantity")
        batch.quantity = new_qty
        return batch

    def quarantine_batch(self, batch_id: str) -> Batch:
        batch = self.get_batch(batch_id)
        batch.quarantined = True
        return batch

    def release_quarantine(self, batch_id: str) -> Batch:
        batch = self.get_batch(batch_id)
        batch.quarantined = False
        return batch

    def low_stock(self, reference: date | None = None) -> list[dict]:
        rows = []
        for drug in self.search_drugs():
            level = self.stock_level(drug.sku, reference=reference)
            if level["below_reorder_level"]:
                level["suggested_order_quantity"] = drug.reorder_quantity
                rows.append(level)
        return sorted(rows, key=lambda r: (r["available"], r["sku"]))

    def inventory_value(self, reference: date | None = None) -> dict:
        reference = reference or today()
        cost_value = Decimal("0.00")
        retail_value = Decimal("0.00")
        units = 0
        for batch in self.batches.values():
            if batch.quarantined or batch.is_expired(reference):
                continue
            cost_value += batch.unit_cost * batch.quantity
            retail_value += self.drugs[batch.sku].unit_price * batch.quantity
            units += batch.quantity
        from .utils import money_str
        return {"units": units, "cost_value": money_str(cost_value),
                "retail_value": money_str(retail_value),
                "potential_margin": money_str(retail_value - cost_value)}

    # -- persistence -------------------------------------------------------
    def to_dict(self) -> dict:
        return {"drugs": [d.to_dict() for d in self.drugs.values()],
                "batches": [b.to_dict() for b in self.batches.values()]}

    def load(self, data: dict) -> None:
        self.drugs = {row["sku"]: Drug.from_dict(row)
                      for row in data.get("drugs", [])}
        self.batches = {row["batch_id"]: Batch.from_dict(row)
                        for row in data.get("batches", [])}
