"""PharmacyPlatform facade wiring every subsystem together."""
from __future__ import annotations

from datetime import date

from .audit import AuditLog
from .config import PlatformConfig
from .errors import ValidationError
from .expiry import ExpiryEngine
from .inventory import Inventory
from .models import Sale
from .notifications import NotificationCenter
from .orders import OrderManager
from .prescriptions import PrescriptionRegistry
from .reporting import Reporter
from .storage import load_snapshot, save_snapshot
from .suppliers import SupplierDirectory
from .users import UserDirectory
from .utils import money, new_id, now_iso, today
from .validation import require_positive_int, validate_percentage


class PharmacyPlatform:
    """One object exposing catalogue, stock, procurement, sales, reports."""

    def __init__(self, config: PlatformConfig | dict | None = None):
        self.config = config if isinstance(config, PlatformConfig) \
            else PlatformConfig.from_dict(config)
        self.inventory = Inventory(self.config)
        self.suppliers = SupplierDirectory()
        self.orders = OrderManager(self.inventory, self.suppliers)
        self.prescriptions = PrescriptionRegistry(self.inventory)
        self.expiry = ExpiryEngine(self.inventory, self.config)
        self.users = UserDirectory()
        self.audit = AuditLog()
        self.notifications = NotificationCenter()
        self.sales: list[Sale] = []
        self.reporter = Reporter(self)

    # -- catalogue / stock -------------------------------------------------
    def add_drug(self, actor: str = "system", **kwargs):
        drug = self.inventory.add_drug(**kwargs)
        self.audit.record("drug.created", "drug", drug.sku, actor)
        return drug

    def receive_batch(self, actor: str = "system", **kwargs):
        batch = self.inventory.receive_batch(**kwargs)
        self.audit.record("batch.received", "batch", batch.batch_id, actor,
                          {"sku": batch.sku, "lot": batch.lot,
                           "quantity": batch.quantity})
        self._check_stock_alerts(batch.sku)
        return batch

    def add_supplier(self, actor: str = "system", **kwargs):
        supplier = self.suppliers.add(**kwargs)
        self.audit.record("supplier.created", "supplier",
                          supplier.supplier_id, actor)
        return supplier

    def _check_stock_alerts(self, sku: str) -> None:
        level = self.inventory.stock_level(sku)
        if level["below_reorder_level"]:
            self.notifications.notify(
                "low_stock", f"Low stock: {sku}",
                f"{sku} has {level['available']} usable units, at or below "
                f"reorder level {level['reorder_level']}.",
                severity="warning", entity_id=sku)

    def refresh_alerts(self, reference: date | None = None) -> dict:
        """Generate low-stock and expiry notifications; returns counts."""
        low = self.inventory.low_stock(reference)
        for row in low:
            self._check_stock_alerts(row["sku"])
        expiry_rows = self.expiry.report(reference)
        for row in expiry_rows:
            if row["status"] in {"expired", "critical"}:
                self.notifications.notify(
                    "expiry", f"{row['status'].title()} batch: {row['sku']}",
                    f"Lot {row['lot']} expires {row['expiry_date']} "
                    f"({row['days_to_expiry']} days).",
                    severity="critical" if row["status"] == "expired"
                    else "warning",
                    entity_id=row["batch_id"])
        return {"low_stock": len(low), "expiry_alerts": len(expiry_rows)}

    # -- dispensing / sales --------------------------------------------------
    def dispense(self, *, sku, quantity, customer_ref="",
                 prescription_ref="", discount_percent="0",
                 tax_percent=None, is_refill=False,
                 reference: date | None = None,
                 actor: str = "system") -> Sale:
        drug = self.inventory.get_drug(sku)
        if not drug.active:
            raise ValidationError(f"drug is inactive: {drug.sku}")
        quantity = require_positive_int(quantity, "quantity")
        discount = validate_percentage(discount_percent, "discount_percent")
        if discount > money(self.config.max_discount_percent):
            raise ValidationError(
                f"discount exceeds configured maximum "
                f"{self.config.max_discount_percent}%")
        tax = validate_percentage(
            self.config.default_tax_percent if tax_percent is None
            else tax_percent, "tax_percent")
        reference = reference or today()
        record = None
        if drug.prescription_required or prescription_ref:
            if not prescription_ref:
                raise ValidationError(
                    f"{drug.sku} requires a prescription reference")
            record = self.prescriptions.validate_for_dispense(
                prescription_ref, drug.sku, quantity, reference,
                is_refill=is_refill)
        plan = self.inventory.allocate_fefo(drug.sku, quantity, reference)
        self.inventory.deduct(plan)
        if record is not None and is_refill:
            self.prescriptions.consume_refill(prescription_ref)
        sale = Sale(sale_id=new_id("sal"), sku=drug.sku, quantity=quantity,
                    unit_price=drug.unit_price, discount_percent=discount,
                    tax_percent=tax, customer_ref=customer_ref or "",
                    prescription_ref=prescription_ref or "",
                    allocations=plan, created_at=now_iso())
        self.sales.append(sale)
        self.audit.record("sale.created", "sale", sale.sale_id, actor,
                          {"sku": drug.sku, "quantity": quantity,
                           "total": str(sale.total)})
        self._check_stock_alerts(drug.sku)
        return sale

    def sales_for(self, sku: str) -> list[Sale]:
        from .utils import normalize_sku
        sku = normalize_sku(sku)
        return [s for s in self.sales if s.sku == sku]

    # -- convenience passthroughs -------------------------------------------
    def stock_level(self, sku: str) -> dict:
        return self.inventory.stock_level(sku)

    def low_stock(self) -> list[dict]:
        return self.inventory.low_stock()

    def inventory_value(self) -> dict:
        return self.inventory.inventory_value()

    def dashboard(self) -> dict:
        return self.reporter.dashboard()

    # -- persistence ---------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "config": self.config.to_dict(),
            "inventory": self.inventory.to_dict(),
            "suppliers": self.suppliers.to_list(),
            "orders": self.orders.to_list(),
            "prescriptions": self.prescriptions.to_list(),
            "users": self.users.to_list(),
            "sales": [s.to_dict() for s in self.sales],
            "audit": self.audit.to_list(),
            "notifications": self.notifications.to_list(),
        }

    def load_dict(self, data: dict) -> "PharmacyPlatform":
        self.config = PlatformConfig.from_dict(data.get("config"))
        self.inventory.config = self.config
        self.expiry.config = self.config
        self.inventory.load(data.get("inventory", {}))
        self.suppliers.load(data.get("suppliers", []))
        self.orders.load(data.get("orders", []))
        self.prescriptions.load(data.get("prescriptions", []))
        self.users.load(data.get("users", []))
        self.sales = [Sale.from_dict(row) for row in data.get("sales", [])]
        self.audit.load(data.get("audit", []))
        self.notifications.load(data.get("notifications", []))
        return self

    def save(self, path: str) -> str:
        save_snapshot(path, self.to_dict())
        self.audit.record("platform.saved", "platform", path)
        return path

    @classmethod
    def load(cls, path: str) -> "PharmacyPlatform":
        return cls().load_dict(load_snapshot(path))


