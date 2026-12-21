"""Pricing calculations with exact Decimal arithmetic."""
from __future__ import annotations

from decimal import Decimal

from .errors import ValidationError
from .utils import money, money_str
from .validation import require_money_non_negative, validate_percentage


def apply_markup(cost, markup_percent) -> Decimal:
    cost = require_money_non_negative(cost, "cost")
    markup = validate_percentage(markup_percent, "markup_percent") \
        if money(markup_percent) <= 100 else money(markup_percent)
    if markup < 0:
        raise ValidationError("markup_percent must not be negative")
    return money(cost * (Decimal("1") + markup / 100))


def apply_discount(price, discount_percent) -> Decimal:
    price = require_money_non_negative(price, "price")
    discount = validate_percentage(discount_percent, "discount_percent")
    return money(price * (Decimal("1") - discount / 100))


def add_tax(price, tax_percent) -> Decimal:
    price = require_money_non_negative(price, "price")
    tax = validate_percentage(tax_percent, "tax_percent")
    return money(price * (Decimal("1") + tax / 100))


def margin_percent(cost, price) -> Decimal:
    cost = require_money_non_negative(cost, "cost")
    price = require_money_non_negative(price, "price")
    if price == 0:
        return Decimal("0.00")
    return money((price - cost) / price * 100)


def quote(*, unit_price, quantity, discount_percent="0", tax_percent="0",
          coverage_percent="0", copay_cap=None) -> dict:
    """Full price quote including optional coverage split."""
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValidationError("quantity must be a positive integer")
    unit = require_money_non_negative(unit_price, "unit_price")
    discount = validate_percentage(discount_percent, "discount_percent")
    tax = validate_percentage(tax_percent, "tax_percent")
    coverage = validate_percentage(coverage_percent, "coverage_percent")
    subtotal = money(unit * quantity)
    discount_amount = money(subtotal * discount / 100)
    taxable = subtotal - discount_amount
    tax_amount = money(taxable * tax / 100)
    total = taxable + tax_amount
    covered = money(total * coverage / 100)
    patient_pays = total - covered
    if copay_cap is not None:
        cap = require_money_non_negative(copay_cap, "copay_cap")
        if patient_pays > cap:
            covered = total - cap
            patient_pays = cap
    return {"unit_price": money_str(unit), "quantity": quantity,
            "subtotal": money_str(subtotal),
            "discount_amount": money_str(discount_amount),
            "tax_amount": money_str(tax_amount), "total": money_str(total),
            "covered_amount": money_str(covered),
            "patient_pays": money_str(patient_pays)}


def tiered_discount_percent(quantity: int, tiers: list[tuple[int, str]]) -> Decimal:
    """Highest applicable tier: tiers are (min_quantity, percent)."""
    best = Decimal("0.00")
    for min_qty, percent in sorted(tiers):
        if quantity >= min_qty:
            best = max(best, validate_percentage(percent, "tier percent"))
    return best
