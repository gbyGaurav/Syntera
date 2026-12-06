from datetime import datetime

from pydantic import BaseModel


class DatasetUploadResponse(BaseModel):
    """Structured response returned after dataset ingestion."""
    dataset_id: str
    version_id: str = "v0"
    filename: str
    file_type: str
    rows: int
    columns: int
    sha256: str
    status: str
    message: str = "Dataset successfully uploaded and ingested into immutable v0 snapshot."


class DatasetSummaryResponse(BaseModel):
    """Summary of an ingested dataset."""
    dataset_id: str
    original_name: str
    file_type: str
    size_bytes: int
    sha256_hash: str
    current_version: str
    row_count: int
    column_count: int
    status: str
    created_at: datetime
    has_profile: bool = False
    has_quality_report: bool = False
