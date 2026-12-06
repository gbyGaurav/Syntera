import pytest
from pydantic import ValidationError

from app.schemas.enums import (
    ColumnDataType,
    CriticVerdict,
    ExecutionStatus,
    HumanGate1Status,
    LineageEventType,
    QualityDimension,
    RepairOperationType,
    RiskLevel,
    WorkflowStatus,
)
from app.schemas.lineage import AgentExecution, DatasetVersion, LineageEvent
from app.schemas.profiling import ColumnProfile, DatasetProfile
from app.schemas.quality import DimensionScores, QualityIssue, QualityReport
from app.schemas.readiness import MLReadinessReport
from app.schemas.repair import (
    RepairAlternative,
    RepairRecommendation,
)
from app.schemas.state import WorkflowState
from app.schemas.validation import CriticResult, MetricDelta, ValidationResult


def test_column_and_dataset_profile_valid():
    """Test valid DatasetProfile and ColumnProfile construction."""
    col = ColumnProfile(
        name="age",
        inferred_type=ColumnDataType.NUMERICAL_CONTINUOUS,
        python_type="float64",
        total_count=100,
        null_count=5,
        null_percentage=5.0,
        unique_count=45,
        cardinality_ratio=0.45,
        mean=34.2,
        median=32.0,
        std=8.1,
    )
    assert col.name == "age"
    assert col.null_percentage == 5.0
    assert col.inferred_type == ColumnDataType.NUMERICAL_CONTINUOUS

    profile = DatasetProfile(
        dataset_id="ds_123",
        file_name="users.csv",
        file_size_bytes=1024,
        sha256_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        file_format="csv",
        row_count=100,
        column_count=1,
        columns={"age": col},
        exact_duplicate_rows=2,
        duplicate_row_percentage=2.0,
        memory_usage_mb=0.15,
    )
    assert profile.dataset_id == "ds_123"
    assert profile.columns["age"].name == "age"


def test_column_profile_invalid():
    """Test that invalid bounds raise ValidationError."""
    with pytest.raises(ValidationError):
        # null_percentage must be <= 100
        ColumnProfile(
            name="salary",
            inferred_type=ColumnDataType.NUMERICAL_CONTINUOUS,
            python_type="float64",
            total_count=100,
            null_count=10,
            null_percentage=150.0,  # Invalid
            unique_count=50,
            cardinality_ratio=0.5,
        )


def test_quality_schemas_valid_and_invalid():
    """Test QualityIssue, DimensionScores, and QualityReport schemas."""
    issue = QualityIssue(
        issue_id="iss_01",
        dimension=QualityDimension.COMPLETENESS,
        column="salary",
        severity=RiskLevel.MEDIUM,
        description="7.8% missing values in salary",
        affected_rows=78,
        affected_percentage=7.8,
    )
    assert issue.severity == RiskLevel.MEDIUM

    scores = DimensionScores(
        completeness=92.2,
        uniqueness=98.0,
        validity=88.0,
        consistency=95.0,
        accuracy_plausibility=84.5,
        integrity=100.0,
    )
    assert scores.completeness == 92.2
    assert scores.uniqueness == 98.0
    assert scores.accuracy_plausibility == 84.5
    assert scores.integrity == 100.0

    report = QualityReport(
        report_id="rep_01",
        dataset_id="ds_123",
        overall_score=91.5,
        dimension_scores=scores,
        issues=[issue],
        summary_text="High overall quality with minor missingness.",
    )
    assert report.overall_score == 91.5

    # Invalid dimension score > 100
    with pytest.raises(ValidationError):
        DimensionScores(
            completeness=105.0,
            uniqueness=80.0,
            validity=80.0,
            consistency=80.0,
            accuracy_plausibility=80.0,
            integrity=80.0,
        )


