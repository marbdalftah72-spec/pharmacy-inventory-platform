"""Purchase orders with a strict status lifecycle and partial receiving."""
from __future__ import annotations

from .errors import (InvalidTransitionError, NotFoundError, ValidationError)
from .models import OrderLine, PurchaseOrder
from .utils import new_id, normalize_sku, now_iso, parse_date
from .validation import (optional_text, require_money_non_negative,
                         require_positive_int)

TRANSITIONS = {
    "draft": {"submitted", "cancelled"},
    "submitted": {"approved", "cancelled"},
    "approved": {"partially_received", "received", "cancelled"},
    "partially_received": {"partially_received", "received", "cancelled"},
    "received": set(),
    "cancelled": set(),
}


class OrderManager:
    def __init__(self, inventory, suppliers):
        self.inventory = inventory
        self.suppliers = suppliers
        self._orders: dict[str, PurchaseOrder] = {}

    def create(self, *, supplier_id, lines, expected_date="",
               notes="") -> PurchaseOrder:
        supplier = self.suppliers.get(supplier_id)
        if not supplier.active:
            raise ValidationError("supplier is inactive")
        if not isinstance(lines, list) or not lines:
            raise ValidationError("lines must be a non-empty list")
        order_lines, seen = [], set()
        for raw in lines:
            if not isinstance(raw, dict):
                raise ValidationError("each order line must be an object")
            sku = normalize_sku(raw.get("sku", ""))
            self.inventory.get_drug(sku)
            if sku in seen:
                raise ValidationError(f"duplicate order line for {sku}")
            seen.add(sku)
            order_lines.append(OrderLine(
                sku=sku,
                quantity=require_positive_int(raw.get("quantity"), "quantity"),
                unit_cost=require_money_non_negative(raw.get("unit_cost"),
                                                     "unit_cost")))
        if expected_date:
            parse_date(expected_date)
        order = PurchaseOrder(order_id=new_id("po"), supplier_id=supplier_id,
                              lines=order_lines, created_at=now_iso(),
                              expected_date=expected_date or "",
                              notes=optional_text(notes, "notes"))
        self._orders[order.order_id] = order
        return order

    def get(self, order_id: str) -> PurchaseOrder:
        order = self._orders.get(order_id)
        if order is None:
            raise NotFoundError(f"purchase order not found: {order_id}")
        return order

    def _transition(self, order: PurchaseOrder, target: str) -> PurchaseOrder:
        if target not in TRANSITIONS.get(order.status, set()):
            raise InvalidTransitionError(
                f"cannot move order from {order.status} to {target}",
                details={"from": order.status, "to": target})
        order.status = target
        return order

    def submit(self, order_id: str) -> PurchaseOrder:
        return self._transition(self.get(order_id), "submitted")

    def approve(self, order_id: str) -> PurchaseOrder:
        return self._transition(self.get(order_id), "approved")

    def cancel(self, order_id: str) -> PurchaseOrder:
        order = self.get(order_id)
        if any(line.received for line in order.lines) \
                and order.status == "partially_received":
            # Cancelling after partial receipt is allowed; received stock stays.
            pass
        return self._transition(order, "cancelled")

    def receive(self, order_id: str, receipts: list[dict]) -> PurchaseOrder:
        """Receive stock: receipts = [{sku, quantity, lot, expiry_date}]."""
        order = self.get(order_id)
        if order.status not in {"approved", "partially_received"}:
            raise InvalidTransitionError(
                f"cannot receive against an order in status {order.status}")
        if not isinstance(receipts, list) or not receipts:
            raise ValidationError("receipts must be a non-empty list")
        # Validate everything before mutating anything.
        prepared = []
        for raw in receipts:
            if not isinstance(raw, dict):
                raise ValidationError("each receipt must be an object")
            sku = normalize_sku(raw.get("sku", ""))
            line = next((x for x in order.lines if x.sku == sku), None)
            if line is None:
                raise ValidationError(f"{sku} is not on this order")
            quantity = require_positive_int(raw.get("quantity"), "quantity")
            if quantity > line.outstanding:
                raise ValidationError(
                    f"receiving {quantity} of {sku} exceeds outstanding "
                    f"{line.outstanding}")
            if not raw.get("lot") or not raw.get("expiry_date"):
                raise ValidationError("each receipt needs lot and expiry_date")
            parse_date(raw["expiry_date"])
            prepared.append((line, raw, quantity))
        for line, raw, quantity in prepared:
            self.inventory.receive_batch(
                sku=line.sku, lot=raw["lot"], quantity=quantity,
                expiry_date=raw["expiry_date"], unit_cost=line.unit_cost,
                manufacture_date=raw.get("manufacture_date"),
                supplier_id=order.supplier_id)
            line.received += quantity
        if all(line.outstanding == 0 for line in order.lines):
            order.status = "received"
        else:
            order.status = "partially_received"
        return order

    def list(self, *, status: str | None = None,
             supplier_id: str | None = None) -> list[PurchaseOrder]:
        rows = list(self._orders.values())
        if status:
            rows = [o for o in rows if o.status == status]
        if supplier_id:
            rows = [o for o in rows if o.supplier_id == supplier_id]
        return sorted(rows, key=lambda o: o.created_at)

    def outstanding_value(self) -> str:
        from decimal import Decimal
        from .utils import money_str
        total = Decimal("0.00")
        for order in self._orders.values():
            if order.status in {"approved", "partially_received", "submitted"}:
                for line in order.lines:
                    total += line.unit_cost * line.outstanding
        return money_str(total)

    def to_list(self) -> list[dict]:
        return [o.to_dict() for o in self._orders.values()]

    def load(self, rows: list[dict]) -> None:
        self._orders = {r["order_id"]: PurchaseOrder.from_dict(r) for r in rows}
