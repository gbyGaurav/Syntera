import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.enums import (
    CriticVerdict,
    ExecutionStatus,
    HumanGate1Status,
    HumanGate2Status,
    ReadinessStatus,
    RiskLevel,
    ValidationStatus,
)


class ExecutiveSummary(BaseModel):
    """Section 1: Executive Summary."""
    project_name: str = "SYNTERA"
    tagline: str = "From Raw Data to Trusted Intelligence."
    academic_title: str = (
        "SYNTERA: An Autonomous Multi-Agent Framework for Data Quality Assessment, "
        "Intelligent Repair, Validation, and ML/DL Readiness with Human-in-the-Loop Verification."
    )
    dataset_name: str
    dataset_id: str
    execution_id: str | None = None
    original_version: str = "v0"
    final_version: str | None = None
    pipeline_status: str
    original_dqs: float = 0.0
    post_repair_dqs: float | None = None
    readiness_score: float | None = None
    final_readiness_status: ReadinessStatus | str | None = None
    human_gate_1_decision: HumanGate1Status | str | None = None
    human_gate_2_decision: HumanGate2Status | str | None = None
    finalization_status: str  # "FINALIZED" or "NOT_FINALIZED"
    summary_narrative: str


class ParentChildRelationship(BaseModel):
    """Parent to child version relationship."""
    parent_version: str
    child_version: str
    operation: str = ""


class DatasetOverview(BaseModel):
    """Section 2: Dataset Overview."""
    dataset_id: str
    filename: str
    file_format: str
    initial_row_count: int = 0
    initial_column_count: int = 0
    original_sha256: str
    ingestion_timestamp: datetime
    original_version: str = "v0"
    latest_version: str = "v0"
    final_version: str | None = None
    parent_child_relationships: list[ParentChildRelationship] = Field(default_factory=list)


class ProfileColumnSummary(BaseModel):
    """Individual column profiling metrics."""
    name: str
    inferred_type: str
    python_type: str
    null_count: int = 0
    null_percentage: float = 0.0
    unique_count: int = 0
    cardinality_ratio: float = 0.0
    is_constant: bool = False
    is_primary_key_candidate: bool = False
    mean: float | None = None
    std: float | None = None
    median: float | None = None
    skewness: float | None = None
    kurtosis: float | None = None
    iqr: float | None = None
    infinite_count: int = 0


class InitialDataProfile(BaseModel):
    """Section 3: Initial Data Profile."""
    total_rows: int = 0
    total_columns: int = 0
    columns: list[ProfileColumnSummary] = Field(default_factory=list)
    constant_columns: list[str] = Field(default_factory=list)
    primary_key_candidates: list[str] = Field(default_factory=list)
    potential_target_column: str | None = None
    strong_correlations_count: int = 0


class QualityIssueSummary(BaseModel):
    """Identified data quality defect."""
    issue_id: str
    dimension: str
    column: str | None = None
    severity: RiskLevel
    description: str
    affected_rows: int = 0
    affected_percentage: float = 0.0
    metric: str | None = None
    observed_value: Any = None
    threshold: Any = None
    suggested_remedy: str | None = None


class InitialQualityAssessment(BaseModel):
    """Section 4: Initial Data Quality Assessment."""
    overall_score: float
    weights: dict[str, float] = Field(
        default_factory=lambda: {
            "COMPLETENESS": 0.25,
            "UNIQUENESS": 0.15,
            "VALIDITY": 0.20,
            "CONSISTENCY": 0.15,
            "ACCURACY_PLAUSIBILITY": 0.15,
            "INTEGRITY": 0.10,
        }
    )
    dimension_scores: dict[str, float]
    issues: list[QualityIssueSummary] = Field(default_factory=list)
    critical_issues_count: int = 0
    high_issues_count: int = 0
    summary_text: str = ""


class RepairOperationAuditItem(BaseModel):
    """Individual repair operation in plan."""
    operation_id: str
    operation_type: str
    target_columns: list[str] = Field(default_factory=list)
    reason: str
    evidence: str = ""
    parameters: dict[str, Any] = Field(default_factory=dict)
    expected_effect: str = ""
    risk: RiskLevel = RiskLevel.LOW
    dependencies: list[str] = Field(default_factory=list)
    status: str = "PLANNED"  # PLANNED, APPROVED, EXECUTED, NOT_EXECUTED


class RepairPlanAudit(BaseModel):
    """Section 5: Repair Plan."""
    plan_id: str
    version_id: str
    total_operations: int = 0
    high_risk_count: int = 0
    overall_risk: RiskLevel = RiskLevel.LOW
    operations: list[RepairOperationAuditItem] = Field(default_factory=list)


class Gate1Audit(BaseModel):
    """Section 6: Human Gate 1."""
    decision: HumanGate1Status | str
    decided_at: datetime | None = None
    reviewer_id: str = "human_operator"
    comments: str | None = None
    approved_operations_count: int = 0
    customized_operations_count: int = 0
    rejected_operations_count: int = 0
    modifications: list[dict[str, Any]] = Field(default_factory=list)


