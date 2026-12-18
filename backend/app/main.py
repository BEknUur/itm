import asyncio
from contextlib import asynccontextmanager
import logging

from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncEngine

from app.application.use_cases.expire import ExpireDuePayments
from app.core.auth import revoke_firebase_refresh_tokens, verify_firebase_id_token
from app.core.config import Settings
from app.core.di import build_container
from app.domain.errors import (
    DomainError,
    InvalidPaymentState,
    InvalidQrPayload,
    InvalidQrSignature,
    NotFound,
    QrExpired,
    QrSecretNotConfigured,
    StepUpLocked,
    UntrustedDevice,
)
from app.infrastructure.db.seed import init_db
from app.presentation.api import account, agent, payments, qr

_STATUS = {
    NotFound: 404,
    InvalidPaymentState: 409,
    UntrustedDevice: 403,
    StepUpLocked: 423,
    InvalidQrPayload: 400,
    InvalidQrSignature: 400,
    QrExpired: 410,
    QrSecretNotConfigured: 503,
}

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    container = build_container(settings)

    async def _expire_loop() -> None:
        while True:
            await asyncio.sleep(settings.expire_poll_seconds)
            try:
                async with container() as req:
                    uc = await req.get(ExpireDuePayments)
                    await uc()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Auto-expire background tick failed")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await init_db(await container.get(AsyncEngine))
        expire_task = asyncio.create_task(_expire_loop())
        try:
            yield
        finally:
            expire_task.cancel()
            await asyncio.gather(expire_task, return_exceptions=True)
            await container.close()

    app = FastAPI(title="SafeStep API", lifespan=lifespan)
    app.state.settings = settings
    app.state.firebase_token_verifier = verify_firebase_id_token
    app.state.firebase_token_revoker = revoke_firebase_refresh_tokens
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def never_cache_demo_api(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            # External rewrites must not cache a payment's old state or audit.
            response.headers["Cache-Control"] = "no-store"
            response.headers["CDN-Cache-Control"] = "no-store"
            response.headers["Vercel-CDN-Cache-Control"] = "no-store"
        return response

    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError):
        return JSONResponse({"detail": str(exc)}, status_code=_STATUS.get(type(exc), 400))

    @app.get("/api/health")
    async def health():
        return {"status": "ok"}

    app.include_router(payments.router, prefix="/api")
    app.include_router(agent.router, prefix="/api")
    app.include_router(account.router, prefix="/api")
    app.include_router(qr.router, prefix="/api")
    setup_dishka(container, app)
    return app


app = create_app()
