import unittest
from datetime import date

from pharmacy_inventory import seed_demo
from pharmacy_inventory.analytics import (abc_classification, days_of_supply,
                                          economic_order_quantity,
                                          forecast_next, moving_average,
                                          reorder_point, safety_stock,
                                          turnover_ratio)
from pharmacy_inventory.errors import ValidationError
from pharmacy_inventory.expiry import classify
from pharmacy_inventory.pricing import (add_tax, apply_discount, apply_markup,
                                        margin_percent, quote,
                                        tiered_discount_percent)
from pharmacy_inventory.utils import money, normalize_sku, paginate, slugify
from pharmacy_inventory.validation import validate_email, validate_phone


class PricingTests(unittest.TestCase):
    def test_markup_discount_tax(self):
        self.assertEqual(str(apply_markup("10", "25")), "12.50")
        self.assertEqual(str(apply_discount("12.50", "20")), "10.00")
        self.assertEqual(str(add_tax("10", "10")), "11.00")

    def test_margin(self):
        self.assertEqual(str(margin_percent("6", "12")), "50.00")
        self.assertEqual(str(margin_percent("6", "0")), "0.00")

    def test_quote_with_coverage_and_cap(self):
        result = quote(unit_price="20", quantity=2, discount_percent="10",
                       tax_percent="0", coverage_percent="80")
        self.assertEqual(result["total"], "36.00")
        self.assertEqual(result["patient_pays"], "7.20")
        capped = quote(unit_price="100", quantity=1, coverage_percent="10",
                       copay_cap="25")
        self.assertEqual(capped["patient_pays"], "25.00")
        self.assertEqual(capped["covered_amount"], "75.00")

    def test_tiered_discount(self):
        tiers = [(10, "5"), (50, "10"), (100, "15")]
        self.assertEqual(str(tiered_discount_percent(60, tiers)), "10.00")
        self.assertEqual(str(tiered_discount_percent(5, tiers)), "0.00")

    def test_invalid_percentage(self):
        with self.assertRaises(ValidationError):
            apply_discount("10", "101")


class AnalyticsTests(unittest.TestCase):
    def test_eoq(self):
        self.assertEqual(economic_order_quantity(1000, 50, 2), 224)
        with self.assertRaises(ValidationError):
            economic_order_quantity(0, 50, 2)

    def test_reorder_point_and_safety_stock(self):
        self.assertEqual(reorder_point(10, 5, 20), 70)
        self.assertEqual(safety_stock(15, 10, 7, 5), 55)

    def test_moving_average_and_forecast(self):
        self.assertEqual(moving_average([1, 2, 3, 4], 2), [1.5, 2.5, 3.5])
        self.assertEqual(forecast_next([10, 20, 30], 3), 20.0)

    def test_abc(self):
        result = abc_classification({"A": "800", "B": "150", "C": "50"})
        self.assertEqual(result["A"]["class"], "A")
        self.assertEqual(result["C"]["class"], "C")

    def test_turnover_and_days_of_supply(self):
        self.assertEqual(turnover_ratio(100, 50), 2.0)
        self.assertEqual(days_of_supply(100, 10), 10.0)
        self.assertIsNone(days_of_supply(100, 0))


class ExpiryAndUtilsTests(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(classify(-1), "expired")
        self.assertEqual(classify(10), "critical")
        self.assertEqual(classify(60), "warning")
        self.assertEqual(classify(200), "ok")

    def test_expiry_report_and_quarantine(self):
        p = seed_demo()
        # Force one batch expired relative to a far-future reference.
        rows = p.expiry.report(date(2030, 1, 1))
        self.assertTrue(all(r["status"] == "expired" for r in rows))
        swept = p.expiry.quarantine_expired(date(2030, 1, 1))
        self.assertTrue(swept)
        result = p.expiry.write_off_expired(date(2030, 1, 1))
        self.assertGreater(result["units"], 0)

    def test_money_and_sku_and_slug(self):
        self.assertEqual(str(money("1.005")), "1.01")
        self.assertEqual(normalize_sku(" amx-500 "), "AMX-500")
        self.assertEqual(slugify("Ibuprofen 200 mg!"), "ibuprofen-200-mg")
        with self.assertRaises(ValidationError):
            money("abc")

    def test_paginate(self):
        page = paginate(list(range(25)), page=2, page_size=10)
        self.assertEqual(page["items"], list(range(10, 20)))
        self.assertEqual(page["pages"], 3)
        with self.assertRaises(ValidationError):
            paginate([], page=0)

    def test_email_phone_validation(self):
        self.assertEqual(validate_email("A@Example.COM"), "a@example.com")
        self.assertTrue(validate_phone("+1 555 010 2233"))
        with self.assertRaises(ValidationError):
            validate_phone("call me")


if __name__ == "__main__":
    unittest.main()
