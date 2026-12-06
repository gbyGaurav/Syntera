from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.enums import HumanGate1Status, HumanGate2Status, WorkflowStatus
from app.schemas.human_gate import Gate1ApprovalPayload, Gate2ApprovalPayload
from app.schemas.lineage import AgentExecution, LineageEvent
from app.schemas.profiling import DatasetProfile
from app.schemas.quality import QualityReport
from app.schemas.readiness import MLReadinessReport
from app.schemas.repair import RepairPlan
from app.schemas.validation import CriticResult, ValidationResult


class WorkflowState(BaseModel):
    """Strongly typed state model representing the entire multi-agent lifecycle."""
    workflow_id: str
    dataset_id: str
    original_file_path: str
    current_version: str = "v0"
    current_version_id: str | None = None
    status: WorkflowStatus = WorkflowStatus.INITIALIZED
    repair_iteration: int = Field(default=0, ge=0)
    max_repair_iterations: int = 3

    # Agent evaluation artifacts (references & structured models)
    profile: DatasetProfile | None = None
    quality_report: QualityReport | None = None
    repair_plan: RepairPlan | None = None
    validation_results: ValidationResult | None = None
    critic_result: CriticResult | None = None
    ml_readiness: MLReadinessReport | None = None

    # Human Gate States
    human_gate_1: HumanGate1Status = HumanGate1Status.PENDING
    human_gate_1_payload: Gate1ApprovalPayload | None = None
    human_gate_2: HumanGate2Status = HumanGate2Status.PENDING
    human_gate_2_payload: Gate2ApprovalPayload | None = None

    # Lineage and Execution Telemetry
    lineage_events: list[LineageEvent] = Field(default_factory=list)
    agent_executions: list[AgentExecution] = Field(default_factory=list)
    active_agent: str | None = None
    errors: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)
