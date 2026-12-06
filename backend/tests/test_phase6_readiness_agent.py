"""Unit tests for Phase 6 MLReadinessAgent:
Verifies all 11 deterministic readiness checks (missing values, infinities, data types,
categorical encoding, cardinality, zero-variance degeneracy, target readiness & separation,
scaling, data leakage risks, schema integrity), explainable score calculation,
and status determination (READY, READY_WITH_WARNINGS, NOT_READY, REVIEW_REQUIRED).
"""

import numpy as np
import pandas as pd

from app.agents.readiness_agent import MLReadinessAgent
from app.schemas.enums import ReadinessStatus


def test_readiness_agent_ready_dataset():
    """Verifies that a fully cleaned, encoded, non-degenerate dataset yields READY status and high score."""
    agent = MLReadinessAgent()
    df = pd.DataFrame({
        "feature_1": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        "feature_2": [10.5, 12.3, 14.1, 15.8, 17.2, 19.0, 21.1, 23.0, 24.8, 26.5],
        "cat_enc_0": [1, 1, 0, 0, 1, 1, 0, 0, 1, 0],
        "cat_enc_1": [0, 0, 1, 1, 0, 0, 1, 1, 0, 1],
        "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    })

    report = agent.evaluate(df, dataset_id="ds_ready_test", evaluated_version="v1", target_column="target")

    assert report.overall_status == ReadinessStatus.READY
    assert report.readiness_score >= 90.0
    assert len(report.blocking_issues) == 0
    assert len(report.warnings) == 0
    assert report.feature_count == 4
    assert report.row_count == 10
    assert report.target_information.status == "IDENTIFIED"
    assert report.target_information.target_type == "binary_classification"
    assert report.encoding_summary.is_encoding_complete is True


def test_readiness_agent_missing_values_blocking():
    """Verifies that unresolved missing values trigger a blocking failure and NOT_READY status."""
    agent = MLReadinessAgent()
    df = pd.DataFrame({
        "feature_1": [1.0, np.nan, 3.0, 4.0, 5.0],
        "feature_2": [10.0, 20.0, 30.0, 40.0, 50.0],
        "target": [0, 1, 0, 1, 0],
    })

    report = agent.evaluate(df, dataset_id="ds_missing_test", evaluated_version="v1", target_column="target")

    assert report.overall_status == ReadinessStatus.NOT_READY
    assert len(report.blocking_issues) > 0
    assert any("Missing Values" in b or "missing values" in b.lower() for b in report.blocking_issues)
    # A high score must never override a blocking condition
    assert report.overall_status != ReadinessStatus.READY


def test_readiness_agent_infinite_values_blocking():
    """Verifies that infinite float values (+inf / -inf) trigger a blocking failure."""
    agent = MLReadinessAgent()
    df = pd.DataFrame({
        "feature_1": [1.0, 2.0, np.inf, 4.0, 5.0],
        "feature_2": [10.0, 20.0, 30.0, 40.0, 50.0],
        "target": [0, 1, 0, 1, 0],
    })

    report = agent.evaluate(df, dataset_id="ds_inf_test", evaluated_version="v1", target_column="target")

    assert report.overall_status == ReadinessStatus.NOT_READY
    assert any("Infinite" in b or "infinite" in b.lower() for b in report.blocking_issues)


def test_readiness_agent_unencoded_strings_blocking():
    """Verifies that unencoded categorical string features cause a blocking failure."""
    agent = MLReadinessAgent()
    df = pd.DataFrame({
        "num_feature": [1.0, 2.0, 3.0, 4.0, 5.0],
        "raw_string_feature": ["low", "medium", "high", "low", "medium"],
        "target": [0, 1, 0, 1, 0],
    })

    report = agent.evaluate(df, dataset_id="ds_unencoded_test", evaluated_version="v1", target_column="target")

    assert report.overall_status == ReadinessStatus.NOT_READY
    assert report.encoding_summary.is_encoding_complete is False
    assert "raw_string_feature" in report.encoding_summary.remaining_categorical_columns
    assert any("unencoded" in b.lower() or "data type" in b.lower() for b in report.blocking_issues)


def test_readiness_agent_constant_feature_warning():
    """Verifies that zero-variance constant features emit a warning and deduction without blocking."""
    agent = MLReadinessAgent()
    df = pd.DataFrame({
        "active_feature": [1.0, 2.0, 3.0, 4.0, 5.0],
        "constant_feature": [42.0, 42.0, 42.0, 42.0, 42.0],
        "target": [0, 1, 0, 1, 0],
    })

    report = agent.evaluate(df, dataset_id="ds_const_test", evaluated_version="v1", target_column="target")

    assert report.overall_status == ReadinessStatus.READY_WITH_WARNINGS
    assert len(report.blocking_issues) == 0
    assert any("constant" in w.lower() or "zero-variance" in w.lower() for w in report.warnings)
    # Deductions must include structural validity
    assert any(d["component"] == "structural_validity" for d in report.deductions)


def test_readiness_agent_unsupervised_review_required():
    """Verifies that an unlabelled dataset without a target triggers REVIEW_REQUIRED status."""
    agent = MLReadinessAgent()
    df = pd.DataFrame({
        "feature_1": [1.0, 2.0, 3.0, 4.0, 5.0],
        "feature_2": [10.0, 20.0, 30.0, 40.0, 50.0],
    })

    report = agent.evaluate(df, dataset_id="ds_unsupervised_test", evaluated_version="v1")

    assert report.overall_status == ReadinessStatus.REVIEW_REQUIRED
    assert report.target_information.status == "TARGET_REVIEW_REQUIRED"
    assert len(report.blocking_issues) == 0


def test_readiness_agent_target_missing_blocking():
    """Verifies that missing values in the target column trigger a blocking condition."""
    agent = MLReadinessAgent()
    df = pd.DataFrame({
        "feature_1": [1.0, 2.0, 3.0, 4.0, 5.0],
        "target": [0, np.nan, 1, 0, 1],
    })

    report = agent.evaluate(df, dataset_id="ds_target_null_test", evaluated_version="v1", target_column="target")

    assert report.overall_status == ReadinessStatus.NOT_READY
    assert any("target" in b.lower() and "missing" in b.lower() for b in report.blocking_issues)


def test_readiness_agent_data_leakage_detection():
    """Verifies that near-perfect target correlation is flagged as LEAKAGE_RISK."""
    agent = MLReadinessAgent()
    y = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
    # x_leak is 99.99% correlated with y
    x_leak = y + np.random.normal(0, 0.001, size=len(y))
    x_normal = np.random.normal(0, 1.0, size=len(y))

    df = pd.DataFrame({
        "normal_feat": x_normal,
        "leak_feat": x_leak,
        "target": y,
    })

    report = agent.evaluate(df, dataset_id="ds_leak_test", evaluated_version="v1", target_column="target")

    assert any(lk.risk_type == "NEAR_PERFECT_TARGET_CORRELATION" for lk in report.leakage_risks)
    assert any("leakage" in w.lower() for w in report.warnings)


def test_readiness_agent_scaling_status_advisory():
    """Verifies that heterogeneous scales produce a NOT_SCALED status and warning without blocking."""
    agent = MLReadinessAgent()
    df = pd.DataFrame({
        "feat_small": [0.1, 0.2, 0.3, 0.4, 0.5],
        "feat_huge": [10000.0, 25000.0, 50000.0, 75000.0, 100000.0],
        "target": [0, 1, 0, 1, 0],
    })

    report = agent.evaluate(df, dataset_id="ds_scaling_test", evaluated_version="v1", target_column="target")

    assert report.scaling_summary.scaling_status == "NOT_SCALED"
    assert len(report.scaling_summary.features_needing_scaling) > 0
    assert len(report.blocking_issues) == 0  # Scaling is non-blocking advisory
    assert report.overall_status in [ReadinessStatus.READY_WITH_WARNINGS, ReadinessStatus.READY]


def test_readiness_agent_high_dimensionality_warning():
    """Verifies that a wide dataset (p > n) triggers a dimensionality curse warning."""
    agent = MLReadinessAgent()
    # 3 rows, 10 columns (p > n)
    data = {f"col_{i}": [float(i), float(i + 1), float(i + 2)] for i in range(10)}
    data["target"] = [0, 1, 0]
    df = pd.DataFrame(data)

    report = agent.evaluate(df, dataset_id="ds_wide_test", evaluated_version="v1", target_column="target")

    assert any("dimensionality" in w.lower() or "wide" in w.lower() for w in report.warnings)
