"""Auth service — owns transactions; routers stay thin, repositories own SQL."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import cast

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth_backends import DirectoryIdentity, get_directory_backend
from app.config import get_settings
from app.errors import ConflictError, NotFoundError, UnauthorizedError
from app.logging import get_logger
from app.models.refresh_session import RefreshSession
from app.models.user import User
from app.pagination import encode_cursor
from app.repositories.refresh_session import RefreshSessionRepository
from app.repositories.user import UserRepository
from app.schemas.auth import SessionRead
from app.services import security

logger = get_logger(__name__)


def _jti_key(session_id: uuid.UUID | str) -> str:
    return f"refresh:jti:{session_id}"


class AuthService:
    def __init__(self, session: AsyncSession, redis: Redis) -> None:
        self._db = session
        self._redis = redis
        self._users = UserRepository(session)
        self._sessions = RefreshSessionRepository(session)

    # ── Registration / login ─────────────────────────────────────

    async def register(self, email: str, password: str) -> User:
        if await self._users.get_by_email(email) is not None:
            raise ConflictError("Email already registered")
        user = await self._users.create(email, security.hash_password(password))
        await self._db.commit()
        logger.info("user_registered", user_id=str(user.id))
        return user

    # Per-ACCOUNT brute-force lockout. A per-IP rate limit alone is not enough when
    # a whole office shares one NAT egress IP — an insider could spray passwords
    # across accounts while staying inside the IP budget.
    _LOCKOUT_MAX_FAILURES = 5
    _LOCKOUT_WINDOW_SECONDS = 900  # failures counted, and lock held, for 15 min

    def _lockout_key(self, identifier: str) -> str:
        return f"login:fail:{identifier.strip().lower()}"

    async def _check_lockout(self, identifier: str) -> None:
        raw = await self._redis.get(self._lockout_key(identifier))
        if raw is not None and int(raw) >= self._LOCKOUT_MAX_FAILURES:
            logger.warning("login_account_locked", identifier=identifier)
            raise UnauthorizedError("Too many failed attempts — try again later")

    async def _record_failure(self, identifier: str) -> None:
        key = self._lockout_key(identifier)
        count = await self._redis.incr(key)
        if count == 1:
            await self._redis.expire(key, self._LOCKOUT_WINDOW_SECONDS)

    async def authenticate(self, identifier: str, password: str) -> User:
        """identifier = email or directory username. Local password wins when the
        user holds one (bootstrap admins); everyone else goes to the directory."""
        await self._check_lockout(identifier)

        user = await self._users.get_by_email(identifier)
        if user is not None and user.password_hash is not None:
            if not security.verify_password(password, user.password_hash) or not user.is_active:
                await self._record_failure(identifier)
                raise UnauthorizedError("Invalid credentials")
            await self._redis.delete(self._lockout_key(identifier))
            return user

        identity = await get_directory_backend().verify(identifier, password)
        if identity is None:
            # Constant-shape: hash check even on rejection (timing parity)
            security.verify_password(password, security.hash_password("timing-parity"))
            await self._record_failure(identifier)
            raise UnauthorizedError("Invalid credentials")
        user = await self._provision_directory_user(identity)
        if not user.is_active:
            await self._record_failure(identifier)
            raise UnauthorizedError("Invalid credentials")
        await self._redis.delete(self._lockout_key(identifier))
        return user

    async def _provision_directory_user(self, identity: DirectoryIdentity) -> User:
        """JIT create/refresh the local row for a directory-verified identity."""
        user = await self._users.get_by_email(identity.email)
        if user is None:
            user = await self._users.create_directory_user(
                email=identity.email,
                full_name=identity.full_name,
                employee_id=identity.employee_id,
            )
            logger.info("user_provisioned_from_directory", user_id=str(user.id))
        else:
            user.full_name = identity.full_name[:200]
            if identity.employee_id:
                user.employee_id = identity.employee_id
        await self._db.commit()
        return user

    async def issue_pair(
        self, user: User, user_agent: str = "", ip_address: str = ""
    ) -> tuple[str, str]:
        """Create a session row + Redis jti pointer. Returns (access, refresh)."""
        settings = get_settings()
        expires_at = datetime.now(UTC) + timedelta(seconds=settings.refresh_token_ttl_seconds)
        session_id = uuid.uuid4()
        refresh, refresh_jti = security.mint_token("refresh", user.id, session_id, user.tenant_id)
        row = RefreshSession(
            id=session_id,
            user_id=user.id,
            current_jti=refresh_jti,
            expires_at=expires_at,
            user_agent=user_agent[:512],
            ip_address=ip_address[:64],
        )
        self._db.add(row)
        await self._db.commit()
        await self._redis.set(
            _jti_key(session_id), refresh_jti, ex=settings.refresh_token_ttl_seconds
        )
        access, _ = security.mint_token("access", user.id, session_id, user.tenant_id)
        return access, refresh

    # ── Rotation with reuse detection ────────────────────────────

    async def rotate(self, refresh_token: str) -> tuple[str, str]:
        claims = security.decode_token(refresh_token, "refresh")
        session_id = uuid.UUID(claims["sid"])
        row = await self._sessions.get_active(session_id)
        if row is None:
            raise UnauthorizedError("Session revoked or expired")

        # decode_responses=True ⇒ str, but redis-py types don't narrow
        current_jti = cast(str | None, await self._redis.get(_jti_key(session_id)))
        if current_jti is None:
            # Redis lost the pointer (restart/eviction) — fall back to the DB mirror
            current_jti = row.current_jti

        if claims["jti"] != current_jti:
            # REUSE DETECTED: an old refresh token was presented. Kill the session.
            await self._sessions.soft_delete(session_id)
            await self._db.commit()
            await self._redis.delete(_jti_key(session_id))
            logger.warning("refresh_reuse_detected", session_id=str(session_id))
            raise UnauthorizedError("Token reuse detected — session revoked")

        settings = get_settings()
        tenant_id = uuid.UUID(claims["tid"]) if claims["tid"] is not None else None
        user_id = uuid.UUID(claims["sub"])
        new_refresh, new_jti = security.mint_token("refresh", user_id, session_id, tenant_id)
        await self._sessions.rotate(session_id, new_jti)
        await self._db.commit()
        await self._redis.set(_jti_key(session_id), new_jti, ex=settings.refresh_token_ttl_seconds)
        access, _ = security.mint_token("access", user_id, session_id, tenant_id)
        return access, new_refresh

    # ── Logout / revocation ──────────────────────────────────────

    async def revoke_session_by_token(self, refresh_token: str) -> None:
        claims = security.decode_token(refresh_token, "refresh")
        session_id = uuid.UUID(claims["sid"])
        await self._sessions.soft_delete(session_id)
        await self._db.commit()
        await self._redis.delete(_jti_key(session_id))

    async def revoke_session(self, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
        row = await self._sessions.get_active(session_id)
        if row is None or row.user_id != user_id:
            raise NotFoundError("Session not found")
        await self._sessions.soft_delete(session_id)
        await self._db.commit()
        await self._redis.delete(_jti_key(session_id))

    # ── Sessions list (cursor pagination reference) ──────────────

    async def list_sessions(
        self, user_id: uuid.UUID, current_session_id: uuid.UUID, cursor: str | None, limit: int
    ) -> tuple[list[SessionRead], str | None]:
        rows = await self._sessions.list_active_page(user_id, cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        items = [
            SessionRead.model_validate(row).model_copy(
                update={"is_current": row.id == current_session_id}
            )
            for row in page
        ]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return items, next_cursor

    # ── Password reset ───────────────────────────────────────────

    async def start_password_reset(self, email: str) -> str | None:
        """Returns the signed token if the user exists — caller enqueues the email.
        Endpoint ALWAYS answers 200 (anti-enumeration)."""
        user = await self._users.get_by_email(email)
        if user is None or not user.is_active:
            return None
        return security.mint_password_reset_token(user.id)

    async def finish_password_reset(self, token: str, new_password: str) -> None:
        user_id = security.verify_password_reset_token(token)
        user = await self._users.get_by_id(user_id)
        if user is None:
            raise UnauthorizedError("Invalid reset token")
        user.password_hash = security.hash_password(new_password)
        revoked = await self._sessions.soft_delete_all_for_user(user_id)
        await self._db.commit()
        for sid in revoked:
            await self._redis.delete(_jti_key(sid))
        logger.info("password_reset_completed", user_id=str(user_id), sessions_revoked=len(revoked))
