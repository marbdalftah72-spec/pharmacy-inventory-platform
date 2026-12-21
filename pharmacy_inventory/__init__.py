"""Pharmacy Inventory Platform — dependency-free inventory operations."""
from .api import PharmacyAPI
from .config import PlatformConfig
from .errors import (AuthenticationError, ConflictError, ExpiredStockError,
                     InsufficientStockError, InvalidTransitionError,
                     NotFoundError, PermissionDeniedError, PersistenceError,
                     PharmacyError, ValidationError)
from .platform import PharmacyPlatform, seed_demo

__version__ = "1.0.0"
__all__ = [
    "PharmacyAPI", "PharmacyPlatform", "PlatformConfig", "seed_demo",
    "PharmacyError", "ValidationError", "NotFoundError", "ConflictError",
    "InsufficientStockError", "ExpiredStockError", "InvalidTransitionError",
    "PermissionDeniedError", "AuthenticationError", "PersistenceError",
    "__version__",
]
