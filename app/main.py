"""FastAPI application for Clinical Data Normalization Engine."""

from __future__ import annotations
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from app.api.routes import router
from app.database import init_db
from app.exceptions import NormEngineError


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    logger.info("Initializing Clinical Normalization Engine...")
    init_db()
    logger.info("Database initialized. Engine ready.")
    yield
    logger.info("Shutting down engine.")


app = FastAPI(
    title="Clinical & Administrative Data Normalization Engine",
    description=(
        "AI-powered engine that ingests medical documents (discharge summaries, lab reports, "
        "bills, claims), extracts clinical and financial data using NLP, maps to FHIR R4 resources, "
        "and performs revenue reconciliation to detect billing discrepancies.\n\n"
        "**Modules:** Data Ingestion | AI Extraction | FHIR R4 Mapping | Revenue Reconciliation"
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
    contact={"name": "Team Jilo", "url": "https://github.com/your-username/clinical-normalization-engine"},
    license_info={"name": "MIT License"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_timing_header(request: Request, call_next):
    """Add processing time header to all responses."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{elapsed:.4f}"
    return response


@app.exception_handler(NormEngineError)
async def norm_engine_error_handler(request: Request, exc: NormEngineError):
    """Handle custom application exceptions."""
    logger.error(f"[{exc.code}] {exc.message}", extra=exc.details)
    status_map = {
        "DOC_NOT_FOUND": 404,
        "PARSE_ERROR": 422,
        "EXTRACTION_ERROR": 500,
        "FHIR_ERROR": 500,
        "FILE_TOO_LARGE": 413,
        "UNSUPPORTED_TYPE": 415,
    }
    return JSONResponse(
        status_code=status_map.get(exc.code, 500),
        content={"error": exc.code, "message": exc.message, "details": exc.details},
    )


@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    """Catch-all for unhandled exceptions."""
    logger.exception(f"Unhandled error: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "INTERNAL_ERROR", "message": "An unexpected error occurred"},
    )


app.include_router(router, prefix="/api/v1", tags=["Normalization Engine"])


@app.get("/", tags=["System"])
async def root():
    return {
        "name": "Clinical & Administrative Data Normalization Engine",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "endpoints": {
            "upload": "POST /api/v1/upload",
            "extract": "GET /api/v1/extract/{id}",
            "fhir": "GET /api/v1/fhir/{id}",
            "reconcile": "GET /api/v1/reconcile/{id}",
            "pipeline": "POST /api/v1/pipeline",
            "batch": "POST /api/v1/batch",
            "analytics": "GET /api/v1/analytics",
        },
        "modules": [
            "Data Ingestion (PDF/OCR)",
            "AI Extraction (Clinical + Financial NLP)",
            "FHIR R4 Mapping Engine",
            "Revenue Reconciliation Logic",
        ],
    }


@app.get("/health", tags=["System"])
async def health():
    return {"status": "healthy", "version": "1.0.0"}
