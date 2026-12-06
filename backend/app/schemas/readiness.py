import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.enums import ReadinessStatus, RiskLevel


class ReadinessCheck(BaseModel):
    """Granular deterministic readiness check evaluating a specific ML/DL prerequisite."""
    check_id: str = Field(default_factory=lambda: f"chk_{uuid.uuid4().hex[:8]}")
    check_name: str
    status: str  # PASS, WARNING, FAIL, REVIEW_REQUIRED
    severity: RiskLevel
    description: str
    observed_value: Any = None
    threshold: Any = None
    affected_columns: list[str] = Field(default_factory=list)
    evidence: str = ""
    recommendation: str = ""
    is_blocking: bool = False


class TargetInformation(BaseModel):
    """Metadata regarding supervised target variable readiness."""
    target_column: str | None = None
    target_type: str | None = None  # classification, regression, binary, multiclass
    status: str = "NOT_SPECIFIED"  # IDENTIFIED, NOT_SPECIFIED, TARGET_REVIEW_REQUIRED
    class_distribution: dict[str, int] | None = None
    class_imbalance_ratio: float | None = None
    is_target_separated: bool = True
    leakage_concerns: list[str] = Field(default_factory=list)
    recommendation: str = ""


class EncodingSummary(BaseModel):
    """Audit of categorical encoding suitability for ML tensors."""
    encoded_columns: list[str] = Field(default_factory=list)
    remaining_categorical_columns: list[str] = Field(default_factory=list)
    encoding_types: dict[str, str] = Field(default_factory=dict)
    is_encoding_complete: bool = True
    excessive_cardinality_columns: list[str] = Field(default_factory=list)


class ScalingSummary(BaseModel):
    """Assessment of feature scale distribution and normalization requirement."""
    scaling_status: str = "UNKNOWN"  # SCALED, NOT_SCALED, UNKNOWN, NOT_REQUIRED
    features_needing_scaling: list[str] = Field(default_factory=list)
    evidence: str = ""


class LeakageRisk(BaseModel):
    """Deterministic rule-based risk finding regarding feature leakage."""
    risk_type: str
    severity: RiskLevel
    affected_columns: list[str] = Field(default_factory=list)
    description: str
    evidence: str


class ReadinessReport(BaseModel):
    """Comprehensive explainable ML/DL readiness assessment report."""
    report_id: str = Field(default_factory=lambda: f"readiness_{uuid.uuid4().hex[:8]}")
    dataset_id: str
    evaluated_version: str = "v1"
    version_id: str | None = None
    parent_version: str | None = None
    overall_status: ReadinessStatus = ReadinessStatus.READY
    readiness_score: float = Field(ge=0.0, le=100.0)  # Explainable ML/DL Readiness Score
    component_scores: dict[str, float] = Field(default_factory=dict)
    deductions: list[dict[str, Any]] = Field(default_factory=list)
    blocking_issues: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checks: list[ReadinessCheck] | dict[str, Any] = Field(default_factory=list)
    feature_count: int = 0
    row_count: int = 0
    target_information: TargetInformation = Field(default_factory=TargetInformation)
    encoding_summary: EncodingSummary = Field(default_factory=EncodingSummary)
    scaling_summary: ScalingSummary = Field(default_factory=ScalingSummary)
    leakage_risks: list[LeakageRisk] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    is_ready_for_training: bool = True
    feature_matrix_shape: list[int] = Field(default_factory=lambda: [0, 0])

    def model_post_init(self, __context: Any) -> None:
        if self.version_id and not self.evaluated_version:
            self.evaluated_version = self.version_id
        elif not self.version_id and self.evaluated_version:
            self.version_id = self.evaluated_version


# Backward compatibility alias
MLReadinessReport = ReadinessReport
