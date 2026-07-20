"""Idempotent bootstrap admin (local-password login survives LDAP mode).

Usage: uv run python scripts/create_admin.py admin@example.com "S3cure-Passw0rd"
Re-running updates the password and re-promotes to admin.
"""

import asyncio
import sys
from pathlib import Path

# Running as a loose script puts scripts/ on sys.path, not apps/api — add it so
# `python scripts/create_admin.py` works without PYTHONPATH.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db import create_engine, create_session_factory
from app.models.user import User, UserRole
from app.services import security


async def create_admin(email: str, password: str) -> str:
    engine = create_engine()
    factory = create_session_factory(engine)
    try:
        async with factory() as session:
            stmt = select(User).where(User.email == email.lower(), User.deleted_at.is_(None))
            user = (await session.execute(stmt)).scalar_one_or_none()
            if user is None:
                session.add(
                    User(
                        email=email.lower(),
                        password_hash=security.hash_password(password),
                        full_name="Administrator",
                        role=UserRole.SUPER_ADMIN,
                    )
                )
                action = "created"
            else:
                user.password_hash = security.hash_password(password)
                user.role = UserRole.SUPER_ADMIN
                user.is_active = True
                action = "updated"
            await session.commit()
        return action
    finally:
        await engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python scripts/create_admin.py <email> <password>")
        raise SystemExit(2)
    result = asyncio.run(create_admin(sys.argv[1], sys.argv[2]))
    print(f"Admin {sys.argv[1]} {result}.")
