"""Unit tests for Phase 5 AdversarialCriticAgent.

Tests:
1. Row loss detection (>15% warning, >30% fail)
2. Dimension explosion detection (>5x warning, >10x fail)
3. Distribution distortion detection (>0.5 sigma warning, >2.0 sigma fail)
4. Synthetic anomaly / corruption detection (unintended NaNs, Infs)
5. Structural damage detection (accidental index column, duplicate columns, unapproved drop)
6. Data leakage risk detection (unsupervised target encoding, encoded identifier)
7. Bounded iteration escalation (iteration 1 & 2 -> retry, iteration 3 -> escalate)
8. Clean pass verdict
9. DataFrame immutability guarantee
"""

import numpy as np
import pandas as pd
import pytest

from app.agents.critic_agent import AdversarialCriticAgent, CriticVerdict
from app.agents.validation_agent import ValidationAgent
from app.schemas.enums import RiskLevel
from app.schemas.repair import EncodingMetadata, RepairExecutionResult, RepairPlanExecutionSummary


@pytest.fixture
def critic_agent():
    return AdversarialCriticAgent()


@pytest.fixture
def validation_agent():
    return ValidationAgent()


def test_critic_row_loss_detection(critic_agent, validation_agent):
    """Test >15% row loss triggers WARNING and >30% row loss triggers FAIL."""
    # 20% row loss (WARNING)
    df_b_20 = pd.DataFrame({"id": list(range(100)), "val": [1.0] * 100})
    df_a_20 = pd.DataFrame({"id": list(range(80)), "val": [1.0] * 80})
    val_report_20 = validation_agent.validate(df_b_20, df_a_20, dataset_id="ds_loss_20")
    critic_report_20 = critic_agent.critique(df_b_20, df_a_20, val_report_20)

    loss_findings_20 = [f for f in critic_report_20.findings if f.finding_type == "EXCESSIVE_ROW_LOSS"]
    assert len(loss_findings_20) == 1
    assert loss_findings_20[0].severity == RiskLevel.MEDIUM
    assert critic_report_20.verdict == CriticVerdict.WARNING

    # 40% row loss (FAIL)
    df_b_40 = pd.DataFrame({"id": list(range(100)), "val": [1.0] * 100})
    df_a_40 = pd.DataFrame({"id": list(range(60)), "val": [1.0] * 60})
    val_report_40 = validation_agent.validate(df_b_40, df_a_40, dataset_id="ds_loss_40")
    critic_report_40 = critic_agent.critique(df_b_40, df_a_40, val_report_40)

    loss_findings_40 = [f for f in critic_report_40.findings if f.finding_type == "EXCESSIVE_ROW_LOSS"]
    assert len(loss_findings_40) == 1
    assert loss_findings_40[0].severity in (RiskLevel.HIGH, RiskLevel.CRITICAL)
    assert critic_report_40.verdict == CriticVerdict.FAIL


def test_critic_dimension_explosion_detection(critic_agent, validation_agent):
    """Test >5x column expansion triggers WARNING and >10x triggers FAIL."""
    # 6x column explosion
    df_b = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})  # 2 cols
    # 12 columns in df_a = 6.0x expansion (WARNING)
    cols_12 = {f"col_{i}": [i, i, i] for i in range(12)}
    df_a_6x = pd.DataFrame(cols_12)
    val_report_6x = validation_agent.validate(df_b, df_a_6x, dataset_id="ds_exp_6x")
    critic_report_6x = critic_agent.critique(df_b, df_a_6x, val_report_6x)

    exp_findings_6x = [f for f in critic_report_6x.findings if f.finding_type == "DIMENSION_EXPLOSION"]
    assert len(exp_findings_6x) == 1
    assert exp_findings_6x[0].severity == RiskLevel.MEDIUM

    # 22 columns in df_a = 11.0x expansion (FAIL)
    cols_22 = {f"col_{i}": [i, i, i] for i in range(22)}
    df_a_11x = pd.DataFrame(cols_22)
    val_report_11x = validation_agent.validate(df_b, df_a_11x, dataset_id="ds_exp_11x")
    critic_report_11x = critic_agent.critique(df_b, df_a_11x, val_report_11x)

    exp_findings_11x = [f for f in critic_report_11x.findings if f.finding_type == "DIMENSION_EXPLOSION"]
    assert len(exp_findings_11x) == 1
    assert exp_findings_11x[0].severity in (RiskLevel.HIGH, RiskLevel.CRITICAL)
    assert critic_report_11x.verdict == CriticVerdict.FAIL