class VersionLineageNode(BaseModel):
    """Individual version snapshot node in lineage."""
    version_id: str
    version_tag: str
    parent_version_id: str | None = None
    sha256_hash: str
    row_count: int = 0
    column_count: int = 0
    created_at: datetime
    is_final: bool = False
    agent: str = ""
    operation: str = ""
    status: str = "SUCCESS"


class RepairExecutionAndLineage(BaseModel):
    """Section 7: Repair Execution & Version Lineage."""
    versions: list[VersionLineageNode] = Field(default_factory=list)
    lineage_path: str = ""  # e.g., "v0 -> v1 -> vFinal"
    total_versions_count: int = 0


class ValidationDimensionResult(BaseModel):
    """Pre/post score comparison for a canonical quality dimension."""
    dimension: str
    score_before: float
    score_after: float
    score_delta: float
    status: ValidationStatus | str


class DistributionShiftAudit(BaseModel):
    """Empirical distribution shift evidence."""
    column: str
    wasserstein_distance: float | None = None
    ks_statistic: float | None = None
    ks_p_value: float | None = None
    mean_shift_sigma: float | None = None
    status: ValidationStatus | str = "PASS"


class EncodingValidationAudit(BaseModel):
    """Encoding tensor verification."""
    column: str
    encoding_type: str
    generated_columns_count: int = 0
    dimension_expansion_ratio: float = 1.0
    all_values_valid: bool = True
    status: ValidationStatus | str = "PASS"


class ValidationAudit(BaseModel):
    """Section 8: Empirical Differential Validation Report."""
    has_validation: bool = False
    validation_id: str | None = None
    source_version: str | None = None
    repaired_version: str | None = None
    overall_status: ValidationStatus | str = "PASS"
    pre_repair_score: float = 0.0
    post_repair_score: float = 0.0
    score_delta: float = 0.0
    row_delta: int = 0
    column_delta: int = 0
    row_retention_ratio: float = 1.0
    dimension_results: list[ValidationDimensionResult] = Field(default_factory=list)
    distribution_shifts: list[DistributionShiftAudit] = Field(default_factory=list)
    encoding_results: list[EncodingValidationAudit] = Field(default_factory=list)


class CriticFindingAudit(BaseModel):
    """Adversarial critic defect finding."""
    finding_id: str
    finding_type: str
    severity: RiskLevel
    title: str
    description: str
    evidence: str
    recommended_action: str


class CriticIterationAudit(BaseModel):
    """Record of a single critic iteration."""
    iteration: int
    verdict: CriticVerdict | str
    risk_score: float
    findings_count: int


class CriticAudit(BaseModel):
    """Section 9: Adversarial Critic Report."""
    has_critic: bool = False
    critic_id: str | None = None
    verdict: CriticVerdict | str = "PASS"
    severity: RiskLevel = RiskLevel.LOW
    risk_score: float = 0.0
    iteration: int = 1
    iteration_history: list[CriticIterationAudit] = Field(default_factory=list)
    findings: list[CriticFindingAudit] = Field(default_factory=list)
    is_escalated: bool = False


class ReadinessCheckAudit(BaseModel):
    """Deterministic readiness check summary."""
    check_id: str
    check_name: str
    status: str  # PASS, WARNING, FAIL, REVIEW_REQUIRED
    severity: RiskLevel
    is_blocking: bool
    evidence: str = ""
    recommendation: str = ""


class ReadinessAudit(BaseModel):
    """Section 10: ML/DL Readiness Report."""
    has_readiness: bool = False
    report_id: str | None = None
    readiness_score: float = 0.0
    overall_status: ReadinessStatus | str = "REVIEW_REQUIRED"
    component_scores: dict[str, float] = Field(default_factory=dict)
    deductions: list[dict[str, Any]] = Field(default_factory=list)
    blocking_issues: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checks: list[ReadinessCheckAudit] = Field(default_factory=list)
    target_column: str | None = None
    target_type: str | None = None
    class_imbalance_ratio: float | None = None
    features_needing_scaling_count: int = 0
    leakage_risks_count: int = 0


class Gate2Audit(BaseModel):
    """Section 11: Human Gate 2."""
    evaluated_version: str | None = None
    decision: HumanGate2Status | str = "PENDING"
    decided_at: datetime | None = None
    reviewer_id: str = "Lead ML Engineer"
    reason: str | None = None
    comments: str | None = None
    acknowledged_risks: list[str] = Field(default_factory=list)
    outcome_summary: str


class FinalArtifactCertification(BaseModel):
    """Section 12: Final Artifact Certification."""
    is_finalized: bool = False
    status_message: str
    vfinal_id: str | None = None
    parent_candidate_version: str | None = None
    final_row_count: int | None = None
    final_column_count: int | None = None
    sha256_hash: str | None = None
    parquet_path: str | None = None
    finalized_at: datetime | None = None
    approved_by: str | None = None


