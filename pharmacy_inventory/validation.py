"""Input validation helpers used by every subsystem."""
from __future__ import annotations

import re
from datetime import date

from .errors import ValidationError
from .utils import money, parse_date

DOSAGE_FORMS = {
    "tablet", "capsule", "syrup", "suspension", "injection", "cream",
    "ointment", "drops", "inhaler", "patch", "powder", "solution",
    "suppository", "spray", "gel", "other",
}
STORAGE_CLASSES = {"ambient", "refrigerated", "frozen", "controlled_room"}
ROLES = {"admin", "pharmacist", "technician", "auditor", "viewer"}
ORDER_STATUSES = {"draft", "submitted", "approved", "partially_received",
                  "received", "cancelled"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9 ()-]{6,19}$")


def require_text(value, field: str, *, max_len: int = 200) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} is required")
    value = value.strip()
    if len(value) > max_len:
        raise ValidationError(f"{field} exceeds {max_len} characters")
    return value


def optional_text(value, field: str, *, max_len: int = 500) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be text")
    value = value.strip()
    if len(value) > max_len:
        raise ValidationError(f"{field} exceeds {max_len} characters")
    return value


def require_positive_int(value, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValidationError(f"{field} must be a positive integer")
    return value


def require_non_negative_int(value, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError(f"{field} must be a non-negative integer")
    return value


def require_money_non_negative(value, field: str):
    result = money(value)
    if result < 0:
        raise ValidationError(f"{field} must not be negative")
    return result


def require_choice(value, field: str, choices: set) -> str:
    if value not in choices:
        raise ValidationError(
            f"{field} must be one of {sorted(choices)}", details={"value": value})
    return value


def validate_email(value: str) -> str:
    value = require_text(value, "email", max_len=254)
    if not EMAIL_RE.match(value):
        raise ValidationError(f"invalid email: {value!r}")
    return value.lower()


def validate_phone(value: str) -> str:
    value = require_text(value, "phone", max_len=32)
    if not PHONE_RE.match(value):
        raise ValidationError(f"invalid phone: {value!r}")
    return value


def validate_barcode(value) -> str:
    if value is None or value == "":
        return ""
    value = require_text(str(value), "barcode", max_len=64)
    if not re.fullmatch(r"[0-9A-Za-z-]{4,64}", value):
        raise ValidationError(f"invalid barcode: {value!r}")
    return value


def validate_expiry(expiry, manufacture=None, *, allow_past: bool = False,
                    reference: date | None = None) -> date:
    expiry_date = parse_date(expiry)
    if manufacture is not None:
        made = parse_date(manufacture)
        if expiry_date <= made:
            raise ValidationError("expiry_date must be after manufacture_date")
    if not allow_past and reference is not None and expiry_date < reference:
        raise ValidationError("expiry_date is in the past")
    return expiry_date


def validate_percentage(value, field: str):
    result = money(value)
    if result < 0 or result > 100:
        raise ValidationError(f"{field} must be between 0 and 100")
    return result


def ensure_payload_dict(payload) -> dict:
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise ValidationError("payload must be an object")
    return payload


def reject_unknown(payload: dict, allowed: set) -> None:
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValidationError(f"unknown fields: {unknown}",
                              details={"unknown": unknown})
