"""
InsureVisionAI Backend Application Entrypoint.
Initializes FastAPI, configures CORS, registers API routers under /api/v1,
Initializes configured persistence and sets up global error handling.
"""

import logging
import os
from contextlib import asynccontextmanager
from typing import List
from urllib.parse import urlparse

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

from routes.analysis import router as analysis_router
from routes.auth import router as auth_router
from routes.contacts import router as contacts_router
from routes.dashboard import router as dashboard_router
from routes.incidents import router as incidents_router
from routes.insurance import router as insurance_router
from routes.reports import router as reports_router
from routes.services import router as services_router
from routes.chat import router as chat_router
from routes.sos import assistance_router, sos_router
from routes.vision import router as vision_router
from services.csv_storage import csv_storage, storage_backend


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan event handler.
    Initializes the configured persistence backend on startup.
    """
    csv_storage.initialize_storage()
    yield


app = FastAPI(
    title="InsureVisionAI API",
    description=(
        "Intelligent Road-Safety, Accident-Analysis, Insurance-Support, "
        "and Emergency-Assistance Backend Engine."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# ==========================================
# CORS Configuration
# ==========================================

DEFAULT_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
]


def _resolve_allowed_origins(
    app_environment: str,
    env_origins: str,
) -> List[str]:
    environment = app_environment.strip().lower()
    origins = [origin.strip() for origin in env_origins.split(",") if origin.strip()]
    if environment == "production":
        if not origins:
            raise RuntimeError(
                "ALLOWED_ORIGINS must contain the deployed frontend origin in production."
            )
        if "*" in origins:
            raise RuntimeError("Wildcard CORS origins are not allowed in production.")
        for origin in origins:
            parsed_origin = urlparse(origin)
            if (
                parsed_origin.scheme not in {"http", "https"}
                or not parsed_origin.netloc
                or parsed_origin.path not in {"", "/"}
                or parsed_origin.query
                or parsed_origin.fragment
            ):
                raise RuntimeError(
                    "ALLOWED_ORIGINS must contain only frontend origins, without paths."
                )
        return origins
    return origins or DEFAULT_ORIGINS


def _validate_gemini_configuration(
    app_environment: str,
    api_key: str,
) -> None:
    if app_environment.strip().lower() == "production" and (
        not api_key.strip() or api_key.strip().lower().startswith("replace-with-")
    ):
        raise RuntimeError("GEMINI_API_KEY must be configured in production.")


configured_origins = _resolve_allowed_origins(
    os.getenv("APP_ENV", "development"),
    os.getenv("ALLOWED_ORIGINS", ""),
)
_validate_gemini_configuration(
    os.getenv("APP_ENV", "development"),
    os.getenv("GEMINI_API_KEY", ""),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=configured_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# Global Exception Handlers
# ==========================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Ensure uniform error payloads for HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "status_code": exc.status_code
        },
        headers=getattr(exc, "headers", None)
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Ensure clean, understandable error payloads for schema validation errors."""
    errors = exc.errors()
    first_msg = errors[0].get("msg", "Validation error") if errors else "Invalid request data."
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": f"Validation Error: {first_msg}",
            "status_code": 422,
            "errors": errors
        }
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Catch-all error handler preventing raw internal stack trace exposure."""
    logger.exception("Unhandled API exception.")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected internal server error occurred.",
            "status_code": 500
        }
    )


# ==========================================
# Health Check & Root Endpoints
# ==========================================

@app.get("/", tags=["System"])
def root():
    """Root landing endpoint with system navigation links."""
    return {
        "application": "InsureVisionAI API",
        "status": "online",
        "version": "1.0.0",
        "documentation": "/docs",
        "redoc": "/redoc",
        "health_check": "/health",
        "api_v1_prefix": "/api/v1"
    }


@app.get("/health", tags=["System"])
def health_check():
    """
    System Health Check Endpoint.
    Returns status, application identity, storage medium, and version.
    """
    return {
        "status": "ok",
        "application": "InsureVisionAI",
        "storage": "Supabase" if storage_backend == "supabase" else "CSV",
        "version": "1.0.0"
    }


# ==========================================
# Register API Routers under /api/v1
# ==========================================

API_V1_PREFIX = os.getenv("API_V1_PREFIX", "/api/v1")

app.include_router(auth_router, prefix=API_V1_PREFIX)
app.include_router(dashboard_router, prefix=API_V1_PREFIX)
app.include_router(incidents_router, prefix=API_V1_PREFIX)
app.include_router(analysis_router, prefix=API_V1_PREFIX)
app.include_router(insurance_router, prefix=API_V1_PREFIX)
app.include_router(services_router, prefix=API_V1_PREFIX)
app.include_router(chat_router, prefix=API_V1_PREFIX)
app.include_router(sos_router, prefix=API_V1_PREFIX)
app.include_router(assistance_router, prefix=API_V1_PREFIX)
app.include_router(reports_router, prefix=API_V1_PREFIX)
app.include_router(contacts_router, prefix=API_V1_PREFIX)
app.include_router(vision_router, prefix=API_V1_PREFIX)


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host=host, port=port, reload=True)
