"""Application settings, loaded from environment variables / .env.

Uses pydantic-settings so every configuration value is validated at process
startup rather than failing deep inside a request handler.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# The repo-root VERSION file is the single source of the product version:
# the backend reads it here, the frontend reads it at build time
# (frontend/vite.config.ts), and other installations compare their copy with
# the one on GitHub (app/services/update_check.py). Bump it to release.
_VERSION_FILE = Path(__file__).resolve().parents[3] / "VERSION"


def _read_version() -> str:
    try:
        return _VERSION_FILE.read_text(encoding="utf-8").strip() or "0.0.0"
    except OSError:
        return "0.0.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- App ---
    environment: str = Field(default="development")
    debug: bool = Field(default=True)
    project_name: str = "OBEvolve"
    # Product version, from the repo-root VERSION file (see _read_version).
    # Exposed via GET /health and the OpenAPI spec (see app/main.py).
    app_version: str = Field(default_factory=_read_version)
    api_v1_prefix: str = "/api/v1"

    # --- Database ---
    database_url: str = Field(
        default="postgresql+psycopg://obevolve:change-me@localhost:5432/obevolve"
    )

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, v: str) -> str:
        """Managed Postgres providers (Render, Heroku, ...) hand out bare
        `postgres://`/`postgresql://` connection strings — SQLAlchemy's
        `postgresql` dialect defaults to the psycopg2 driver for those, which
        isn't installed here (only psycopg3, `psycopg[binary]`). Rewrite to
        the explicit `postgresql+psycopg://` driver so a URL pasted straight
        from a hosting provider's dashboard works without hand-editing."""
        if v.startswith("postgres://"):
            return "postgresql+psycopg://" + v[len("postgres://") :]
        if v.startswith("postgresql://"):
            return "postgresql+psycopg://" + v[len("postgresql://") :]
        return v

    # --- Redis / Celery ---
    redis_url: str = Field(default="redis://localhost:6379/0")

    # --- Auth / JWT ---
    jwt_secret_key: str = Field(default="change-me-to-a-long-random-string")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=30)
    refresh_token_expire_days: int = Field(default=7)

    # --- Break-glass super admin (app/core/super_admin.py) ---
    # Encrypted credentials file checked before the database on platform
    # login, so the platform console stays reachable when Postgres is down.
    # The key is a Fernet key; keep it in the environment, never beside the
    # file. On Render, upload the file as a Secret File and point this at
    # /etc/secrets/super_admin.enc.
    super_admin_file: str = Field(default="secrets/super_admin.enc")
    super_admin_key: str | None = Field(default=None)

    # --- Google Sign-In ---
    # OAuth 2.0 Client ID from https://console.cloud.google.com/apis/credentials
    # (type "Web application"). Required both here (to verify the ID token's
    # `aud` claim, app/api/v1/endpoints/auth.py's /auth/google) and on the
    # frontend (frontend/.env's VITE_GOOGLE_CLIENT_ID, to request the token in
    # the first place) — same value in both places. Google Sign-In is an
    # additional login path, not a replacement: any existing user account
    # whose email Google reports as verified can use it, but password login
    # keeps working for everyone regardless.
    google_client_id: str | None = Field(default=None)

    # --- Update notifications (app/services/update_check.py) ---
    # Every installation periodically reads the VERSION file on the main
    # branch of the public GitHub repo and tells platform admins when it is
    # behind. Only a plain GET of that file is sent; nothing about this
    # installation is included. Set UPDATE_CHECK_ENABLED=false to turn off.
    update_check_enabled: bool = Field(default=True)
    update_check_repo: str = Field(default="NafeesMansoor/OBEvolve")
    update_check_branch: str = Field(default="main")
    update_check_interval_hours: float = Field(default=6.0)

    # --- CORS ---
    backend_cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    @field_validator("backend_cors_origins")
    @classmethod
    def _mirror_loopback_origins(cls, v: list[str]) -> list[str]:
        """Browsers treat http://localhost:N and http://127.0.0.1:N as
        different origins, and Vite prints the 127.0.0.1 form when bound to
        it. Allow both spellings of any loopback origin so opening either URL
        works. Non-loopback (production) origins are left untouched."""
        out = list(v)
        for origin in v:
            for a, b in (("//localhost", "//127.0.0.1"), ("//127.0.0.1", "//localhost")):
                if a + ":" in origin or origin.endswith(a):
                    twin = origin.replace(a, b, 1)
                    if twin not in out:
                        out.append(twin)
        return out

    # --- Frontend ---
    # Origin the SPA is served from — used only to build absolute links back
    # to the frontend (e.g. the password-reset link mailed to a user). Not
    # to be confused with backend_cors_origins above.
    frontend_origin: str = Field(default="http://localhost:5173")

    # --- Tenancy ---
    dev_tenant_header: str = Field(default="X-Institution-Slug")
    tenant_schema_prefix: str = Field(default="tenant_")

    # --- Object storage ---
    # If s3_endpoint_url/s3_access_key/s3_secret_key are unset (the default —
    # nothing requires S3 credentials to run this app locally), uploads fall
    # back to local disk under `local_upload_dir`. See app/services/storage.py.
    s3_endpoint_url: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_bucket_name: str = Field(default="obevolve-evidence")
    local_upload_dir: str = Field(default="uploads")
    max_upload_size_mb: int = Field(default=20)


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton — avoids re-parsing the environment per call."""
    return Settings()


settings = get_settings()
