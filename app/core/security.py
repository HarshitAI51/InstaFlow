"""Security utilities for encrypting OAuth tokens at rest in SQLite."""
import base64
import hashlib
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
from app.core.config import DATA_DIR, settings

KEY_FILE = DATA_DIR / ".instaflow_key"


def _get_fernet() -> Fernet:
    """Resolve or generate a persistent local Fernet encryption key."""
    if settings.APP_SECRET_KEY:
        digest = hashlib.sha256(settings.APP_SECRET_KEY.encode("utf-8")).digest()
        key = base64.urlsafe_b64encode(digest)
        return Fernet(key)

    if KEY_FILE.exists():
        key = KEY_FILE.read_bytes().strip()
    else:
        key = Fernet.generate_key()
        KEY_FILE.write_bytes(key)

    return Fernet(key)


def encrypt_token(plain_token: str) -> str:
    """Encrypt an OAuth token for database storage."""
    if not plain_token:
        return ""
    fernet = _get_fernet()
    return fernet.encrypt(plain_token.encode("utf-8")).decode("utf-8")


def decrypt_token(token_reference: str) -> str:
    """Decrypt a stored OAuth token reference."""
    if not token_reference:
        return ""
    fernet = _get_fernet()
    try:
        return fernet.decrypt(token_reference.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored OAuth token. Verify APP_SECRET_KEY or data/.instaflow_key.") from exc


def mask_value(value: str, visible_chars: int = 4) -> str:
    """Safely mask sensitive identifiers for UI diagnostics."""
    if not value:
        return ""
    if len(value) <= visible_chars * 2:
        return "*" * len(value)
    return f"{value[:visible_chars]}...{value[-visible_chars:]}"
