# Operations guide

## Daily workflow

1. **Receive stock** — approve purchase orders, then receive against them so
   batches carry supplier and cost provenance. Direct `receive-batch` is
   available for ad-hoc deliveries.
2. **Dispense** — sales allocate FEFO automatically; prescription-required
   drugs demand a valid prescription reference within its quantity cap.
3. **Watch alerts** — `refresh_alerts()` (or the CLI `low-stock` / `expiry`
   commands) surfaces reorder and expiry risks as notifications.
4. **Expiry hygiene** — run `expiry.quarantine_expired()` on a schedule, then
   `write_off_expired()` after review to zero expired quantities with a
   value report.
5. **Reorder** — low-stock rows include a suggested order quantity; use
   `analytics.reorder_point`, `safety_stock`, and
   `economic_order_quantity` to tune thresholds per SKU.
6. **Report** — dashboard JSON for systems, Markdown for humans, CSV for
   spreadsheets. ABC classification focuses attention on revenue drivers.

## Configuration

`PlatformConfig` fields: `currency`, `default_tax_percent`,
`expiry_warning_days`, `expiry_critical_days`, `allow_expired_receipt`,
`max_discount_percent`, `page_size`. Load from a dict or from environment
variables prefixed `PHARMACY_` (currency, expiry thresholds, page size).

## Persistence and backup

`platform.save(path)` writes an atomic, versioned JSON snapshot;
`PharmacyPlatform.load(path)` restores it. Snapshot files are plain JSON and
can be backed up with any file tooling. Treat snapshots containing user
records as sensitive: credential hashes are included for restore.
