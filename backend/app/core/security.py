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
import uuid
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
ADMIN_TOKEN_EXPIRE_MINUTES = 60 * 12  # SEC4: one working day
STREAM_TICKET_TTL_SECONDS = 300
_STREAM_SCOPE = "stream"
_EPHEMERAL_DEV_SECRET: str | None = None
_WORKSPACE_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{3,64}$")
SHARED_OWNER_ID = "ws:default"


def _get_jwt_secret() -> str:
    global _EPHEMERAL_DEV_SECRET
    if settings.jwt_secret_key:
        return settings.jwt_secret_key
    # CI #41 phase 4: a hosted deployment fails closed. A per-instance key would sign sessions that the
    # next serverless instance cannot read, so sign-in and stream tickets error out until the key is set.
    if os.environ.get("VERCEL_ENV") in ("production", "preview"):
        raise RuntimeError("JWT_SECRET_KEY is not set for this deployment; refusing to sign with a throwaway key")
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


def create_access_token(user_id: str, email: str, role: str = "user") -> str:
    """Create a signed JWT access token scoped to user_id."""
    now = datetime.now(UTC)
    minutes = ADMIN_TOKEN_EXPIRE_MINUTES if role == "admin" else ACCESS_TOKEN_EXPIRE_MINUTES
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm=ALGORITHM)


def _session_id(payload: dict) -> str:
    """The token's own ID; tokens issued before SEC4 have none and are named by user and issue time."""
    return str(payload.get("jti") or f"{payload.get('sub')}:{payload.get('iat')}")


def decode_access_token(token: str) -> dict[str, str] | None:
    """Validate and decode a Bearer JWT access token. A signed-out session is refused (SEC4)."""
    from app.db import store as store_module

    try:
        payload = jwt.decode(token, _get_jwt_secret(), algorithms=[ALGORITHM])
        if payload.get("scope") == _STREAM_SCOPE:
            return None
        user_id = payload.get("sub")
        email = payload.get("email", "")
        if not isinstance(user_id, str) or not user_id:
            return None
        if store_module.store.is_session_revoked(_session_id(payload)):
            return None
        return {"id": user_id, "email": str(email), "role": str(payload.get("role", "user"))}
    except JWTError:
        return None


def revoke_access_token(token: str) -> None:
    """End the session behind a valid access token (SEC4)."""
    from app.db import store as store_module

    payload = jwt.decode(token, _get_jwt_secret(), algorithms=[ALGORITHM])
    store_module.store.revoke_session(_session_id(payload), int(payload["exp"]))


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
TOTP_STEP_SECONDS = 30
_last_admin_totp_step = -1
_totp_lock = threading.Lock()


def totp_code(secret_b32: str, at: float | None = None) -> str:
    """RFC 6238 six-digit code (SHA-1, 30 s steps), as authenticator apps produce."""
    step = int((time.time() if at is None else at) // TOTP_STEP_SECONDS)
    return _hotp(secret_b32, step)


def _hotp(secret_b32: str, counter: int) -> str:
    key = base64.b32decode(secret_b32.replace(" ", "").upper() + "=" * (-len(secret_b32.replace(" ", "")) % 8))
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


def verify_admin_totp(code: str) -> None:
    """Check the admin's second factor. Allows one step of clock drift and refuses a reused code."""
    global _last_admin_totp_step
    secret = settings.admin_totp_secret.strip()
    if not secret:
        raise HTTPException(status_code=503, detail="Two-factor login is not set up on this server")
    now_step = int(time.time() // TOTP_STEP_SECONDS)
    with _totp_lock:  # SEC3: check and mark as one step, or two simultaneous requests both use the code
        for step in (now_step - 1, now_step, now_step + 1):
            if step > _last_admin_totp_step and hmac.compare_digest(_hotp(secret, step), code):
                _last_admin_totp_step = step
                return
    raise HTTPException(status_code=401, detail="Invalid two-factor code")


def is_admin_session(claims: dict[str, str], user: dict | None) -> bool:
    """SEC3: the account is admin now, and this session came from the admin sign-in. A session opened before
    the account was promoted never passed the second factor, so it stays a user session."""
    return bool(user) and user.get("role") == "admin" and claims.get("role") == "admin"


def require_admin(
    claims: Annotated[dict[str, str], Depends(get_authenticated_user)],
) -> dict[str, str]:
    """FastAPI dependency allowing only admin sessions of accounts whose current DB role is admin."""
    from app.db import store as store_module

    if not is_admin_session(claims, store_module.store.get_user_by_id(claims["id"])):
        raise HTTPException(status_code=403, detail="Admin access required")
    return claims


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
