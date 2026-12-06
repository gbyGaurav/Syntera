"""Comprehensive unit tests for Phase 4 specialized deterministic repair agents:
- MissingValueAgent
- DuplicateAgent
- EncodingAgent
- OutlierAgent
- TransformationAgent
- FeatureProcessingAgent
"""

import numpy as np
import pandas as pd
import pytest

from app.agents.duplicate_agent import DuplicateAgent
from app.agents.encoding_agent import EncodingAgent
from app.agents.feature_processing_agent import FeatureProcessingAgent
from app.agents.missing_value_agent import MissingValueAgent
from app.agents.outlier_agent import OutlierAgent
from app.agents.transformation_agent import TransformationAgent
from app.schemas.enums import ExecutionStatus, QualityDimension, RepairOperationType, RiskLevel
from app.schemas.repair import RepairOperation


def _make_op(
    op_type: RepairOperationType,
    target_columns: list[str],
    strategy: str = "",
    parameters: dict | None = None,
    dimension: QualityDimension = QualityDimension.COMPLETENESS,
) -> RepairOperation:
    """Helper to instantiate test RepairOperation."""
    return RepairOperation(
        operation_id=f"op_{op_type.value.lower()}_test",
        quality_dimension=dimension,
        operation_type=op_type,
        target_columns=target_columns,
        strategy=strategy,
        reason="Unit test execution verification.",
        evidence="Observed test defect.",
        proposed_parameters=parameters or {},
        risk_level=RiskLevel.LOW,
        execution_agent="TestAgent",
    )


# =============================================================================
# 1. MissingValueAgent Tests
# =============================================================================

