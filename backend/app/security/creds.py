"""In-memory encrypted credential store using Fernet.

Credentials are never written to disk. The encryption key is generated
once per process startup (or loaded from FERNET_KEY env var).
"""
import os
from typing import Optional
from cryptography.fernet import Fernet

from app.models import Credentials


def _get_key() -> bytes:
    key_env = os.getenv("FERNET_KEY", "")
    if key_env:
        return key_env.encode()
    return Fernet.generate_key()


_fernet = Fernet(_get_key())
_store: dict[str, bytes] = {}


def store_credentials(job_id: str, creds: Credentials) -> None:
    """Encrypt and store credentials keyed by job_id."""
    payload = creds.model_dump_json().encode()
    _store[job_id] = _fernet.encrypt(payload)


def load_credentials(job_id: str) -> Optional[Credentials]:
    """Decrypt and return credentials, or None if not found."""
    blob = _store.get(job_id)
    if blob is None:
        return None
    raw = _fernet.decrypt(blob)
    return Credentials.model_validate_json(raw)


def delete_credentials(job_id: str) -> None:
    _store.pop(job_id, None)
