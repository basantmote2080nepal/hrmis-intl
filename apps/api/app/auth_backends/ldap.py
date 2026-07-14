"""Active Directory / LDAP backend (ldap3).

ldap3 is synchronous — every directory call runs in a thread via asyncio.to_thread.
Untyped-import quarantine: keep all ldap3 usage inside this module.
"""

import asyncio

import ldap3
from ldap3.core.exceptions import LDAPBindError, LDAPInvalidCredentialsResult

from app.auth_backends.backend import DirectoryIdentity
from app.config import get_settings
from app.logging import get_logger

logger = get_logger(__name__)

_ATTRS = ["sAMAccountName", "mail", "displayName", "employeeID"]


def _first(entry: ldap3.Entry, attr: str) -> str | None:
    value = getattr(entry, attr, None)
    if value is None:
        return None
    raw = value.value
    if raw is None:
        return None
    return str(raw)


class LdapDirectoryBackend:
    async def verify(self, identifier: str, password: str) -> DirectoryIdentity | None:
        if not password:
            return None  # LDAP treats empty password as anonymous bind — never allow
        return await asyncio.to_thread(self._verify_sync, identifier, password)

    def _verify_sync(self, identifier: str, password: str) -> DirectoryIdentity | None:
        settings = get_settings()
        server = ldap3.Server(
            settings.ldap_server_url,
            use_ssl=settings.ldap_use_ssl,
            connect_timeout=settings.ldap_timeout_seconds,
        )
        try:
            if "@" in identifier:
                user_dn = self._find_dn_by_mail(server, identifier)
                if user_dn is None:
                    return None
            else:
                user_dn = settings.ldap_user_dn_template.format(username=identifier)
            conn = ldap3.Connection(
                server,
                user=user_dn,
                password=password,
                auto_bind=True,
                receive_timeout=settings.ldap_timeout_seconds,
            )
        except (LDAPBindError, LDAPInvalidCredentialsResult):
            logger.info("ldap_bind_rejected", identifier=identifier)
            return None
        try:
            return self._read_identity(conn, identifier)
        finally:
            conn.unbind()

    def _find_dn_by_mail(self, server: ldap3.Server, email: str) -> str | None:
        settings = get_settings()
        service = ldap3.Connection(
            server,
            user=settings.ldap_bind_dn,
            password=settings.ldap_bind_password,
            auto_bind=True,
            receive_timeout=settings.ldap_timeout_seconds,
        )
        try:
            service.search(
                settings.ldap_search_base,
                f"(mail={ldap3.utils.conv.escape_filter_chars(email)})",
                attributes=["distinguishedName"],
            )
            if not service.entries:
                return None
            return str(service.entries[0].entry_dn)
        finally:
            service.unbind()

    def _read_identity(self, conn: ldap3.Connection, identifier: str) -> DirectoryIdentity | None:
        settings = get_settings()
        username = identifier.split("@")[0] if "@" in identifier else identifier
        if "\\" in username:
            username = username.split("\\")[-1]
        conn.search(
            settings.ldap_search_base,
            f"(sAMAccountName={ldap3.utils.conv.escape_filter_chars(username)})",
            attributes=_ATTRS,
        )
        if not conn.entries:
            logger.warning("ldap_user_attrs_missing", identifier=identifier)
            return None
        entry = conn.entries[0]
        email = _first(entry, "mail")
        if email is None:
            logger.warning("ldap_user_has_no_mail", identifier=identifier)
            return None
        return DirectoryIdentity(
            username=_first(entry, "sAMAccountName") or username,
            email=email.lower(),
            full_name=_first(entry, "displayName") or username,
            employee_id=_first(entry, "employeeID"),
        )
