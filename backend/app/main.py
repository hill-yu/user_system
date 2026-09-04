from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.app_packages.router import router as app_packages_router
from app.audit.router import router as audit_router
from app.auth.router import router as auth_router
from app.imports.router import router as imports_router
from app.config import get_settings
from app.dimension_reports.router import router as dimension_reports_router
from app.permissions.router import router as permissions_router
from app.reports.router import router as reports_router
from app.resources.router import router as resources_router
from app.sync.router import router as sync_router
from app.users.router import router as users_router


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(title=settings.app_name)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:4174","http://localhost:4174",
            "http://127.0.0.1:4176",
            "http://localhost:4176",
            "http://127.0.0.1:5175",
            "http://localhost:5175",
            "http://127.0.0.1:5174",
            "http://localhost:5174",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    application.include_router(audit_router)
    application.include_router(app_packages_router)
    application.include_router(auth_router)
    application.include_router(imports_router)
    application.include_router(dimension_reports_router)
    application.include_router(permissions_router)
    application.include_router(reports_router)
    application.include_router(resources_router)
    application.include_router(sync_router)
    application.include_router(users_router)

    return application


app = create_app()

