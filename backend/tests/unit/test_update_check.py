"""Update notification: version comparison and the platform endpoint."""

from __future__ import annotations

import pytest
import requests
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token
from app.main import app
from app.services import update_check


@pytest.mark.parametrize(
    ("remote", "local", "expected"),
    [
        ("1.4.0", "1.3.0", True),
        ("1.3.10", "1.3.9", True),
        ("v2.0.0", "1.9.9", True),
        ("1.3.0", "1.3.0", False),
        ("1.2.9", "1.3.0", False),
        ("garbage", "1.3.0", False),
    ],
)
def test_is_newer(remote: str, local: str, expected: bool) -> None:
    assert update_check.is_newer(remote, local) is expected


def test_check_now_reports_newer_version(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "app_version", "1.3.0")
    monkeypatch.setattr(update_check, "fetch_latest_version", lambda: "1.4.0")
    status = update_check.check_now()
    assert status.update_available
    assert status.latest_version == "1.4.0"
    assert status.error is None


def test_check_now_survives_network_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> str:
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(update_check, "fetch_latest_version", boom)
    status = update_check.check_now()
    assert status.error is not None


def test_endpoint_requires_platform_admin() -> None:
    client = TestClient(app)
    assert client.get("/api/v1/system/update-status").status_code == 401
    tenant_token = create_access_token("x", institution_slug="demo")
    resp = client.get(
        "/api/v1/system/update-status", headers={"Authorization": f"Bearer {tenant_token}"}
    )
    assert resp.status_code == 403
