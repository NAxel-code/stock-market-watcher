"""Authentication, JWT token lifecycle, and owner isolation helpers."""

import base64
import hashlib
import hmac
import logging
import os
import re
import secrets
import struct
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, Header, HTTPException
from jose import JWTError, jwt

from app.core.config import settings

if TYPE_CHECKING:
    from app.db.store import PersistenceStore

logger = logging.getLogger(__name__)

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days
STREAM_TICKET_TTL_SECONDS = 300
_STREAM_SCOPE = "stream"
_EPHEMERAL_DEV_SECRET: str | None = None
_WORKSPACE_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{3,64}$")
SHARED_OWNER_ID = "ws:default"
TOTP_STEP_SECONDS = 30
TOTP_DRIFT_STEPS = 1
_totp_last_step: dict[str, int] = {}
_totp_lock = threading.Lock()


def _get_jwt_secret() -> str:
    global _EPHEMERAL_DEV_SECRET
    if settings.jwt_secret_key:
        return settings.jwt_secret_key
    if _EPHEMERAL_DEV_SECRET is None:
        _EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)
        logger.warning(
            "JWT_SECRET_KEY not configured; using ephemeral runtime signing key. "
            "Set JWT_SECRET_KEY in environment for persistent multi-instance sessions."
        )
    return _EPHEMERAL_DEV_SECRET


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification of a password against stored salt:digest."""
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(candidate, expected)
    except Exception:
        return False


def totp_code(secret_b32: str, step: int, digits: int = 6) -> str:
    """RFC 6238 time-based one-time code (HMAC-SHA1) for a base32 secret at a given time step."""
    cleaned = secret_b32.strip().replace(" ", "").upper()
    key = base64.b32decode(cleaned + "=" * (-len(cleaned) % 8))
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 10**digits:0{digits}d}"


def verify_totp(secret_b32: str, code: str, user_id: str, now: float | None = None) -> bool:
    """Accept a code from the current step or one step either side, each step only once per user."""
    current = int(time.time() if now is None else now) // TOTP_STEP_SECONDS
    try:
        matched = next(
            (
                step
                for step in range(current - TOTP_DRIFT_STEPS, current + TOTP_DRIFT_STEPS + 1)
                if hmac.compare_digest(totp_code(secret_b32, step), code)
            ),
            None,
        )
    except (ValueError, TypeError):
        logger.error("ADMIN_TOTP_SECRET is not valid base32; two-factor login cannot succeed.")
        return False
    if matched is None:
        return False
    with _totp_lock:
        if matched <= _totp_last_step.get(user_id, -1):
            return False
        _totp_last_step[user_id] = matched
    return True


def reset_totp_replay_cache() -> None:
    """Forget which codes were used (tests only)."""
    with _totp_lock:
        _totp_last_step.clear()


def create_access_token(user_id: str, email: str, role: str = "user", mfa: bool = False) -> str:
    """Create a signed JWT access token scoped to user_id.

    `mfa` marks a token issued after a two-factor check; only such tokens carry admin rights (A2).
    """
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "mfa": mfa,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict[str, str] | None:
    """Validate and decode a Bearer JWT access token."""
    try:
        payload = jwt.decode(token, _get_jwt_secret(), algorithms=[ALGORITHM])
        if payload.get("scope") == _STREAM_SCOPE:
            return None
        user_id = payload.get("sub")
        email = payload.get("email", "")
        if not isinstance(user_id, str) or not user_id:
            return None
        return {"id": user_id, "email": str(email), "mfa": "true" if payload.get("mfa") is True else "false"}
    except JWTError:
        return None


def create_stream_ticket(owner_id: str) -> str:
    """Short-lived, stream-only credential for URLs that cannot carry headers (A4).

    It names the owner whose alerts the stream may push and nothing else: it is not
    accepted as a login token, so a copy left in a server log is useless within minutes.
    """
    now = datetime.now(UTC)
    payload = {
        "scope": _STREAM_SCOPE,
        "owner": owner_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=STREAM_TICKET_TTL_SECONDS)).timestamp()),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm=ALGORITHM)


def decode_stream_ticket(ticket: str) -> str | None:
    """Owner ID from a valid stream ticket; None for anything else, login tokens included."""
    try:
        payload = jwt.decode(ticket, _get_jwt_secret(), algorithms=[ALGORITHM])
    except JWTError:
        return None
    owner = payload.get("owner")
    if payload.get("scope") != _STREAM_SCOPE or not isinstance(owner, str) or not owner:
        return None
    return owner


def resolve_owner_id(
    authorization: str | None = None,
    x_workspace_id: str | None = None,
) -> str:
    """Resolve authoritative owner scope from verified JWT or sanitized workspace ID."""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        claims = decode_access_token(token)
        if not claims:
            raise HTTPException(status_code=401, detail="Invalid or expired access token")
        return f"user:{claims['id']}"

    if x_workspace_id and _WORKSPACE_ID_PATTERN.match(x_workspace_id.strip()):
        return f"ws:{x_workspace_id.strip()}"

    return SHARED_OWNER_ID


def get_owner_id(
    authorization: Annotated[str | None, Header()] = None,
    x_workspace_id: Annotated[str | None, Header(alias="X-Workspace-ID")] = None,
) -> str:
    """FastAPI dependency returning verified owner scope (`user:<id>` or `ws:<id>`)."""
    return resolve_owner_id(authorization=authorization, x_workspace_id=x_workspace_id)


def get_private_owner_id(owner_id: Annotated[str, Depends(get_owner_id)]) -> str:
    """Owner scope that must be a user or a private workspace, never the shared default (A3)."""
    if owner_id == SHARED_OWNER_ID:
        raise HTTPException(status_code=401, detail="Sign in or send a private workspace ID")
    return owner_id


def get_authenticated_user(
    authorization: Annotated[str | None, Header()] = None,
) -> dict[str, str]:
    """FastAPI dependency requiring a valid Bearer JWT."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing authentication token")
    token = authorization[7:].strip()
    claims = decode_access_token(token)
    if not claims:
        raise HTTPException(status_code=401, detail="Invalid or expired access token")
    return claims


ADMIN_MIN_PASSWORD_LENGTH = 12


def require_admin(
    claims: Annotated[dict[str, str], Depends(get_authenticated_user)],
) -> dict[str, str]:
    """FastAPI dependency: current DB role is admin AND the token came from the two-factor sign-in."""
    from app.db import store as store_module

    user = store_module.store.get_user_by_id(claims["id"])
    if not user or effective_role(user, claims) != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return claims


def effective_role(user: dict, claims: dict[str, str]) -> str:
    """Admin only when the account is an admin and this token passed two-factor; otherwise user."""
    return "admin" if user.get("role") == "admin" and claims.get("mfa") == "true" else "user"


def seed_admin_from_settings(target_store: "PersistenceStore") -> bool:
    """Create or update the admin account from ADMIN_EMAIL / ADMIN_PASSWORD. Returns True when seeded."""
    email = settings.admin_email.strip()
    password = settings.admin_password
    if not email or not password:
        return False
    if len(password) < ADMIN_MIN_PASSWORD_LENGTH:
        logger.error(
            "ADMIN_PASSWORD must be at least %d characters; admin account was not created.",
            ADMIN_MIN_PASSWORD_LENGTH,
        )
        return False
    target_store.ensure_admin(email, hash_password(password))
    logger.info("Admin account ensured for configured ADMIN_EMAIL")
    return True
