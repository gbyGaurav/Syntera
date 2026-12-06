from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.schemas.enums import ColumnDataType


class ColumnProfile(BaseModel):
    """Granular statistical and structural profile for a single column."""
    name: str
    inferred_type: ColumnDataType
    python_type: str
    total_count: int = Field(default=0, ge=0)
    null_count: int = Field(default=0, ge=0)
    null_percentage: float = Field(default=0.0, ge=0.0, le=100.0)
    missing_count: int = Field(default=0, ge=0)
    missing_percentage: float = Field(default=0.0, ge=0.0, le=100.0)
    unique_count: int = Field(default=0, ge=0)
    cardinality: int = Field(default=0, ge=0)
    cardinality_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    unique_percentage: float = Field(default=0.0, ge=0.0, le=100.0)

    # Boolean flags
    is_constant: bool = False
    is_primary_key_candidate: bool = False
    is_numeric: bool = False
    is_categorical: bool = False
    is_datetime: bool = False
    is_boolean: bool = False

    # Numerical metrics
    mean: float | None = None
    median: float | None = None
    std: float | None = None
    min: float | None = None
    max: float | None = None
    q1: float | None = None
    q25: float | None = None
    q3: float | None = None
    q75: float | None = None
    iqr: float | None = None
    skewness: float | None = None
    kurtosis: float | None = None
    outlier_count_iqr: int | None = None
    outlier_percentage_iqr: float | None = None
    infinite_count: int = 0

    # Categorical metrics
    top_categories: dict[str, int] | None = None
    mode: Any | None = None

    # Text / Date metrics
    sample_values: list[Any] = Field(default_factory=list)

    @model_validator(mode="after")
    def sync_aliases(self) -> "ColumnProfile":
        """Synchronize aliases between null and missing, and quartile naming."""
        if self.missing_count == 0 and self.null_count > 0:
            self.missing_count = self.null_count
        elif self.null_count == 0 and self.missing_count > 0:
            self.null_count = self.missing_count

        if self.missing_percentage == 0.0 and self.null_percentage > 0.0:
            self.missing_percentage = self.null_percentage
        elif self.null_percentage == 0.0 and self.missing_percentage > 0.0:
            self.null_percentage = self.missing_percentage

        if self.cardinality == 0 and self.unique_count > 0:
            self.cardinality = self.unique_count
        elif self.unique_count == 0 and self.cardinality > 0:
            self.unique_count = self.cardinality

        if self.q1 is not None and self.q25 is None:
            self.q25 = self.q1
        elif self.q25 is not None and self.q1 is None:
            self.q1 = self.q25

        if self.q3 is not None and self.q75 is None:
            self.q75 = self.q3
        elif self.q75 is not None and self.q3 is None:
            self.q3 = self.q75

        return self


class DatasetProfile(BaseModel):
    """Complete dataset-level structural and statistical profile."""
    dataset_id: str
    version_id: str = "v0"
    file_name: str
    file_size_bytes: int = Field(ge=0)
    sha256_hash: str
    file_format: str
    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    columns: dict[str, ColumnProfile]
    exact_duplicate_rows: int = Field(default=0, ge=0)
    duplicate_row_count: int = Field(default=0, ge=0)
    duplicate_row_percentage: float = Field(default=0.0, ge=0.0, le=100.0)
    missing_cell_count: int = Field(default=0, ge=0)
    missing_cell_percentage: float = Field(default=0.0, ge=0.0, le=100.0)
    memory_usage_mb: float = Field(ge=0.0)

    # Column type counts
    numeric_column_count: int = 0
    categorical_column_count: int = 0
    datetime_column_count: int = 0
    boolean_column_count: int = 0
    constant_column_count: int = 0

    # Signals
    potential_target_column: str | None = None
    constant_columns: list[str] = Field(default_factory=list)
    high_missing_columns: list[str] = Field(default_factory=list)
    potential_identifiers: list[str] = Field(default_factory=list)
    strong_correlations: list[dict[str, Any]] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    @model_validator(mode="after")
    def sync_duplicate_counts(self) -> "DatasetProfile":
        if self.duplicate_row_count == 0 and self.exact_duplicate_rows > 0:
            self.duplicate_row_count = self.exact_duplicate_rows
        elif self.exact_duplicate_rows == 0 and self.duplicate_row_count > 0:
            self.exact_duplicate_rows = self.duplicate_row_count
        return self
