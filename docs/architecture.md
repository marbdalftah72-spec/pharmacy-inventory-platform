# Architecture

The platform is a layered, dependency-free Python package. `PharmacyPlatform`
(`platform.py`) is the facade; each subsystem owns one concern and can also be
used directly.

| Module | Responsibility |
| --- | --- |
| `models.py` | Dataclasses: Drug, Batch, Supplier, PurchaseOrder, Sale, PrescriptionRecord |
| `inventory.py` | Catalogue, batches, FEFO allocation, reservations, adjustments, valuation |
| `orders.py` | Purchase-order lifecycle and partial receiving into batches |
| `suppliers.py` | Supplier directory, ratings, lead times |
| `prescriptions.py` | Prescription validity windows and refill accounting |
| `pricing.py` | Markup, discount, tax, coverage/copay quotes, tiered discounts |
| `expiry.py` | Expiry classification, quarantine sweeps, write-offs |
| `analytics.py` | EOQ, reorder points, safety stock, ABC, turnover, forecasting |
| `reporting.py` | Dashboard, sales summary, CSV/Markdown exports |
| `users.py` | Roles, permissions, PBKDF2 credential hashing |
| `audit.py` | Append-only audit trail |
| `notifications.py` | Low-stock / expiry notification queue |
| `storage.py` | Atomic JSON snapshot save/load |
| `config.py` | Validated runtime configuration (dict or environment) |
| `validation.py`, `errors.py`, `utils.py` | Shared validation, typed errors, money/date helpers |
| `api.py` | Framework-free `dispatch(method, path, payload)` router |
| `cli.py` | argparse command-line interface |

## Design rules

- Money is always `Decimal` quantized to cents; floats never store money.
- Dispensing allocates FEFO and never touches expired or quarantined batches.
- Multi-step mutations (order receiving) validate fully before mutating.
- Every public error is a `PharmacyError` subclass with a stable `code` and
  an HTTP-style status, so the API layer can render uniform envelopes.
- Persistence is a versioned JSON snapshot written atomically
  (temp file + `os.replace`).
