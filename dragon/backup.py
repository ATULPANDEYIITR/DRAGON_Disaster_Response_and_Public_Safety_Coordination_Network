"""Versioned JSON backup envelopes with SHA-256 integrity verification."""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any

BACKUP_FORMAT = "dragon-backup"
BACKUP_VERSION = 1


class BackupError(ValueError):
    """Raised when a backup document is invalid or its data was modified."""


def _canonical_bytes(data: dict[str, Any]) -> bytes:
    try:
        serialized = json.dumps(
            data,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise BackupError("Backup data must contain finite JSON-compatible values.") from exc
    return serialized.encode("utf-8")


def build_backup(state: dict[str, Any]) -> dict[str, Any]:
    """Create a portable backup envelope without mutating the supplied state."""
    if not isinstance(state, dict):
        raise BackupError("Backup state must be a JSON object.")
    data = copy.deepcopy(state)
    checksum = hashlib.sha256(_canonical_bytes(data)).hexdigest()
    exported_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {
        "format": BACKUP_FORMAT,
        "format_version": BACKUP_VERSION,
        "exported_at": exported_at,
        "checksum_algorithm": "sha256",
        "checksum": checksum,
        "data": data,
    }


def verify_backup(document: dict[str, Any]) -> dict[str, Any]:
    """Verify a backup envelope and return a defensive copy of its state."""
    if not isinstance(document, dict):
        raise BackupError("Backup document must be a JSON object.")
    if document.get("format") != BACKUP_FORMAT:
        raise BackupError("Unsupported backup format.")
    if type(document.get("format_version")) is not int or document["format_version"] != BACKUP_VERSION:
        raise BackupError("Unsupported backup format version.")
    if document.get("checksum_algorithm") != "sha256":
        raise BackupError("Unsupported backup checksum algorithm.")
    if not isinstance(document.get("exported_at"), str) or not document["exported_at"]:
        raise BackupError("Backup export timestamp is missing.")
    if not isinstance(document.get("data"), dict):
        raise BackupError("Backup data must be a JSON object.")
    checksum = document.get("checksum")
    if (
        not isinstance(checksum, str)
        or len(checksum) != 64
        or any(character not in "0123456789abcdef" for character in checksum)
    ):
        raise BackupError("Backup checksum is invalid.")
    actual = hashlib.sha256(_canonical_bytes(document["data"])).hexdigest()
    if not hmac.compare_digest(checksum, actual):
        raise BackupError("Backup checksum verification failed.")
    return copy.deepcopy(document["data"])
