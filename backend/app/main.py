import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.api.health import router as health_router
from app.core.config import get_settings
from app.core.errors import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.observability import SecurityAndRequestIdMiddleware
from app.domains.admin.router import router as admin_router
from app.domains.analytics.router import router as analytics_router
from app.domains.auth.router import router as auth_router
from app.domains.crop_id.router import router as crop_id_router
from app.domains.logistics.router import router as logistics_router
from app.domains.notifications.router import router as notifications_router
from app.domains.orders.router import router as orders_router
from app.domains.payments.router import router as payments_router
from app.domains.pricing.router import router as pricing_router
from app.domains.products.router import router as products_router
from app.domains.users.router import router as users_router

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=__version__,
    summary="Kisan Link API.",
    description=(
        "Kisan Link API exposing service health, authentication/RBAC, user profiles/addresses, "
        "produce catalog & moderation (Phase 2), price intelligence (Phase 3), crop "
        "identification foundation (Phase 4), and cart/orders/simulated payments (Phase 5). "
        "Logistics and shared delivery are not implemented yet. Error responses use the envelope "
        "in docs/api-conventions.md. The health route returns its own status document on both "
        "200 and 503."
    ),
    openapi_tags=[
        {"name": "health", "description": "Process and database reachability. No authentication."},
        {"name": "auth", "description": "Registration, login, refresh, logout, and identity."},
        {"name": "users", "description": "Profiles, geo-ready addresses, and audited overrides."},
        {"name": "products", "description": "Produce taxonomy, farmer listings, and moderation."},
        {
            "name": "pricing",
            "description": "Provenance-backed market price sources, ingestion, and read views.",
        },
        {
            "name": "crop-id",
            "description": "Access-controlled crop image upload and pluggable inference fallback.",
        },
        {
            "name": "orders",
            "description": "Consumer cart, transactional idempotent checkout, and order lifecycle.",
        },
        {
            "name": "payments",
            "description": (
                "Clearly labelled simulated payment intents and receipts (no real funds)."
            ),
        },
        {
            "name": "logistics",
            "description": (
                "Service areas, transparent shared-delivery feasibility, batches, and tracking."
            ),
        },
        {
            "name": "notifications",
            "description": "In-app notifications inbox, preferences, and disabled external stubs.",
        },
        {
            "name": "admin",
            "description": "Admin-only user directory and immutable audit log search.",
        },
        {
            "name": "analytics",
            "description": "Privacy-aware aggregate operational metrics (zero PII).",
        },
    ],
)

app.add_middleware(SecurityAndRequestIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(products_router, prefix="/api/v1")
app.include_router(pricing_router, prefix="/api/v1")
app.include_router(crop_id_router, prefix="/api/v1")
app.include_router(orders_router, prefix="/api/v1")
app.include_router(payments_router, prefix="/api/v1")
app.include_router(logistics_router, prefix="/api/v1")
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
