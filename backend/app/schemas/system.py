"""Schemas for installation-level endpoints (app/api/v1/endpoints/system.py)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class UpdateStatusRead(BaseModel):
    enabled: bool
    current_version: str
    latest_version: str | None
    update_available: bool
    checked_at: datetime | None
    error: str | None
    repo_url: str
    changes_url: str