class LineageTimelineItem(BaseModel):
    """Section 13: Complete Lineage Timeline event."""
    event_id: str
    timestamp: datetime
    event_type: str
    agent_name: str
    operation: str
    source_version_id: str | None = None
    resulting_version_id: str | None = None
    summary: str = ""


class AgentExecutionAuditItem(BaseModel):
    """Section 14: Agent Execution Audit."""
    agent_name: str
    operation: str
    phase: str
    start_time: datetime
    end_time: datetime | None = None
    duration_ms: float = 0.0
    status: ExecutionStatus | str
    input_version_id: str | None = None
    output_version_id: str | None = None
    error_message: str | None = None


class QualityComparisonRow(BaseModel):
    """Section 15: Data Quality Before vs After row."""
    dimension: str
    before_score: float
    after_score: float
    delta: float
    status: str  # "IMPROVED", "UNCHANGED", "REGRESSED"


class RepairImpactSummary(BaseModel):
    """Section 16: Repair Impact Summary."""
    rows_before: int = 0
    rows_after: int = 0
    rows_delta: int = 0
    columns_before: int = 0
    columns_after: int = 0
    columns_delta: int = 0
    missing_cells_reduced: int = 0
    duplicates_purged: int = 0
    outliers_treated: int = 0
    encodings_performed: int = 0
    transformations_performed: int = 0
    overall_impact_verdict: str  # "IMPROVED", "UNCHANGED", "CHANGED", "WARNING"


class RiskItem(BaseModel):
    """Individual risk or warning."""
    category: str  # "BLOCKING", "WARNING", "INFORMATIONAL"
    source: str
    description: str


class RiskAndExceptionSummary(BaseModel):
    """Section 17: Risk & Exception Summary."""
    blocking_items: list[RiskItem] = Field(default_factory=list)
    warning_items: list[RiskItem] = Field(default_factory=list)
    informational_items: list[RiskItem] = Field(default_factory=list)
    known_limitations: list[str] = Field(
        default_factory=lambda: [
            "Data Quality Score weights are expert-defined heuristics and not calibrated probabilities.",
            "Leakage audits test statistical correlations and identifier markers, but cannot prove zero domain leakage.",
            "Downstream model performance is not trained or measured within Phase 1-7.",
            "Dataset immutability guarantees Parquet snapshot integrity, but does not alter source network transports.",
        ]
    )


class CryptographicAuditItem(BaseModel):
    """Verification entry for an immutable snapshot."""
    version_tag: str
    version_id: str
    parent_version_id: str | None = None
    sha256_hash: str
    file_path: str
    file_exists: bool
    is_immutable: bool


class ImmutabilityCryptographicAudit(BaseModel):
    """Section 18: Immutability & Cryptographic Audit."""
    v0_sha256: str
    candidate_sha256: str | None = None
    vfinal_sha256: str | None = None
    snapshots: list[CryptographicAuditItem] = Field(default_factory=list)
    all_snapshots_immutable: bool = True


class AuditReport(BaseModel):
    """Complete SYNTERA Audit Report encompassing all 18 sections."""
    report_id: str = Field(default_factory=lambda: f"audit_{uuid.uuid4().hex[:12]}")
    dataset_id: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    execution_id: str = Field(default_factory=lambda: f"exec_{uuid.uuid4().hex[:8]}")
    report_version: str = "v1.0"
    report_sha256: str | None = None
    pdf_path: str | None = None

    # All 18 Sections
    executive_summary: ExecutiveSummary
    dataset_overview: DatasetOverview
    initial_profile: InitialDataProfile
    initial_quality: InitialQualityAssessment
    repair_plan: RepairPlanAudit
    gate_1: Gate1Audit
    repair_execution_and_lineage: RepairExecutionAndLineage
    validation: ValidationAudit
    critic: CriticAudit
    readiness: ReadinessAudit
    gate_2: Gate2Audit
    final_certification: FinalArtifactCertification
    lineage_timeline: list[LineageTimelineItem] = Field(default_factory=list)
    agent_executions: list[AgentExecutionAuditItem] = Field(default_factory=list)
    quality_comparison: list[QualityComparisonRow] = Field(default_factory=list)
    repair_impact: RepairImpactSummary
    risk_and_exceptions: RiskAndExceptionSummary
    cryptographic_audit: ImmutabilityCryptographicAudit

    # Section 19: Downstream ML Evaluation & Benchmarking (Phase 8 Extension)
    downstream_ml_evaluation: Any | None = None


class AuditReportResponse(BaseModel):
    """API response envelope for audit report."""
    report_id: str
    dataset_id: str
    generated_at: datetime
    report: AuditReport
    pdf_available: bool = False
    pdf_download_url: str | None = None
