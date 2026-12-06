"""Tests for Phase 3 RepairPlannerAgent:
Verifies deterministic AI repair planning, explainable recommendations,
encoding planning, ID protection, and canonical dimension alignment.
"""

from datetime import datetime

from app.agents.repair_planner_agent import RepairPlannerAgent
from app.schemas.enums import (
    ColumnDataType,
    HumanGate1Status,
    QualityDimension,
    RepairOperationType,
    RiskLevel,
)
from app.schemas.profiling import ColumnProfile, DatasetProfile
from app.schemas.quality import DimensionScores, QualityIssue, QualityReport
from app.schemas.repair import RepairPlan


def _create_mock_profile() -> DatasetProfile:
    """Helper to construct a comprehensive DatasetProfile covering diverse data quality characteristics."""
    return DatasetProfile(
        dataset_id="ds_test_p3",
        version_id="v0",
        file_name="test_data.csv",
        file_size_bytes=10240,
        sha256_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        file_format="csv",
        created_at=datetime.utcnow(),
        row_count=100,
        column_count=8,
        memory_usage_mb=0.01,
        exact_duplicate_rows=5,
        duplicate_row_percentage=5.0,
        constant_columns=["constant_flag"],
        potential_identifiers=["customer_id"],
        columns={
            "customer_id": ColumnProfile(
                name="customer_id",
                inferred_type=ColumnDataType.IDENTIFIER,
                python_type="int64",
                total_count=100,
                null_count=0,
                null_percentage=0.0,
                unique_count=100,
                cardinality_ratio=1.0,
                is_constant=False,
                is_primary_key_candidate=True,
                is_numeric=True,
                is_categorical=False,
            ),
            "constant_flag": ColumnProfile(
                name="constant_flag",
                inferred_type=ColumnDataType.CATEGORICAL_NOMINAL,
                python_type="object",
                total_count=100,
                null_count=0,
                null_percentage=0.0,
                unique_count=1,
                cardinality_ratio=0.01,
                is_constant=True,
                is_primary_key_candidate=False,
                is_numeric=False,
                is_categorical=True,
                cardinality=1,
                top_categories={"STATIC": 100},
            ),
            "severe_missing_col": ColumnProfile(
                name="severe_missing_col",
                inferred_type=ColumnDataType.NUMERICAL_CONTINUOUS,
                python_type="float64",
                total_count=100,
                null_count=75,
                null_percentage=75.0,
                unique_count=20,
                cardinality_ratio=0.8,
                is_constant=False,
                is_primary_key_candidate=False,
                is_numeric=True,
                is_categorical=False,
                skewness=0.1,
            ),
            "skewed_salary": ColumnProfile(
                name="skewed_salary",
                inferred_type=ColumnDataType.NUMERICAL_CONTINUOUS,
                python_type="float64",
                total_count=100,
                null_count=10,
                null_percentage=10.0,
                unique_count=85,
                cardinality_ratio=0.94,
                is_constant=False,
                is_primary_key_candidate=False,
                is_numeric=True,
                is_categorical=False,
                min=1000.0,
                max=250000.0,
                mean=45000.0,
                std=32000.0,
                skewness=2.8,
                outlier_count_iqr=6,
                outlier_percentage_iqr=6.0,
            ),
            "gender": ColumnProfile(
                name="gender",
                inferred_type=ColumnDataType.CATEGORICAL_NOMINAL,
                python_type="object",
                total_count=100,
                null_count=0,
                null_percentage=0.0,
                unique_count=2,
                cardinality_ratio=0.02,
                is_constant=False,
                is_primary_key_candidate=False,
                is_numeric=False,
                is_categorical=True,
                cardinality=2,
                top_categories={"Male": 52, "Female": 48},
            ),
            "education_level": ColumnProfile(
                name="education_level",
                inferred_type=ColumnDataType.CATEGORICAL_ORDINAL,
                python_type="object",
                total_count=100,
                null_count=0,
                null_percentage=0.0,
                unique_count=3,
                cardinality_ratio=0.03,
                is_constant=False,
                is_primary_key_candidate=False,
                is_numeric=False,
                is_categorical=True,
                cardinality=3,
                top_categories={"HighSchool": 30, "Bachelor": 50, "Master": 20},
            ),
            "department": ColumnProfile(
                name="department",
                inferred_type=ColumnDataType.CATEGORICAL_NOMINAL,
                python_type="object",
                total_count=100,
                null_count=0,
                null_percentage=0.0,
                unique_count=4,
                cardinality_ratio=0.04,
                is_constant=False,
                is_primary_key_candidate=False,
                is_numeric=False,
                is_categorical=True,
                cardinality=4,
                top_categories={"Sales": 40, "sales": 5, "HR": 25, "Engineering": 30},
            ),
            "postal_code": ColumnProfile(
                name="postal_code",
                inferred_type=ColumnDataType.CATEGORICAL_NOMINAL,
                python_type="object",
                total_count=100,
                null_count=0,
                null_percentage=0.0,
                unique_count=25,
                cardinality_ratio=0.25,
                is_constant=False,
                is_primary_key_candidate=False,
                is_numeric=False,
                is_categorical=True,
                cardinality=25,
            ),
        },
    )