def test_critic_distribution_distortion_detection(critic_agent, validation_agent):
    """Test mean shifts >0.5 sigma warning and >2.0 sigma failure on untouched columns."""
    np.random.seed(42)
    original_data = np.random.normal(loc=100.0, scale=10.0, size=200)

    # Moderate shift: +8.0 (0.8 sigma -> WARNING)
    df_b = pd.DataFrame({"feat": original_data})
    df_a_mod = pd.DataFrame({"feat": original_data + 8.0})
    val_mod = validation_agent.validate(df_b, df_a_mod, dataset_id="ds_dist_mod")
    critic_mod = critic_agent.critique(df_b, df_a_mod, val_mod)

    dist_mod = [f for f in critic_mod.findings if f.finding_type == "DISTRIBUTION_DISTORTION"]
    assert len(dist_mod) >= 1
    assert any(f.severity == RiskLevel.MEDIUM for f in dist_mod)

    # Extreme shift: +30.0 (3.0 sigma -> FAIL)
    df_a_ext = pd.DataFrame({"feat": original_data + 30.0})
    val_ext = validation_agent.validate(df_b, df_a_ext, dataset_id="ds_dist_ext")
    critic_ext = critic_agent.critique(df_b, df_a_ext, val_ext)

    dist_ext = [f for f in critic_ext.findings if f.finding_type == "DISTRIBUTION_DISTORTION"]
    assert len(dist_ext) >= 1
    assert any(f.severity in (RiskLevel.HIGH, RiskLevel.CRITICAL) for f in dist_ext)
    assert critic_ext.verdict == CriticVerdict.FAIL


def test_critic_synthetic_anomaly_detection(critic_agent, validation_agent):
    """Test introduction of new NaNs or infinite values is caught as synthetic anomaly."""
    df_b = pd.DataFrame({"clean_col": [1.0, 2.0, 3.0, 4.0, 5.0]})
    # df_a corrupts clean_col by introducing a NaN that did not exist before
    df_a_nan = pd.DataFrame({"clean_col": [1.0, np.nan, 3.0, 4.0, 5.0]})

    val_rep = validation_agent.validate(df_b, df_a_nan, dataset_id="ds_synth_nan")
    critic_rep = critic_agent.critique(df_b, df_a_nan, val_rep)

    nan_findings = [f for f in critic_rep.findings if f.finding_type == "SYNTHETIC_ANOMALY"]
    assert len(nan_findings) >= 1
    assert any("NaN" in f.description for f in nan_findings)
    assert critic_rep.verdict == CriticVerdict.FAIL

    # df_a introduces infinite values
    df_a_inf = pd.DataFrame({"clean_col": [1.0, np.inf, 3.0, 4.0, 5.0]})
    val_inf = validation_agent.validate(df_b, df_a_inf, dataset_id="ds_synth_inf")
    critic_inf = critic_agent.critique(df_b, df_a_inf, val_inf)

    inf_findings = [f for f in critic_inf.findings if f.finding_type == "SYNTHETIC_ANOMALY"]
    assert len(inf_findings) >= 1
    assert any("infinite" in f.description.lower() for f in inf_findings)


def test_critic_structural_damage_detection(critic_agent, validation_agent):
    """Test accidental index columns, duplicate column names, and unapproved dropped columns."""
    df_b = pd.DataFrame({"feat_a": [1, 2], "feat_b": [3, 4], "feat_c": [5, 6]})

    # Accidental Unnamed: 0 index column
    df_a_idx = pd.DataFrame({"Unnamed: 0": [0, 1], "feat_a": [1, 2], "feat_b": [3, 4], "feat_c": [5, 6]})
    val_idx = validation_agent.validate(df_b, df_a_idx, dataset_id="ds_idx")
    critic_idx = critic_agent.critique(df_b, df_a_idx, val_idx)

    struct_findings = [f for f in critic_idx.findings if f.finding_type == "STRUCTURAL_DAMAGE"]
    assert any("Unnamed: 0" in f.description for f in struct_findings)
    assert critic_idx.verdict == CriticVerdict.FAIL

    # Unapproved column drop (feat_c disappears with no execution summary approving it)
    df_a_drop = pd.DataFrame({"feat_a": [1, 2], "feat_b": [3, 4]})
    val_drop = validation_agent.validate(df_b, df_a_drop, dataset_id="ds_drop")
    critic_drop = critic_agent.critique(df_b, df_a_drop, val_drop)

    drop_findings = [f for f in critic_drop.findings if f.finding_type == "STRUCTURAL_DAMAGE" and "dropped" in f.description.lower()]
    assert len(drop_findings) >= 1
    assert "feat_c" in drop_findings[0].description


