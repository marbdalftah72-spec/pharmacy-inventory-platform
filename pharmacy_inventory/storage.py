"""Atomic JSON snapshot persistence."""
from __future__ import annotations

import json
import os
import tempfile

from .errors import PersistenceError

SNAPSHOT_VERSION = 1


def save_snapshot(path: str, data: dict) -> str:
    payload = {"version": SNAPSHOT_VERSION, "data": data}
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(tmp_path, path)
    except OSError as exc:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise PersistenceError(f"could not save snapshot: {exc}")
    return path


def load_snapshot(path: str) -> dict:
    if not os.path.exists(path):
        raise PersistenceError(f"snapshot not found: {path}")
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise PersistenceError(f"could not load snapshot: {exc}")
    if not isinstance(payload, dict) or "data" not in payload:
        raise PersistenceError("snapshot file has an unexpected shape")
    if payload.get("version") != SNAPSHOT_VERSION:
        raise PersistenceError(
            f"unsupported snapshot version: {payload.get('version')}")
    return payload["data"]


def snapshot_exists(path: str) -> bool:
    return bool(path) and os.path.exists(path)
