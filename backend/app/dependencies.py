"""
Rentillect — Authentication & RBAC Dependencies (Phase 1 / Module 1)

Extracts and verifies Supabase Bearer JWTs, enforces suspended-account blocks,
and exposes `get_current_user` and `require_role(*allowed_roles)` dependencies
for all protected FastAPI endpoints.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError, PyJWKClient, PyJWTError

from app.config import get_settings
from app.db import get_supabase_admin
from app.models.profile import AuthenticatedUser
from app.services.profile_service import get_or_create_profile_and_roles

_bearer_scheme = HTTPBearer(auto_error=False)

ALLOWED_JWT_ALGORITHMS: frozenset[str] = frozenset({"HS256", "RS256", "ES256"})


class SuspendedAccountError(Exception):
    """Raised when an authenticated user's account is suspended by an Admin."""

    def __init__(self, reason: str | None = None) -> None:
        self.reason = reason or "Your account has been suspended by an administrator."
        super().__init__(self.reason)


@lru_cache(maxsize=4)
def _get_jwks_client(jwks_url: str) -> PyJWKClient:
    """Cache Supabase JWKS key fetcher for asymmetric (ES256/RS256) JWTs."""
    return PyJWKClient(jwks_url)


def decode_supabase_jwt(token: str) -> dict[str, Any]:
    """Verify JWT signature and expiration using Supabase JWT secret or JWKS.

    Supports both legacy HS256 (`SUPABASE_JWT_SECRET`) and asymmetric JWKS
    signing keys configured on newer Supabase projects.
    """
    settings = get_settings()

    try:
        header = jwt.get_unverified_header(token)
    except PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    raw_alg = header.get("alg")
    if not isinstance(raw_alg, str) or raw_alg not in ALLOWED_JWT_ALGORITHMS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unsupported authentication token algorithm.",
        )
    alg = raw_alg

    try:
        if alg == "HS256":
            if not settings.supabase_jwt_secret:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Server JWT verification is not configured.",
                )
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
        else:
            if not settings.supabase_url:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Server JWKS verification is not configured.",
                )
            jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
            signing_key = _get_jwks_client(jwks_url).get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=[alg],
                options={"verify_aud": False},
            )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
        ) from exc
    except (InvalidTokenError, PyJWTError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    if not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token missing subject.",
        )

    return payload


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> AuthenticatedUser:
    """Resolve the current authenticated user, profile, and granted roles.

    Blocks suspended accounts with HTTP 403 `{"detail": "Account suspended", "reason": ...}`.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer authentication token.",
        )

    claims = decode_supabase_jwt(credentials.credentials)
    user_id = str(claims["sub"])
    email = claims.get("email")
    metadata = claims.get("user_metadata") or {}
    full_name = metadata.get("full_name") if isinstance(metadata, dict) else None
    initial_role = (
        metadata.get("initial_role") or metadata.get("role")
        if isinstance(metadata, dict)
        else None
    )

    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )

    profile, roles = get_or_create_profile_and_roles(
        sb,
        user_id=user_id,
        email=email,
        full_name=full_name,
        initial_role=initial_role,
    )

    if profile.account_status == "suspended":
        raise SuspendedAccountError(profile.suspension_reason)

    return AuthenticatedUser(
        id=user_id,
        email=email,
        profile=profile,
        roles=roles,
        account_status=profile.account_status,
        suspension_reason=profile.suspension_reason,
    )


def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> AuthenticatedUser | None:
    """Resolve the current user if a valid Bearer token is present, else return `None`.

    Used by public endpoints such as `GET /properties/{id}` that need to allow
    owners, admins, or active-lease tenants to view non-active listings without
    requiring authentication for public `active` listings.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        return get_current_user(credentials)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            return None
        raise
    except SuspendedAccountError:
        return None


def require_role(*allowed_roles: str) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """Return a FastAPI dependency enforcing that the user holds at least one allowed role."""
    allowed_set = frozenset(allowed_roles)

    def _role_guard(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if not any(role in allowed_set for role in current_user.roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return current_user

    return _role_guard
