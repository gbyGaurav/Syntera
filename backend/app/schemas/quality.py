from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.enums import QualityDimension, RiskLevel


class QualityIssue(BaseModel):
    """Structured representation of a single identified data quality defect."""
    issue_id: str
    dimension: QualityDimension
    column: str | None = None
    severity: RiskLevel
    description: str
    affected_rows: int = Field(default=0, ge=0)
    affected_percentage: float = Field(default=0.0, ge=0.0, le=100.0)
    sample_records: list[Any] = Field(default_factory=list)
    suggested_remedy: str | None = None

    # Granular evidence fields for UI presentation and auditability
    metric: str | None = None
    observed_value: Any | None = None
    threshold: Any | None = None
    evidence: str | None = None


class DimensionScores(BaseModel):
    """Explainable scores (0–100) for the 6 canonical quality dimensions."""
    completeness: float = Field(ge=0.0, le=100.0)
    uniqueness: float = Field(ge=0.0, le=100.0)
    validity: float = Field(ge=0.0, le=100.0)
    consistency: float = Field(ge=0.0, le=100.0)
    accuracy_plausibility: float = Field(ge=0.0, le=100.0)
    integrity: float = Field(ge=0.0, le=100.0)


class QualityReport(BaseModel):
    """Holistic quality evaluation report with explainable breakdown and issues."""
    report_id: str
    dataset_id: str
    version_id: str = "v0"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    overall_score: float = Field(ge=0.0, le=100.0)
    dimension_scores: DimensionScores
    weights: dict[str, float] = Field(
        default_factory=lambda: {
            "completeness": 0.25,
            "uniqueness": 0.15,
            "validity": 0.20,
            "consistency": 0.15,
            "accuracy_plausibility": 0.15,
            "integrity": 0.10,
        }
    )
    issues: list[QualityIssue] = Field(default_factory=list)
    critical_issues_count: int = 0
    high_issues_count: int = 0
    thresholds: dict[str, float] = Field(default_factory=dict)
    summary_text: str
