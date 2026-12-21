"""Reports and exports (dict, CSV, Markdown) over platform state."""
from __future__ import annotations

import csv
import io
from decimal import Decimal

from .analytics import abc_classification, sales_by_sku, top_sellers
from .utils import money_str, today


class Reporter:
    def __init__(self, platform):
        self.platform = platform

    def stock_report(self) -> list[dict]:
        inventory = self.platform.inventory
        return [inventory.stock_level(drug.sku)
                for drug in inventory.search_drugs(active_only=False)]

    def sales_summary(self) -> dict:
        sales = self.platform.sales
        revenue = sum((s.total for s in sales), Decimal("0.00"))
        tax = sum((s.tax_amount for s in sales), Decimal("0.00"))
        discounts = sum((s.discount_amount for s in sales), Decimal("0.00"))
        return {"transactions": len(sales),
                "units_sold": sum(s.quantity for s in sales),
                "revenue": money_str(revenue), "tax_collected": money_str(tax),
                "discounts_given": money_str(discounts),
                "average_transaction": money_str(revenue / len(sales))
                if sales else "0.00"}

    def dashboard(self) -> dict:
        platform = self.platform
        return {
            "generated_on": today().isoformat(),
            "currency": platform.config.currency,
            "drugs": len(platform.inventory.drugs),
            "batches": len(platform.inventory.batches),
            "suppliers": len(platform.suppliers.search()),
            "open_orders": len([o for o in platform.orders.list()
                                if o.status not in {"received", "cancelled"}]),
            "inventory": platform.inventory.inventory_value(),
            "low_stock_count": len(platform.inventory.low_stock()),
            "expiry": platform.expiry.summary(),
            "sales": self.sales_summary(),
            "unread_notifications": platform.notifications.unread_count(),
            "audit_events": platform.audit.count(),
        }

    def abc_report(self) -> dict:
        revenue = {sku: row["revenue"]
                   for sku, row in sales_by_sku(self.platform.sales).items()}
        return abc_classification(revenue)

    def top_sellers(self, limit: int = 10) -> list[dict]:
        return top_sellers(self.platform.sales, limit)

    @staticmethod
    def to_csv(rows: list[dict], fieldnames: list[str] | None = None) -> str:
        if not rows and not fieldnames:
            return ""
        fields = fieldnames or list(rows[0].keys())
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
        return buffer.getvalue()

    def stock_csv(self) -> str:
        return self.to_csv(self.stock_report(),
                           ["sku", "name", "on_hand", "reserved", "available",
                            "expired", "quarantined", "reorder_level",
                            "below_reorder_level", "batch_count"])

    def sales_csv(self) -> str:
        rows = [s.to_dict() for s in self.platform.sales]
        return self.to_csv(rows, ["sale_id", "sku", "quantity", "unit_price",
                                  "subtotal", "discount_amount", "tax_amount",
                                  "total", "customer_ref", "created_at"])

    def dashboard_markdown(self) -> str:
        data = self.dashboard()
        lines = ["# Pharmacy Inventory Dashboard", "",
                 f"Generated: {data['generated_on']} ({data['currency']})", "",
                 "| Metric | Value |", "| --- | --- |",
                 f"| Drugs | {data['drugs']} |",
                 f"| Batches | {data['batches']} |",
                 f"| Suppliers | {data['suppliers']} |",
                 f"| Open orders | {data['open_orders']} |",
                 f"| Units on hand (usable) | {data['inventory']['units']} |",
                 f"| Inventory cost value | {data['inventory']['cost_value']} |",
                 f"| Inventory retail value | {data['inventory']['retail_value']} |",
                 f"| Low-stock items | {data['low_stock_count']} |",
                 f"| Sales transactions | {data['sales']['transactions']} |",
                 f"| Revenue | {data['sales']['revenue']} |", "",
                 "## Low stock", ""]
        low = self.platform.inventory.low_stock()
        if low:
            lines += ["| SKU | Available | Reorder level |", "| --- | --- | --- |"]
            lines += [f"| {r['sku']} | {r['available']} | {r['reorder_level']} |"
                      for r in low]
        else:
            lines.append("No items below reorder level.")
        return "\n".join(lines) + "\n"
