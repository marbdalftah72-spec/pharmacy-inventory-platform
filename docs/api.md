# API-like interface

`PharmacyAPI.dispatch(method, path, payload=None, query=None)` returns a
JSON-ready envelope: `{"ok": bool, "status": int, "data": ..., "error": ...}`.
Mount it behind an HTTP framework or call it in-process.

## Routes

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness + catalogue size |
| GET | `/drugs` | List/search drugs (`q`, `dosage_form`, `page`, `page_size`) |
| POST | `/drugs` | Create a drug (201) |
| GET | `/drugs/{sku}` | Fetch one drug |
| GET | `/drugs/{sku}/stock` | Stock level for a SKU |
| POST | `/batches` | Receive a batch (201) |
| GET | `/suppliers` | List/search suppliers |
| POST | `/suppliers` | Create a supplier (201) |
| GET | `/orders` | List orders (`status` filter) |
| POST | `/orders` | Create a purchase order (201) |
| POST | `/orders/{id}/submit` | draft → submitted |
| POST | `/orders/{id}/approve` | submitted → approved |
| POST | `/orders/{id}/receive` | Receive `{receipts: [...]}` (partial allowed) |
| POST | `/orders/{id}/cancel` | Cancel an order |
| POST | `/prescriptions` | Register a prescription record (201) |
| POST | `/sales` | Dispense stock FEFO (201) |
| GET | `/sales` | List sales (`sku` filter) |
| POST | `/pricing/quote` | Price quote with discount/tax/coverage |
| GET | `/reports/dashboard` | Full dashboard |
| GET | `/reports/inventory-value` | Cost/retail valuation |
| GET | `/reports/low-stock` | Items at/below reorder level |
| GET | `/reports/expiry` | Near-expiry batches (`within_days`) |
| GET | `/reports/sales-summary` | Revenue, tax, discounts |
| GET | `/notifications` | Notification queue (`unread_only`) |
| GET | `/audit` | Audit trail (`limit`) |

Errors carry a stable `code` (`validation_error`, `not_found`, `conflict`,
`insufficient_stock`, `invalid_transition`, ...) and an HTTP-style status.