def _create_mock_quality_report() -> QualityReport:
    """Helper to construct a corresponding QualityReport."""
    return QualityReport(
        report_id="qr_test_p3",
        dataset_id="ds_test_p3",
        version_id="v0",
        created_at=datetime.utcnow(),
        overall_score=72.5,
        dimension_scores=DimensionScores(
            completeness=70.0,
            uniqueness=95.0,
            validity=98.0,
            consistency=85.0,
            accuracy_plausibility=80.0,
            integrity=78.0,
        ),
        issues=[
            QualityIssue(
                issue_id="iss_1",
                dimension=QualityDimension.UNIQUENESS,
                severity=RiskLevel.MEDIUM,
                column=None,
                description="5 duplicate rows detected",
                metric="duplicate_row_percentage",
                observed_value=5.0,
                suggested_remedy="Deduplicate rows preserving first occurrence.",
            )
        ],
        critical_issues_count=0,
        high_issues_count=1,
        summary_text="Quality assessment identified issues across multiple dimensions.",
    )


def test_repair_planner_agent_initialization():
    """Verify RepairPlannerAgent identity, attributes, and BaseAgent inheritance."""
    planner = RepairPlannerAgent()
    assert planner.name == "RepairPlannerAgent"
    assert "explainable AI repair" in planner.description
    assert planner.default_operation == "PLAN_REPAIRS"


def test_plan_repairs_canonical_dimensions_alignment():
    """Verify that every generated repair operation belongs strictly to the 6 canonical dimensions."""
    profile = _create_mock_profile()
    quality = _create_mock_quality_report()
    planner = RepairPlannerAgent()

    plan = planner.plan_repairs(profile, quality)
    assert isinstance(plan, RepairPlan)
    assert plan.total_operations > 0
    assert plan.status == HumanGate1Status.PENDING

    canonical_dims = {
        QualityDimension.COMPLETENESS,
        QualityDimension.UNIQUENESS,
        QualityDimension.VALIDITY,
        QualityDimension.CONSISTENCY,
        QualityDimension.ACCURACY_PLAUSIBILITY,
        QualityDimension.INTEGRITY,
    }

    for op in plan.operations:
        assert op.quality_dimension in canonical_dims, f"Invalid dimension: {op.quality_dimension}"
        assert str(op.quality_dimension) not in ("OUTLIER_QUALITY", "SCHEMA_QUALITY")
        # Assert explainability fields
        assert op.operation_id
        assert op.reason
        assert op.evidence
        assert op.expected_effect
        assert op.strategy
        assert op.risk_level in (RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL)
        assert op.execution_agent


def test_uniqueness_repair_operation():
    """Verify duplicate row detection generates DUPLICATE_REMOVAL with first priority."""
    profile = _create_mock_profile()
    quality = _create_mock_quality_report()
    planner = RepairPlannerAgent()

    plan = planner.plan_repairs(profile, quality)
    dup_ops = [op for op in plan.operations if op.operation_type == RepairOperationType.DUPLICATE_REMOVAL]
    assert len(dup_ops) == 1
    op = dup_ops[0]
    assert op.quality_dimension == QualityDimension.UNIQUENESS
    assert op.proposed_parameters == {"keep": "first"}
    assert op.execution_agent == "DuplicateAgent"
    assert op.priority == RiskLevel.CRITICAL
    assert len(op.alternatives) >= 1
    assert op.alternatives[0].strategy == "flag_duplicates_only"