def test_missing_value_numeric_median_imputation():
    """Verify median imputation on skewed numerical column."""
    df = pd.DataFrame({"salary": [10.0, 20.0, np.nan, 100.0, 50.0]})
    df_orig = df.copy()
    agent = MissingValueAgent()

    op = _make_op(
        op_type=RepairOperationType.MISSING_VALUE_IMPUTATION,
        target_columns=["salary"],
        strategy="median",
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert res.status == ExecutionStatus.SUCCESS
    assert transformed_df["salary"].isna().sum() == 0
    # Median of [10, 20, 50, 100] is 35.0
    assert transformed_df["salary"].iloc[2] == 35.0
    # Immutability check on input df
    assert df.equals(df_orig)


def test_missing_value_numeric_mean_imputation():
    """Verify mean imputation on symmetric numerical column."""
    df = pd.DataFrame({"score": [10.0, 20.0, np.nan, 30.0]})
    agent = MissingValueAgent()

    op = _make_op(
        op_type=RepairOperationType.MISSING_VALUE_IMPUTATION,
        target_columns=["score"],
        strategy="mean",
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert transformed_df["score"].isna().sum() == 0
    # Mean of [10, 20, 30] is 20.0
    assert transformed_df["score"].iloc[2] == 20.0


def test_missing_value_categorical_mode_imputation():
    """Verify mode imputation on categorical column."""
    df = pd.DataFrame({"city": ["Paris", "Tokyo", np.nan, "Paris", "London"]})
    agent = MissingValueAgent()

    op = _make_op(
        op_type=RepairOperationType.MISSING_VALUE_IMPUTATION,
        target_columns=["city"],
        strategy="mode",
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert transformed_df["city"].isna().sum() == 0
    assert transformed_df["city"].iloc[2] == "Paris"


def test_missing_value_column_drop():
    """Verify severe missingness column drop."""
    df = pd.DataFrame({"a": [1, 2, 3], "severe_missing": [np.nan, np.nan, 3]})
    agent = MissingValueAgent()

    op = _make_op(
        op_type=RepairOperationType.MISSING_VALUE_COLUMN_DROP,
        target_columns=["severe_missing"],
        strategy="drop_column",
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert "severe_missing" not in transformed_df.columns
    assert len(transformed_df.columns) == 1
    assert res.columns_after == 1


def test_missing_value_row_drop():
    """Verify row drop on target columns with missing entries."""
    df = pd.DataFrame({"id": [1, 2, 3, 4], "val": [10.0, np.nan, 30.0, np.nan]})
    agent = MissingValueAgent()

    op = _make_op(
        op_type=RepairOperationType.MISSING_VALUE_ROW_DROP,
        target_columns=["val"],
        strategy="drop_rows",
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert len(transformed_df) == 2
    assert res.metrics["rows_dropped"] == 2


def test_missing_value_invalid_type_error():
    """Verify median imputation on string column fails with clean structured error."""
    df = pd.DataFrame({"name": ["Alice", None, "Bob"]})
    agent = MissingValueAgent()

    op = _make_op(
        op_type=RepairOperationType.MISSING_VALUE_IMPUTATION,
        target_columns=["name"],
        strategy="median",
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is False
    assert res.status == ExecutionStatus.FAILED
    assert res.error_code == "INVALID_INPUT_TYPE"


# =============================================================================
# 2. DuplicateAgent Tests
# =============================================================================

def test_duplicate_removal_keep_first():
    """Verify exact duplicate removal preserving first occurrence."""
    df = pd.DataFrame({
        "id": [1, 2, 2, 3],
        "name": ["A", "B", "B", "C"],
    })
    df_orig = df.copy()
    agent = DuplicateAgent()

    op = _make_op(
        op_type=RepairOperationType.DUPLICATE_REMOVAL,
        target_columns=[],
        strategy="drop_exact_duplicates",
        parameters={"keep": "first"},
        dimension=QualityDimension.UNIQUENESS,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert len(transformed_df) == 3
    assert res.metrics["duplicates_removed"] == 1
    assert df.equals(df_orig)


def test_duplicate_flag_duplicates_only():
    """Verify flag_duplicates_only adds _is_duplicate column without dropping rows."""
    df = pd.DataFrame({"x": [1, 2, 2, 3]})
    agent = DuplicateAgent()

    op = _make_op(
        op_type=RepairOperationType.DUPLICATE_REMOVAL,
        target_columns=[],
        strategy="flag_duplicates_only",
        parameters={"add_indicator_column": True},
        dimension=QualityDimension.UNIQUENESS,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert len(transformed_df) == 4
    assert "_is_duplicate" in transformed_df.columns
    assert transformed_df["_is_duplicate"].sum() == 1


# =============================================================================
# 3. EncodingAgent Tests (First-Class Phase 4 Component)
# =============================================================================

def test_binary_encoding_success():
    """Verify binary encoding transforms 2 categories to 0 and 1 with recorded mapping."""
    df = pd.DataFrame({"gender": ["Male", "Female", "Female", "Male", "Female"]})
    agent = EncodingAgent()

    op = _make_op(
        op_type=RepairOperationType.BINARY_ENCODING,
        target_columns=["gender"],
        strategy="binary_mapping",
        parameters={"drop_first": True},
        dimension=QualityDimension.CONSISTENCY,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert pd.api.types.is_numeric_dtype(transformed_df["gender"])
    assert set(transformed_df["gender"].unique()).issubset({0, 1})
    assert res.encoding_metadata is not None
    assert res.encoding_metadata.encoding_strategy == "binary"
    assert "Male" in res.encoding_metadata.category_mapping
    assert "Female" in res.encoding_metadata.category_mapping


def test_binary_encoding_invalid_cardinality():
    """Verify binary encoding on 3 categories fails cleanly with INVALID_INPUT_TYPE."""
    df = pd.DataFrame({"category": ["A", "B", "C", "A"]})
    agent = EncodingAgent()

    op = _make_op(
        op_type=RepairOperationType.BINARY_ENCODING,
        target_columns=["category"],
        strategy="binary_mapping",
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is False
    assert res.status == ExecutionStatus.FAILED
    assert res.error_code == "INVALID_INPUT_TYPE"


def test_one_hot_encoding_nominal():
    """Verify one-hot encoding expands low-cardinality nominal into unique binary indicators."""
    df = pd.DataFrame({"dept": ["Sales", "HR", "Engineering", "Sales"]})
    agent = EncodingAgent()

    op = _make_op(
        op_type=RepairOperationType.ONE_HOT_ENCODING,
        target_columns=["dept"],
        strategy="one_hot_encoding",
        parameters={"drop_first": False, "handle_unknown": "ignore"},
        dimension=QualityDimension.CONSISTENCY,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert "dept" not in transformed_df.columns
    assert "dept_Sales" in transformed_df.columns
    assert "dept_HR" in transformed_df.columns
    assert "dept_Engineering" in transformed_df.columns
    assert res.encoding_metadata.dimensionality_change == 2  # 3 dummy cols minus 1 original
    assert res.columns_after == 3


def test_ordinal_encoding_blocked_when_ordering_missing():
    """Guardrail: Verify ordinal encoding is strictly BLOCKED if explicit ordering is missing."""
    df = pd.DataFrame({"education": ["Bachelor", "Master", "PhD", "HighSchool"]})
    agent = EncodingAgent()

    op = _make_op(
        op_type=RepairOperationType.ORDINAL_ENCODING,
        target_columns=["education"],
        strategy="ordinal_human_review_required",
        parameters={"requires_ordering_definition": True},
        dimension=QualityDimension.CONSISTENCY,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is False
    assert res.status == ExecutionStatus.BLOCKED
    assert res.error_code == "ORDINAL_ORDER_MISSING"
    assert "education" in transformed_df.columns  # Column unmodified


def test_ordinal_encoding_with_approved_explicit_order():
    """Verify ordinal encoding executes when explicit ranking list is provided."""
    df = pd.DataFrame({"tier": ["Bronze", "Gold", "Silver", "Bronze", "Gold"]})
    agent = EncodingAgent()

    op = _make_op(
        op_type=RepairOperationType.ORDINAL_ENCODING,
        target_columns=["tier"],
        strategy="ordinal_explicit",
        parameters={"order": ["Bronze", "Silver", "Gold"]},
        dimension=QualityDimension.CONSISTENCY,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert pd.api.types.is_numeric_dtype(transformed_df["tier"])
    assert transformed_df["tier"].iloc[0] == 0  # Bronze
    assert transformed_df["tier"].iloc[1] == 2  # Gold
    assert transformed_df["tier"].iloc[2] == 1  # Silver


def test_high_cardinality_protection_and_frequency_encoding():
    """Guardrail: Verify high cardinality is protected from blind one-hot explosion."""
    df = pd.DataFrame({"zip": [f"ZIP_{i}" for i in range(50)]})
    agent = EncodingAgent()

    # 1. Blind high cardinality without strategy -> REVIEW_REQUIRED
    op_review = _make_op(
        op_type=RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW,
        target_columns=["zip"],
        strategy="review_required",
        dimension=QualityDimension.CONSISTENCY,
    )
    _, res_review = agent.execute_repair(df, op_review)
    assert res_review.success is False
    assert res_review.status == ExecutionStatus.REVIEW_REQUIRED

    # 2. Approved frequency encoding strategy -> succeeds without feature explosion
    op_freq = _make_op(
        op_type=RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW,
        target_columns=["zip"],
        strategy="frequency",
        parameters={"strategy": "frequency"},
        dimension=QualityDimension.CONSISTENCY,
    )
    transformed_df, res_freq = agent.execute_repair(df, op_freq)
    assert res_freq.success is True
    assert "zip_freq" in transformed_df.columns
    assert len(transformed_df.columns) == 1  # 0 dimensional explosion


def test_target_encoding_unsupported_leakage_guard():
    """Guardrail: Verify target encoding is blocked in Phase 4 to prevent target leakage."""
    df = pd.DataFrame({"cat": ["A", "B", "A"], "target": [1, 0, 1]})
    agent = EncodingAgent()

    op = _make_op(
        op_type=RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW,
        target_columns=["cat"],
        strategy="target_encoding",
        parameters={"strategy": "target"},
    )
    _, res = agent.execute_repair(df, op)
    assert res.success is False
    assert res.status == ExecutionStatus.BLOCKED
    assert res.error_code == "UNSUPPORTED_OPERATION"


def test_id_column_protection_from_encoding():
    """Guardrail: Verify ID columns are protected and excluded from feature encoding."""
    df = pd.DataFrame({"customer_id": [101, 102, 103, 104], "val": [1, 2, 3, 4]})
    agent = EncodingAgent()

    op = _make_op(
        op_type=RepairOperationType.ID_COLUMN_REVIEW,
        target_columns=["customer_id"],
        strategy="exclude_from_features",
        parameters={"exclude_from_features": True},
        dimension=QualityDimension.INTEGRITY,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert "customer_id" in transformed_df.columns  # Preserved as metadata
    assert len(transformed_df.columns) == 2


# =============================================================================
# 4. OutlierAgent Tests
# =============================================================================

def test_outlier_winsorization():
    """Verify percentile winsorization caps extreme values without dropping records."""
    df = pd.DataFrame({"income": [1000.0, 2000.0, 3000.0, 4000.0, 500000.0]})
    agent = OutlierAgent()

    op = _make_op(
        op_type=RepairOperationType.OUTLIER_HANDLING,
        target_columns=["income"],
        strategy="winsorize_percentiles",
        parameters={"lower_quantile": 0.05, "upper_quantile": 0.95},
        dimension=QualityDimension.ACCURACY_PLAUSIBILITY,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert len(transformed_df) == 5  # No rows dropped
    assert transformed_df["income"].max() < 500000.0


def test_outlier_log1p_transformation_and_negative_guard():
    """Verify log1p transformation succeeds on positive values and blocks on negative values."""
    agent = OutlierAgent()

    # 1. Non-negative values -> succeeds
    df_pos = pd.DataFrame({"skewed_feature": [0.0, 10.0, 100.0, 1000.0]})
    op_pos = _make_op(
        op_type=RepairOperationType.ROBUST_TRANSFORMATION,
        target_columns=["skewed_feature"],
        strategy="log1p",
        dimension=QualityDimension.ACCURACY_PLAUSIBILITY,
    )
    transformed_df, res_pos = agent.execute_repair(df_pos, op_pos)
    assert res_pos.success is True
    assert transformed_df["skewed_feature"].iloc[0] == 0.0
    assert transformed_df["skewed_feature"].iloc[3] == pytest.approx(np.log1p(1000.0))

    # 2. Negative values -> BLOCKED
    df_neg = pd.DataFrame({"neg_feature": [-5.0, 10.0, 20.0]})
    op_neg = _make_op(
        op_type=RepairOperationType.ROBUST_TRANSFORMATION,
        target_columns=["neg_feature"],
        strategy="log1p",
    )
    _, res_neg = agent.execute_repair(df_neg, op_neg)
    assert res_neg.success is False
    assert res_neg.status == ExecutionStatus.BLOCKED
    assert res_neg.error_code == "BLOCKED_INVALID_INPUT"


# =============================================================================
# 5. TransformationAgent Tests
# =============================================================================

def test_transformation_infinity_coercion():
    """Verify infinite floating-point values are coerced to NaN."""
    df = pd.DataFrame({"x": [1.0, np.inf, 3.0, -np.inf, 5.0]})
    agent = TransformationAgent()

    op = _make_op(
        op_type=RepairOperationType.INVALID_VALUE_HANDLING,
        target_columns=["x"],
        strategy="replace_with_nan_and_impute",
        dimension=QualityDimension.VALIDITY,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert np.isinf(transformed_df["x"]).sum() == 0
    assert transformed_df["x"].isna().sum() == 2
    assert res.metrics["infinite_values_coerced"] == 2


def test_transformation_category_normalization():
    """Verify string normalization (trimming whitespace and lowercase)."""
    df = pd.DataFrame({"country": [" USA ", "usa", "Usa", "CANADA"]})
    agent = TransformationAgent()

    op = _make_op(
        op_type=RepairOperationType.CATEGORY_NORMALIZATION,
        target_columns=["country"],
        strategy="lower_strip",
        dimension=QualityDimension.CONSISTENCY,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert list(transformed_df["country"]) == ["usa", "usa", "usa", "canada"]


# =============================================================================
# 6. FeatureProcessingAgent Tests
# =============================================================================

def test_feature_processing_constant_column_removal():
    """Verify zero-variance constant column is removed."""
    df = pd.DataFrame({"id": [1, 2, 3], "static_col": ["CONST", "CONST", "CONST"]})
    agent = FeatureProcessingAgent()

    op = _make_op(
        op_type=RepairOperationType.CONSTANT_COLUMN_REMOVAL,
        target_columns=["static_col"],
        strategy="drop_constant_column",
        dimension=QualityDimension.INTEGRITY,
    )

    transformed_df, res = agent.execute_repair(df, op)
    assert res.success is True
    assert "static_col" not in transformed_df.columns
    assert len(transformed_df.columns) == 1
