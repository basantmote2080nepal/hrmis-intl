import contextlib

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from app.dependencies import DbSession, RedisDep

router = APIRouter(tags=["health"])


class HealthStatus(BaseModel):
    status: str
    database: bool
    redis: bool


@router.get("/healthz", response_model=HealthStatus)
async def healthz(db: DbSession, redis: RedisDep) -> HealthStatus:
    # Health endpoint reports, never raises — suppress everything.
    db_ok = redis_ok = False
    with contextlib.suppress(Exception):
        await db.execute(text("SELECT 1"))
        db_ok = True
    with contextlib.suppress(Exception):
        redis_ok = bool(await redis.ping())
    return HealthStatus(
        status="ok" if db_ok and redis_ok else "degraded", database=db_ok, redis=redis_ok
    )
