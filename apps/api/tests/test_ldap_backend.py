"""LdapDirectoryBackend unit tests — ldap3 fully faked, no directory needed.

The stub backend hides TLS/referral behavior by design (ADR 0003); these tests
cover the backend's own logic: bind paths, attribute mapping, rejections.
"""

from typing import Any

import ldap3
import pytest
from ldap3.core.exceptions import LDAPBindError

from app.auth_backends.ldap import LdapDirectoryBackend
from app.config import get_settings


class FakeAttr:
    def __init__(self, value: str | None) -> None:
        self.value = value


class FakeEntry:
    entry_dn = "CN=Dev User,OU=HO,DC=example,DC=com"

    def __init__(self, attrs: dict[str, str | None]) -> None:
        for key, value in attrs.items():
            setattr(self, key, FakeAttr(value))


class FakeConnection:
    """Scripted ldap3.Connection: rejects password 'wrong', serves one entry."""

    search_attrs: dict[str, str | None] = {}

    def __init__(self, server: object, **kwargs: Any) -> None:
        if kwargs.get("password") == "wrong":
            raise LDAPBindError("invalid credentials")
        self.entries: list[FakeEntry] = []

    def search(self, base: str, flt: str, attributes: list[str] | None = None) -> None:
        self.entries = [FakeEntry(type(self).search_attrs)] if type(self).search_attrs else []

    def unbind(self) -> None:
        pass


@pytest.fixture
def ldap_env(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "ldap_server_url", "ldaps://dc.example.local:636")
    monkeypatch.setattr(settings, "ldap_user_dn_template", "EXAMPLE\\{username}")
    monkeypatch.setattr(settings, "ldap_bind_dn", "CN=svc,DC=example")
    monkeypatch.setattr(settings, "ldap_bind_password", "svc-pass")
    monkeypatch.setattr(settings, "ldap_search_base", "DC=example,DC=com")
    monkeypatch.setattr(ldap3, "Server", lambda *a, **k: object())
    monkeypatch.setattr(ldap3, "Connection", FakeConnection)
    FakeConnection.search_attrs = {
        "sAMAccountName": "dev.user",
        "mail": "Dev.User@Example.com",
        "displayName": "Dev User",
        "employeeID": "1234",
    }


async def test_username_bind_maps_attributes(ldap_env: None) -> None:
    identity = await LdapDirectoryBackend().verify("dev.user", "good-pass")
    assert identity is not None
    assert identity.email == "dev.user@example.com"  # lowercased
    assert identity.full_name == "Dev User"
    assert identity.employee_id == "1234"


async def test_email_login_uses_search_then_bind(ldap_env: None) -> None:
    identity = await LdapDirectoryBackend().verify("dev.user@example.com", "good-pass")
    assert identity is not None
    assert identity.username == "dev.user"


async def test_wrong_password_returns_none(ldap_env: None) -> None:
    assert await LdapDirectoryBackend().verify("dev.user", "wrong") is None


async def test_empty_password_rejected_without_bind(ldap_env: None) -> None:
    # Empty password would be an anonymous bind — must never authenticate.
    assert await LdapDirectoryBackend().verify("dev.user", "") is None


async def test_user_without_mail_rejected(ldap_env: None) -> None:
    FakeConnection.search_attrs = {"sAMAccountName": "dev.user", "mail": None}
    assert await LdapDirectoryBackend().verify("dev.user", "good-pass") is None


async def test_email_login_unknown_mailbox_returns_none(ldap_env: None) -> None:
    FakeConnection.search_attrs = {}
    assert await LdapDirectoryBackend().verify("ghost@example.com", "good-pass") is None