def test_completeness_missingness_strategies():
    """Verify missing value strategies: high missingness (>50%) recommends column drop,
    while skewed numerical features recommend median imputation.
    """
    profile = _create_mock_profile()
    quality = _create_mock_quality_report()
    planner = RepairPlannerAgent()

    plan = planner.plan_repairs(profile, quality)

    # Severe missingness column (75%)
    drop_ops = [
        op for op in plan.operations
        if op.operation_type == RepairOperationType.MISSING_VALUE_COLUMN_DROP
        and "severe_missing_col" in op.target_columns
    ]
    assert len(drop_ops) == 1
    assert drop_ops[0].risk_level == RiskLevel.HIGH
    assert drop_ops[0].risk_details.data_loss_risk is True

    # Skewed numerical column (10% missing, skewness=2.8) -> median imputation
    impute_ops = [
        op for op in plan.operations
        if op.operation_type == RepairOperationType.MISSING_VALUE_IMPUTATION
        and "skewed_salary" in op.target_columns
    ]
    assert len(impute_ops) == 1
    assert impute_ops[0].strategy == "median"
    assert impute_ops[0].proposed_parameters == {"strategy": "median"}


def test_accuracy_plausibility_and_transformations():
    """Verify that outliers trigger statistical plausibility review (winsorization)
    and severe skewness recommends variance-stabilizing transformation.
    """
    profile = _create_mock_profile()
    quality = _create_mock_quality_report()
    planner = RepairPlannerAgent()

    plan = planner.plan_repairs(profile, quality)

    # Outlier handling for skewed_salary (6% outliers)
    outlier_ops = [
        op for op in plan.operations
        if op.operation_type == RepairOperationType.OUTLIER_HANDLING
        and "skewed_salary" in op.target_columns
    ]
    assert len(outlier_ops) == 1
    assert outlier_ops[0].quality_dimension == QualityDimension.ACCURACY_PLAUSIBILITY
    assert outlier_ops[0].strategy == "winsorize_percentiles"
    assert any(alt.strategy == "retain_and_robust_scale" for alt in outlier_ops[0].alternatives)

    # Skewness transformation for skewed_salary (skewness = 2.8, min >= 0)
    skew_ops = [
        op for op in plan.operations
        if op.operation_type == RepairOperationType.ROBUST_TRANSFORMATION
        and "skewed_salary" in op.target_columns
    ]
    assert len(skew_ops) == 1
    assert skew_ops[0].strategy == "log1p"


def test_integrity_safeguards_constant_and_id_columns():
    """Verify that zero-variance columns are scheduled for removal and ID columns
    are strictly excluded from feature encoding.
    """
    profile = _create_mock_profile()
    quality = _create_mock_quality_report()
    planner = RepairPlannerAgent()

    plan = planner.plan_repairs(profile, quality)

    # Constant column removal
    const_ops = [
        op for op in plan.operations
        if op.operation_type == RepairOperationType.CONSTANT_COLUMN_REMOVAL
        and "constant_flag" in op.target_columns
    ]
    assert len(const_ops) == 1
    assert const_ops[0].quality_dimension == QualityDimension.INTEGRITY

    # Identifier column protection
    id_ops = [
        op for op in plan.operations
        if op.operation_type == RepairOperationType.ID_COLUMN_REVIEW
        and "customer_id" in op.target_columns
    ]
    assert len(id_ops) == 1
    assert id_ops[0].strategy == "exclude_from_features"
    assert id_ops[0].proposed_parameters.get("exclude_from_features") is True

    # Crucially ensure customer_id and constant_flag are NEVER assigned encoding operations!
    encoding_ops = [
        op for op in plan.operations
        if op.operation_type in (
            RepairOperationType.BINARY_ENCODING,
            RepairOperationType.ONE_HOT_ENCODING,
            RepairOperationType.ORDINAL_ENCODING,
            RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW,
        )
    ]
    for enc_op in encoding_ops:
        assert "customer_id" not in enc_op.target_columns, "customer_id should never be encoded!"
        assert "constant_flag" not in enc_op.target_columns, "constant_flag should never be encoded!"


