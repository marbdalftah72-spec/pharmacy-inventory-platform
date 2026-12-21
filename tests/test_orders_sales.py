import unittest
from datetime import date

from pharmacy_inventory import PharmacyPlatform, seed_demo
from pharmacy_inventory.errors import (InvalidTransitionError, ValidationError)

REF = date(2026, 12, 20)


def stocked():
    p = seed_demo()
    return p


class SupplierTests(unittest.TestCase):
    def test_add_rate_best(self):
        p = PharmacyPlatform()
        a = p.add_supplier(name="Alpha", email="a@example.com", lead_time_days=3)
        b = p.add_supplier(name="Beta", email="b@example.com", lead_time_days=9)
        p.suppliers.rate(a.supplier_id, 5)
        p.suppliers.rate(a.supplier_id, 4)
        self.assertEqual(p.suppliers.get(a.supplier_id).rating, 4.5)
        self.assertEqual(p.suppliers.best().supplier_id, a.supplier_id)
        self.assertIsNone(p.suppliers.best(max_lead_time_days=1))

    def test_invalid_email_and_score(self):
        p = PharmacyPlatform()
        with self.assertRaises(ValidationError):
            p.add_supplier(name="X", email="not-an-email")
        s = p.add_supplier(name="Y")
        with self.assertRaises(ValidationError):
            p.suppliers.rate(s.supplier_id, 9)


class OrderTests(unittest.TestCase):
    def _order(self, p):
        supplier = p.suppliers.search()[0]
        return p.orders.create(
            supplier_id=supplier.supplier_id,
            lines=[{"sku": "IBU-200", "quantity": 100, "unit_cost": "3.00"}])

    def test_full_lifecycle_partial_then_received(self):
        p = stocked()
        order = self._order(p)
        self.assertEqual(order.status, "draft")
        with self.assertRaises(InvalidTransitionError):
            p.orders.approve(order.order_id)
        p.orders.submit(order.order_id)
        p.orders.approve(order.order_id)
        before = p.stock_level("IBU-200")["available"]
        p.orders.receive(order.order_id, [{"sku": "IBU-200", "quantity": 40,
                                           "lot": "NEW-1",
                                           "expiry_date": "2028-01-01"}])
        self.assertEqual(order.status, "partially_received")
        p.orders.receive(order.order_id, [{"sku": "IBU-200", "quantity": 60,
                                           "lot": "NEW-2",
                                           "expiry_date": "2028-01-01"}])
        self.assertEqual(order.status, "received")
        self.assertEqual(p.stock_level("IBU-200")["available"], before + 100)

    def test_over_receipt_rejected_atomically(self):
        p = stocked()
        order = self._order(p)
        p.orders.submit(order.order_id)
        p.orders.approve(order.order_id)
        with self.assertRaises(ValidationError):
            p.orders.receive(order.order_id, [{"sku": "IBU-200", "quantity": 101,
                                               "lot": "X-1",
                                               "expiry_date": "2028-01-01"}])
        self.assertEqual(order.lines[0].received, 0)

    def test_cancel_and_total(self):
        p = stocked()
        order = self._order(p)
        self.assertEqual(str(order.total), "300.00")
        p.orders.cancel(order.order_id)
        self.assertEqual(order.status, "cancelled")
        with self.assertRaises(InvalidTransitionError):
            p.orders.submit(order.order_id)

    def test_order_unknown_sku_and_duplicate_lines(self):
        p = stocked()
        supplier = p.suppliers.search()[0]
        with self.assertRaises(Exception):
            p.orders.create(supplier_id=supplier.supplier_id,
                            lines=[{"sku": "NOPE-1", "quantity": 1,
                                    "unit_cost": "1"}])
        with self.assertRaises(ValidationError):
            p.orders.create(supplier_id=supplier.supplier_id, lines=[
                {"sku": "IBU-200", "quantity": 1, "unit_cost": "1"},
                {"sku": "IBU-200", "quantity": 1, "unit_cost": "1"}])


class SalesTests(unittest.TestCase):
    def test_dispense_totals_and_deduction(self):
        p = stocked()
        before = p.stock_level("IBU-200")["available"]
        sale = p.dispense(sku="IBU-200", quantity=10, discount_percent="10",
                          tax_percent="10", reference=REF)
        # 80.00 - 8.00 + 7.20 = 79.20
        self.assertEqual(str(sale.total), "79.20")
        self.assertEqual(p.stock_level("IBU-200")["available"], before - 10)

    def test_prescription_required(self):
        p = stocked()
        with self.assertRaises(ValidationError):
            p.dispense(sku="AMX-500", quantity=10, reference=REF)
        sale = p.dispense(sku="AMX-500", quantity=10,
                          prescription_ref="RX-1001", reference=REF)
        self.assertEqual(sale.prescription_ref, "RX-1001")

    def test_prescription_quantity_cap_and_refills(self):
        p = stocked()
        with self.assertRaises(ValidationError):
            p.dispense(sku="AMX-500", quantity=31,
                       prescription_ref="RX-1001", reference=REF)
        p.dispense(sku="AMX-500", quantity=10, prescription_ref="RX-1001",
                   is_refill=True, reference=REF)
        record = p.prescriptions.get_by_reference("RX-1001")
        self.assertEqual(record.refills_remaining, 1)

    def test_discount_cap(self):
        p = stocked()
        with self.assertRaises(ValidationError):
            p.dispense(sku="IBU-200", quantity=1, discount_percent="90",
                       reference=REF)

    def test_expired_prescription_rejected(self):
        p = stocked()
        p.prescriptions.register(reference="RX-OLD", sku="INS-100", quantity=5,
                                 issued_date="2020-01-01",
                                 expiry_date="2020-12-31")
        with self.assertRaises(ValidationError):
            p.dispense(sku="INS-100", quantity=1, prescription_ref="RX-OLD",
                       reference=REF)


if __name__ == "__main__":
    unittest.main()
