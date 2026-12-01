"""Create, rotate or check the encrypted break-glass super admin file.

See app/core/super_admin.py for how the file is used. Nothing here touches
the database.

Usage (from backend/):
    # New key + file. Prints the key once; put it in .env as SUPER_ADMIN_KEY.
    python scripts/super_admin_file.py init --email you@example.com --name "Your Name"

    # Re-encrypt with the key already in SUPER_ADMIN_KEY (e.g. new password).
    python scripts/super_admin_file.py init --email you@example.com --reuse-key

    # Decrypt and check a password without starting the server.
    python scripts/super_admin_file.py verify

The password is read from a prompt, or from the SUPER_ADMIN_PASSWORD env var
when set (so it stays out of shell history and `ps`).
"""

from __future__ import annotations

import argparse
import contextlib
import getpass
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptography.fernet import Fernet  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password, verify_password  # noqa: E402
from app.core.super_admin import (  # noqa: E402
    SuperAdminRecord,
    decrypt_record,
    encrypt_record,
)


def _password(confirm: bool) -> str:
    env = os.environ.get("SUPER_ADMIN_PASSWORD")
    if env:
        return env
    pw = getpass.getpass("Super admin password: ")
    if confirm and getpass.getpass("Repeat password: ") != pw:
        sys.exit("Passwords do not match.")
    return pw


def cmd_init(args: argparse.Namespace) -> None:
    path = Path(args.file)
    if args.reuse_key:
        if not settings.super_admin_key:
            sys.exit("--reuse-key given but SUPER_ADMIN_KEY is not set.")
        key = settings.super_admin_key
    else:
        key = Fernet.generate_key().decode()

    # Keep the same id across rotations so open sessions survive a password change.
    admin_id = uuid.uuid4()
    if path.is_file() and args.reuse_key:
        # An unreadable old file just gets a new id.
        with contextlib.suppress(Exception):
            admin_id = decrypt_record(path.read_bytes(), key).id

    password = _password(confirm=True)
    if len(password) < 10:
        sys.exit("Password must be at least 10 characters.")

    record = SuperAdminRecord(
        id=admin_id,
        email=args.email.strip().lower(),
        full_name=args.name,
        password_hash=hash_password(password),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(encrypt_record(record, key))
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    print(f"Wrote {path} for {record.email} (id {record.id}).")
    if not args.reuse_key:
        print("\nAdd this to the backend environment (.env) and keep it secret:\n")
        print(f"SUPER_ADMIN_KEY={key}")


def cmd_verify(args: argparse.Namespace) -> None:
    if not settings.super_admin_key:
        sys.exit("SUPER_ADMIN_KEY is not set.")
    record = decrypt_record(Path(args.file).read_bytes(), settings.super_admin_key)
    print(f"File OK: {record.email} ({record.full_name}), id {record.id}")
    ok = verify_password(_password(confirm=False), record.password_hash)
    print("Password matches." if ok else "Password does NOT match.")
    sys.exit(0 if ok else 1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--file", default=settings.super_admin_file)
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="create or rotate the file")
    p_init.add_argument("--email", required=True)
    p_init.add_argument("--name", default="Super Administrator")
    p_init.add_argument("--reuse-key", action="store_true")
    p_init.set_defaults(func=cmd_init)

    p_verify = sub.add_parser("verify", help="decrypt the file and check a password")
    p_verify.set_defaults(func=cmd_verify)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
