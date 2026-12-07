"""Authentication and cloud account synchronization API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import settings
from app.core.security import (
    create_access_token,
    effective_role,
    get_authenticated_user,
    hash_password,
    verify_password,
    verify_totp,
)
from app.db.store import store
from app.models.schemas import (
    AdminLoginRequest,
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthTokenResponse,
    AuthUserProfile,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthTokenResponse)
def register(payload: AuthRegisterRequest) -> AuthTokenResponse:
    """Register a new cloud account and migrate any active guest workspace data."""
    existing = store.get_user_by_email(payload.email)
    if existing:
        raise HTTPException(status_code=409, detail="Email is already registered")

    pwd_hash = hash_password(payload.password)
    user = store.create_user(
        email=payload.email,
        password_hash=pwd_hash,
        display_name=payload.display_name,
    )
    if payload.workspace_id:
        store.migrate_workspace_to_user(payload.workspace_id, user["id"])

    return _issue_token(user)


def _issue_token(user: dict, mfa: bool = False) -> AuthTokenResponse:
    """Admin rights ride only on a two-factor token (A2); every other sign-in is a user session."""
    role = "admin" if mfa and user.get("role") == "admin" else "user"
    token = create_access_token(user_id=user["id"], email=user["email"], role=role, mfa=mfa)
    profile = {
        "id": user["id"],
        "email": user["email"],
        "display_name": user["display_name"],
        "created_at": user["created_at"],
        "role": role,
    }
    return AuthTokenResponse(access_token=token, user=AuthUserProfile(**profile))


def _authenticate(payload: AuthLoginRequest | AdminLoginRequest) -> dict:
    user = store.get_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return user


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: AuthLoginRequest) -> AuthTokenResponse:
    """Authenticate an existing account and sync workspace state."""
    user = _authenticate(payload)
    if payload.workspace_id:
        store.migrate_workspace_to_user(payload.workspace_id, user["id"])
    return _issue_token(user)


@router.post("/admin/login", response_model=AuthTokenResponse)
def admin_login(payload: AdminLoginRequest) -> AuthTokenResponse:
    """Authenticate an admin account with password and authenticator code (A2)."""
    user = _authenticate(payload)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="This account does not have admin access")
    secret = settings.admin_totp_secret.strip()
    if not secret:
        raise HTTPException(
            status_code=503,
            detail="Two-factor login is not set up on the server. Set ADMIN_TOTP_SECRET in backend/.env.",
        )
    if not verify_totp(secret, payload.otp, user_id=user["id"]):
        raise HTTPException(status_code=401, detail="Invalid or expired two-factor code")
    return _issue_token(user, mfa=True)


@router.get("/me", response_model=AuthUserProfile)
def get_me(claims: Annotated[dict[str, str], Depends(get_authenticated_user)]) -> AuthUserProfile:
    """Return authenticated user profile from database."""
    user = store.get_user_by_id(claims["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User account not found")
    return AuthUserProfile(**{**user, "role": effective_role(user, claims)})
