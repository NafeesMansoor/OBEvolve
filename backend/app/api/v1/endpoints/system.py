"""Installation-level info for platform admins (not tenant-scoped)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.v1.endpoints.platform_auth import get_current_platform_admin
from app.models.public.platform_admin import PlatformAdmin
from app.schemas.system import UpdateStatusRead
from app.services import update_check

router = APIRouter()


@router.get("/update-status", response_model=UpdateStatusRead)
def read_update_status(
    refresh: bool = False,
    _admin: PlatformAdmin = Depends(get_current_platform_admin),
) -> UpdateStatusRead:
    """Whether a newer version is on GitHub. `refresh=true` checks right now
    instead of returning the result of the last background check."""
    if update_check.get_status().enabled and (
        refresh or update_check.get_status().checked_at is None
    ):
        status = update_check.check_now()
    else:
        status = update_check.get_status()
    return UpdateStatusRead.model_validate(status.as_dict())
