
import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")   # suppress TF C++ logs
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")  # suppress oneDNN warnings

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import db.models  # noqa: F401 (registers database tables)

# Existing API routers
from api.air_quality import router as air_quality_router
from api.dashboard import router as dashboard_router
from api.environment import router as environmental_router
from api.health import router as health_router
from api.location import router as location_router
from api.users import router as users_router

# New AQI forecasting router
from api.forecast import router as forecast_router

# Spatial interpolation router
from api.interpolation import router as interpolation_router

# Route pollution estimation router
from api.route import router as route_router

# Admin retraining and registry router
from api.admin import router as admin_router

# Personalised advisory router
from api.advisory import router as advisory_router

# AQI alerts router
from api.alerts import router as alerts_router

# AQI trends router
from api.trends import router as trends_router

# Database and application configuration
from core.config import settings
from db.postgres import Base, engine

logger = logging.getLogger(__name__)


# Application lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        Base.metadata.create_all(bind=engine)
    except Exception as exc:
        # PostgreSQL may be temporarily unavailable (or containers may still be starting).
        # Keep the API live so health checks and providers that do not need PostgreSQL work.
        logger.warning("PostgreSQL startup unavailable: %s", exc)
    yield


# Create FastAPI application
app = FastAPI(
    title="AirSense API",
    version="0.5.0",
    lifespan=lifespan,
)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Existing API endpoints
app.include_router(health_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(location_router, prefix="/api")
app.include_router(air_quality_router, prefix="/api")
app.include_router(dashboard_router, prefix="/api")
app.include_router(environmental_router, prefix="/api")

# New forecasting API endpoint
app.include_router(forecast_router, prefix="/api")

# Spatial interpolation endpoints
app.include_router(interpolation_router, prefix="/api")

# Route pollution estimation endpoints
app.include_router(route_router, prefix="/api")

# Admin retraining and registry endpoints
app.include_router(admin_router, prefix="/api")

# Personalised advisory endpoints
app.include_router(advisory_router, prefix="/api")

# AQI alerts endpoints
app.include_router(alerts_router, prefix="/api")

# AQI trends endpoints
app.include_router(trends_router, prefix="/api")


# Root endpoint
@app.get("/")
def root():
    return {
        "message": "AirSense API is running",
        "version": "0.5.0",
    }
