"""Authentication & multi-user token utilities for pagent (Private Agent)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import db
from app.config import get_settings

_RUNTIME_FALLBACK_SECRET = secrets.token_hex(32)
_bearer_scheme = HTTPBearer(auto_error=False)


def _get_auth_secret() -> bytes:
    secret = get_settings().auth_secret or os.getenv("PAGENT_AUTH_SECRET")
    if secret:
        return secret.encode("utf-8")
    if os.getenv("VERCEL"):
        seed = os.getenv("VERCEL_PROJECT_ID") or os.getenv("VERCEL_URL") or "pagent-vercel-default"
        return hashlib.sha256(f"pagent-auth:{seed}".encode("utf-8")).digest()
    return _RUNTIME_FALLBACK_SECRET.encode("utf-8")


def _get_fernet() -> Fernet:
    digest = hashlib.sha256(_get_auth_secret()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str | None) -> str:
    """Encrypt a user API key with Fernet derived from PAGENT_AUTH_SECRET."""
    clean = (plaintext or "").strip()
    if not clean:
        return ""
    return _get_fernet().encrypt(clean.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str | None) -> str:
    """Decrypt a stored Fernet ciphertext; return empty string on failure."""
    clean = (ciphertext or "").strip()
    if not clean:
        return ""
    try:
        return _get_fernet().decrypt(clean.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


def mask_secret(plaintext: str | None) -> str | None:
    """Return a masked key hint like 'sk-or-...3265d', or None if empty."""
    clean = (plaintext or "").strip()
    if not clean:
        return None
    if len(clean) <= 10:
        return "***" + clean[-2:] if len(clean) >= 3 else "***"
    return f"{clean[:6]}...{clean[-5:]}"


def _get_fernet():
    from cryptography.fernet import Fernet

    key = base64.urlsafe_b64encode(hashlib.sha256(_get_auth_secret()).digest())
    return Fernet(key)


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a user API key with Fernet (key derived from PAGENT_AUTH_SECRET)."""
    clean = (plaintext or "").strip()
    if not clean:
        return ""
    return _get_fernet().encrypt(clean.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a stored Fernet-encrypted API key; return empty string if invalid/empty."""
    clean = (ciphertext or "").strip()
    if not clean:
        return ""
    try:
        return _get_fernet().decrypt(clean.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


def mask_secret(plaintext: str) -> str:
    """Return a safe masked hint like 'sk-or-...3265d' without exposing the secret."""
    s = (plaintext or "").strip()
    if not s:
        return ""
    if len(s) <= 10:
        return "*" * len(s)
    return f"{s[:6]}...{s[-5:]}"


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Hash password with PBKDF2-HMAC-SHA256."""
    use_salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), use_salt, 120_000)
    return f"pbkdf2_sha256${use_salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored PBKDF2-HMAC-SHA256 hash."""
    try:
        scheme, salt_hex, dk_hex = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_access_token(user_id: int, username: str, ttl_seconds: int = 60 * 60 * 24 * 7) -> str:
    """Create a signed HMAC-SHA256 bearer token."""
    payload = {
        "uid": user_id,
        "sub": username,
        "exp": int(time.time()) + ttl_seconds,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_get_auth_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Verify and decode signed bearer token; return payload or None."""
    try:
        b64, sig = token.split(".", 1)
        expected_sig = hmac.new(_get_auth_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict[str, Any]:
    """FastAPI dependency enforcing valid Bearer token and returning the user record."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    payload = decode_access_token(credentials.credentials)
    if not payload or "uid" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    with db.get_conn() as conn:
        user = db.get_user_by_id(conn, int(payload["uid"]))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    return user
