"""Users, roles, permissions, and credential hashing."""
from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass

from .errors import (AuthenticationError, ConflictError, NotFoundError,
                     PermissionDeniedError, ValidationError)
from .utils import new_id, now_iso
from .validation import ROLES, require_choice, require_text, validate_email

PERMISSIONS = {
    "admin": {"*"},
    "pharmacist": {"drugs:write", "drugs:read", "stock:write", "stock:read",
                   "sales:write", "sales:read", "orders:write", "orders:read",
                   "suppliers:write", "suppliers:read", "reports:read",
                   "prescriptions:write", "prescriptions:read"},
    "technician": {"drugs:read", "stock:write", "stock:read", "sales:read",
                   "orders:read", "suppliers:read"},
    "auditor": {"drugs:read", "stock:read", "sales:read", "orders:read",
                "suppliers:read", "reports:read", "audit:read"},
    "viewer": {"drugs:read", "stock:read", "reports:read"},
}

ITERATIONS = 120_000


def hash_credential(credential: str, salt: bytes | None = None) -> str:
    if not isinstance(credential, str) or len(credential) < 8:
        raise ValidationError("credential must be at least 8 characters")
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", credential.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_credential(credential: str, stored: str) -> bool:
    try:
        scheme, iterations, salt_hex, digest_hex = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", credential.encode(), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, AttributeError):
        return False


@dataclass
class User:
    user_id: str
    username: str
    email: str
    role: str
    credential_hash: str = ""
    active: bool = True
    created_at: str = ""

    def can(self, permission: str) -> bool:
        granted = PERMISSIONS.get(self.role, set())
        return "*" in granted or permission in granted

    def require(self, permission: str) -> None:
        if not self.active:
            raise PermissionDeniedError("user is inactive")
        if not self.can(permission):
            raise PermissionDeniedError(
                f"role {self.role} lacks permission {permission}")

    def to_dict(self, *, include_hash: bool = False) -> dict:
        data = {"user_id": self.user_id, "username": self.username,
                "email": self.email, "role": self.role,
                "active": self.active, "created_at": self.created_at,
                "permissions": sorted(PERMISSIONS.get(self.role, set()))}
        if include_hash:
            data["credential_hash"] = self.credential_hash
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "User":
        return cls(user_id=data["user_id"], username=data["username"],
                   email=data["email"], role=data["role"],
                   credential_hash=data.get("credential_hash", ""),
                   active=bool(data.get("active", True)),
                   created_at=data.get("created_at", ""))


class UserDirectory:
    def __init__(self):
        self._users: dict[str, User] = {}

    def create(self, username: str, email: str, role: str,
               credential: str) -> User:
        username = require_text(username, "username", max_len=64)
        email = validate_email(email)
        require_choice(role, "role", ROLES)
        if any(u.username.lower() == username.lower() for u in self._users.values()):
            raise ConflictError(f"username already exists: {username}")
        if any(u.email == email for u in self._users.values()):
            raise ConflictError(f"email already exists: {email}")
        user = User(user_id=new_id("usr"), username=username, email=email,
                    role=role, credential_hash=hash_credential(credential),
                    created_at=now_iso())
        self._users[user.user_id] = user
        return user

    def get(self, user_id: str) -> User:
        user = self._users.get(user_id)
        if user is None:
            raise NotFoundError(f"user not found: {user_id}")
        return user

    def find_by_username(self, username: str) -> User | None:
        for user in self._users.values():
            if user.username.lower() == str(username).lower():
                return user
        return None

    def authenticate(self, username: str, credential: str) -> User:
        user = self.find_by_username(username)
        if user is None or not user.active or \
                not verify_credential(credential, user.credential_hash):
            raise AuthenticationError("invalid username or credential")
        return user

    def deactivate(self, user_id: str) -> User:
        user = self.get(user_id)
        user.active = False
        return user

    def list(self) -> list[dict]:
        return [u.to_dict() for u in self._users.values()]

    def to_list(self) -> list[dict]:
        return [u.to_dict(include_hash=True) for u in self._users.values()]

    def load(self, rows: list[dict]) -> None:
        self._users = {r["user_id"]: User.from_dict(r) for r in rows}
