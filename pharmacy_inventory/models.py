"""Domain models as dataclasses with dict (de)serialisation."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date
from decimal import Decimal

from .utils import money_str, parse_date


@dataclass
class Drug:
    sku: str
    name: str
    generic_name: str
    dosage_form: str
    unit_price: Decimal
    barcode: str = ""
    manufacturer: str = ""
    strength: str = ""
    storage_class: str = "ambient"
    prescription_required: bool = False
    controlled: bool = False
    reorder_level: int = 10
    reorder_quantity: int = 100
    active: bool = True
    created_at: str = ""

    def to_dict(self) -> dict:
        data = asdict(self)
        data["unit_price"] = money_str(self.unit_price)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Drug":
        data = dict(data)
        data["unit_price"] = Decimal(str(data["unit_price"]))
        return cls(**data)


@dataclass
class Batch:
    batch_id: str
    sku: str
    lot: str
    quantity: int
    expiry_date: date
    unit_cost: Decimal
    manufacture_date: date | None = None
    supplier_id: str = ""
    quarantined: bool = False
    reserved: int = 0
    received_at: str = ""

    @property
    def available(self) -> int:
        return max(0, self.quantity - self.reserved)

    def is_expired(self, reference: date) -> bool:
        return self.expiry_date < reference

    def days_to_expiry(self, reference: date) -> int:
        return (self.expiry_date - reference).days

    def to_dict(self) -> dict:
        return {
            "batch_id": self.batch_id, "sku": self.sku, "lot": self.lot,
            "quantity": self.quantity, "reserved": self.reserved,
            "available": self.available,
            "expiry_date": self.expiry_date.isoformat(),
            "manufacture_date": self.manufacture_date.isoformat()
            if self.manufacture_date else None,
            "unit_cost": money_str(self.unit_cost),
            "supplier_id": self.supplier_id,
            "quarantined": self.quarantined, "received_at": self.received_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Batch":
        return cls(
            batch_id=data["batch_id"], sku=data["sku"], lot=data["lot"],
            quantity=int(data["quantity"]), reserved=int(data.get("reserved", 0)),
            expiry_date=parse_date(data["expiry_date"]),
            manufacture_date=parse_date(data["manufacture_date"])
            if data.get("manufacture_date") else None,
            unit_cost=Decimal(str(data["unit_cost"])),
            supplier_id=data.get("supplier_id", ""),
            quarantined=bool(data.get("quarantined", False)),
            received_at=data.get("received_at", ""),
        )


@dataclass
class Supplier:
    supplier_id: str
    name: str
    email: str = ""
    phone: str = ""
    lead_time_days: int = 7
    rating: float = 0.0
    ratings_count: int = 0
    active: bool = True
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Supplier":
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


@dataclass
class OrderLine:
    sku: str
    quantity: int
    unit_cost: Decimal
    received: int = 0

    @property
    def outstanding(self) -> int:
        return self.quantity - self.received

    @property
    def line_total(self) -> Decimal:
        return (self.unit_cost * self.quantity).quantize(Decimal("0.01"))

    def to_dict(self) -> dict:
        return {"sku": self.sku, "quantity": self.quantity,
                "received": self.received, "outstanding": self.outstanding,
                "unit_cost": money_str(self.unit_cost),
                "line_total": money_str(self.line_total)}

    @classmethod
    def from_dict(cls, data: dict) -> "OrderLine":
        return cls(sku=data["sku"], quantity=int(data["quantity"]),
                   received=int(data.get("received", 0)),
                   unit_cost=Decimal(str(data["unit_cost"])))


@dataclass
class PurchaseOrder:
    order_id: str
    supplier_id: str
    lines: list = field(default_factory=list)
    status: str = "draft"
    created_at: str = ""
    expected_date: str = ""
    notes: str = ""

    @property
    def total(self) -> Decimal:
        return sum((line.line_total for line in self.lines), Decimal("0.00"))

    def to_dict(self) -> dict:
        return {"order_id": self.order_id, "supplier_id": self.supplier_id,
                "status": self.status, "created_at": self.created_at,
                "expected_date": self.expected_date, "notes": self.notes,
                "total": money_str(self.total),
                "lines": [line.to_dict() for line in self.lines]}

    @classmethod
    def from_dict(cls, data: dict) -> "PurchaseOrder":
        return cls(order_id=data["order_id"], supplier_id=data["supplier_id"],
                   status=data.get("status", "draft"),
                   created_at=data.get("created_at", ""),
                   expected_date=data.get("expected_date", ""),
                   notes=data.get("notes", ""),
                   lines=[OrderLine.from_dict(x) for x in data.get("lines", [])])


@dataclass
class Sale:
    sale_id: str
    sku: str
    quantity: int
    unit_price: Decimal
    discount_percent: Decimal = Decimal("0.00")
    tax_percent: Decimal = Decimal("0.00")
    customer_ref: str = ""
    prescription_ref: str = ""
    allocations: list = field(default_factory=list)
    created_at: str = ""

    @property
    def subtotal(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal("0.01"))

    @property
    def discount_amount(self) -> Decimal:
        return (self.subtotal * self.discount_percent / 100).quantize(Decimal("0.01"))

    @property
    def tax_amount(self) -> Decimal:
        taxable = self.subtotal - self.discount_amount
        return (taxable * self.tax_percent / 100).quantize(Decimal("0.01"))

    @property
    def total(self) -> Decimal:
        return self.subtotal - self.discount_amount + self.tax_amount

    def to_dict(self) -> dict:
        return {"sale_id": self.sale_id, "sku": self.sku,
                "quantity": self.quantity, "unit_price": money_str(self.unit_price),
                "subtotal": money_str(self.subtotal),
                "discount_percent": money_str(self.discount_percent),
                "discount_amount": money_str(self.discount_amount),
                "tax_percent": money_str(self.tax_percent),
                "tax_amount": money_str(self.tax_amount),
                "total": money_str(self.total),
                "customer_ref": self.customer_ref,
                "prescription_ref": self.prescription_ref,
                "allocations": list(self.allocations),
                "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data: dict) -> "Sale":
        return cls(sale_id=data["sale_id"], sku=data["sku"],
                   quantity=int(data["quantity"]),
                   unit_price=Decimal(str(data["unit_price"])),
                   discount_percent=Decimal(str(data.get("discount_percent", "0"))),
                   tax_percent=Decimal(str(data.get("tax_percent", "0"))),
                   customer_ref=data.get("customer_ref", ""),
                   prescription_ref=data.get("prescription_ref", ""),
                   allocations=list(data.get("allocations", [])),
                   created_at=data.get("created_at", ""))


@dataclass
class PrescriptionRecord:
    record_id: str
    reference: str
    sku: str
    quantity: int
    issued_date: date
    expiry_date: date
    refills_allowed: int = 0
    refills_used: int = 0
    patient_ref: str = ""
    prescriber_ref: str = ""

    @property
    def refills_remaining(self) -> int:
        return max(0, self.refills_allowed - self.refills_used)

    def is_valid_on(self, reference: date) -> bool:
        return self.issued_date <= reference <= self.expiry_date

    def to_dict(self) -> dict:
        data = asdict(self)
        data["issued_date"] = self.issued_date.isoformat()
        data["expiry_date"] = self.expiry_date.isoformat()
        data["refills_remaining"] = self.refills_remaining
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "PrescriptionRecord":
        return cls(record_id=data["record_id"], reference=data["reference"],
                   sku=data["sku"], quantity=int(data["quantity"]),
                   issued_date=parse_date(data["issued_date"]),
                   expiry_date=parse_date(data["expiry_date"]),
                   refills_allowed=int(data.get("refills_allowed", 0)),
                   refills_used=int(data.get("refills_used", 0)),
                   patient_ref=data.get("patient_ref", ""),
                   prescriber_ref=data.get("prescriber_ref", ""))
