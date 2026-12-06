"""Pydantic schemas and contracts for Phase 8: Downstream ML Evaluation & Comparative Benchmarking.
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.enums import EvaluationOutcome, TaskType


class EvaluationConfig(BaseModel):
    """Configuration for reproducible downstream ML evaluation."""
    target_column: str
    task_type: TaskType | str = TaskType.CLASSIFICATION
    model_name: str = "LogisticRegression"
    cv_folds: int = 5
    random_state: int = 42
    preprocessing_policy: str = "fold_safe_standard_imputation"
    positive_label: Any = None
    scoring_strategy: str = "weighted"


class DatasetAlignmentReport(BaseModel):
    """Structural and semantic alignment between raw baseline (v0) and trusted artifact (vFinal)."""
    raw_row_count: int
    final_row_count: int
    row_difference: int
    row_retention_percentage: float
    raw_feature_count: int
    final_feature_count: int
    added_columns: list[str] = Field(default_factory=list)
    removed_columns: list[str] = Field(default_factory=list)
    common_features: list[str] = Field(default_factory=list)
    encoded_features: list[str] = Field(default_factory=list)
    target_column: str
    target_compatible: bool = True
    target_type_raw: str = ""
    target_type_final: str = ""
    alignment_notes: list[str] = Field(default_factory=list)


class FoldMetric(BaseModel):
    """Evaluation metrics for a single cross-validation fold."""
    fold: int
    metrics: dict[str, float | None]
    train_size: int = 0
    val_size: int = 0


class DatasetEvaluationResult(BaseModel):
    """Performance evaluation result for a specific dataset snapshot."""
    dataset_version: str  # e.g., "v0" or "vFinal"
    version_id: str
    sha256_hash: str
    task_type: str
    model_name: str
    cv_folds: int
    random_state: int
    fold_results: list[FoldMetric] = Field(default_factory=list)
    mean_metrics: dict[str, float] = Field(default_factory=dict)
    std_metrics: dict[str, float] = Field(default_factory=dict)
    feature_count_used: int = 0
    row_count_used: int = 0


class ComparativeEvaluationResult(BaseModel):
    """Side-by-side empirical benchmarking comparison between raw and trusted datasets."""
    raw_result: DatasetEvaluationResult
    final_result: DatasetEvaluationResult
    metric_differences: dict[str, float] = Field(default_factory=dict)
    improvement_percentages: dict[str, float] = Field(default_factory=dict)
    winner_by_metric: dict[str, str] = Field(default_factory=dict)  # "vFinal", "v0", or "TIE"
    overall_conclusion: EvaluationOutcome | str
    conclusion_narrative: str
    academic_notes: list[str] = Field(
        default_factory=lambda: [
            "Evaluations executed under identical models, random seeds, and cross-validation folds.",
            "Preprocessing fitted strictly within training folds to guarantee zero validation leakage.",
            "Results provide empirical evidence of downstream performance under tested baseline models.",
            "Data Quality Score improvements do not mathematically imply downstream performance gains on all tasks.",
        ]
    )


class MLEvaluationResponse(BaseModel):
    """Full API response for downstream ML evaluation."""
    id: str = Field(default_factory=lambda: f"mleval_{uuid.uuid4().hex[:10]}")
    evaluation_id: str | None = None
    dataset_id: str
    raw_version: str = "v0"
    final_version: str = "vFinal"
    target_column: str
    task_type: str
    model_name: str
    cv_folds: int = 5
    random_state: int = 42
    preprocessing_policy: str = "fold_safe_standard_imputation"
    zero_mutation_verified: bool = True
    raw_sha256_pre: str | None = None
    raw_sha256_post: str | None = None
    final_sha256_pre: str | None = None
    final_sha256_post: str | None = None
    config: EvaluationConfig
    alignment: DatasetAlignmentReport
    raw_result: DatasetEvaluationResult
    final_result: DatasetEvaluationResult
    comparison: ComparativeEvaluationResult
    overall_conclusion: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
