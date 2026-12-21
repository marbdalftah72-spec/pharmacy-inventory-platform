"""Allow `python -m pharmacy_inventory` as a CLI alias."""
from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
