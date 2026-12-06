from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class DatasetModel(Base):
    """Uploaded dataset entity."""
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="UPLOADED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    versions: Mapped[list["DatasetVersionModel"]] = relationship(
        "DatasetVersionModel", back_populates="dataset", cascade="all, delete-orphan"
    )
    profiles: Mapped[list["DatasetProfileModel"]] = relationship(
        "DatasetProfileModel", back_populates="dataset", cascade="all, delete-orphan"
    )
    quality_reports: Mapped[list["QualityReportModel"]] = relationship(
        "QualityReportModel", back_populates="dataset", cascade="all, delete-orphan"
    )
    repair_plans: Mapped[list["RepairPlanModel"]] = relationship(
        "RepairPlanModel", back_populates="dataset", cascade="all, delete-orphan"
    )
    readiness_reports: Mapped[list["ReadinessReportModel"]] = relationship(
        "ReadinessReportModel", back_populates="dataset", cascade="all, delete-orphan"
    )
    audit_reports: Mapped[list["AuditReportModel"]] = relationship(
        "AuditReportModel", back_populates="dataset", cascade="all, delete-orphan"
    )
    ml_evaluations: Mapped[list["MLEvaluationModel"]] = relationship(
        "MLEvaluationModel", back_populates="dataset", cascade="all, delete-orphan"
    )
    lineage_events: Mapped[list["LineageEventModel"]] = relationship(
        "LineageEventModel", back_populates="dataset", cascade="all, delete-orphan"
    )


class DatasetVersionModel(Base):
    """Immutable version of a dataset in Parquet format."""
    __tablename__ = "dataset_versions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    version_tag: Mapped[str] = mapped_column(String(32), nullable=False)  # "v0", "v1", "vFinal"
    parent_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parquet_path: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    column_count: Mapped[int] = mapped_column(Integer, nullable=False)
    is_final: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    # Relationships
    dataset: Mapped["DatasetModel"] = relationship("DatasetModel", back_populates="versions")


class DatasetProfileModel(Base):
    """Persisted statistical and structural dataset profile."""
    __tablename__ = "dataset_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    profile_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    dataset: Mapped["DatasetModel"] = relationship("DatasetModel", back_populates="profiles")


class QualityReportModel(Base):
    """Persisted quality assessment report."""
    __tablename__ = "quality_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    dimension_scores: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    issues_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    dataset: Mapped["DatasetModel"] = relationship("DatasetModel", back_populates="quality_reports")


class RepairPlanModel(Base):
    """Persisted repair recommendations plan."""
    __tablename__ = "repair_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    recommendations_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    total_operations: Mapped[int] = mapped_column(Integer, default=0)
    high_risk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    dataset: Mapped["DatasetModel"] = relationship("DatasetModel", back_populates="repair_plans")


class HumanApprovalModel(Base):
    """Audit log of Human Gate 1 or Gate 2 decisions."""
    __tablename__ = "human_approvals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    workflow_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dataset_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    gate_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 or 2
    decision: Mapped[str] = mapped_column(String(32), nullable=False)  # APPROVED, MODIFIED, REJECTED
    reviewer_id: Mapped[str] = mapped_column(String(64), default="human_operator")
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    decided_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class ValidationResultModel(Base):
    """Differential validation result between pre- and post-repair states."""
    __tablename__ = "validation_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    input_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    validated_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    pre_repair_score: Mapped[float] = mapped_column(Float, nullable=False)
    post_repair_score: Mapped[float] = mapped_column(Float, nullable=False)
    score_delta: Mapped[float] = mapped_column(Float, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class CriticReportModel(Base):
    """Persisted adversarial critique report challenging repair safety and plausibility."""
    __tablename__ = "critic_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    validation_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    source_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    repaired_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)  # PASS, WARNING, FAIL
    severity: Mapped[str] = mapped_column(String(32), default="LOW", nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    iteration: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    findings_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class ReadinessReportModel(Base):
    """Persisted ML/DL readiness assessment report."""
    __tablename__ = "readiness_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    overall_status: Mapped[str] = mapped_column(String(32), nullable=False)
    readiness_score: Mapped[float] = mapped_column(Float, nullable=False)
    blocking_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warning_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    report_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    dataset: Mapped["DatasetModel"] = relationship("DatasetModel", back_populates="readiness_reports")


class AgentExecutionModel(Base):
    """Telemetry and execution trace of specialized agents."""
    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    workflow_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    end_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0)
    input_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    output_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rows_affected: Mapped[int] = mapped_column(Integer, default=0)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class LineageEventModel(Base):
    """Append-only lineage record of dataset transformations."""
    __tablename__ = "lineage_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resulting_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    execution_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    dataset: Mapped["DatasetModel"] = relationship("DatasetModel", back_populates="lineage_events")


class AuditReportModel(Base):
    """Persisted audit and governance report manifest."""
    __tablename__ = "audit_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    execution_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    report_version: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)
    report_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    report_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    dataset: Mapped["DatasetModel"] = relationship("DatasetModel", back_populates="audit_reports")


class MLEvaluationModel(Base):
    """Persisted downstream machine-learning evaluation and comparative benchmarking record."""
    __tablename__ = "ml_evaluations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    final_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_column: Mapped[str] = mapped_column(String(128), nullable=False)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    cv_folds: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    random_state: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    preprocessing_policy: Mapped[str] = mapped_column(String(128), nullable=False)

    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    alignment_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    raw_result_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    final_result_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    comparison_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    overall_conclusion: Mapped[str] = mapped_column(String(64), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    dataset: Mapped["DatasetModel"] = relationship("DatasetModel", back_populates="ml_evaluations")

