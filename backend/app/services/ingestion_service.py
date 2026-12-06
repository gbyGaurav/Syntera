import hashlib
import uuid
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models.db_models import DatasetModel, DatasetVersionModel
from app.schemas.enums import LineageEventType
from app.schemas.ingestion import DatasetUploadResponse
from app.services.lineage_service import lineage_service
from app.storage.versioning import versioning_service

logger = get_logger("syntera.services.ingestion")

SUPPORTED_EXTENSIONS = {".csv", ".parquet"}


class IngestionService:
    """Handles secure file validation, storage, parsing, v0 creation, and database persistence."""

    def __init__(self) -> None:
        self.max_size_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def calculate_bytes_sha256(self, content: bytes) -> str:
        """Calculates cryptographic SHA-256 of raw uploaded bytes."""
        sha256 = hashlib.sha256()
        sha256.update(content)
        return sha256.hexdigest()

    async def ingest_dataset(
        self,
        file: UploadFile,
        db_session: Session,
    ) -> tuple[DatasetModel, DatasetVersionModel, DatasetUploadResponse]:
        """Validates, stores, parses, versions, and persists an uploaded dataset."""
        original_name = file.filename or "uploaded_dataset.csv"
        file_path_obj = Path(original_name)
        extension = file_path_obj.suffix.lower()

        # 1. Validate file extension
        if extension not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{extension}'. SYNTERA accepts CSV (.csv) or Parquet (.parquet) files.",
            )

        # 2. Read file content safely with size check
        content = await file.read()
        size_bytes = len(content)

        if size_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty (0 bytes).",
            )

        if size_bytes > self.max_size_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=(
                    f"File size ({size_bytes / (1024 * 1024):.2f}MB) exceeds "
                    f"configured limit of {settings.MAX_UPLOAD_SIZE_MB}MB."
                ),
            )

        # 3. Calculate SHA-256 of raw file
        sha256_hash = self.calculate_bytes_sha256(content)

        # 4. Generate unique dataset ID
        dataset_id = f"ds_{uuid.uuid4().hex[:12]}"

        # 5. Store original raw file in storage/datasets/{dataset_id}/
        dataset_storage_dir = settings.datasets_dir / dataset_id
        dataset_storage_dir.mkdir(parents=True, exist_ok=True)
        raw_target_path = dataset_storage_dir / original_name

        try:
            with open(raw_target_path, "wb") as f:
                f.write(content)
        except Exception as e:
            logger.error(f"Failed to persist raw upload to disk: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to store raw dataset file.",
            ) from e

        # 6. Parse dataset into Pandas DataFrame safely
        try:
            if extension == ".csv":
                try:
                    df = pd.read_csv(BytesIO(content), encoding="utf-8")
                except UnicodeDecodeError:
                    # Fallback to latin-1 if utf-8 fails
                    df = pd.read_csv(BytesIO(content), encoding="latin-1")
            elif extension == ".parquet":
                df = pd.read_parquet(BytesIO(content), engine="pyarrow")
            else:
                raise ValueError("Unsupported format")
        except pd.errors.EmptyDataError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Dataset contains no data (EmptyDataError).",
            ) from e
        except pd.errors.ParserError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Malformed CSV file structure: {str(e)[:100]}",
            ) from e
        except Exception as e:
            logger.error(f"Error reading dataset: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unable to parse dataset. Please ensure file has valid headers and formatting.",
            ) from e

        # 7. Check non-empty rows and columns
        if df.empty or len(df.columns) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Dataset has zero rows or zero columns.",
            )

        row_count = int(len(df))
        column_count = int(len(df.columns))

        # 8. Create immutable version v0 via VersioningService
        try:
            v0_record = versioning_service.save_version(
                dataset_id=dataset_id,
                version_tag="v0",
                df=df,
                parent_version_id=None,
                is_final=False,
                metadata={
                    "original_name": original_name,
                    "file_type": extension.lstrip("."),
                    "source_sha256": sha256_hash,
                },
            )
        except Exception as e:
            logger.error(f"Failed to create v0 parquet version: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to generate immutable v0 version snapshot.",
            ) from e

        # 9. Persist database records
        now = datetime.utcnow()
        dataset_db = DatasetModel(
            id=dataset_id,
            original_name=original_name,
            file_type=extension.lstrip("."),
            size_bytes=size_bytes,
            sha256_hash=sha256_hash,
            storage_path=str(raw_target_path.resolve()),
            status="INGESTED",
            created_at=now,
            updated_at=now,
        )

        version_db = DatasetVersionModel(
            id=v0_record.version_id,
            dataset_id=dataset_id,
            version_tag="v0",
            parent_version_id=None,
            parquet_path=v0_record.file_path,
            sha256_hash=v0_record.sha256_hash,
            row_count=row_count,
            column_count=column_count,
            is_final=False,
            created_at=now,
            metadata_json=v0_record.metadata,
        )

        db_session.add(dataset_db)
        db_session.add(version_db)
        db_session.commit()

        # 10. Record Lineage Event (DATASET_CREATED)
        lineage_service.record_event(
            dataset_id=dataset_id,
            event_type=LineageEventType.DATASET_CREATED,
            agent_name="IngestionService",
            operation="INGEST",
            source_version_id=None,
            resulting_version_id=v0_record.version_id,
            parameters={
                "original_filename": original_name,
                "file_type": extension.lstrip("."),
                "rows": row_count,
                "columns": column_count,
                "sha256": sha256_hash,
            },
            db_session=db_session,
        )

        logger.info(
            f"Successfully ingested dataset '{original_name}' as {dataset_id} (v0)",
            extra={
                "dataset_id": dataset_id,
                "version_id": v0_record.version_id,
                "operation": "ingest_dataset",
                "status": "SUCCESS",
            },
        )

        response = DatasetUploadResponse(
            dataset_id=dataset_id,
            version_id="v0",
            filename=original_name,
            file_type=extension.lstrip("."),
            rows=row_count,
            columns=column_count,
            sha256=sha256_hash,
            status="INGESTED",
            message="Dataset successfully uploaded and ingested into immutable v0 snapshot.",
        )

        return dataset_db, version_db, response


ingestion_service = IngestionService()
