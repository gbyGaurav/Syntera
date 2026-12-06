from io import BytesIO

import pytest
from fastapi import HTTPException, UploadFile

from app.db.session import SessionLocal
from app.services.ingestion_service import IngestionService


@pytest.mark.asyncio
async def test_ingest_valid_csv():
    """Test successful ingestion of a valid CSV file creating immutable v0."""
    service = IngestionService()
    csv_bytes = b"id,name,value\n1,alpha,10.5\n2,beta,20.0\n3,gamma,30.5\n"
    upload_file = UploadFile(filename="test_dataset.csv", file=BytesIO(csv_bytes))

    db = SessionLocal()
    try:
        dataset_db, version_db, response = await service.ingest_dataset(upload_file, db)

        assert dataset_db.id.startswith("ds_")
        assert dataset_db.original_name == "test_dataset.csv"
        assert dataset_db.file_type == "csv"
        assert dataset_db.status == "INGESTED"

        assert version_db.version_tag == "v0"
        assert version_db.row_count == 3
        assert version_db.column_count == 3
        assert len(version_db.sha256_hash) == 64

        assert response.dataset_id == dataset_db.id
        assert response.version_id == "v0"
        assert response.rows == 3
        assert response.columns == 3
    finally:
        db.close()


@pytest.mark.asyncio
async def test_ingest_empty_file():
    """Test ingestion rejection for an empty (0 byte) file."""
    service = IngestionService()
    upload_file = UploadFile(filename="empty.csv", file=BytesIO(b""))

    db = SessionLocal()
    try:
        with pytest.raises(HTTPException) as exc_info:
            await service.ingest_dataset(upload_file, db)
        assert exc_info.value.status_code == 400
        assert "empty" in exc_info.value.detail.lower()
    finally:
        db.close()


@pytest.mark.asyncio
async def test_ingest_unsupported_file_type():
    """Test ingestion rejection for unsupported file extension (e.g. .exe, .json)."""
    service = IngestionService()
    upload_file = UploadFile(filename="script.exe", file=BytesIO(b"binary_executable_code"))

    db = SessionLocal()
    try:
        with pytest.raises(HTTPException) as exc_info:
            await service.ingest_dataset(upload_file, db)
        assert exc_info.value.status_code == 400
        assert "unsupported file format" in exc_info.value.detail.lower()
    finally:
        db.close()


@pytest.mark.asyncio
async def test_ingest_malformed_csv():
    """Test rejection for malformed CSV with inconsistent column counts."""
    service = IngestionService()
    # Inconsistent number of columns: line 3 has 3 columns while headers define 2
    bad_csv = b"col1,col2\nval1,val2\nval3,val4,extra_val\n"
    upload_file = UploadFile(filename="malformed.csv", file=BytesIO(bad_csv))

    db = SessionLocal()
    try:
        with pytest.raises(HTTPException) as exc_info:
            await service.ingest_dataset(upload_file, db)
        assert exc_info.value.status_code == 400
    finally:
        db.close()


@pytest.mark.asyncio
async def test_ingest_file_too_large(monkeypatch):
    """Test rejection when file size exceeds configured MAX_UPLOAD_SIZE_MB."""
    service = IngestionService()
    # Force max size to 10 bytes for testing
    service.max_size_bytes = 10
    upload_file = UploadFile(filename="big.csv", file=BytesIO(b"12345678901234567890"))

    db = SessionLocal()
    try:
        with pytest.raises(HTTPException) as exc_info:
            await service.ingest_dataset(upload_file, db)
        assert exc_info.value.status_code == 413
    finally:
        db.close()