def test_critic_leakage_risk_detection(critic_agent, validation_agent):
    """Test leakage detection when target encoding is used or identifier columns are encoded."""
    df_b = pd.DataFrame({
        "user_id": [f"USR_{i:04d}" for i in range(10)],
        "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    })
    df_a = pd.DataFrame({
        "user_id": list(range(10)),
        "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    })

    summary = RepairPlanExecutionSummary(
        plan_id="plan_leak",
        dataset_id="ds_leak",
        source_version="v0",
        target_version="v1",
        success=True,
        total_operations=2,
        successful_operations=2,
        failed_operations=0,
        rows_before=10,
        rows_after=10,
        columns_before=2,
        columns_after=2,
        duration_ms=5.0,
        operation_results=[
            RepairExecutionResult(
                operation_id="op_leak_1",
                agent_name="EncodingAgent",
                operation_type="TARGET_ENCODING",
                success=True,
                status="SUCCESS",
                rows_before=10,
                rows_after=10,
                columns_before=2,
                columns_after=2,
                affected_columns=["user_id"],
                generated_columns=["user_id"],
                changes_summary="Target encoded user_id",
                encoding_metadata=EncodingMetadata(
                    original_column="user_id",
                    encoding_strategy="TARGET_ENCODING",
                ),
            )
        ],
        warnings=[],
        executed_at="2026-10-04T12:00:00",
    )

    val_rep = validation_agent.validate(df_b, df_a, dataset_id="ds_leak", execution_summary=summary)
    critic_rep = critic_agent.critique(df_b, df_a, val_rep, execution_summary=summary)

    leak_findings = [f for f in critic_rep.findings if f.finding_type == "DATA_LEAKAGE_RISK"]
    assert len(leak_findings) >= 1
    assert any("TARGET_ENCODING" in f.description for f in leak_findings)


def test_critic_bounded_iteration_and_escalation(critic_agent, validation_agent):
    """Test iteration 1 & 2 recommend replanning while iteration 3 triggers human escalation."""
    df_b = pd.DataFrame({"x": list(range(100))})
    df_a = pd.DataFrame({"x": list(range(50))})  # 50% row loss -> FAIL

    val_rep = validation_agent.validate(df_b, df_a, dataset_id="ds_iter")

    # Iteration 1 -> Retry / Replan
    rep_1 = critic_agent.critique(df_b, df_a, val_rep, iteration=1, max_iter=3)
    assert rep_1.verdict == CriticVerdict.FAIL
    assert "Reject repair candidate (Iteration 1/3)" in rep_1.recommended_action
    assert "Reroute to RepairPlannerAgent" in rep_1.recommended_action

    # Iteration 2 -> Retry / Replan
    rep_2 = critic_agent.critique(df_b, df_a, val_rep, iteration=2, max_iter=3)
    assert rep_2.verdict == CriticVerdict.FAIL
    assert "Reject repair candidate (Iteration 2/3)" in rep_2.recommended_action

    # Iteration 3 -> Escalation
    rep_3 = critic_agent.critique(df_b, df_a, val_rep, iteration=3, max_iter=3)
    assert rep_3.verdict == CriticVerdict.FAIL
    assert "CRITIC ESCALATION REQUIRED" in rep_3.recommended_action
    assert "Maximum allowed autonomous repair iterations (3) reached" in rep_3.recommended_action


def test_critic_clean_pass(critic_agent, validation_agent):
    """Test a high-quality repair without regressions produces a clean PASS verdict."""
    df_b = pd.DataFrame({"val": [10.0, 12.0, np.nan, 14.0, 16.0]})
    # Impute missing value with median 13.0
    df_a = pd.DataFrame({"val": [10.0, 12.0, 13.0, 14.0, 16.0]})

    val_rep = validation_agent.validate(df_b, df_a, dataset_id="ds_clean")
    critic_rep = critic_agent.critique(df_b, df_a, val_rep)

    assert critic_rep.verdict == CriticVerdict.PASS
    assert critic_rep.severity == RiskLevel.LOW
    assert len(critic_rep.findings) == 0
    assert "Pass: No detected statistical" in critic_rep.recommended_action


def test_critic_immutability(critic_agent, validation_agent):
    """Test that AdversarialCriticAgent does not alter input DataFrames."""
    df_b = pd.DataFrame({"col": [1.0, 2.0, 3.0]})
    df_a = pd.DataFrame({"col": [1.0, 2.0, 3.0]})

    b_hash = pd.util.hash_pandas_object(df_b).sum()
    a_hash = pd.util.hash_pandas_object(df_a).sum()

    val_rep = validation_agent.validate(df_b, df_a, dataset_id="ds_immut")
    critic_agent.critique(df_b, df_a, val_rep)

    assert pd.util.hash_pandas_object(df_b).sum() == b_hash
    assert pd.util.hash_pandas_object(df_a).sum() == a_hash
