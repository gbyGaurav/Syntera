from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.schemas.enums import (
    ExecutionStatus,
    HumanGate1Status,
    QualityDimension,
    RepairOperationType,
    RiskLevel,
)


class RepairEvidence(BaseModel):
    """Empirical evidence supporting a repair recommendation."""
    metric: str
    observed_value: Any
    threshold: Any | None = None
    description: str
    affected_rows: int = 0
    affected_percentage: float = 0.0


class RepairRisk(BaseModel):
    """Risk evaluation for an individual repair operation."""
    level: RiskLevel
    impact_summary: str
    data_loss_risk: bool = False
    leakage_risk: bool = False


class RepairParameter(BaseModel):
    """Configurable parameter for a repair strategy."""
    name: str
    value: Any
    description: str = ""
    options: list[Any] = Field(default_factory=list)


class RepairAlternative(BaseModel):
    """Viable alternative repair technique presented to the user for what-if comparison."""
    strategy: str
    risk: RiskLevel
    description: str
    expected_impact: str
    parameters: dict[str, Any] = Field(default_factory=dict)


class RepairOperation(BaseModel):
    """Structured repair operation recommended by RepairPlannerAgent and dispatched to Phase 4."""
    operation_id: str = ""
    quality_dimension: QualityDimension = QualityDimension.COMPLETENESS
    operation_type: RepairOperationType = RepairOperationType.IMPUTE_MISSING
    target_columns: list[str] = Field(default_factory=list)
    reason: str
    evidence: str = ""
    evidence_details: RepairEvidence | None = None
    proposed_parameters: dict[str, Any] = Field(default_factory=dict)
    risk_level: RiskLevel = RiskLevel.LOW
    risk_details: RepairRisk | None = None
    expected_effect: str = ""
    requires_human_approval: bool = True
    execution_agent: str = "MissingValueAgent"
    priority: RiskLevel = RiskLevel.MEDIUM
    depends_on: list[str] = Field(default_factory=list)
    strategy: str = ""
    alternatives: list[RepairAlternative] = Field(default_factory=list)

    # Compatibility fields for legacy references
    issue_id: str | None = None
    columns: list[str] = Field(default_factory=list)
    recommendation_id: str | None = None
    agent_target: str | None = None
    agent_name: str | None = None
    operation: RepairOperationType | None = None
    confidence: float = 85.0
    parameters: dict[str, Any] = Field(default_factory=dict)
    risk: RiskLevel | None = None
    expected_impact: str | None = None

    # Human Gate 1 decision tracking per operation
    user_status: HumanGate1Status = HumanGate1Status.PENDING
    user_override_strategy: str | None = None
    user_override_parameters: dict[str, Any] | None = None
    user_comments: str | None = None
    is_enabled: bool = True

    @model_validator(mode="before")
    @classmethod
    def sync_pre_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "recommendation_id" in data and not data.get("operation_id"):
                data["operation_id"] = data["recommendation_id"]
            elif "operation_id" in data and not data.get("recommendation_id"):
                data["recommendation_id"] = data["operation_id"]

            if "operation" in data and not data.get("operation_type"):
                data["operation_type"] = data["operation"]
            elif "operation_type" in data and not data.get("operation"):
                data["operation"] = data["operation_type"]

            if "agent_target" in data and not data.get("execution_agent"):
                data["execution_agent"] = data["agent_target"]
            elif "execution_agent" in data and not data.get("agent_target"):
                data["agent_target"] = data["execution_agent"]

            if "expected_impact" in data and not data.get("expected_effect"):
                data["expected_effect"] = data["expected_impact"]
            elif "expected_effect" in data and not data.get("expected_impact"):
                data["expected_impact"] = data["expected_effect"]

            if "risk" in data and not data.get("risk_level"):
                data["risk_level"] = data["risk"]
            elif "risk_level" in data and not data.get("risk"):
                data["risk"] = data["risk_level"]

            if "columns" in data and not data.get("target_columns"):
                data["target_columns"] = data["columns"]
            elif "target_columns" in data and not data.get("columns"):
                data["columns"] = data["target_columns"]

            if "parameters" in data and not data.get("proposed_parameters"):
                data["proposed_parameters"] = data["parameters"]
            elif "proposed_parameters" in data and not data.get("parameters"):
                data["parameters"] = data["proposed_parameters"]

        return data

    def model_post_init(self, __context: Any) -> None:
        if self.operation is not None:
            self.operation_type = self.operation
        else:
            self.operation = self.operation_type

        if not self.target_columns and self.columns:
            self.target_columns = list(self.columns)
        elif not self.columns and self.target_columns:
            self.columns = list(self.target_columns)

        if not self.proposed_parameters and self.parameters:
            self.proposed_parameters = dict(self.parameters)
        elif not self.parameters and self.proposed_parameters:
            self.parameters = dict(self.proposed_parameters)

        if self.agent_target:
            self.execution_agent = self.agent_target
        if not self.agent_name:
            self.agent_name = self.execution_agent
        if not self.agent_target:
            self.agent_target = self.execution_agent

        if self.risk is not None:
            self.risk_level = self.risk
        else:
            self.risk = self.risk_level

        if self.expected_impact and not self.expected_effect:
            self.expected_effect = self.expected_impact
        elif self.expected_effect and not self.expected_impact:
            self.expected_impact = self.expected_effect

        if not self.recommendation_id:
            self.recommendation_id = self.operation_id
        if not self.operation_id:
            self.operation_id = self.recommendation_id


