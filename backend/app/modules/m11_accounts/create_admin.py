"""Operator management CLI to create the first Admin account (Decision D2).

Usage:
    uv run python -m app.modules.m11_accounts.create_admin --email admin@example.com --name Admin
"""

import argparse
import getpass
import sys

from app.core.db import SessionLocal
from app.modules.m11_accounts import repository
from app.modules.m11_accounts.domain.email_address import normalize_email
from app.modules.m11_accounts.domain.password_hasher import (
    hash_password,
    validate_password_policy,
)


def create_admin_account(*, name: str, email: str, password: str) -> str:
    """Create a single Admin account when no automatic seed exists. Returns user ID."""
    normalized_email = normalize_email(email)
    clean_name = name.strip()
    if not clean_name or "@" not in normalized_email:
        raise ValueError("Valid name and email are required.")
    if not validate_password_policy(password):
        raise ValueError("Password does not meet minimum policy length.")

    with SessionLocal() as db:
        if repository.get_user_by_email(db, normalized_email) is not None:
            raise ValueError("An account with this email already exists.")
        row = repository.create_user(
            db,
            name=clean_name,
            email=normalized_email,
            password_hash=hash_password(password),
            role="Admin",
        )
        row.email_verified = True
        repository.record_audit_event(db, user_id=row.id, event="admin_created", result="success")
        db.commit()
        return row.id


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for creating an Admin account."""
    parser = argparse.ArgumentParser(description="Create an Admin account for Siftly.")
    parser.add_argument("--name", required=True, help="Admin display name")
    parser.add_argument("--email", required=True, help="Admin email address")
    args = parser.parse_args(argv)

    password = getpass.getpass("Admin password: ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("Passwords do not match.", file=sys.stderr)
        return 1

    try:
        user_id = create_admin_account(name=args.name, email=args.email, password=password)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"Created Admin account with id={user_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
