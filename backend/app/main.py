from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.db.session import Base, engine

logger = get_logger("syntera.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle management."""
    # 1. Setup structured logging
    setup_logging(settings.LOG_LEVEL)
    logger.info(
        f"Starting {settings.APP_TITLE} v{settings.VERSION} [{settings.ENVIRONMENT}]",
        extra={"operation": "startup", "status": "INITIALIZING"},
    )

    # 2. Ensure database schema is initialized
    Base.metadata.create_all(bind=engine)
    logger.info("Database connection and tables verified.")

    # 3. Ensure storage directories exist
    _ = settings.datasets_dir
    _ = settings.versions_dir
    _ = settings.reports_dir
    logger.info(f"Storage path initialized at: {settings.STORAGE_PATH}")

    yield

    logger.info("Shutting down SYNTERA Backend cleanly.")


app = FastAPI(
    title=settings.APP_TITLE,
    version=settings.VERSION,
    description="Autonomous Multi-Agent Data Quality Intelligence Framework Backend Gateway",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def root_health():
    """Root level health check endpoint."""
    return {
        "status": "healthy",
        "service": "syntera-backend",
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "timestamp": datetime.utcnow().isoformat(),
    }


# Include API v1 routes
app.include_router(api_v1_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
