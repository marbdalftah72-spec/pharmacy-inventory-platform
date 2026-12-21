import unittest
from datetime import date

from pharmacy_inventory import PharmacyPlatform, seed_demo
from pharmacy_inventory.errors import (ConflictError, InsufficientStockError,
                                       NotFoundError, ValidationError)

REF = date(2026, 12, 20)


def make():
    p = PharmacyPlatform()
    p.add_drug(sku="AMX-500", name="Amoxicillin 500mg", generic_name="amoxicillin",
               dosage_form="capsule", unit_price="12.50", reorder_level=10)
    return p


class CatalogueTests(unittest.TestCase):
    def test_add_and_get_drug(self):
        p = make()
        self.assertEqual(p.inventory.get_drug("amx-500").name,
                         "Amoxicillin 500mg")

    def test_duplicate_sku_rejected(self):
        p = make()
        with self.assertRaises(ConflictError):
            p.add_drug(sku="AMX-500", name="x", generic_name="y",
                       dosage_form="tablet", unit_price="1")

    def test_duplicate_barcode_rejected(self):
        p = make()
        p.inventory.drugs["AMX-500"].barcode = "123456"
        with self.assertRaises(ConflictError):
            p.add_drug(sku="OTH-1", name="x", generic_name="y",
                       dosage_form="tablet", unit_price="1", barcode="123456")

    def test_invalid_dosage_form(self):
        p = PharmacyPlatform()
        with self.assertRaises(ValidationError):
            p.add_drug(sku="X-1", name="x", generic_name="y",
                       dosage_form="vapour", unit_price="1")

    def test_negative_price_rejected(self):
        p = PharmacyPlatform()
        with self.assertRaises(ValidationError):
            p.add_drug(sku="X-1", name="x", generic_name="y",
                       dosage_form="tablet", unit_price="-1")

    def test_missing_drug(self):
        with self.assertRaises(NotFoundError):
            make().inventory.get_drug("NOPE-1")

    def test_search_and_price_update(self):
        p = seed_demo()
        self.assertTrue(p.inventory.search_drugs("ibuprofen"))
        p.inventory.update_price("IBU-200", "9.00")
        self.assertEqual(str(p.inventory.get_drug("IBU-200").unit_price), "9.00")

    def test_deactivate_hides_from_search(self):
        p = make()
        p.inventory.deactivate_drug("AMX-500")
        self.assertEqual(p.inventory.search_drugs("amoxicillin"), [])


class BatchTests(unittest.TestCase):
    def test_receive_and_stock_level(self):
        p = make()
        p.receive_batch(sku="AMX-500", lot="L1", quantity=100,
                        expiry_date="2028-01-01", unit_cost="6")
        level = p.stock_level("AMX-500")
        self.assertEqual(level["available"], 100)
        self.assertFalse(level["below_reorder_level"])

    def test_duplicate_lot_rejected(self):
        p = make()
        p.receive_batch(sku="AMX-500", lot="L1", quantity=10,
                        expiry_date="2028-01-01", unit_cost="6")
        with self.assertRaises(ConflictError):
            p.receive_batch(sku="AMX-500", lot="L1", quantity=10,
                            expiry_date="2028-01-01", unit_cost="6")

    def test_expired_receipt_rejected(self):
        p = make()
        with self.assertRaises(ValidationError):
            p.receive_batch(sku="AMX-500", lot="L1", quantity=10,
                            expiry_date="2020-01-01", unit_cost="6")

    def test_expiry_before_manufacture_rejected(self):
        p = make()
        with self.assertRaises(ValidationError):
            p.receive_batch(sku="AMX-500", lot="L1", quantity=10,
                            expiry_date="2028-01-01",
                            manufacture_date="2028-06-01", unit_cost="6")

    def test_fefo_order(self):
        p = make()
        p.receive_batch(sku="AMX-500", lot="LATE", quantity=50,
                        expiry_date="2028-06-01", unit_cost="6")
        p.receive_batch(sku="AMX-500", lot="EARLY", quantity=50,
                        expiry_date="2027-06-01", unit_cost="6")
        plan = p.inventory.allocate_fefo("AMX-500", 60, REF)
        self.assertEqual([x["lot"] for x in plan], ["EARLY", "LATE"])
        self.assertEqual(plan[1]["quantity"], 10)

    def test_insufficient_stock(self):
        p = make()
        p.receive_batch(sku="AMX-500", lot="L1", quantity=5,
                        expiry_date="2028-01-01", unit_cost="6")
        with self.assertRaises(InsufficientStockError):
            p.inventory.allocate_fefo("AMX-500", 6, REF)

    def test_quarantined_not_allocated(self):
        p = make()
        batch = p.receive_batch(sku="AMX-500", lot="L1", quantity=50,
                                expiry_date="2028-01-01", unit_cost="6")
        p.inventory.quarantine_batch(batch.batch_id)
        with self.assertRaises(InsufficientStockError):
            p.inventory.allocate_fefo("AMX-500", 1, REF)
        p.inventory.release_quarantine(batch.batch_id)
        self.assertEqual(len(p.inventory.allocate_fefo("AMX-500", 1, REF)), 1)

    def test_reserve_and_release(self):
        p = make()
        p.receive_batch(sku="AMX-500", lot="L1", quantity=50,
                        expiry_date="2028-01-01", unit_cost="6")
        plan = p.inventory.reserve("AMX-500", 20, REF)
        self.assertEqual(p.stock_level("AMX-500")["available"], 30)
        p.inventory.release_reservation(plan)
        self.assertEqual(p.stock_level("AMX-500")["available"], 50)

    def test_adjust_batch(self):
        p = make()
        batch = p.receive_batch(sku="AMX-500", lot="L1", quantity=50,
                                expiry_date="2028-01-01", unit_cost="6")
        p.inventory.adjust_batch(batch.batch_id, -5, "damaged units")
        self.assertEqual(p.inventory.get_batch(batch.batch_id).quantity, 45)
        with self.assertRaises(ValidationError):
            p.inventory.adjust_batch(batch.batch_id, -100, "too much")

    def test_low_stock_and_value(self):
        p = seed_demo()
        skus = [r["sku"] for r in p.low_stock()]
        self.assertIn("CET-10", skus)
        value = p.inventory_value()
        self.assertGreater(int(value["units"]), 0)
        self.assertGreater(float(value["retail_value"]),
                           float(value["cost_value"]))


if __name__ == "__main__":
    unittest.main()
