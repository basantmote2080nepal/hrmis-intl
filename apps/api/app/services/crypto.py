"""Reversible secret encryption for stored data-source credentials (ADR 0007).

Fernet (AES-128-CBC + HMAC) keyed by ``datasource_encryption_key``. Only
data-source passwords use this — app secrets stay in env vars, and user
passwords stay one-way hashed (pwdlib). itsdangerous is NOT a substitute here:
it signs (tamper-evident) but does not hide the value.
"""

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


class SecretDecryptionError(Exception):
    """Stored ciphertext cannot be decrypted — wrong key or corrupted value."""


@lru_cache
def _fernet() -> Fernet:
    """Fernet from the configured key.

    Accepts either a proper urlsafe-base64 32-byte Fernet key or an arbitrary
    passphrase (dev convenience) which is stretched via SHA-256. Production MUST
    set a real generated key (``Fernet.generate_key()``).
    """
    key = get_settings().datasource_encryption_key
    try:
        return Fernet(key.encode())
    except ValueError:
        digest = hashlib.sha256(key.encode()).digest()
        return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        raise SecretDecryptionError(
            "Cannot decrypt stored credential — DATASOURCE_ENCRYPTION_KEY changed "
            "or the value is corrupted. Re-enter the data source password."
        ) from exc
