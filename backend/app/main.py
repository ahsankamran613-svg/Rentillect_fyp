"""
Rentillect — FastAPI Application Entrypoint (Phase 0 / Core Infrastructure)

Lightweight API server designed to stay well under Render's 512MB RAM limit
(zero PyTorch, zero EasyOCR). Mounts versioned `/api/v1` routers and strict
CORS middleware for the Next.js 15 frontend.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app.config import get_settings
from app.dependencies import SuspendedAccountError
from app.routers import (
    admin,
    applications,
    chat,
    compliance,
    disputes,
    health,
    lease_ai,
    leases,
    maintenance,
    payments,
    profiles,
    properties,
    verifications,
)


def create_app() -> FastAPI:
    """Construct and configure the Rentillect FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title="Rentillect API",
        description="Pakistani AI-Powered Rental Lifecycle & Legal Compliance Platform",
        version="0.1.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(SuspendedAccountError)
    async def suspended_account_handler(
        _request: Request,
        exc: SuspendedAccountError,
    ) -> JSONResponse:
        """Return structured 403 payload when a suspended user hits any protected route."""
        return JSONResponse(
            status_code=403,
            content={"detail": "Account suspended", "reason": exc.reason},
        )

    @application.get("/", include_in_schema=False)
    async def root_redirect() -> RedirectResponse:
        """Redirect bare API root requests to interactive OpenAPI docs."""
        return RedirectResponse(url="/docs")

    application.include_router(health.router, prefix="/api/v1")
    application.include_router(profiles.router, prefix="/api/v1")
    application.include_router(properties.locations_router, prefix="/api/v1")
    application.include_router(properties.router, prefix="/api/v1")
    application.include_router(applications.router, prefix="/api/v1")
    application.include_router(applications.landlord_router, prefix="/api/v1")
    application.include_router(verifications.applications_verif_router, prefix="/api/v1")
    application.include_router(verifications.router, prefix="/api/v1")
    application.include_router(leases.router, prefix="/api/v1")
    application.include_router(lease_ai.router, prefix="/api/v1")
    application.include_router(compliance.router, prefix="/api/v1")
    application.include_router(payments.router, prefix="/api/v1")
    application.include_router(maintenance.router, prefix="/api/v1")
    application.include_router(chat.router, prefix="/api/v1")
    application.include_router(disputes.router, prefix="/api/v1")
    application.include_router(admin.router, prefix="/api/v1")
    return application


app = create_app()
