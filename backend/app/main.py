"""Punto de entrada de la aplicación FastAPI (API REST + frontend estático)."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.errors import field_name, translate
from backend.app.api.routes import ai, analytics, catalog, operations
from backend.app.core.config import get_settings
from backend.app.core.database import init_db
from backend.app.core.exceptions import DomainError
from backend.app.core.logging import configure_logging

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan,
                  description="ERP inteligente para una cadena de supermercados ficticia.")

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError):
        errors = [{"campo": field_name(e["loc"]), "mensaje": translate(e)} for e in exc.errors()]
        message = "; ".join(f"{e['campo']}: {e['mensaje']}" if e["campo"] else e["mensaje"] for e in errors)
        return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            content={"detail": f"Datos inválidos — {message}", "errors": errors})

    @app.exception_handler(Exception)
    async def unexpected_error_handler(_request: Request, exc: Exception):
        logger.exception("Error no controlado: %s", exc)
        return JSONResponse(status_code=500, content={"detail": "Ocurrió un error inesperado. Intente de nuevo."})

    for router in (catalog.router, operations.router, analytics.router, ai.router):
        app.include_router(router, prefix="/api")

    @app.get("/api/health", tags=["Sistema"])
    def health():
        return {"status": "ok"}

    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(FRONTEND_DIR / "index.html")

    return app


app = create_app()
