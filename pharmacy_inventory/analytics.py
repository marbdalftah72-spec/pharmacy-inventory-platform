"""Inventory analytics: ABC classes, turnover, reorder points, EOQ, forecast."""
from __future__ import annotations

import math
from decimal import Decimal

from .errors import ValidationError
from .utils import money_str


def economic_order_quantity(annual_demand: float, order_cost,
                            holding_cost_per_unit) -> int:
    if annual_demand <= 0:
        raise ValidationError("annual_demand must be positive")
    order_cost = float(order_cost)
    holding = float(holding_cost_per_unit)
    if order_cost <= 0 or holding <= 0:
        raise ValidationError("order and holding costs must be positive")
    return max(1, round(math.sqrt(2 * annual_demand * order_cost / holding)))


def reorder_point(daily_demand: float, lead_time_days: float,
                  safety_stock: float = 0) -> int:
    if daily_demand < 0 or lead_time_days < 0 or safety_stock < 0:
        raise ValidationError("demand, lead time, and safety stock must be >= 0")
    return math.ceil(daily_demand * lead_time_days + safety_stock)


def safety_stock(max_daily_demand: float, avg_daily_demand: float,
                 max_lead_time: float, avg_lead_time: float) -> int:
    values = [max_daily_demand, avg_daily_demand, max_lead_time, avg_lead_time]
    if any(v < 0 for v in values):
        raise ValidationError("inputs must be >= 0")
    result = max_daily_demand * max_lead_time - avg_daily_demand * avg_lead_time
    return max(0, math.ceil(result))


def moving_average(values: list[float], window: int) -> list[float]:
    if window <= 0:
        raise ValidationError("window must be positive")
    if window > len(values):
        return []
    return [round(sum(values[i:i + window]) / window, 4)
            for i in range(len(values) - window + 1)]


def forecast_next(values: list[float], window: int = 3) -> float:
    if not values:
        raise ValidationError("values must not be empty")
    tail = values[-window:] if window > 0 else values
    return round(sum(tail) / len(tail), 4)


def abc_classification(revenue_by_sku: dict) -> dict:
    """A = top ~80% of revenue, B = next ~15%, C = remainder."""
    items = sorted(revenue_by_sku.items(),
                   key=lambda kv: Decimal(str(kv[1])), reverse=True)
    total = sum((Decimal(str(v)) for _, v in items), Decimal("0"))
    result, cumulative = {}, Decimal("0")
    for sku, revenue in items:
        share_before = (cumulative / total) if total else Decimal("1")
        cumulative += Decimal(str(revenue))
        if share_before < Decimal("0.80"):
            klass = "A"
        elif share_before < Decimal("0.95"):
            klass = "B"
        else:
            klass = "C"
        result[sku] = {"class": klass, "revenue": money_str(revenue),
                       "cumulative_share_percent":
                           money_str(cumulative / total * 100) if total else "0.00"}
    return result


def turnover_ratio(units_sold: int, average_units_on_hand: float) -> float:
    if average_units_on_hand <= 0:
        raise ValidationError("average_units_on_hand must be positive")
    if units_sold < 0:
        raise ValidationError("units_sold must be >= 0")
    return round(units_sold / average_units_on_hand, 4)


def days_of_supply(units_on_hand: int, daily_demand: float) -> float | None:
    if daily_demand <= 0:
        return None
    return round(units_on_hand / daily_demand, 2)


def sales_by_sku(sales: list) -> dict:
    totals: dict[str, dict] = {}
    for sale in sales:
        row = totals.setdefault(sale.sku, {"sku": sale.sku, "units": 0,
                                           "revenue": Decimal("0.00"),
                                           "transactions": 0})
        row["units"] += sale.quantity
        row["revenue"] += sale.total
        row["transactions"] += 1
    for row in totals.values():
        row["revenue"] = money_str(row["revenue"])
    return totals


def top_sellers(sales: list, limit: int = 10) -> list[dict]:
    rows = list(sales_by_sku(sales).values())
    rows.sort(key=lambda r: Decimal(r["revenue"]), reverse=True)
    return rows[:limit]
