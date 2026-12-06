"""Unit tests for Phase 5 ValidationAgent:
Verifies shape comparisons, all six canonical quality dimensions, deterministic
distribution preservation (Wasserstein, KS test), categorical encoding verification,
and strict non-mutation immutability.
"""

import numpy as np
import pandas as pd

from app.agents.validation_agent import ValidationAgent
from app.schemas.enums import QualityDimension, ValidationStatus
from app.schemas.repair import EncodingMetadata, RepairExecutionResult, RepairPlanExecutionSummary


def test_validation_agent_shape_comparison():
    agent = ValidationAgent()
    df_b = pd.DataFrame({"a": [1, 2, 3, 4, 5], "b": [10, 20, 30, 40, 50]})
    df_a = pd.DataFrame({"a": [1, 2, 3, 4], "b": [10, 20, 30, 40], "c": [100, 200, 300, 400]})

    report = agent.validate(df_b, df_a, dataset_id="ds_shape_test")

    assert report.shape_comparison.rows_before == 5
    assert report.shape_comparison.rows_after == 4
    assert report.shape_comparison.row_delta == -1
    assert report.shape_comparison.row_loss_percentage == 20.0
    assert report.shape_comparison.columns_before == 2
    assert report.shape_comparison.columns_after == 3
    assert report.shape_comparison.column_delta == 1
    assert report.shape_comparison.column_growth_percentage == 50.0


def test_validation_agent_all_six_canonical_dimensions():
    agent = ValidationAgent()
    # Before: missing values, duplicates, infs, inconsistent case, outliers, constant cols
    df_b = pd.DataFrame({
        "id": [1, 2, 3, 4, 5, 5],
        "category": ["Male", "male", "Female", "female", "Male", "Male"],
        "age": [25.0, np.nan, 30.0, 35.0, 150.0, 150.0],
        "val": [1.0, 2.0, np.inf, 4.0, 5.0, 5.0],
        "const": [1, 1, 1, 1, 1, 1],
    })

    # After: cleaned, deduplicated, imputed, finite, normalized, constant dropped
    df_a = pd.DataFrame({
        "id": [1, 2, 3, 4, 5],
        "category": ["male", "male", "female", "female", "male"],
        "age": [25.0, 30.0, 30.0, 35.0, 35.0],  # imputed & capped
        "val": [1.0, 2.0, 3.0, 4.0, 5.0],  # inf removed
    })

    report = agent.validate(df_b, df_a, dataset_id="ds_dims_test")

    # Verify all 6 canonical dimensions exist in results
    dim_names = {dr.dimension for dr in report.dimension_results}
    assert QualityDimension.COMPLETENESS in dim_names
    assert QualityDimension.UNIQUENESS in dim_names
    assert QualityDimension.VALIDITY in dim_names
    assert QualityDimension.CONSISTENCY in dim_names
    assert QualityDimension.ACCURACY_PLAUSIBILITY in dim_names
    assert QualityDimension.INTEGRITY in dim_names

    # Assert no obsolete dimensions
    assert "outlier_quality" not in [d.value for d in dim_names]
    assert "schema_quality" not in [d.value for d in dim_names]

    # Verify score lift
    assert report.post_repair_score >= report.pre_repair_score
    assert report.overall_status in (ValidationStatus.PASS, ValidationStatus.PASS_WITH_WARNINGS)


def test_validation_agent_distribution_preservation():
    agent = ValidationAgent()
    np.random.seed(42)
    # Both drawn from identical distribution -> shift should be minimal
    vals_b = np.random.normal(loc=50.0, scale=10.0, size=200)
    vals_a = np.random.normal(loc=50.2, scale=9.9, size=200)

    df_b = pd.DataFrame({"metric": vals_b})
    df_a = pd.DataFrame({"metric": vals_a})

    report = agent.validate(df_b, df_a, dataset_id="ds_dist_test")

    assert len(report.distribution_results) == 1
    dist = report.distribution_results[0]
    assert dist.column == "metric"
    assert dist.mean_shift_sigma < 0.2  # Very low shift
    assert dist.wasserstein_distance < 2.0
    assert dist.ks_statistic < 0.2
    assert dist.status == ValidationStatus.PASS


def test_validation_agent_encoding_verification():
    agent = ValidationAgent()
    df_b = pd.DataFrame({"gender": ["M", "F", "M", "F"], "target": [1, 0, 1, 0]})
    # Encoded into binary 0/1
    df_a = pd.DataFrame({"gender": [1, 0, 1, 0], "target": [1, 0, 1, 0]})

    summary = RepairPlanExecutionSummary(
        dataset_id="ds_enc_val",
        plan_id="plan_enc_val",
        source_version="v0",
        resulting_version="v1",
        status="SUCCESS",
        total_operations=1,
        executed_operations=1,
        blocked_operations=0,
        failed_operations=0,
        rows_before=4,
        rows_after=4,
        columns_before=2,
        columns_after=2,
        duration_ms=10.0,
        operation_results=[
            RepairExecutionResult(
                operation_id="op_enc_1",
                agent_name="EncodingAgent",
                operation_type="BINARY_ENCODING",
                success=True,
                status="SUCCESS",
                rows_before=4,
                rows_after=4,
                columns_before=2,
                columns_after=2,
                affected_columns=["gender"],
                generated_columns=["gender"],
                changes_summary="Binary encoded gender to {F: 0, M: 1}",
                encoding_metadata=EncodingMetadata(
                    original_column="gender",
                    encoding_strategy="BINARY_ENCODING",
                    category_mapping={"F": 0, "M": 1},
                    generated_columns=["gender"],
                ),
            )
        ],
        warnings=[],
        executed_at="2026-10-04T12:00:00",
    )

    report = agent.validate(df_b, df_a, dataset_id="ds_enc_val", execution_summary=summary)

    assert len(report.encoding_results) == 1
    enc = report.encoding_results[0]
    assert enc.column == "gender"
    assert enc.encoding_type == "BINARY_ENCODING"
    assert enc.all_values_valid is True
    assert enc.has_accidental_index is False
    assert enc.status == ValidationStatus.PASS


def test_validation_agent_strict_immutability():
    """Ensure ValidationAgent never mutates input DataFrames."""
    agent = ValidationAgent()
    df_b = pd.DataFrame({"val": [1.0, 2.0, np.nan, 4.0]})
    df_a = pd.DataFrame({"val": [1.0, 2.0, 2.5, 4.0]})

    b_before_copy = df_b.copy()
    a_before_copy = df_a.copy()

    agent.validate(df_b, df_a, dataset_id="ds_immut_test")

    pd.testing.assert_frame_equal(df_b, b_before_copy)
    pd.testing.assert_frame_equal(df_a, a_before_copy)
