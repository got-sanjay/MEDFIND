from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.controllers.admin_controller import router as admin_router
from app.controllers.auth_controller import router as auth_router
from app.controllers.dispense_controller import router as dispense_router
from app.controllers.medicine_controller import router as medicine_router
from app.controllers.order_controller import router as order_router
from app.controllers.patient_controller import router as patient_router
from app.controllers.pharmacy_controller import router as pharmacy_router
from app.controllers.prescription_controller import router as prescription_router
from app.controllers.substitute_controller import router as substitute_router
from app.core.config import settings
from app.database import engine, get_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    yield
    # Graceful shutdown: dispose of Oracle connection pool
    engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.1.0",
    description=(
        "Enterprise REST API for Smart Medical Prescription Verification, "
        "Proximity-Based Nearby Pharmacy Locator, Generic Substitution Recommender, "
        "Anti-Tamper One-Time Dispensation, and DDI Safety Checker powered by Oracle SQL*Plus."
    ),
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# CORS Middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Resource-Oriented Controllers under /api/v1/
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(admin_router, prefix=settings.API_V1_STR)
app.include_router(medicine_router, prefix=settings.API_V1_STR)
app.include_router(substitute_router, prefix=settings.API_V1_STR)
app.include_router(prescription_router, prefix=settings.API_V1_STR)
app.include_router(dispense_router, prefix=settings.API_V1_STR)
app.include_router(pharmacy_router, prefix=settings.API_V1_STR)
app.include_router(order_router, prefix=settings.API_V1_STR)
app.include_router(patient_router, prefix=settings.API_V1_STR)
uploads_dir = Path(__file__).resolve().parent.parent / "uploads" / "prescriptions"
uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static/prescriptions", StaticFiles(directory=uploads_dir), name="prescriptions")


@app.get("/health", tags=["Health"], summary="Health check endpoint with live database connectivity test")
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        dialect = db.bind.dialect.name if db.bind is not None else ""
        db.execute(text("SELECT 1" if dialect == "sqlite" else "SELECT 1 FROM DUAL"))
        db_status = "healthy"
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connectivity check failed: {str(exc)}",
        )

    return {
        "status": "ok",
        "database": db_status,
        "project": settings.PROJECT_NAME,
    }
