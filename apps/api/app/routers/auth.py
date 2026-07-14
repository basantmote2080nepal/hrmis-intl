"""Auth endpoints — THIN: parse request, call service, shape response.

Web/mobile split: web gets the refresh token as an HttpOnly SameSite=Strict
cookie scoped to /api/v1/auth; mobile gets it in the body (stored in
expo-secure-store). Route function names become orval hook names (useAuthLogin).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from app.config import get_settings
from app.dependencies import AuthServiceDep, CurrentIdentityDep, client_meta
from app.errors import ForbiddenError, UnauthorizedError
from app.pagination import CursorPage
from app.rate_limit import limiter
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionRead,
    TokenPair,
)
from app.schemas.common import Message
from app.schemas.user import UserRead
from app.tasks.email import send_password_reset_email

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        max_age=settings.refresh_token_ttl_seconds,
        path=settings.refresh_cookie_path,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
    )


def _extract_refresh_token(request: Request, body: RefreshRequest) -> str:
    if body.client == "mobile":
        if not body.refresh_token:
            raise UnauthorizedError("Missing refresh token")
        return body.refresh_token
    token = request.cookies.get(get_settings().refresh_cookie_name)
    if not token:
        raise UnauthorizedError("Missing refresh token")
    return token


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute;30/hour")
async def auth_register(
    request: Request, payload: RegisterRequest, auth: AuthServiceDep
) -> UserRead:
    # Bank staff arrive via the directory (JIT on login) — open self-registration
    # is dev/test-only. Bootstrap admins: scripts/create_admin.py.
    if get_settings().environment == "production":
        raise ForbiddenError("Self-registration is disabled")
    user = await auth.register(payload.email, payload.password)
    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenPair)
@limiter.limit("5/minute;20/hour")
async def auth_login(
    request: Request, payload: LoginRequest, auth: AuthServiceDep, response: Response
) -> TokenPair:
    user = await auth.authenticate(payload.email, payload.password)
    ua, ip = client_meta(request)
    access, refresh = await auth.issue_pair(user, user_agent=ua, ip_address=ip)
    if payload.client == "mobile":
        return TokenPair(access_token=access, refresh_token=refresh)
    _set_refresh_cookie(response, refresh)
    return TokenPair(access_token=access)


@router.post("/refresh", response_model=TokenPair)
@limiter.limit("30/minute")
async def auth_refresh(
    request: Request, payload: RefreshRequest, auth: AuthServiceDep, response: Response
) -> TokenPair:
    token = _extract_refresh_token(request, payload)
    access, new_refresh = await auth.rotate(token)
    if payload.client == "mobile":
        return TokenPair(access_token=access, refresh_token=new_refresh)
    _set_refresh_cookie(response, new_refresh)
    return TokenPair(access_token=access)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def auth_logout(
    request: Request, payload: RefreshRequest, auth: AuthServiceDep, response: Response
) -> None:
    try:
        token = _extract_refresh_token(request, payload)
        await auth.revoke_session_by_token(token)
    except UnauthorizedError:
        pass  # logout is idempotent — no token, nothing to revoke
    _clear_refresh_cookie(response)


@router.post("/forgot-password", response_model=Message)
@limiter.limit("3/minute;10/hour")
async def auth_forgot_password(
    request: Request, payload: ForgotPasswordRequest, auth: AuthServiceDep
) -> Message:
    token = await auth.start_password_reset(payload.email)
    if token is not None:
        send_password_reset_email.delay(payload.email, token)
    # ALWAYS 200 — never reveal whether the email exists
    return Message(message="If that email exists, a reset link has been sent.")


@router.post("/reset-password", response_model=Message)
@limiter.limit("5/minute")
async def auth_reset_password(
    request: Request, payload: ResetPasswordRequest, auth: AuthServiceDep
) -> Message:
    await auth.finish_password_reset(payload.token, payload.new_password)
    return Message(message="Password updated. Please log in again.")


@router.get("/sessions", response_model=CursorPage[SessionRead])
async def auth_sessions_list(
    identity: CurrentIdentityDep,
    auth: AuthServiceDep,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[SessionRead]:
    items, next_cursor = await auth.list_sessions(
        identity.user.id, identity.session_id, cursor, limit
    )
    return CursorPage[SessionRead](items=items, next_cursor=next_cursor)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def auth_sessions_revoke(
    session_id: uuid.UUID, identity: CurrentIdentityDep, auth: AuthServiceDep
) -> None:
    await auth.revoke_session(identity.user.id, session_id)