def test_repair_schemas_and_operation_enum():
    """Test RepairRecommendation, RepairPlan, and RepairOperation enum enforcement."""
    # Strict Enum Validation
    assert RepairOperationType.IMPUTE_MISSING == "IMPUTE_MISSING"

    alt = RepairAlternative(
        strategy="median",
        risk=RiskLevel.LOW,
        description="Impute with median value",
        expected_impact="Robust against skew",
    )

    rec = RepairRecommendation(
        recommendation_id="rec_01",
        issue_id="iss_01",
        columns=["salary"],
        operation=RepairOperationType.IMPUTE_MISSING,
        strategy="knn",
        parameters={"k": 5},
        reason="Correlated with experience and role",
        confidence=88.0,
        risk=RiskLevel.MEDIUM,
        expected_impact="Restores salary feature matrix without skew",
        agent_target="MissingValueAgent",
        alternatives=[alt],
    )
    assert rec.operation == RepairOperationType.IMPUTE_MISSING
    assert rec.user_status == HumanGate1Status.PENDING

    # Attempt invalid operation enum
    with pytest.raises(ValidationError):
        RepairRecommendation(
            recommendation_id="rec_invalid",
            issue_id="iss_01",
            columns=["salary"],
            operation="ARBITRARY_PYTHON_EXEC",  # Invalid! Safety guard.
            strategy="exec",
            reason="Illegal",
            confidence=50.0,
            risk=RiskLevel.HIGH,
            expected_impact="None",
            agent_target="InvalidAgent",
        )


def test_validation_and_critic_schemas():
    """Test ValidationResult and CriticResult schemas."""
    delta = MetricDelta(
        metric_name="missing_percentage",
        before_value=12.4,
        after_value=0.0,
        absolute_change=-12.4,
        percentage_change=-100.0,
        improved=True,
    )

    val = ValidationResult(
        validation_id="val_01",
        dataset_id="ds_123",
        input_version="v0",
        validated_version="v1",
        pre_repair_score=68.0,
        post_repair_score=92.0,
        score_delta=24.0,
        metric_deltas=[delta],
        passed_validation=True,
    )
    assert val.score_delta == 24.0
    assert val.passed_validation is True

    critic = CriticResult(
        critic_id="crit_01",
        dataset_id="ds_123",
        target_version="v1",
        verdict=CriticVerdict.PASS,
        risk_score=12.0,
        identified_problems=[],
        critic_reasoning="Zero row loss, variance preserved, KS tests passed.",
    )
    assert critic.verdict == CriticVerdict.PASS
    assert critic.risk_score == 12.0


def test_ml_readiness_and_lineage_schemas():
    """Test MLReadinessReport, DatasetVersion, LineageEvent, AgentExecution."""
    readiness = MLReadinessReport(
        report_id="read_01",
        dataset_id="ds_123",
        version_id="vFinal",
        readiness_score=95.0,
        is_ready_for_training=True,
        checks={"no_missing_values": True, "numerical_features_scaled": True},
        feature_matrix_shape=[1000, 15],
    )
    assert readiness.readiness_score == 95.0

    version = DatasetVersion(
        version_id="ver_01",
        dataset_id="ds_123",
        version_tag="v0",
        file_path="/storage/versions/ds_123/v0.parquet",
        sha256_hash="abc12345",
        row_count=500,
        column_count=10,
    )
    assert version.version_tag == "v0"

    event = LineageEvent(
        event_id="lin_01",
        dataset_id="ds_123",
        event_type=LineageEventType.DATASET_CREATED,
        agent_name="OrchestratorAgent",
        operation="INGEST",
    )
    assert event.event_type == LineageEventType.DATASET_CREATED

    execution = AgentExecution(
        execution_id="exec_01",
        workflow_id="wf_01",
        agent_name="MissingValueAgent",
        operation="IMPUTE_MISSING",
        status=ExecutionStatus.SUCCESS,
        duration_ms=45.2,
    )
    assert execution.status == ExecutionStatus.SUCCESS


def test_workflow_state_schema():
    """Test full WorkflowState schema defaults and structure."""
    state = WorkflowState(
        workflow_id="wf_123",
        dataset_id="ds_123",
        original_file_path="/data/users.csv",
        status=WorkflowStatus.INITIALIZED,
    )
    assert state.workflow_id == "wf_123"
    assert state.current_version == "v0"
    assert state.repair_iteration == 0
    assert state.human_gate_1 == HumanGate1Status.PENDING
    assert state.human_gate_2 == HumanGate1Status.PENDING
