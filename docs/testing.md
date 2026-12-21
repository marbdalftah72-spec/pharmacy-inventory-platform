# Testing

```bash
python3 -m unittest discover -s tests -v
```

The suite (60+ tests) covers catalogue and batch rules, FEFO allocation,
reservations, quarantine, supplier ratings, the purchase-order lifecycle,
prescription caps and refills, pricing math, analytics formulas, expiry
sweeps, the API envelope and routes, JSON persistence round-trips, users and
permissions, reporting exports, and CLI commands. Everything runs
on the standard library `unittest` runner with no fixtures on disk.
