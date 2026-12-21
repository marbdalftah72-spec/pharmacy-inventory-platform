# CLI reference

```bash
python3 -m pharmacy_inventory.cli <command> [options]
# or, after installation:
pharmacy-inventory <command> [options]
```

| Command | Purpose |
| --- | --- |
| `demo` | Seed demo data, dispense once, print sale + dashboard JSON |
| `seed --db FILE` | Write demo data to a JSON snapshot |
| `report [--db FILE]` | Dashboard JSON |
| `list-drugs [--db FILE]` | Catalogue JSON |
| `low-stock [--db FILE]` | Low-stock JSON |
| `expiry [--db FILE]` | Near-expiry JSON |
| `sales-summary [--db FILE]` | Sales summary JSON |
| `add-drug --sku --name --generic-name --dosage-form --unit-price [--db]` | Add a drug |
| `receive-batch --sku --lot --quantity --expiry-date --unit-cost [--db]` | Receive stock |
| `stock --sku [--db FILE]` | Stock level JSON |
| `dispense --sku --quantity [--prescription-ref] [--discount-percent] [--db]` | Dispense FEFO |
| `export --kind stock\|sales [--db FILE]` | CSV to stdout |
| `markdown-report [--db FILE]` | Markdown dashboard to stdout |

Mutating commands persist back to `--db` when given. Domain errors print a
JSON error envelope to stderr and exit with code 1.
