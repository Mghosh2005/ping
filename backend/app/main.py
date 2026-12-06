from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import settings
from app.core.logging import logger
from app.core.rate_limit import limiter
from app.db.base import Base
from app.db.session import SessionLocal, engine
import app.models  # noqa: F401
from app.modules.admin.router import router as admin_router
from app.modules.analytics.router import router as analytics_router
from app.modules.auth.router import router as auth_router
from app.modules.calendar.router import router as calendar_router
from app.modules.discovery.router import router as discovery_router
from app.modules.email.router import router as integrations_router
from app.modules.followups.router import router as followups_router
from app.modules.matches.router import router as matches_router
from app.modules.matching.router import router as matching_router
from app.modules.outreach.router import router as outreach_router
from app.modules.pipeline.router import router as pipeline_router
from app.modules.professionals.router import router as professionals_router
from app.modules.professionals.seed import ensure_demo_directory_seeded
from app.modules.profiles.router import router as profiles_router
from app.modules.resumes.router import router as resumes_router
from app.modules.swipes.router import router as swipes_router
from app.modules.users.router import router as users_router

if settings.SENTRY_DSN:
    import sentry_sdk
    sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=0.1)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    warnings = settings.validate_startup()
    for w in warnings:
        logger.warning(w)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        created = ensure_demo_directory_seeded(db, count=120)
        if created:
            logger.info(f"Seeded {created} clearly-labeled synthetic demo professionals")
    finally:
        db.close()
    yield


app = FastAPI(
    title="PING API",
    description="AI-powered professional networking, explainable matching, and outreach SaaS platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def custom_rate_limit_handler(_request: Request, _exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": {"code": "rate_limited", "message": "Too many requests. Please slow down and try again."}},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_dialect": "postgresql" if settings.is_postgres else "sqlite",
    }


api_prefix = settings.API_V1_PREFIX
for router in (
    auth_router,
    users_router,
    profiles_router,
    resumes_router,
    professionals_router,
    discovery_router,
    matching_router,
    swipes_router,
    matches_router,
    outreach_router,
    integrations_router,
    pipeline_router,
    followups_router,
    calendar_router,
    analytics_router,
    admin_router,
):
    app.include_router(router, prefix=api_prefix)