def test_ml_encoding_planning_rules():
    """Verify ML encoding classification rules:
    - Binary (cardinality == 2) -> BINARY_ENCODING
    - Low-cardinality nominal -> ONE_HOT_ENCODING
    - Low-cardinality ordinal candidate (name contains 'level') -> ORDINAL_ENCODING with review requirement
    - High cardinality (> 10) -> HIGH_CARDINALITY_ENCODING_REVIEW with leakage warning
    """
    profile = _create_mock_profile()
    quality = _create_mock_quality_report()
    planner = RepairPlannerAgent()

    plan = planner.plan_repairs(profile, quality)

    # Binary encoding: gender (cardinality 2)
    bin_ops = [op for op in plan.operations if op.operation_type == RepairOperationType.BINARY_ENCODING]
    assert len(bin_ops) == 1
    assert "gender" in bin_ops[0].target_columns
    assert bin_ops[0].proposed_parameters.get("drop_first") is True

    # Ordinal encoding candidate: education_level (cardinality 3, keyword 'level')
    ord_ops = [op for op in plan.operations if op.operation_type == RepairOperationType.ORDINAL_ENCODING]
    assert len(ord_ops) == 1
    assert "education_level" in ord_ops[0].target_columns
    assert ord_ops[0].strategy == "ordinal_human_review_required"
    assert ord_ops[0].proposed_parameters.get("requires_ordering_definition") is True

    # One-hot encoding: department (cardinality 4, nominal)
    ohe_ops = [op for op in plan.operations if op.operation_type == RepairOperationType.ONE_HOT_ENCODING]
    assert len(ohe_ops) == 1
    assert "department" in ohe_ops[0].target_columns
    assert ohe_ops[0].proposed_parameters.get("handle_unknown") == "ignore"

    # High-cardinality review: postal_code (cardinality 25)
    hc_ops = [op for op in plan.operations if op.operation_type == RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW]
    assert len(hc_ops) == 1
    assert "postal_code" in hc_ops[0].target_columns
    assert hc_ops[0].risk_level == RiskLevel.HIGH
    assert hc_ops[0].risk_details.leakage_risk is True


def test_immutability_during_repair_planning():
    """Verify that repair planning does not mutate profile or input data structures."""
    profile = _create_mock_profile()
    quality = _create_mock_quality_report()
    planner = RepairPlannerAgent()

    profile_dump_before = profile.model_dump()
    quality_dump_before = quality.model_dump()

    plan = planner.plan_repairs(profile, quality)
    assert plan is not None

    # Assert deep equality of profile and quality report before and after
    assert profile.model_dump() == profile_dump_before
    assert quality.model_dump() == quality_dump_before


def test_dependency_graph_in_repair_operations():
    """Verify that downstream operations depend on prerequisite operations
    such as duplicate removal and validity correction.
    """
    profile = _create_mock_profile()
    quality = _create_mock_quality_report()
    planner = RepairPlannerAgent()

    plan = planner.plan_repairs(profile, quality)

    dup_op = next(op for op in plan.operations if op.operation_type == RepairOperationType.DUPLICATE_REMOVAL)
    assert dup_op.depends_on == []

    # Missing value operations should list duplicate_removal in depends_on
    missing_ops = [op for op in plan.operations if op.operation_type in (
        RepairOperationType.MISSING_VALUE_IMPUTATION,
        RepairOperationType.MISSING_VALUE_COLUMN_DROP,
    )]
    for m_op in missing_ops:
        assert dup_op.operation_id in m_op.depends_on, f"Op {m_op.operation_type} must depend on duplicate removal"


def test_symmetric_vs_skewed_imputation():
    """Verify symmetric numerical columns recommend mean, whereas skewed recommend median."""
    profile = _create_mock_profile()
    quality = _create_mock_quality_report()

    # Add a symmetric numerical column with moderate missingness
    profile.columns["symmetric_metric"] = ColumnProfile(
        name="symmetric_metric",
        inferred_type=ColumnDataType.NUMERICAL_CONTINUOUS,
        python_type="float64",
        total_count=100,
        null_count=10,
        null_percentage=10.0,
        unique_count=80,
        cardinality_ratio=0.8,
        is_constant=False,
        is_primary_key_candidate=False,
        is_numeric=True,
        is_categorical=False,
        skewness=0.05,  # Approximately symmetric (|skewness| < 1.0)
    )

    planner = RepairPlannerAgent()
    plan = planner.plan_repairs(profile, quality)

    sym_op = next(
        op for op in plan.operations
        if op.operation_type == RepairOperationType.MISSING_VALUE_IMPUTATION
        and "symmetric_metric" in op.target_columns
    )
    assert sym_op.strategy == "mean"
    assert sym_op.proposed_parameters == {"strategy": "mean"}

    skew_op = next(
        op for op in plan.operations
        if op.operation_type == RepairOperationType.MISSING_VALUE_IMPUTATION
        and "skewed_salary" in op.target_columns
    )
    assert skew_op.strategy == "median"
    assert skew_op.proposed_parameters == {"strategy": "median"}

