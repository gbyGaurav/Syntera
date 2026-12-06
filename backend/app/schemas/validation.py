"""Validation and Critic schemas for Phase 5 empirical differential analysis.
Defines contracts for before/after metrics, distribution shift, encoding verification,
shape deltas, adversarial critic findings, and iterative loop governance.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.enums import CriticVerdict, QualityDimension, RiskLevel, ValidationStatus
from app.schemas.quality import QualityIssue


class ShapeComparison(BaseModel):
    """Row and column dimensionality comparison before vs after repair."""
    rows_before: int
    rows_after: int
    row_delta: int
    row_loss_percentage: float = 0.0
    columns_before: int
    columns_after: int
    column_delta: int
    column_growth_percentage: float = 0.0


class DimensionValidationResult(BaseModel):
    """Validation result for one of the six canonical quality dimensions."""
    dimension: QualityDimension
    before_score: float
    after_score: float
    delta: float
    status: ValidationStatus
    evidence: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class DistributionValidationResult(BaseModel):
    """Deterministic statistical comparison of numerical feature distributions."""
    column: str
    wasserstein_distance: float
    ks_statistic: float
    ks_p_value: float | None = None
    mean_before: float
    mean_after: float
    mean_shift_sigma: float = 0.0
    std_before: float
    std_after: float
    std_shift_ratio: float = 0.0
    median_before: float
    median_after: float
    quantiles_before: dict[str, float] = Field(default_factory=dict)
    quantiles_after: dict[str, float] = Field(default_factory=dict)
    status: ValidationStatus = ValidationStatus.PASS
    warnings: list[str] = Field(default_factory=list)


class EncodingValidationResult(BaseModel):
    """Empirical verification of categorical-to-numerical tensor transformations."""
    column: str
    original_type: str
    unique_categories_before: int
    generated_columns: list[str] = Field(default_factory=list)
    generated_columns_count: int = 0
    encoding_type: str
    mapping: dict[str, Any] | None = None
    dimension_expansion_ratio: float = 1.0
    has_accidental_index: bool = False
    all_values_valid: bool = True
    status: ValidationStatus = ValidationStatus.PASS
    warnings: list[str] = Field(default_factory=list)


class RepairSpecificValidationResult(BaseModel):
    """Specific empirical verification for an individual executed repair operation."""
    operation_type: str
    target_columns: list[str] = Field(default_factory=list)
    status: ValidationStatus = ValidationStatus.PASS
    before_evidence: dict[str, Any] = Field(default_factory=dict)
    after_evidence: dict[str, Any] = Field(default_factory=dict)
    delta_summary: str
    warnings: list[str] = Field(default_factory=list)


class ValidationReport(BaseModel):
    """Comprehensive empirical differential analysis report comparing pre- and post-repair states."""
    validation_id: str
    dataset_id: str
    source_version: str
    repaired_version: str
    overall_status: ValidationStatus
    pre_repair_score: float = Field(ge=0.0, le=100.0)
    post_repair_score: float = Field(ge=0.0, le=100.0)
    score_delta: float
    shape_comparison: ShapeComparison
    before_metrics: dict[str, Any] = Field(default_factory=dict)
    after_metrics: dict[str, Any] = Field(default_factory=dict)
    dimension_results: list[DimensionValidationResult] = Field(default_factory=list)
    distribution_results: list[DistributionValidationResult] = Field(default_factory=list)
    encoding_results: list[EncodingValidationResult] = Field(default_factory=list)
    repair_results: list[RepairSpecificValidationResult] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    failures: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class CriticFinding(BaseModel):
    """An individual defect, risk, or regression flagged by the Adversarial Critic."""
    finding_id: str
    finding_type: str  # EXCESSIVE_ROW_LOSS, DIMENSION_EXPLOSION, DISTRIBUTION_DISTORTION, SYNTHETIC_ANOMALY, DATA_LEAKAGE_RISK, STRUCTURAL_DAMAGE
    severity: RiskLevel  # LOW, MEDIUM, HIGH, CRITICAL
    title: str
    description: str
    evidence: str
    observed_value: Any = None
    threshold: Any = None
    affected_operation: str | None = None
    affected_columns: list[str] = Field(default_factory=list)
    recommended_action: str


class CriticReport(BaseModel):
    """Adversarial evaluation challenging the safety, plausibility, and integrity of executed repairs."""
    critic_id: str
    dataset_id: str
    source_version: str
    repaired_version: str
    verdict: CriticVerdict  # PASS, WARNING, FAIL
    severity: RiskLevel = RiskLevel.LOW
    risk_score: float = Field(default=0.0, ge=0.0, le=100.0)
    findings: list[CriticFinding] = Field(default_factory=list)
    affected_columns: list[str] = Field(default_factory=list)
    recommended_action: str
    iteration: int = 1
    generated_at: datetime = Field(default_factory=datetime.utcnow)


# =============================================================================
# Backward Compatibility Models
# =============================================================================

class MetricDelta(BaseModel):
    """Before vs after delta for a specific quality metric."""
    metric_name: str
    before_value: float
    after_value: float
    absolute_change: float
    percentage_change: float
    improved: bool


class ValidationResult(BaseModel):
    """Legacy validation result contract."""
    validation_id: str
    dataset_id: str
    input_version: str
    validated_version: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    pre_repair_score: float = Field(ge=0.0, le=100.0)
    post_repair_score: float = Field(ge=0.0, le=100.0)
    score_delta: float
    metric_deltas: list[MetricDelta] = Field(default_factory=list)
    distribution_shift_warnings: list[str] = Field(default_factory=list)
    newly_introduced_issues: list[QualityIssue] = Field(default_factory=list)
    passed_validation: bool


class CriticResult(BaseModel):
    """Legacy adversarial evaluation result."""
    critic_id: str
    dataset_id: str
    target_version: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    verdict: CriticVerdict
    risk_score: float = Field(ge=0.0, le=100.0)
    identified_problems: list[str] = Field(default_factory=list)
    critic_reasoning: str
    excessive_row_loss: bool = False
    excessive_dimension_growth: bool = False
    distribution_distortion: bool = False
    synthetic_outlier_created: bool = False
    data_leakage_suspected: bool = False
    recommend_re_iteration: bool = False
    suggested_iteration_guidance: str | None = None
