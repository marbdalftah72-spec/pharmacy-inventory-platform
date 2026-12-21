"""Command-line interface: python -m pharmacy_inventory.cli <command>."""
from __future__ import annotations

import argparse
import json
import sys

from .errors import PharmacyError
from .platform import PharmacyPlatform, seed_demo
from .storage import snapshot_exists


def _load(db: str | None) -> PharmacyPlatform:
    if db and snapshot_exists(db):
        return PharmacyPlatform.load(db)
    return PharmacyPlatform()


def _save(platform: PharmacyPlatform, db: str | None) -> None:
    if db:
        platform.save(db)


def _print(data) -> None:
    print(json.dumps(data, indent=2, sort_keys=True, default=str))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pharmacy-inventory",
        description="Pharmacy Inventory Platform CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="seed demo data, dispense, print dashboard")

    seed = sub.add_parser("seed", help="write demo data to a snapshot file")
    seed.add_argument("--db", required=True)

    for name, help_text in [
            ("report", "print the dashboard report"),
            ("list-drugs", "list catalogue entries"),
            ("low-stock", "list items at/below reorder level"),
            ("expiry", "print near-expiry report"),
            ("sales-summary", "print sales summary")]:
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("--db")

    add = sub.add_parser("add-drug", help="add a drug to the catalogue")
    add.add_argument("--db")
    add.add_argument("--sku", required=True)
    add.add_argument("--name", required=True)
    add.add_argument("--generic-name", required=True)
    add.add_argument("--dosage-form", required=True)
    add.add_argument("--unit-price", required=True)
    add.add_argument("--reorder-level", type=int, default=10)
    add.add_argument("--prescription-required", action="store_true")

    batch = sub.add_parser("receive-batch", help="receive a stock batch")
    batch.add_argument("--db")
    batch.add_argument("--sku", required=True)
    batch.add_argument("--lot", required=True)
    batch.add_argument("--quantity", type=int, required=True)
    batch.add_argument("--expiry-date", required=True)
    batch.add_argument("--unit-cost", required=True)

    stock = sub.add_parser("stock", help="show stock level for a SKU")
    stock.add_argument("--db")
    stock.add_argument("--sku", required=True)

    dispense = sub.add_parser("dispense", help="dispense stock (FEFO)")
    dispense.add_argument("--db")
    dispense.add_argument("--sku", required=True)
    dispense.add_argument("--quantity", type=int, required=True)
    dispense.add_argument("--customer-ref", default="")
    dispense.add_argument("--prescription-ref", default="")
    dispense.add_argument("--discount-percent", default="0")

    export = sub.add_parser("export", help="export stock or sales as CSV")
    export.add_argument("--db")
    export.add_argument("--kind", choices=["stock", "sales"], default="stock")

    markdown = sub.add_parser("markdown-report",
                              help="print the dashboard as Markdown")
    markdown.add_argument("--db")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "demo":
            platform = seed_demo()
            sale = platform.dispense(sku="IBU-200", quantity=20,
                                     customer_ref="C-100",
                                     discount_percent="5", tax_percent="10")
            _print({"sale": sale.to_dict(), "dashboard": platform.dashboard()})
            return 0
        if args.command == "seed":
            platform = seed_demo()
            platform.save(args.db)
            _print({"seeded": args.db, "dashboard": platform.dashboard()})
            return 0

        platform = _load(getattr(args, "db", None))
        if args.command == "report":
            _print(platform.dashboard())
        elif args.command == "list-drugs":
            _print([d.to_dict() for d in platform.inventory.search_drugs()])
        elif args.command == "low-stock":
            _print(platform.low_stock())
        elif args.command == "expiry":
            _print(platform.expiry.report())
        elif args.command == "sales-summary":
            _print(platform.reporter.sales_summary())
        elif args.command == "add-drug":
            drug = platform.add_drug(
                sku=args.sku, name=args.name, generic_name=args.generic_name,
                dosage_form=args.dosage_form, unit_price=args.unit_price,
                reorder_level=args.reorder_level,
                prescription_required=args.prescription_required)
            _print(drug.to_dict())
            _save(platform, args.db)
        elif args.command == "receive-batch":
            batch = platform.receive_batch(
                sku=args.sku, lot=args.lot, quantity=args.quantity,
                expiry_date=args.expiry_date, unit_cost=args.unit_cost)
            _print(batch.to_dict())
            _save(platform, args.db)
        elif args.command == "stock":
            _print(platform.stock_level(args.sku))
        elif args.command == "dispense":
            sale = platform.dispense(
                sku=args.sku, quantity=args.quantity,
                customer_ref=args.customer_ref,
                prescription_ref=args.prescription_ref,
                discount_percent=args.discount_percent)
            _print(sale.to_dict())
            _save(platform, args.db)
        elif args.command == "export":
            sys.stdout.write(platform.reporter.stock_csv()
                             if args.kind == "stock"
                             else platform.reporter.sales_csv())
        elif args.command == "markdown-report":
            sys.stdout.write(platform.reporter.dashboard_markdown())
        return 0
    except PharmacyError as exc:
        print(json.dumps({"ok": False, "error": exc.to_dict()}, indent=2),
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