# Alias for backward compatibility
RepairRecommendation = RepairOperation


class RepairPlan(BaseModel):
    """Complete aggregated repair plan generated by the RepairPlannerAgent."""
    plan_id: str
    dataset_id: str
    version_id: str = "v0"
    source_version: str = "v0"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    quality_score: float = 0.0
    operations: list[RepairOperation] = Field(default_factory=list)
    recommendations: list[RepairOperation] = Field(default_factory=list)
    overall_risk: RiskLevel = RiskLevel.LOW
    rationale: str = ""
    status: HumanGate1Status = HumanGate1Status.PENDING
    total_operations: int = 0
    high_risk_count: int = 0
    estimated_runtime_seconds: float = 0.0

    @model_validator(mode="before")
    @classmethod
    def sync_plan_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "recommendations" in data and "operations" not in data:
                data["operations"] = data["recommendations"]
            elif "operations" in data and "recommendations" not in data:
                data["recommendations"] = data["operations"]

            if "version_id" in data and "source_version" not in data:
                data["source_version"] = data["version_id"]
            elif "source_version" in data and "version_id" not in data:
                data["version_id"] = data["source_version"]
        return data

    def model_post_init(self, __context: Any) -> None:
        if not self.operations and self.recommendations:
            self.operations = list(self.recommendations)
        elif not self.recommendations and self.operations:
            self.recommendations = list(self.operations)

        if self.total_operations == 0:
            self.total_operations = len(self.operations)

        if self.high_risk_count == 0:
            self.high_risk_count = sum(
                1 for op in self.operations if op.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
            )

        if not self.source_version and self.version_id:
            self.source_version = self.version_id
        elif not self.version_id and self.source_version:
            self.version_id = self.source_version


class HumanGateDecision(BaseModel):
    """Structured decision audit record for Human Gate 1."""
    gate_id: str
    dataset_id: str
    plan_id: str
    dataset_version: str = "v0"
    decision: HumanGate1Status
    reviewer: str = "human_operator"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    selected_operations: list[str] = Field(default_factory=list)
    modified_parameters: dict[str, dict[str, Any]] = Field(default_factory=dict)
    reason: str | None = None
    comments: str | None = None


class EncodingMetadata(BaseModel):
    """Structured audit metadata for deterministic categorical feature encoding."""
    original_column: str
    encoding_strategy: str
    category_mapping: dict[str, Any] = Field(default_factory=dict)
    generated_columns: list[str] = Field(default_factory=list)
    categories_seen: list[str] = Field(default_factory=list)
    drop_first: bool = False
    handle_unknown: str = "ignore"
    dimensionality_change: int = 0


class RepairExecutionResult(BaseModel):
    """Outcome and telemetry of a single executed deterministic repair operation."""
    operation_id: str
    agent_name: str
    operation_type: str
    success: bool
    status: ExecutionStatus = ExecutionStatus.SUCCESS
    rows_before: int = 0
    rows_after: int = 0
    columns_before: int = 0
    columns_after: int = 0
    affected_columns: list[str] = Field(default_factory=list)
    changes_summary: str = ""
    warnings: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    error_code: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    encoding_metadata: EncodingMetadata | None = None


class RepairPlanExecutionSummary(BaseModel):
    """Aggregate execution summary of an entire approved RepairPlan execution cycle."""
    dataset_id: str
    plan_id: str
    source_version: str = "v0"
    resulting_version: str | None = None
    source_version_id: str | None = None
    resulting_version_id: str | None = None
    status: str = "COMPLETED"  # COMPLETED, PARTIALLY_COMPLETED, FAILED, BLOCKED
    total_operations: int = 0
    executed_operations: int = 0
    blocked_operations: int = 0
    failed_operations: int = 0
    skipped_operations: int = 0
    rows_before: int = 0
    rows_after: int = 0
    columns_before: int = 0
    columns_after: int = 0
    operation_results: list[RepairExecutionResult] = Field(default_factory=list)
    duration_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    executed_at: datetime = Field(default_factory=datetime.utcnow)

