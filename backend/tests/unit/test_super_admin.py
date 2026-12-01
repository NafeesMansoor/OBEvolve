"""File-backed super admin: works with no database at all."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core import super_admin as sa
from app.core.config import settings
from app.core.security import hash_password
from app.db.tenancy import get_public_db
from app.main import app

EMAIL = "root@example.org"
PASSWORD = "a-long-test-password"


class _DeadDB:
    """Stands in for a session whose server is down: any use fails."""

    def __getattr__(self, name: str):
        raise ConnectionError(f"database unreachable (session.{name} called)")


def _dead_db() -> Generator[_DeadDB]:
    yield _DeadDB()


@pytest.fixture
def super_admin_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> sa.SuperAdminRecord:
    key = Fernet.generate_key().decode()
    record = sa.SuperAdminRecord(
        id=uuid.uuid4(), email=EMAIL, full_name="Root", password_hash=hash_password(PASSWORD)
    )
    path = tmp_path / "super_admin.enc"
    path.write_bytes(sa.encrypt_record(record, key))
    monkeypatch.setattr(settings, "super_admin_file", str(path))
    monkeypatch.setattr(settings, "super_admin_key", key)
    monkeypatch.setattr(sa, "_cache", None)
    return record


@pytest.fixture
def client_without_db() -> Generator[TestClient]:
    app.dependency_overrides[get_public_db] = _dead_db
    try:
        yield TestClient(app, raise_server_exceptions=False)
    finally:
        app.dependency_overrides.pop(get_public_db, None)


def test_round_trip_and_tamper_detection(super_admin_file: sa.SuperAdminRecord) -> None:
    key = settings.super_admin_key
    assert key
    blob = sa.encrypt_record(super_admin_file, key)
    assert EMAIL.encode() not in blob
    assert sa.decrypt_record(blob, key) == super_admin_file

    tampered = blob[:-5] + (b"A" if blob[-5:-4] != b"A" else b"B") + blob[-4:]
    with pytest.raises(sa.SuperAdminFileError):
        sa.decrypt_record(tampered, key)
    with pytest.raises(sa.SuperAdminFileError):
        sa.decrypt_record(blob, Fernet.generate_key())


def test_wrong_key_disables_super_admin(
    super_admin_file: sa.SuperAdminRecord, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "super_admin_key", Fernet.generate_key().decode())
    assert sa.authenticate_super_admin(EMAIL, PASSWORD) is None


def test_login_refresh_me_with_database_down(
    super_admin_file: sa.SuperAdminRecord, client_without_db: TestClient
) -> None:
    resp = client_without_db.post(
        "/api/v1/platform-auth/login", json={"email": EMAIL.upper(), "password": PASSWORD}
    )
    assert resp.status_code == 200, resp.text
    tokens = resp.json()

    me = client_without_db.get(
        "/api/v1/platform-auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me.status_code == 200, me.text
    assert me.json()["email"] == EMAIL
    assert me.json()["id"] == str(super_admin_file.id)

    refreshed = client_without_db.post(
        "/api/v1/platform-auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refreshed.status_code == 200, refreshed.text


def test_wrong_password_falls_through_to_database(
    super_admin_file: sa.SuperAdminRecord, client_without_db: TestClient
) -> None:
    # A wrong super admin password is not accepted from the file; the request
    # then tries the DB, which here is down, so it errors instead of logging in.
    resp = client_without_db.post(
        "/api/v1/platform-auth/login", json={"email": EMAIL, "password": "nope-nope-nope"}
    )
    assert resp.status_code != 200


def test_removing_file_revokes_tokens(
    super_admin_file: sa.SuperAdminRecord, client_without_db: TestClient
) -> None:
    tokens = client_without_db.post(
        "/api/v1/platform-auth/login", json={"email": EMAIL, "password": PASSWORD}
    ).json()
    Path(settings.super_admin_file).unlink()
    me = client_without_db.get(
        "/api/v1/platform-auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me.status_code == 401
