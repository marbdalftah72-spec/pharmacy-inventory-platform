"""Runtime configuration with validation."""
from __future__ import annotations

import os
from dataclasses import dataclass, asdict

from .errors import ValidationError
from .validation import reject_unknown


@dataclass
class PlatformConfig:
    currency: str = "USD"
    default_tax_percent: str = "0.00"
    expiry_warning_days: int = 90
    expiry_critical_days: int = 30
    low_stock_multiplier: float = 1.0
    allow_expired_receipt: bool = False
    max_discount_percent: str = "50.00"
    page_size: int = 50

    def __post_init__(self):
        if len(self.currency) != 3 or not self.currency.isalpha():
            raise ValidationError("currency must be a 3-letter code")
        self.currency = self.currency.upper()
        if self.expiry_critical_days < 0 or self.expiry_warning_days < self.expiry_critical_days:
            raise ValidationError("expiry thresholds are inconsistent")
        if self.page_size < 1 or self.page_size > 500:
            raise ValidationError("page_size out of range")
        from .utils import money
        if money(self.default_tax_percent) < 0 or money(self.default_tax_percent) > 100:
            raise ValidationError("default_tax_percent out of range")
        if money(self.max_discount_percent) < 0 or money(self.max_discount_percent) > 100:
            raise ValidationError("max_discount_percent out of range")

    @classmethod
    def from_dict(cls, data: dict | None) -> "PlatformConfig":
        if not data:
            return cls()
        reject_unknown(data, set(cls.__dataclass_fields__))
        return cls(**data)

    @classmethod
    def from_env(cls, prefix: str = "PHARMACY_") -> "PlatformConfig":
        data = {}
        mapping = {
            "CURRENCY": "currency",
            "EXPIRY_WARNING_DAYS": "expiry_warning_days",
            "EXPIRY_CRITICAL_DAYS": "expiry_critical_days",
            "PAGE_SIZE": "page_size",
        }
        for env_key, field_name in mapping.items():
            raw = os.environ.get(prefix + env_key)
            if raw is None:
                continue
            if field_name == "currency":
                data[field_name] = raw
            else:
                try:
                    data[field_name] = int(raw)
                except ValueError:
                    raise ValidationError(f"{prefix + env_key} must be an integer")
        return cls.from_dict(data)

    def to_dict(self) -> dict:
        return asdict(self)
