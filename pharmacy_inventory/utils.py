"""Shared utilities: money, dates, identifiers, pagination, text."""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

from .errors import ValidationError

CENT = Decimal("0.01")


def money(value) -> Decimal:
    """Coerce int/str/Decimal/float to a 2dp Decimal, rejecting junk."""
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, bool):
        raise ValidationError("money value must be numeric")
    elif isinstance(value, (int, float, str)):
        try:
            result = Decimal(str(value).strip())
        except (InvalidOperation, ValueError):
            raise ValidationError(f"invalid money value: {value!r}")
    else:
        raise ValidationError(f"invalid money value: {value!r}")
    if result.is_nan() or result.is_infinite():
        raise ValidationError("money value must be finite")
    return result.quantize(CENT, rounding=ROUND_HALF_UP)


def money_str(value) -> str:
    return format(money(value), ".2f")


def parse_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            raise ValidationError(f"invalid ISO date: {value!r}")
    raise ValidationError(f"invalid date value: {value!r}")


def today() -> date:
    return datetime.now(timezone.utc).date()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return slug or "item"


def normalize_sku(sku: str) -> str:
    if not isinstance(sku, str) or not sku.strip():
        raise ValidationError("sku is required")
    normalized = sku.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{1,63}", normalized):
        raise ValidationError(f"invalid sku: {sku!r}")
    return normalized


def paginate(items: list, page: int = 1, page_size: int = 50) -> dict:
    if page < 1:
        raise ValidationError("page must be >= 1")
    if page_size < 1 or page_size > 500:
        raise ValidationError("page_size must be between 1 and 500")
    total = len(items)
    start = (page - 1) * page_size
    chunk = items[start:start + page_size]
    return {
        "items": chunk,
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": (total + page_size - 1) // page_size if total else 0,
    }


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def percent(part, whole) -> Decimal:
    whole_d = Decimal(str(whole))
    if whole_d == 0:
        return Decimal("0.00")
    return (Decimal(str(part)) / whole_d * Decimal("100")).quantize(
        CENT, rounding=ROUND_HALF_UP)
