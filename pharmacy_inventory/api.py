"""API-like dispatch interface: method + path + payload -> envelope dict.

This is deliberately framework-free. Mount ``dispatch`` behind any HTTP
framework, message bus, or test harness; every response is JSON-ready.
"""
from __future__ import annotations

from .errors import NotFoundError, PharmacyError, ValidationError
from .platform import PharmacyPlatform
from .pricing import quote
from .utils import paginate
from .validation import ensure_payload_dict


class PharmacyAPI:
    def __init__(self, platform: PharmacyPlatform | None = None):
        self.platform = platform or PharmacyPlatform()
        self._routes = [
            ("GET", "/health", self._health),
            ("GET", "/drugs", self._list_drugs),
            ("POST", "/drugs", self._create_drug),
            ("GET", "/drugs/{sku}", self._get_drug),
            ("GET", "/drugs/{sku}/stock", self._stock),
            ("POST", "/batches", self._receive_batch),
            ("GET", "/suppliers", self._list_suppliers),
            ("POST", "/suppliers", self._create_supplier),
            ("GET", "/orders", self._list_orders),
            ("POST", "/orders", self._create_order),
            ("POST", "/orders/{order_id}/submit", self._submit_order),
            ("POST", "/orders/{order_id}/approve", self._approve_order),
            ("POST", "/orders/{order_id}/receive", self._receive_order),
            ("POST", "/orders/{order_id}/cancel", self._cancel_order),
            ("POST", "/prescriptions", self._create_prescription),
            ("POST", "/sales", self._dispense),
            ("GET", "/sales", self._list_sales),
            ("POST", "/pricing/quote", self._quote),
            ("GET", "/reports/dashboard", self._dashboard),
            ("GET", "/reports/inventory-value", self._inventory_value),
            ("GET", "/reports/low-stock", self._low_stock),
            ("GET", "/reports/expiry", self._expiry_report),
            ("GET", "/reports/sales-summary", self._sales_summary),
            ("GET", "/notifications", self._notifications),
            ("GET", "/audit", self._audit),
        ]

    # -- routing -----------------------------------------------------------
    def dispatch(self, method: str, path: str, payload: dict | None = None,
                 query: dict | None = None) -> dict:
        method = str(method).upper()
        path = "/" + str(path).strip("/")
        query = query or {}
        try:
            payload = ensure_payload_dict(payload)
            for route_method, pattern, handler in self._routes:
                if route_method != method:
                    continue
                params = self._match(pattern, path)
                if params is not None:
                    data, status = handler(params, payload, query)
                    return {"ok": True, "status": status, "data": data,
                            "error": None}
            raise NotFoundError(f"no route for {method} {path}")
        except PharmacyError as exc:
            return {"ok": False, "status": exc.http_status, "data": None,
                    "error": exc.to_dict()}
        except TypeError as exc:
            error = ValidationError(str(exc))
            return {"ok": False, "status": error.http_status, "data": None,
                    "error": error.to_dict()}
        except Exception as exc:  # defensive envelope for embedders
            return {"ok": False, "status": 500, "data": None,
                    "error": {"code": "internal_error", "message": str(exc),
                              "details": {}}}

    @staticmethod
    def _match(pattern: str, path: str) -> dict | None:
        pattern_parts = [p for p in pattern.split("/") if p]
        path_parts = [p for p in path.split("/") if p]
        if len(pattern_parts) != len(path_parts):
            return None
        params = {}
        for expected, actual in zip(pattern_parts, path_parts):
            if expected.startswith("{") and expected.endswith("}"):
                params[expected[1:-1]] = actual
            elif expected != actual:
                return None
        return params

    def routes(self) -> list[dict]:
        return [{"method": m, "path": p} for m, p, _ in self._routes]

    # -- handlers ------------------------------------------------------------
    def _health(self, params, payload, query):
        return {"status": "ok", "drugs": len(self.platform.inventory.drugs)}, 200

    def _list_drugs(self, params, payload, query):
        drugs = self.platform.inventory.search_drugs(
            query.get("q", ""), dosage_form=query.get("dosage_form"))
        rows = [d.to_dict() for d in drugs]
        page = paginate(rows, int(query.get("page", 1)),
                        int(query.get("page_size",
                                      self.platform.config.page_size)))
        return page, 200

    def _create_drug(self, params, payload, query):
        return self.platform.add_drug(**payload).to_dict(), 201

    def _get_drug(self, params, payload, query):
        return self.platform.inventory.get_drug(params["sku"]).to_dict(), 200

    def _stock(self, params, payload, query):
        return self.platform.stock_level(params["sku"]), 200

    def _receive_batch(self, params, payload, query):
        return self.platform.receive_batch(**payload).to_dict(), 201

    def _list_suppliers(self, params, payload, query):
        return [s.to_dict() for s in
                self.platform.suppliers.search(query.get("q", ""))], 200

    def _create_supplier(self, params, payload, query):
        return self.platform.add_supplier(**payload).to_dict(), 201

    def _list_orders(self, params, payload, query):
        return [o.to_dict() for o in self.platform.orders.list(
            status=query.get("status"))], 200

    def _create_order(self, params, payload, query):
        if "supplier_id" not in payload or "lines" not in payload:
            raise ValidationError("supplier_id and lines are required")
        order = self.platform.orders.create(**payload)
        self.platform.audit.record("order.created", "order", order.order_id)
        return order.to_dict(), 201

    def _submit_order(self, params, payload, query):
        return self.platform.orders.submit(params["order_id"]).to_dict(), 200

    def _approve_order(self, params, payload, query):
        return self.platform.orders.approve(params["order_id"]).to_dict(), 200

    def _receive_order(self, params, payload, query):
        order = self.platform.orders.receive(params["order_id"],
                                             payload.get("receipts", []))
        self.platform.audit.record("order.received", "order", order.order_id)
        return order.to_dict(), 200

    def _cancel_order(self, params, payload, query):
        return self.platform.orders.cancel(params["order_id"]).to_dict(), 200

    def _create_prescription(self, params, payload, query):
        return self.platform.prescriptions.register(**payload).to_dict(), 201

    def _dispense(self, params, payload, query):
        if "sku" not in payload or "quantity" not in payload:
            raise ValidationError("sku and quantity are required")
        return self.platform.dispense(**payload).to_dict(), 201

    def _list_sales(self, params, payload, query):
        sales = self.platform.sales
        if query.get("sku"):
            sales = self.platform.sales_for(query["sku"])
        return [s.to_dict() for s in sales], 200

    def _quote(self, params, payload, query):
        return quote(**payload), 200

    def _dashboard(self, params, payload, query):
        return self.platform.dashboard(), 200

    def _inventory_value(self, params, payload, query):
        return self.platform.inventory_value(), 200

    def _low_stock(self, params, payload, query):
        return self.platform.low_stock(), 200

    def _expiry_report(self, params, payload, query):
        within = query.get("within_days")
        return self.platform.expiry.report(
            within_days=int(within) if within is not None else None), 200

    def _sales_summary(self, params, payload, query):
        return self.platform.reporter.sales_summary(), 200

    def _notifications(self, params, payload, query):
        return self.platform.notifications.list(
            unread_only=bool(query.get("unread_only"))), 200

    def _audit(self, params, payload, query):
        limit = query.get("limit")
        return self.platform.audit.list(
            limit=int(limit) if limit is not None else None), 200
