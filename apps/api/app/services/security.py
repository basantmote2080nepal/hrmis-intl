"""Password hashing (pwdlib/argon2), JWT mint+verify (PyJWT), signed reset tokens."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal, TypedDict

import jwt
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pwdlib import PasswordHash

from app.config import get_settings
from app.errors import UnauthorizedError

_password_hasher = PasswordHash.recommended()

TokenType = Literal["access", "refresh"]

PASSWORD_RESET_SALT = "password-reset"  # noqa: S105 — itsdangerous namespace, not a secret


class TokenClaims(TypedDict):
    sub: str
    sid: str
    jti: str
    type: str
    exp: int
    # Informational tenant claim (str) or None for platform users. Authorization
    # re-reads user.tenant_id from the DB each request — see ADR-0002.
    tid: str | None


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _password_hasher.verify(password, password_hash)


def mint_token(
    token_type: TokenType,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    tenant_id: uuid.UUID | None = None,
) -> tuple[str, str]:
    """Returns (token, jti)."""
    settings = get_settings()
    ttl = (
        settings.access_token_ttl_seconds
        if token_type == "access"  # noqa: S105 — token kind literal
        else settings.refresh_token_ttl_seconds
    )
    jti = uuid.uuid4().hex
    claims: TokenClaims = {
        "sub": str(user_id),
        "sid": str(session_id),
        "jti": jti,
        "type": token_type,
        "exp": int((datetime.now(UTC) + timedelta(seconds=ttl)).timestamp()),
        "tid": str(tenant_id) if tenant_id is not None else None,
    }
    token = jwt.encode(dict(claims), settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, jti


def decode_token(token: str, expected_type: TokenType) -> TokenClaims:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid token") from exc
    if payload.get("type") != expected_type:
        raise UnauthorizedError("Wrong token type")
    raw_tid = payload.get("tid")
    return TokenClaims(
        sub=str(payload["sub"]),
        sid=str(payload["sid"]),
        jti=str(payload["jti"]),
        type=str(payload["type"]),
        exp=int(payload["exp"]),
        tid=str(raw_tid) if raw_tid is not None else None,
    )


def _reset_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().jwt_secret, salt=PASSWORD_RESET_SALT)


def mint_password_reset_token(user_id: uuid.UUID) -> str:
    return _reset_serializer().dumps(str(user_id))


def verify_password_reset_token(token: str) -> uuid.UUID:
    settings = get_settings()
    try:
        raw = _reset_serializer().loads(token, max_age=settings.password_reset_max_age_seconds)
    except SignatureExpired as exc:
        raise UnauthorizedError("Reset token expired") from exc
    except BadSignature as exc:
        raise UnauthorizedError("Invalid reset token") from exc
    return uuid.UUID(str(raw))
