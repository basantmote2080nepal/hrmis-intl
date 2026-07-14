"""Directory backends — verify credentials against an external directory.

The directory answers only "who are you"; roles stay local on User.
Dev/CI default is the stub backend (AUTH_STUB_USERS) so tests never touch AD —
mirror of the email backend pattern in app/emails/backend.py.
"""

from dataclasses import dataclass
from typing import Protocol

from app.config import get_settings
from app.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class DirectoryIdentity:
    username: str
    email: str
    full_name: str
    employee_id: str | None = None


class DirectoryBackend(Protocol):
    async def verify(self, identifier: str, password: str) -> DirectoryIdentity | None: ...


class StubDirectoryBackend:
    """Fixed users from AUTH_STUB_USERS: "username:password,other:pw2"."""

    def __init__(self, spec: str) -> None:
        self._users: dict[str, str] = {}
        for entry in spec.split(","):
            entry = entry.strip()
            if not entry:
                continue
            parts = entry.split(":")
            if len(parts) < 2:
                continue
            username, password = parts[0].strip(), parts[1]
            self._users[username] = password

    def _identity(self, username: str) -> DirectoryIdentity:
        return DirectoryIdentity(
            username=username,
            # .local is a special-use TLD that EmailStr rejects — use a stub subdomain
            email=f"{username}@stub.example.com",
            full_name=username.replace(".", " ").title(),
            employee_id=f"STUB-{username}",
        )

    async def verify(self, identifier: str, password: str) -> DirectoryIdentity | None:
        username = identifier.split("@")[0] if "@" in identifier else identifier
        password_for_user = self._users.get(username)
        if password_for_user is None or password_for_user != password:
            return None
        return self._identity(username)


def get_directory_backend() -> DirectoryBackend:
    settings = get_settings()
    if settings.auth_backend == "stub":
        if settings.environment == "production":
            raise ValueError("AUTH_BACKEND=stub is not allowed in production — configure ldap")
        return StubDirectoryBackend(settings.auth_stub_users)
    if settings.auth_backend == "ldap":
        from app.auth_backends.ldap import LdapDirectoryBackend

        return LdapDirectoryBackend()
    if settings.auth_backend == "api":
        # Reserved slot: REST identity API (an HR/IAM service) instead of raw LDAP.
        # Implement DirectoryBackend in app/auth_backends/api.py and register it here —
        # verify() returns a DirectoryIdentity, everything downstream (JIT provisioning,
        # roles, sessions) is backend-agnostic.
        raise NotImplementedError(
            "AUTH_BACKEND=api is reserved for a REST identity-API backend — not implemented yet"
        )
    raise ValueError(f"Unknown AUTH_BACKEND={settings.auth_backend!r} — expected stub|ldap|api")
