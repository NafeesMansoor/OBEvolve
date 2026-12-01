"""Break-glass super admin, authenticated from an encrypted file, not the DB.

The super admin is a platform admin whose credentials live outside Postgres,
so the platform console can still be reached (log in, refresh, `/me`) while
the database server is down or unreachable. Endpoints that read or write
tenant data still need the database, of course.

File format: a Fernet token (AES-128-CBC + HMAC-SHA256, so it is both
encrypted and tamper-evident) wrapping this JSON:

    {"version": 1, "id": "<uuid>", "email": "...", "full_name": "...",
     "password_hash": "<bcrypt>"}

The password is stored as a bcrypt hash even inside the encrypted file, so a
leaked key alone does not reveal it. The Fernet key comes from the
`SUPER_ADMIN_KEY` env var and must never sit next to the file. Create or
rotate the file with `scripts/super_admin_file.py`.

Removing the file, or changing `SUPER_ADMIN_KEY`, revokes every outstanding
super-admin token on the next request, because each request re-checks the
token's subject against the file.
"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.security import verify_password

logger = logging.getLogger(__name__)

FILE_VERSION = 1


@dataclass(frozen=True)
class SuperAdminRecord:
    id: uuid.UUID
    email: str
    full_name: str
    password_hash: str


class SuperAdminFileError(Exception):
    """The file exists but cannot be decrypted or parsed."""


def encrypt_record(record: SuperAdminRecord, key: str | bytes) -> bytes:
    body = {
        "version": FILE_VERSION,
        "id": str(record.id),
        "email": record.email,
        "full_name": record.full_name,
        "password_hash": record.password_hash,
    }
    return Fernet(key).encrypt(json.dumps(body).encode("utf-8"))


def decrypt_record(blob: bytes, key: str | bytes) -> SuperAdminRecord:
    try:
        raw = json.loads(Fernet(key).decrypt(blob.strip()))
    except (InvalidToken, ValueError) as exc:
        raise SuperAdminFileError(
            "cannot decrypt super admin file (wrong key or tampered)"
        ) from exc
    if raw.get("version") != FILE_VERSION:
        raise SuperAdminFileError(f"unsupported super admin file version {raw.get('version')!r}")
    try:
        return SuperAdminRecord(
            id=uuid.UUID(raw["id"]),
            email=str(raw["email"]).strip().lower(),
            full_name=str(raw["full_name"]),
            password_hash=str(raw["password_hash"]),
        )
    except (KeyError, ValueError) as exc:
        raise SuperAdminFileError("malformed super admin file") from exc


# Cache keyed on (path, mtime, size) so edits to the file are picked up
# without a restart, and bcrypt/Fernet work isn't repeated on every request.
_cache_lock = threading.Lock()
_cache: tuple[tuple[str, float, int], SuperAdminRecord] | None = None


def load_super_admin() -> SuperAdminRecord | None:
    """The configured super admin, or None if the feature is not set up.

    A missing key or missing file means "not configured" (None). A file that
    exists but fails to decrypt is logged and also treated as None, so a bad
    file locks the super admin out instead of crashing login for everyone.
    """
    global _cache
    key = settings.super_admin_key
    path = Path(settings.super_admin_file)
    if not key or not path.is_file():
        return None
    stat = path.stat()
    stamp = (str(path.resolve()), stat.st_mtime, stat.st_size)
    with _cache_lock:
        if _cache is not None and _cache[0] == stamp:
            return _cache[1]
        try:
            record = decrypt_record(path.read_bytes(), key)
        except (SuperAdminFileError, ValueError) as exc:
            logger.error("Super admin file %s is unusable: %s", path, exc)
            return None
        _cache = (stamp, record)
        return record


def authenticate_super_admin(email: str, password: str) -> SuperAdminRecord | None:
    record = load_super_admin()
    if record is None or email.strip().lower() != record.email:
        return None
    return record if verify_password(password, record.password_hash) else None


def super_admin_by_id(subject: str) -> SuperAdminRecord | None:
    record = load_super_admin()
    if record is None:
        return None
    try:
        return record if uuid.UUID(subject) == record.id else None
    except ValueError:
        return None
