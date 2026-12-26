"""Password hashing, random tokens, signing and encryption helpers."""

import hashlib
import hmac
import secrets
from functools import lru_cache
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings


@lru_cache
def _hasher() -> PasswordHasher:
    s = get_settings()
    return PasswordHasher(
        time_cost=s.argon2_time_cost,
        memory_cost=s.argon2_memory_kib,
        parallelism=s.argon2_parallelism,
    )


def hash_secret(value: str) -> str:
    """Argon2id. Used for staff passwords and patient PINs."""
    return _hasher().hash(value)


@lru_cache
def _decoy_hash() -> str:
    return hash_secret(secrets.token_urlsafe(16))


def verify_secret(stored_hash: str | None, value: str) -> bool:
    """With no stored hash the same work is still done, so timing does not reveal who exists."""
    try:
        matched = _hasher().verify(stored_hash or _decoy_hash(), value)
    except VerificationError, InvalidHashError:
        return False
    return matched and stored_hash is not None


def needs_rehash(stored_hash: str) -> bool:
    return _hasher().check_needs_rehash(stored_hash)


def new_token(hospital_id: UUID) -> str:
    """A session token. It names the hospital, so row-level security applies from the first query.

    Changing the hospital part does not help an attacker: the random part will not be found there.
    """
    return f"{hospital_id.hex}.{secrets.token_urlsafe(32)}"


def hospital_of_token(token: str) -> UUID | None:
    try:
        return UUID(hex=token.split(".", 1)[0])
    except ValueError:
        return None


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def keyed_hash(purpose: str, value: str) -> str:
    """For values that are easy to guess, such as phone numbers and six-digit codes."""
    key = bytes.fromhex(get_settings().secret_key.get_secret_value())
    return hmac.new(key, f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


def csrf_token_for(session_token: str) -> str:
    return keyed_hash("csrf", session_token)


def same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def encrypt(plaintext: str, owner: UUID) -> bytes:
    """AES-256-GCM. The owner's ID is bound in, so a copied value fails for anyone else."""
    key = bytes.fromhex(get_settings().field_encryption_key.get_secret_value())
    nonce = secrets.token_bytes(12)
    return nonce + AESGCM(key).encrypt(nonce, plaintext.encode(), owner.bytes)


def decrypt(ciphertext: bytes, owner: UUID) -> str:
    key = bytes.fromhex(get_settings().field_encryption_key.get_secret_value())
    return AESGCM(key).decrypt(ciphertext[:12], ciphertext[12:], owner.bytes).decode()
