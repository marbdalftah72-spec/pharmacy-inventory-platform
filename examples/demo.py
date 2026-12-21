"""Runnable example: seed, order, receive, dispense, report."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pharmacy_inventory import PharmacyAPI, seed_demo


def main() -> None:
    platform = seed_demo()
    api = PharmacyAPI(platform)

    supplier = platform.suppliers.search()[0]
    order = platform.orders.create(
        supplier_id=supplier.supplier_id,
        lines=[{"sku": "CET-10", "quantity": 200, "unit_cost": "2.40"}])
    platform.orders.submit(order.order_id)
    platform.orders.approve(order.order_id)
    platform.orders.receive(order.order_id, [{
        "sku": "CET-10", "quantity": 200, "lot": "CET-32",
        "expiry_date": "2028-05-01"}])

    sale = platform.dispense(sku="AMX-500", quantity=30,
                             prescription_ref="RX-1001", customer_ref="C-1")
    print("Sale:", json.dumps(sale.to_dict(), indent=2))
    print("Dashboard:", json.dumps(
        api.dispatch("GET", "/reports/dashboard")["data"], indent=2))
    print(platform.reporter.dashboard_markdown())


if __name__ == "__main__":
    main()
