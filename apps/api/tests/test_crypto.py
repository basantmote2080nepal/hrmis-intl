import pytest

from app.services.crypto import SecretDecryptionError, decrypt_secret, encrypt_secret


def test_encrypt_decrypt_roundtrip() -> None:
    secret = "s3cr3t-db-password"
    ciphertext = encrypt_secret(secret)
    assert ciphertext != secret
    assert decrypt_secret(ciphertext) == secret


def test_encrypt_is_nondeterministic() -> None:
    # Fernet embeds a random IV, so the same plaintext encrypts differently.
    assert encrypt_secret("same") != encrypt_secret("same")


def test_decrypt_garbage_raises() -> None:
    with pytest.raises(SecretDecryptionError):
        decrypt_secret("not-a-valid-token")
