"""Authentication and cloud account synchronization API endpoints."""

import os
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from app.core.security import (
    SHARED_OWNER_ID,
    create_access_token,
    get_authenticated_user,
    hash_password,
    is_admin_session,
    resolve_owner_id,
    revoke_access_token,
    verify_admin_totp,
    verify_password,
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

# SEC1: failed sign-ins allowed per window, for one account from one address and for one address overall
SIGN_IN_WINDOW_S = 15 * 60
MAX_FAILURES_PER_ACCOUNT = 5
MAX_FAILURES_PER_ADDRESS = 30


def _client_address(request: Request) -> str | None:
    """The caller's address. Only Vercel's proxy overwrites X-Forwarded-For, so elsewhere a client could forge it."""
    if os.environ.get("VERCEL"):
        return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or None
    return request.client.host if request.client else None


def _reserve_attempt(request: Request, email: str) -> tuple[str, str | None]:
    """Count this sign-in attempt, or answer 429 when the account or the address has used its limit."""
    address = _client_address(request)
    address_key = f"address:{address}" if address else None
    account_key = f"account:{email.strip().lower()}|{address}"
    wait = store.reserve_sign_in_attempt(account_key, MAX_FAILURES_PER_ACCOUNT, SIGN_IN_WINDOW_S)
    if wait is None and address_key:
        wait = store.reserve_sign_in_attempt(address_key, MAX_FAILURES_PER_ADDRESS, SIGN_IN_WINDOW_S)
    if wait is not None:
        raise HTTPException(
            status_code=429,
            detail=f"Too many sign-in attempts. Try again in {-(-wait // 60)} min.",
            headers={"Retry-After": str(wait)},
        )
    return account_key, address_key


def _import_guest_workspace(workspace_id: str | None, user_id: str) -> None:
    """Bring a guest's private workspace into the account, never the shared default one (SEC6)."""
    if workspace_id and resolve_owner_id(x_workspace_id=workspace_id) != SHARED_OWNER_ID:
        store.migrate_workspace_to_user(workspace_id, user_id)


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
    _import_guest_workspace(payload.workspace_id, user["id"])

    return _issue_token(user)


def _issue_token(user: dict) -> AuthTokenResponse:
    role = user.get("role") or "user"
    token = create_access_token(user_id=user["id"], email=user["email"], role=role)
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
def login(payload: AuthLoginRequest, request: Request) -> AuthTokenResponse:
    """Authenticate an existing account and sync workspace state."""
    attempt = _reserve_attempt(request, payload.email)
    user = _authenticate(payload)
    if user.get("role") == "admin":
        raise HTTPException(status_code=403, detail="Admin accounts must use the admin sign-in")
    store.clear_sign_in_attempts(*attempt)
    _import_guest_workspace(payload.workspace_id, user["id"])
    return _issue_token(user)


@router.post("/admin/login", response_model=AuthTokenResponse)
def admin_login(payload: AdminLoginRequest, request: Request) -> AuthTokenResponse:
    """Authenticate an admin account with password and a TOTP code. Non-admin accounts are refused."""
    attempt = _reserve_attempt(request, payload.email)
    user = _authenticate(payload)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="This account does not have admin access")
    verify_admin_totp(payload.otp)
    store.clear_sign_in_attempts(*attempt)
    return _issue_token(user)


@router.post("/logout")
def logout(
    _claims: Annotated[dict[str, str], Depends(get_authenticated_user)],
    authorization: Annotated[str, Header()],
) -> dict:
    """End this session on the server, so a copy of its token stops working (SEC4)."""
    revoke_access_token(authorization[7:].strip())
    return {"status": "signed_out"}


@router.get("/me", response_model=AuthUserProfile)
def get_me(claims: Annotated[dict[str, str], Depends(get_authenticated_user)]) -> AuthUserProfile:
    """Return authenticated user profile from database."""
    user = store.get_user_by_id(claims["id"])
    if not user:
        raise HTTPException(status_code=404, detail="User account not found")
    return AuthUserProfile(**{**user, "role": "admin" if is_admin_session(claims, user) else "user"})
