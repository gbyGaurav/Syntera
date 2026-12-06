"""Unit tests for Phase 8 DownstreamEvaluator agent.

Verifies:
- Classification evaluation (binary and multiclass) with Stratified 5-Fold CV.
- Regression evaluation with 5-Fold CV.
- Automatic task detection heuristics.
- Directional metric comparisons (higher-is-better vs lower-is-better).
- Fold-safe preprocessing (imputation, scaling, one-hot encoding).
- Empirical conclusion derivation (IMPROVED, DEGRADED, NO_SIGNIFICANT_CHANGE, MIXED_RESULT).
- Dataset alignment calculation.
"""

import numpy as np
import pandas as pd
import pytest

from app.agents.downstream_evaluator import DownstreamEvaluator
from app.schemas.enums import EvaluationOutcome, TaskType
from app.schemas.ml_evaluation import (
    DatasetEvaluationResult,
    EvaluationConfig,
)


@pytest.fixture
def evaluator():
    return DownstreamEvaluator()


@pytest.fixture
def classification_datasets():
    """Generates synthetic raw and repaired classification datasets."""
    np.random.seed(42)
    n = 200

    # True latent relationship: y depends on feature_1 and feature_2
    f1 = np.random.randn(n)
    f2 = np.random.randn(n)
    logits = 1.5 * f1 - 1.2 * f2 + np.random.randn(n) * 0.5
    probs = 1 / (1 + np.exp(-logits))
    target = (probs > 0.5).astype(int)

    # Raw dataset has missing values and noisy categories
    raw_f1 = f1.copy()
    raw_f1[np.random.choice(n, size=20, replace=False)] = np.nan
    raw_cat = np.random.choice(["A", "B", "C"], size=n)

    df_raw = pd.DataFrame({
        "feat_1": raw_f1,
        "feat_2": f2,
        "category": raw_cat,
        "target": target,
    })

    # Repaired dataset has missing values cleanly imputed or repaired
    clean_f1 = f1.copy()
    clean_f1[np.isnan(raw_f1)] = np.nanmedian(raw_f1)

    df_final = pd.DataFrame({
        "feat_1": clean_f1,
        "feat_2": f2,
        "category": raw_cat,
        "target": target,
    })

    return df_raw, df_final


@pytest.fixture
def regression_datasets():
    """Generates synthetic raw and repaired regression datasets."""
    np.random.seed(42)
    n = 200

    x1 = np.random.uniform(10, 50, size=n)
    x2 = np.random.uniform(1, 5, size=n)
    # y = 3 * x1 + 5 * x2 + noise
    y = 3.0 * x1 + 5.0 * x2 + np.random.normal(0, 2, size=n)

    # Raw has some missing values
    raw_x1 = x1.copy()
    raw_x1[np.random.choice(n, size=15, replace=False)] = np.nan

    df_raw = pd.DataFrame({
        "x1": raw_x1,
        "x2": x2,
        "target": y,
    })

    # Final is repaired
    clean_x1 = x1.copy()
    clean_x1[np.isnan(raw_x1)] = np.nanmedian(raw_x1)

    df_final = pd.DataFrame({
        "x1": clean_x1,
        "x2": x2,
        "target": y,
    })

    return df_raw, df_final


def test_task_detection_heuristics(evaluator):
    """Test automatic task detection for binary, multiclass, and regression targets."""
    # Binary
    s_binary = pd.Series([0, 1, 0, 1, 1, 0])
    assert evaluator.detect_task_type(s_binary) == TaskType.CLASSIFICATION

    # Categorical string
    s_cat = pd.Series(["Cat", "Dog", "Bird", "Cat"])
    assert evaluator.detect_task_type(s_cat) == TaskType.CLASSIFICATION

    # Continuous float
    s_reg = pd.Series(np.linspace(100.5, 999.9, 100))
    assert evaluator.detect_task_type(s_reg) == TaskType.REGRESSION


def test_dataset_alignment_computation(evaluator, classification_datasets):
    """Verifies alignment between raw and final datasets is accurately reported."""
    df_raw, df_final = classification_datasets
    # Add an extra column to final to test column tracking
    df_final_extra = df_final.copy()
    df_final_extra["feat_extra"] = 1.0

    alignment = evaluator.align_datasets(df_raw, df_final_extra, "target")
    assert alignment.raw_row_count == 200
    assert alignment.final_row_count == 200
    assert alignment.row_retention_percentage == 100.0
    assert alignment.target_compatible is True
    assert "feat_extra" in alignment.added_columns
    assert len(alignment.removed_columns) == 0


