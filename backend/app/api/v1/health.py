from datetime import datetime

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["Health"])


@router.get("/health")
def get_v1_health():
    """V1 API health check endpoint."""
    return {
        "status": "healthy",
        "service": "syntera-backend",
        "api_version": "v1",
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "timestamp": datetime.utcnow().isoformat(),
    }
