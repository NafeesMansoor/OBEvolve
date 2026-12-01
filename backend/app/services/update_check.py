"""Tell an installation when a newer OBEvolve version is on GitHub.

OBEvolve is distributed through git, so a release is simply a bump of the
repo-root VERSION file pushed to `main`. Every installation runs a background
thread that reads that file from GitHub (raw.githubusercontent.com, a plain
anonymous GET with no identifying data) every `update_check_interval_hours`,
compares it with its own version, and:

- logs a warning on the server when it is behind, and
- serves the result at GET /api/v1/system/update-status, which the platform
  console shows as a banner.

Network failures are expected (offline installs, firewalls) and only logged
at debug level; the last good result is kept.
"""

from __future__ import annotations

import logging
import re
import threading
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

import requests

from app.core.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 5
_SEMVER = re.compile(r"^\s*v?(\d+)\.(\d+)\.(\d+)")


def parse_version(value: str) -> tuple[int, int, int] | None:
    match = _SEMVER.match(value)
    if not match:
        return None
    major, minor, patch = (int(g) for g in match.groups())
    return major, minor, patch


def is_newer(remote: str, local: str) -> bool:
    r, loc = parse_version(remote), parse_version(local)
    return r is not None and loc is not None and r > loc


@dataclass
class UpdateStatus:
    enabled: bool
    current_version: str
    latest_version: str | None = None
    update_available: bool = False
    checked_at: datetime | None = None
    error: str | None = None
    repo_url: str = ""
    changes_url: str = ""

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def _repo_url() -> str:
    return f"https://github.com/{settings.update_check_repo}"


def _version_file_url() -> str:
    return (
        f"https://raw.githubusercontent.com/{settings.update_check_repo}/"
        f"{settings.update_check_branch}/VERSION"
    )


_lock = threading.Lock()
_status = UpdateStatus(
    enabled=settings.update_check_enabled,
    current_version=settings.app_version,
    repo_url=_repo_url(),
    changes_url=f"{_repo_url()}/commits/{settings.update_check_branch}",
)
_thread: threading.Thread | None = None
_stop = threading.Event()


def fetch_latest_version() -> str:
    resp = requests.get(
        _version_file_url(),
        timeout=_TIMEOUT_SECONDS,
        headers={"User-Agent": "OBEvolve-update-check", "Cache-Control": "no-cache"},
    )
    resp.raise_for_status()
    latest = resp.text.strip()
    if parse_version(latest) is None:
        raise ValueError(f"remote VERSION is not a semantic version: {latest[:40]!r}")
    return latest


def check_now() -> UpdateStatus:
    """Run one check and update the shared status. Never raises."""
    now = datetime.now(UTC)
    try:
        latest = fetch_latest_version()
    except (requests.RequestException, ValueError) as exc:
        logger.debug("Update check failed: %s", exc)
        with _lock:
            _status.error = "Could not reach GitHub to check for updates."
            _status.checked_at = now
            return UpdateStatus(**asdict(_status))

    available = is_newer(latest, settings.app_version)
    with _lock:
        _status.latest_version = latest
        _status.update_available = available
        _status.checked_at = now
        _status.error = None
        snapshot = UpdateStatus(**asdict(_status))
    if available:
        logger.warning(
            "OBEvolve %s is available (this installation runs %s). "
            "Update with `git pull` and restart; see %s",
            latest,
            settings.app_version,
            snapshot.changes_url,
        )
    return snapshot


def get_status() -> UpdateStatus:
    with _lock:
        return UpdateStatus(**asdict(_status))


def _loop() -> None:
    interval = max(settings.update_check_interval_hours, 0.25) * 3600
    while not _stop.is_set():
        check_now()
        _stop.wait(interval)


def start_background_checks() -> None:
    """Start the periodic check once per process (no-op if disabled)."""
    global _thread
    if not settings.update_check_enabled or (_thread is not None and _thread.is_alive()):
        return
    _stop.clear()
    _thread = threading.Thread(target=_loop, name="obevolve-update-check", daemon=True)
    _thread.start()


def stop_background_checks() -> None:
    _stop.set()
