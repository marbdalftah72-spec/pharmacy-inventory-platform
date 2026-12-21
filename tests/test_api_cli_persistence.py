import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from pharmacy_inventory import PharmacyAPI, PharmacyPlatform, seed_demo
from pharmacy_inventory.cli import main as cli_main
from pharmacy_inventory.config import PlatformConfig
from pharmacy_inventory.errors import (AuthenticationError,
                                       PermissionDeniedError, ValidationError)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.api = PharmacyAPI(seed_demo())

    def test_health_and_routes(self):
        result = self.api.dispatch("GET", "/health")
        self.assertTrue(result["ok"])
        self.assertGreater(len(self.api.routes()), 15)

    def test_create_and_fetch_drug(self):
        created = self.api.dispatch("POST", "/drugs", {
            "sku": "VIT-D", "name": "Vitamin D", "generic_name": "cholecalciferol",
            "dosage_form": "tablet", "unit_price": "9.99"})
        self.assertEqual(created["status"], 201)
        fetched = self.api.dispatch("GET", "/drugs/VIT-D")
        self.assertEqual(fetched["data"]["name"], "Vitamin D")

    def test_unknown_route_envelope(self):
        result = self.api.dispatch("GET", "/nope")
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], 404)

    def test_validation_envelope(self):
        result = self.api.dispatch("POST", "/drugs", {"sku": "X-1"})
        self.assertFalse(result["ok"])
        self.assertIn(result["status"], (400, 422))

    def test_dispense_via_api_and_reports(self):
        sale = self.api.dispatch("POST", "/sales",
                                 {"sku": "IBU-200", "quantity": 5})
        self.assertEqual(sale["status"], 201)
        summary = self.api.dispatch("GET", "/reports/sales-summary")
        self.assertEqual(summary["data"]["transactions"], 1)
        dashboard = self.api.dispatch("GET", "/reports/dashboard")
        self.assertTrue(dashboard["data"]["drugs"] >= 5)

    def test_order_flow_via_api(self):
        supplier = self.api.dispatch("GET", "/suppliers")["data"][0]
        order = self.api.dispatch("POST", "/orders", {
            "supplier_id": supplier["supplier_id"],
            "lines": [{"sku": "PAR-500", "quantity": 10, "unit_cost": "2"}]})
        oid = order["data"]["order_id"]
        self.assertTrue(self.api.dispatch(
            "POST", f"/orders/{oid}/submit")["ok"])
        self.assertTrue(self.api.dispatch(
            "POST", f"/orders/{oid}/approve")["ok"])
        received = self.api.dispatch("POST", f"/orders/{oid}/receive", {
            "receipts": [{"sku": "PAR-500", "quantity": 10, "lot": "API-1",
                          "expiry_date": "2028-06-01"}]})
        self.assertEqual(received["data"]["status"], "received")

    def test_quote_endpoint(self):
        result = self.api.dispatch("POST", "/pricing/quote",
                                   {"unit_price": "10", "quantity": 3})
        self.assertEqual(result["data"]["total"], "30.00")


class PersistenceTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "snap.json")
            platform = seed_demo()
            platform.dispense(sku="IBU-200", quantity=7)
            platform.save(path)
            loaded = PharmacyPlatform.load(path)
            self.assertEqual(len(loaded.inventory.drugs), 5)
            self.assertEqual(len(loaded.sales), 1)
            self.assertEqual(loaded.stock_level("IBU-200")["available"],
                             platform.stock_level("IBU-200")["available"])
            self.assertGreater(loaded.audit.count(), 0)

    def test_missing_snapshot(self):
        with self.assertRaises(Exception):
            PharmacyPlatform.load("/tmp/definitely-missing-pharmacy.json")


class UsersAndConfigTests(unittest.TestCase):
    def test_user_auth_and_permissions(self):
        p = PharmacyPlatform()
        user = p.users.create("amina", "amina@example.com", "pharmacist",
                              "correct-horse-9")
        self.assertTrue(user.can("sales:write"))
        self.assertFalse(user.can("audit:read"))
        with self.assertRaises(PermissionDeniedError):
            user.require("audit:read")
        self.assertEqual(p.users.authenticate("amina", "correct-horse-9").user_id,
                         user.user_id)
        with self.assertRaises(AuthenticationError):
            p.users.authenticate("amina", "wrong-credential")

    def test_admin_wildcard_and_deactivate(self):
        p = PharmacyPlatform()
        admin = p.users.create("root", "root@example.com", "admin",
                               "correct-horse-9")
        self.assertTrue(admin.can("anything:at-all"))
        p.users.deactivate(admin.user_id)
        with self.assertRaises(AuthenticationError):
            p.users.authenticate("root", "correct-horse-9")

    def test_config_validation(self):
        self.assertEqual(PlatformConfig(currency="eur").currency, "EUR")
        with self.assertRaises(ValidationError):
            PlatformConfig(currency="EURO")
        with self.assertRaises(ValidationError):
            PlatformConfig.from_dict({"unknown_field": 1})


class ReportingTests(unittest.TestCase):
    def test_dashboard_csv_markdown(self):
        p = seed_demo()
        p.dispense(sku="PAR-500", quantity=100)
        dashboard = p.dashboard()
        self.assertEqual(dashboard["sales"]["units_sold"], 100)
        self.assertIn("sku,name", p.reporter.stock_csv())
        self.assertIn("sale_id,sku", p.reporter.sales_csv())
        self.assertIn("# Pharmacy Inventory Dashboard",
                      p.reporter.dashboard_markdown())
        self.assertTrue(p.reporter.top_sellers())
        self.assertIn("PAR-500", p.reporter.abc_report())

    def test_notifications_and_audit(self):
        p = seed_demo()
        counts = p.refresh_alerts()
        self.assertGreaterEqual(counts["low_stock"], 1)
        self.assertGreater(p.notifications.unread_count(), 0)
        first = p.notifications.list(unread_only=True)[0]
        p.notifications.mark_read(first["notification_id"])
        p.notifications.mark_all_read()
        self.assertEqual(p.notifications.unread_count(), 0)
        self.assertTrue(p.audit.list(entity="drug"))


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli_main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_demo_command(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertIn("dashboard", data)
        self.assertEqual(data["sale"]["sku"], "IBU-200")

    def test_seed_report_dispense_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "db.json")
            self.assertEqual(self.run_cli(["seed", "--db", db])[0], 0)
            code, out, _ = self.run_cli(["report", "--db", db])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["drugs"], 5)
            code, out, _ = self.run_cli(
                ["dispense", "--db", db, "--sku", "IBU-200", "--quantity", "3"])
            self.assertEqual(code, 0)
            code, out, _ = self.run_cli(["stock", "--db", db,
                                         "--sku", "IBU-200"])
            self.assertEqual(json.loads(out)["available"], 497)
            code, out, _ = self.run_cli(["export", "--db", db,
                                         "--kind", "sales"])
            self.assertIn("IBU-200", out)

    def test_cli_error_exit_code(self):
        code, _, err = self.run_cli(["stock", "--sku", "NOPE-1"])
        self.assertEqual(code, 1)
        self.assertIn("not_found", err)


if __name__ == "__main__":
    unittest.main()
