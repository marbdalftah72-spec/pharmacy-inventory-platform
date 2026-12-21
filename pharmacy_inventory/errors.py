"""Typed errors for the pharmacy inventory platform."""
from __future__ import annotations


class PharmacyError(Exception):
    """Base error with a stable machine-readable code."""

    code = "pharmacy_error"
    http_status = 400

    def __init__(self, message: str = "", *, details: dict | None = None):
        super().__init__(message or self.code)
        self.message = message or self.code
        self.details = details or {}

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}


class ValidationError(PharmacyError):
    code = "validation_error"
    http_status = 422


class NotFoundError(PharmacyError):
    code = "not_found"
    http_status = 404


class ConflictError(PharmacyError):
    code = "conflict"
    http_status = 409


class InsufficientStockError(PharmacyError):
    code = "insufficient_stock"
    http_status = 409


class ExpiredStockError(PharmacyError):
    code = "expired_stock"
    http_status = 409


class InvalidTransitionError(PharmacyError):
    code = "invalid_transition"
    http_status = 409


class PermissionDeniedError(PharmacyError):
    code = "permission_denied"
    http_status = 403


class AuthenticationError(PharmacyError):
    code = "authentication_error"
    http_status = 401


class PersistenceError(PharmacyError):
    code = "persistence_error"
    http_status = 500
