"""App factory. KEYSTONE for contracts: generate_unique_id_function turns route
function names into OpenAPI operation ids → orval hook names (auth_login → useAuthLogin).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import sentry_sdk
from fastapi import FastAPI
from fastapi.routing import APIRoute
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app import db, redis
from app.config import get_settings
from app.errors import install_error_handlers
from app.logging import configure_logging, get_logger
from app.middleware import install_middleware
from app.rate_limit import limiter
from app.routers import (
    admin_data_sources,
    ai,
    auth,
    companies,
    documents,
    employee_documents,
    employees,
    health,
    leave,
    legal_entities,
    notifications,
    users,
)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    settings = get_settings()
    if settings.sentry_dsn:
        sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.environment)
    db.init_db()
    redis.init_redis()
    if settings.environment != "test":
        # Tests manage their own bucket (conftest); dev/prod self-provision.
        from app.storage import get_storage_backend

        await get_storage_backend().ensure_bucket()
    logger.info("startup_complete", environment=settings.environment)
    yield
    await redis.dispose_redis()
    await db.dispose_db()


def _operation_id(route: APIRoute) -> str:
    return route.name


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        lifespan=lifespan,
        generate_unique_id_function=_operation_id,
        separate_input_output_schemas=False,
    )

    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)

    install_middleware(app)
    install_error_handlers(app)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request: object, exc: RateLimitExceeded) -> object:
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})

    app.include_router(health.router)
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(users.router, prefix="/api/v1")
    app.include_router(documents.router, prefix="/api/v1")
    app.include_router(companies.router, prefix="/api/v1")
    app.include_router(legal_entities.router, prefix="/api/v1")
    app.include_router(employees.router, prefix="/api/v1")
    app.include_router(employee_documents.router, prefix="/api/v1")
    app.include_router(leave.router, prefix="/api/v1")
    app.include_router(notifications.router, prefix="/api/v1")
    app.include_router(ai.router, prefix="/api/v1")
    app.include_router(admin_data_sources.router, prefix="/api/v1")
    return app


app = create_app()