def seed_demo(platform: PharmacyPlatform | None = None) -> PharmacyPlatform:
    """Deterministic demo data used by the CLI and examples."""
    platform = platform or PharmacyPlatform()
    supplier = platform.add_supplier(
        name="MediSupply Distribution", email="orders@medisupply.example",
        phone="+1 555 010 2233", lead_time_days=5)
    platform.suppliers.rate(supplier.supplier_id, 4.5)
    catalogue = [
        ("AMX-500", "Amoxicillin 500mg", "amoxicillin", "capsule", "12.50", True),
        ("IBU-200", "Ibuprofen 200mg", "ibuprofen", "tablet", "8.00", False),
        ("PAR-500", "Paracetamol 500mg", "paracetamol", "tablet", "5.25", False),
        ("INS-100", "Insulin 100IU/ml", "insulin glargine", "injection",
         "45.00", True),
        ("CET-10", "Cetirizine 10mg", "cetirizine", "tablet", "6.75", False),
    ]
    for sku, name, generic, form, price, rx in catalogue:
        platform.add_drug(sku=sku, name=name, generic_name=generic,
                          dosage_form=form, unit_price=price,
                          prescription_required=rx, reorder_level=40,
                          reorder_quantity=200,
                          storage_class="refrigerated" if sku == "INS-100"
                          else "ambient")
    batches = [
        ("AMX-500", "AMX-2401", 300, "2028-03-01", "6.00"),
        ("AMX-500", "AMX-2402", 150, "2027-09-01", "6.10"),
        ("IBU-200", "IBU-118", 500, "2028-01-15", "3.20"),
        ("PAR-500", "PAR-090", 800, "2027-12-01", "2.00"),
        ("INS-100", "INS-77", 60, "2027-08-01", "28.00"),
        ("CET-10", "CET-31", 25, "2028-05-01", "2.50"),
    ]
    for sku, lot, qty, expiry, cost in batches:
        platform.receive_batch(sku=sku, lot=lot, quantity=qty,
                               expiry_date=expiry, unit_cost=cost,
                               supplier_id=supplier.supplier_id)
    platform.prescriptions.register(
        reference="RX-1001", sku="AMX-500", quantity=30,
        issued_date="2026-01-01", expiry_date="2028-01-01",
        refills_allowed=2, patient_ref="PAT-1", prescriber_ref="PR-9")
    return platform
