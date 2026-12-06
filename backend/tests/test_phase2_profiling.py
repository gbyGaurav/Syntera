import numpy as np
import pandas as pd

from app.agents.profiler_agent import DataProfilingAgent
from app.schemas.enums import ColumnDataType


def test_profiling_agent_metrics():
    """Verify statistical distributions, missingness, duplicates, and types."""
    df = pd.DataFrame({
        "customer_id": [f"ID_{i}" for i in range(100)],
        "age": [20, 25, 30, 35, np.nan] * 20,  # 20% missing
        "salary": [45000.0, 50000.0, 55000.0, 60000.0, 2500000.0] * 20,  # Extreme outlier & skew
        "department": ["Sales", "Engineering", "sales", "HR", "Marketing"] * 20,
        "is_active": [True, False] * 50,
        "constant_col": ["FIXED"] * 100,  # Constant
    })
    # Add 2 duplicate rows
    df = pd.concat([df, df.iloc[:2]], ignore_index=True)

    agent = DataProfilingAgent()
    profile = agent.profile_dataframe(
        df=df,
        dataset_id="ds_prof_test",
        version_id="v0",
        file_name="users.csv",
        file_size_bytes=4096,
        sha256_hash="dummy_hash",
    )

    # 1. Dataset-level checks
    assert profile.row_count == 102
    assert profile.column_count == 6
    assert profile.duplicate_row_count == 2
    assert profile.constant_columns == ["constant_col"]
    assert "customer_id" in profile.potential_identifiers

    # 2. Missing values checks
    age_col = profile.columns["age"]
    assert age_col.null_count == 20
    assert age_col.null_percentage > 18.0

    # 3. Numeric statistics & outlier checks
    sal_col = profile.columns["salary"]
    assert sal_col.is_numeric is True
    assert sal_col.mean is not None
    assert sal_col.median is not None
    assert sal_col.skewness is not None and sal_col.skewness > 1.0  # Positively skewed
    assert sal_col.outlier_count_iqr is not None and sal_col.outlier_count_iqr > 0

    # 4. Inferred data types
    assert profile.columns["customer_id"].inferred_type == ColumnDataType.IDENTIFIER
    assert profile.columns["is_active"].inferred_type == ColumnDataType.BOOLEAN
    assert profile.columns["department"].inferred_type == ColumnDataType.CATEGORICAL_NOMINAL
    assert profile.columns["constant_col"].is_constant is True


def test_profiling_infinite_values():
    """Verify detection of infinite values in numeric columns."""
    df = pd.DataFrame({
        "val": [1.0, 2.0, np.inf, 4.0, -np.inf],
    })

    agent = DataProfilingAgent()
    profile = agent.profile_dataframe(
        df=df,
        dataset_id="ds_inf_test",
        version_id="v0",
        file_name="inf.csv",
        file_size_bytes=100,
        sha256_hash="dummy",
    )

    val_col = profile.columns["val"]
    assert val_col.infinite_count == 2
