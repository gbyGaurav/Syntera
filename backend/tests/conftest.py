import shutil
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.storage.versioning import VersioningService


@pytest.fixture(scope="session")
def test_client():
    """Provides a TestClient fixture for FastAPI endpoints."""
    with TestClient(app) as client:
        yield client


@pytest.fixture
def temp_storage():
    """Provides a temporary storage directory fixture for versioning and storage tests."""
    temp_dir = Path(tempfile.mkdtemp(prefix="syntera_test_storage_"))
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def custom_versioning_service(temp_storage):
    """Provides a VersioningService instance backed by temp directory."""
    return VersioningService(base_path=temp_storage)


@pytest.fixture
def db_session():
    """Provides a database session for test execution."""
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

