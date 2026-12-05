"""Encryption helpers for integration credentials at rest."""

from cryptography.fernet import Fernet, InvalidToken

from ..config.settings import get_settings


def _fernet() -> Fernet:
    key = get_settings().integration_encryption_key
    if not key:
        raise RuntimeError(
            "INTEGRATION_ENCRYPTION_KEY must be configured before connecting integrations."
        )
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise RuntimeError("INTEGRATION_ENCRYPTION_KEY is invalid.") from exc


def validate_encryption_key() -> None:
    _fernet()


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeEncodeError) as exc:
        raise RuntimeError("Stored integration credentials could not be decrypted.") from exc
