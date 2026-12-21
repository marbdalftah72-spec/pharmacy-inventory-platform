# Pharmacy Inventory Platform

Author: Ammar — AI Engineer

A runnable, dependency-free Python platform for pharmacy inventory
operations: catalogue management, batch/lot tracking with FEFO dispensing,
expiry control, supplier management, purchase orders, pricing, sales,
prescription-record validation, reporting, analytics, audit trails,
notifications, role-based access, JSON persistence, a CLI, and an
API-like dispatch interface suitable for embedding behind a web framework.

## Highlights

- **Catalogue & batches** — drugs with SKU/barcode uniqueness, dosage forms,
  controlled-substance flags, reorder thresholds, and lot-level batches with
  manufacture/expiry dates and quarantine state.
- **FEFO dispensing** — first-expiry-first-out allocation that never dispenses
  expired or quarantined stock and supports reservations.
- **Expiry engine** — expired / critical / warning / ok classification,
  quarantine sweeps, and near-expiry reports.
- **Procurement** — suppliers with ratings and lead times, purchase orders
  with a strict status lifecycle, partial receiving, and cancellation rules.
- **Pricing** — markup, discount, tax, and coverage/copay calculations with
  exact `Decimal` money handling.
- **Reporting & analytics** — inventory valuation, sales summaries, CSV and
  Markdown exports, ABC classification, turnover, reorder points, and EOQ.
- **Governance** — append-only audit log, role permissions, hashed
  credentials (PBKDF2), and an in-app notification queue.
- **Interfaces** — argparse CLI (`python -m pharmacy_inventory.cli`) and an
  API-like `dispatch(method, path, payload)` router returning JSON-ready
  envelopes.
- **Persistence** — atomic JSON snapshot save/load of the whole platform.

## Quick start

```bash
cd project67-pharmacy-inventory-platform
python3 -m pharmacy_inventory.cli demo
python3 -m pharmacy_inventory.cli seed --db /tmp/pharmacy.json
python3 -m pharmacy_inventory.cli report --db /tmp/pharmacy.json
python3 -m pharmacy_inventory.cli list-drugs --db /tmp/pharmacy.json
python3 -m unittest discover -s tests -v
```

No third-party packages are required; Python 3.10+ standard library only.

## Library use

```python
from pharmacy_inventory import PharmacyPlatform

platform = PharmacyPlatform()
platform.add_drug(sku="AMX-500", name="Amoxicillin 500mg",
                  generic_name="amoxicillin", dosage_form="capsule",
                  unit_price="12.50", reorder_level=50)
platform.receive_batch(sku="AMX-500", lot="L-001", quantity=200,
                       expiry_date="2027-06-01", unit_cost="6.00")
sale = platform.dispense(sku="AMX-500", quantity=30, customer_ref="C-1")
print(sale.total)
print(platform.inventory_value())
```

## API-like interface

```python
from pharmacy_inventory.api import PharmacyAPI
api = PharmacyAPI()
print(api.dispatch("POST", "/drugs", {"sku": "IBU-200", "name": "Ibuprofen 200mg",
      "generic_name": "ibuprofen", "dosage_form": "tablet", "unit_price": "8.00"}))
print(api.dispatch("GET", "/reports/inventory-value"))
```

## Project layout

```
pharmacy_inventory/   source package (19 modules)
tests/                unittest suite (50+ tests)
docs/                 architecture, API, CLI, data model, operations guides
examples/             runnable example script
```

## Documentation

- [Architecture](docs/architecture.md)
- [API reference](docs/api.md)
- [CLI reference](docs/cli.md)
- [Data model](docs/data-model.md)
- [Operations](docs/operations.md)
- [Testing](docs/testing.md)

## License

MIT — see [LICENSE](LICENSE).

---

## 🖼️ Project Snapshot

![Pharmacy Inventory Platform cover](https://capsule-render.vercel.app/api?type=waving&color=0:0f2027,50:203a43,100:2c5364&height=160&section=header&text=Pharmacy%20Inventory&fontSize=38&fontColor=ffffff&animation=fadeIn)

![Pharmacy Inventory Platform repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=pharmacy-inventory-platform&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [💼 LinkedIn](https://www.linkedin.com/in/ammar-abdelfttah-4279b0325/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)