def test_classification_evaluation_execution(evaluator, classification_datasets):
    """Verifies complete comparative evaluation workflow for classification."""
    df_raw, df_final = classification_datasets
    config = EvaluationConfig(
        target_column="target",
        task_type=TaskType.CLASSIFICATION,
        cv_folds=5,
        random_state=42,
    )

    alignment, raw_res, final_res, comp = evaluator.evaluate_and_compare(
        df_raw=df_raw,
        df_final=df_final,
        raw_version_id="raw_uuid",
        final_version_id="final_uuid",
        raw_sha256="raw_hash",
        final_sha256="final_hash",
        config=config,
    )

    assert isinstance(comp.overall_conclusion, EvaluationOutcome)
    assert comp.overall_conclusion in list(EvaluationOutcome)
    assert raw_res.dataset_version == "v0"
    assert final_res.dataset_version == "vFinal"
    assert raw_res.model_name == "LogisticRegression"
    assert final_res.model_name == "LogisticRegression"

    # Check metrics existence
    metrics = raw_res.mean_metrics
    assert "Accuracy" in metrics
    assert "Precision" in metrics
    assert "Recall" in metrics
    assert "F1" in metrics
    assert "ROC-AUC" in metrics

    # Verify 5 folds were evaluated
    assert len(raw_res.fold_results) == 5
    assert len(final_res.fold_results) == 5

    # Check delta computation: diff = final - raw for higher-is-better
    acc_diff = comp.metric_differences["Accuracy"]
    expected_acc_diff = round(
        final_res.mean_metrics["Accuracy"] - raw_res.mean_metrics["Accuracy"],
        4,
    )
    assert abs(acc_diff - expected_acc_diff) < 1e-4


def test_regression_evaluation_execution(evaluator, regression_datasets):
    """Verifies complete comparative evaluation workflow for regression."""
    df_raw, df_final = regression_datasets
    config = EvaluationConfig(
        target_column="target",
        task_type=TaskType.REGRESSION,
        cv_folds=5,
        random_state=42,
    )

    alignment, raw_res, final_res, comp = evaluator.evaluate_and_compare(
        df_raw=df_raw,
        df_final=df_final,
        raw_version_id="raw_uuid",
        final_version_id="final_uuid",
        raw_sha256="raw_hash",
        final_sha256="final_hash",
        config=config,
    )

    assert raw_res.model_name == "Ridge"
    assert final_res.model_name == "Ridge"

    # Regression metrics
    metrics = final_res.mean_metrics
    assert "MAE" in metrics
    assert "RMSE" in metrics
    assert "R2" in metrics

    # Lower-is-better metrics: diff = raw - final (so positive means reduction in error)
    mae_diff = comp.metric_differences["MAE"]
    expected_mae_diff = round(
        raw_res.mean_metrics["MAE"] - final_res.mean_metrics["MAE"],
        4,
    )
    assert abs(mae_diff - expected_mae_diff) < 1e-4

    # R2 is higher-is-better: diff = final - raw
    r2_diff = comp.metric_differences["R2"]
    expected_r2_diff = round(
        final_res.mean_metrics["R2"] - raw_res.mean_metrics["R2"],
        4,
    )
    assert abs(r2_diff - expected_r2_diff) < 1e-4


def test_missing_target_column_raises(evaluator, classification_datasets):
    """Verifies ValueError when target column is missing from dataset."""
    df_raw, df_final = classification_datasets
    config = EvaluationConfig(target_column="nonexistent_col")

    with pytest.raises(ValueError, match="Target column 'nonexistent_col' not found"):
        evaluator.evaluate_and_compare(
            df_raw=df_raw,
            df_final=df_final,
            raw_version_id="raw_uuid",
            final_version_id="final_uuid",
            raw_sha256="raw_hash",
            final_sha256="final_hash",
            config=config,
        )


