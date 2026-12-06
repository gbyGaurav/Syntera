from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.enums import ExecutionStatus, LineageEventType


class DatasetVersion(BaseModel):
    """Immutable snapshot of a dataset at a specific state."""
    version_id: str
    dataset_id: str
    version_tag: str  # e.g., "v0", "v1", "vFinal"
    parent_version_id: str | None = None
    file_path: str
    sha256_hash: str
    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    is_final: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class LineageEvent(BaseModel):
    """Immutable record in the dataset lineage graph."""
    event_id: str
    dataset_id: str
    event_type: LineageEventType
    source_version_id: str | None = None
    resulting_version_id: str | None = None
    agent_name: str
    operation: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    execution_id: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentExecution(BaseModel):
    """Detailed telemetry record for a specialized agent execution."""
    execution_id: str
    workflow_id: str
    agent_name: str
    operation: str
    status: ExecutionStatus
    start_time: datetime = Field(default_factory=datetime.utcnow)
    end_time: datetime | None = None
    duration_ms: float = 0.0
    input_version_id: str | None = None
    output_version_id: str | None = None
    rows_affected: int = 0
    columns_affected: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    errors: str | None = None
    before_stats: dict[str, Any] | None = None
    after_stats: dict[str, Any] | None = None
