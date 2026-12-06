from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.enums import HumanGate1Status, HumanGate2Status


class ModificationItem(BaseModel):
    """Specific override for an individual recommendation in Human Gate 1."""
    recommendation_id: str
    action: HumanGate1Status  # APPROVED, MODIFIED, REJECTED
    override_strategy: str | None = None
    override_parameters: dict[str, Any] | None = None
    comments: str | None = None


class Gate1ApprovalPayload(BaseModel):
    """Payload submitted by user at Human Gate 1 (Repair Plan Approval)."""
    decision: HumanGate1Status  # APPROVED, MODIFIED, REJECTED
    reviewer_id: str | None = "human_operator"
    comments: str | None = None
    modifications: list[ModificationItem] = Field(default_factory=list)


class Gate2ApprovalPayload(BaseModel):
    """Payload submitted by user at Human Gate 2 (Final Dataset Verification)."""
    decision: HumanGate2Status  # APPROVED, REJECTED, REQUEST_CHANGES
    reviewer_id: str | None = "human_operator"
    reason: str | None = None  # Required when decision is REJECTED or REQUEST_CHANGES
    comments: str | None = None
    acknowledged_risks: list[str] = Field(default_factory=list)
    target_columns_feedback: dict[str, str] | None = None


class Gate2StatusResponse(BaseModel):
    """Response detailing current status and audit trail of Human Gate 2."""
    dataset_id: str
    version: str
    gate_status: HumanGate2Status
    decision: str | None = None
    reviewer_id: str | None = None
    reason: str | None = None
    comments: str | None = None
    readiness_status: str | None = None
    readiness_score: float | None = None
    is_finalized: bool = False
    final_version_id: str | None = None
    final_version_sha256: str | None = None
    final_parquet_path: str | None = None
    decided_at: datetime | None = None
    can_approve: bool = True
    blocking_reasons: list[str] = Field(default_factory=list)
    critic_verdict: str | None = None
    critic_severity: str | None = None
    validation_status: str | None = None


class FinalDatasetResponse(BaseModel):
    """Metadata response for finalized trusted dataset snapshot."""
    dataset_id: str
    version_id: str
    version_tag: str  # "vFinal"
    parent_version_id: str
    sha256_hash: str
    row_count: int
    column_count: int
    parquet_path: str
    is_final: bool = True
    finalized_at: datetime
    readiness_score: float | None = None
    readiness_status: str | None = None
    approved_by: str = "human_operator"


class HumanApproval(BaseModel):
    """Audit log entry capturing a Human Gate decision."""
    approval_id: str
    workflow_id: str
    gate_number: int = Field(ge=1, le=2)
    status: str
    reviewer_id: str = "human_operator"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    comments: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