def test_conclusion_determination_logic(evaluator):
    """Test directional thresholds and conclusion assignment logic using compare_evaluations."""
    # Construct synthetic raw and final results
    def make_res(ver: str, metrics: dict[str, float]) -> DatasetEvaluationResult:
        return DatasetEvaluationResult(
            dataset_version=ver,
            version_id="vid",
            sha256_hash="hash",
            task_type="CLASSIFICATION",
            model_name="LogisticRegression",
            cv_folds=5,
            random_state=42,
            fold_results=[],
            mean_metrics=metrics,
            std_metrics=dict.fromkeys(metrics, 0.01),
            feature_count_used=5,
            row_count_used=100,
        )

    # 1. Clearly improved (vFinal wins all metrics)
    raw_res = make_res("v0", {"Accuracy": 0.80, "Precision": 0.78, "Recall": 0.79, "F1": 0.785})
    final_res = make_res("vFinal", {"Accuracy": 0.86, "Precision": 0.84, "Recall": 0.85, "F1": 0.845})
    comp = evaluator.compare_evaluations(raw_res, final_res)
    assert comp.overall_conclusion == EvaluationOutcome.IMPROVED

    # 2. Clearly degraded (v0 wins all metrics)
    raw_res_deg = make_res("v0", {"Accuracy": 0.85, "F1": 0.84})
    final_res_deg = make_res("vFinal", {"Accuracy": 0.75, "F1": 0.74})
    comp_deg = evaluator.compare_evaluations(raw_res_deg, final_res_deg)
    assert comp_deg.overall_conclusion == EvaluationOutcome.DEGRADED

    # 3. No significant change (all deltas <= 0.005)
    raw_res_tie = make_res("v0", {"Accuracy": 0.800, "F1": 0.800})
    final_res_tie = make_res("vFinal", {"Accuracy": 0.802, "F1": 0.801})
    comp_tie = evaluator.compare_evaluations(raw_res_tie, final_res_tie)
    assert comp_tie.overall_conclusion == EvaluationOutcome.NO_SIGNIFICANT_CHANGE

    # 4. Mixed result (1 win each)
    raw_res_mix = make_res("v0", {"Accuracy": 0.85, "Recall": 0.70})
    final_res_mix = make_res("vFinal", {"Accuracy": 0.78, "Recall": 0.85})
    comp_mix = evaluator.compare_evaluations(raw_res_mix, final_res_mix)
    assert comp_mix.overall_conclusion == EvaluationOutcome.MIXED_RESULT


def test_evaluate_when_target_is_onehot_encoded_from_raw_name(evaluator):
    """Specifying raw target column works cleanly even if vFinal one-hot encoded it."""
    n = 60
    rng = np.random.default_rng(42)
    x1 = np.concatenate([rng.normal(0, 0.4, 20), rng.normal(3, 0.4, 20), rng.normal(6, 0.4, 20)])
    x2 = rng.normal(0, 1, n)
    labels = ["Iris-setosa"] * 20 + ["Iris-versicolor"] * 20 + ["Iris-virginica"] * 20

    df_raw = pd.DataFrame({"f1": x1, "f2": x2, "Iris-setosa": labels})
    df_final = pd.DataFrame({
        "f1": x1,
        "f2": x2,
        "Iris_setosa_Iris_setosa": [1 if lbl == "Iris-setosa" else 0 for lbl in labels],
        "Iris_setosa_Iris_versicolor": [1 if lbl == "Iris-versicolor" else 0 for lbl in labels],
        "Iris_setosa_Iris_virginica": [1 if lbl == "Iris-virginica" else 0 for lbl in labels],
    })

    alignment, raw_res, final_res, _comp = evaluator.evaluate_and_compare(
        df_raw=df_raw,
        df_final=df_final,
        raw_version_id="raw_id",
        final_version_id="final_id",
        raw_sha256="sha0",
        final_sha256="sha1",
        config=EvaluationConfig(target_column="Iris-setosa", cv_folds=3),
    )

    assert alignment.target_compatible is True
    # Ensure one-hot dummies were excluded from features (no target leakage -> only f1, f2 used)
    assert final_res.feature_count_used == 2
    assert raw_res.feature_count_used == 2


def test_evaluate_when_encoded_target_column_selected(evaluator):
    """Specifying an encoded binary column in vFinal maps back to raw column without sibling leakage."""
    n = 60
    rng = np.random.default_rng(42)
    x1 = np.concatenate([rng.normal(0, 0.4, 20), rng.normal(3, 0.4, 20), rng.normal(6, 0.4, 20)])
    x2 = rng.normal(0, 1, n)
    labels = ["Iris-setosa"] * 20 + ["Iris-versicolor"] * 20 + ["Iris-virginica"] * 20

    df_raw = pd.DataFrame({"f1": x1, "f2": x2, "Iris-setosa": labels})
    df_final = pd.DataFrame({
        "f1": x1,
        "f2": x2,
        "Iris_setosa_Iris_setosa": [1 if lbl == "Iris-setosa" else 0 for lbl in labels],
        "Iris_setosa_Iris_versicolor": [1 if lbl == "Iris-versicolor" else 0 for lbl in labels],
        "Iris_setosa_Iris_virginica": [1 if lbl == "Iris-virginica" else 0 for lbl in labels],
    })

    alignment, raw_res, final_res, _comp = evaluator.evaluate_and_compare(
        df_raw=df_raw,
        df_final=df_final,
        raw_version_id="raw_id",
        final_version_id="final_id",
        raw_sha256="sha0",
        final_sha256="sha1",
        config=EvaluationConfig(target_column="Iris_setosa_Iris_setosa", cv_folds=3),
    )

    assert alignment.target_compatible is True
    # Sibling dummies & raw column dropped -> only f1, f2 remain as features
    assert raw_res.feature_count_used == 2
    assert final_res.feature_count_used == 2
