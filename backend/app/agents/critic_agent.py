"""AdversarialCriticAgent: Adversarial auditor challenging the safety, plausibility, and integrity of executed repairs.
Actively inspects repaired datasets for unintended damage: excessive row loss, dimensionality explosion,
distribution distortion, synthetic outliers/artifacts, structural corruption, and leakage risks.
Strictly non-mutating: never modifies datasets; issues structured verdicts (PASS / WARNING / FAIL).
"""

import uuid
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd

from app.agents.base import BaseAgent
from app.core.config import settings
from app.core.logging import get_logger
from app.schemas.enums import CriticVerdict, RiskLevel
from app.schemas.repair import RepairPlanExecutionSummary
from app.schemas.validation import CriticFinding, CriticReport, ValidationReport

logger = get_logger("syntera.agents.critic")


class AdversarialCriticAgent(BaseAgent):
    """Adversarial critic engine that challenges executed repairs.
    Inspects whether repairs improved quality at the expense of data loss,
    variance collapse, dimensionality explosion, or training leakage.
    Enforces the bounded iteration limit (N_max = 3) and escalates on failure.
    """

    def __init__(self) -> None:
        super().__init__(
            name="AdversarialCriticAgent",
            description="Adversarially challenges repair outputs for excessive row loss, drift, leakage, and corruption.",
        )
        self.default_operation = "CRITIQUE_REPAIRS"

    def critique(
        self,
        arg1: Any = None,
        arg2: Any = None,
        arg3: Any = None,
        *,
        validation_report: ValidationReport | None = None,
        df_before: pd.DataFrame | None = None,
        df_after: pd.DataFrame | None = None,
        execution_summary: RepairPlanExecutionSummary | None = None,
        iteration: int = 1,
        max_iterations: int | None = None,
        max_iter: int | None = None,
    ) -> CriticReport:
        """Executes adversarial inspection against the repaired dataset and validation report.
        Strictly read-only: does not modify either dataset.
        Accepts flexible argument order: (validation_report, df_before, df_after) or (df_before, df_after, validation_report).
        """
        # Resolve positional / keyword argument variations flexibly
        if isinstance(arg1, ValidationReport):
            val_rep = arg1
            df_b = arg2
            df_a = arg3
        elif isinstance(arg1, pd.DataFrame) and isinstance(arg2, pd.DataFrame) and isinstance(arg3, ValidationReport):
            df_b = arg1
            df_a = arg2
            val_rep = arg3
        else:
            val_rep = validation_report or (arg1 if isinstance(arg1, ValidationReport) else (arg3 if isinstance(arg3, ValidationReport) else None))
            df_b = df_before if df_before is not None else (arg1 if isinstance(arg1, pd.DataFrame) else (arg2 if isinstance(arg2, pd.DataFrame) else None))
            df_a = df_after if df_after is not None else (arg2 if isinstance(arg2, pd.DataFrame) and df_b is not arg2 else (arg3 if isinstance(arg3, pd.DataFrame) else None))

        effective_max_iter = max_iter or max_iterations or getattr(settings, "MAX_REPAIR_ITERATIONS", 3)

        if val_rep is None:
            raise ValueError("validation_report must be provided to critique()")
        if df_b is None or df_a is None:
            raise ValueError("df_before and df_after must be provided to critique()")

        critic_id = f"crit_{uuid.uuid4().hex[:12]}"
        max_iter_val = effective_max_iter
        logger.info(f"Starting adversarial critique [{critic_id}] for dataset '{val_rep.dataset_id}' (iteration {iteration}/{max_iter_val})")

        findings: list[CriticFinding] = []
        affected_cols_set: set[str] = set()

        # 1. Excessive Row Loss Check
        self._check_row_loss(val_rep, findings, affected_cols_set)

        # 2. Dimension Explosion Check
        self._check_dimension_explosion(val_rep, findings, affected_cols_set)

        # 3. Distribution Distortion Check
        self._check_distribution_distortion(val_rep, execution_summary, findings, affected_cols_set)

        # 4. Synthetic Anomalies and Corruptions Check
        self._check_synthetic_anomalies(df_b, df_a, findings, affected_cols_set)

        # 5. Structural Damage Check
        self._check_structural_damage(df_b, df_a, execution_summary, findings, affected_cols_set)

        # 6. Data Leakage Risk Check
        self._check_leakage_risk(df_b, df_a, execution_summary, findings, affected_cols_set)

        # 7. Evaluate Findings, Verdict, and Severity
        verdict = CriticVerdict.PASS
        max_severity = RiskLevel.LOW
        risk_score = 0.0

        has_critical = any(f.severity == RiskLevel.CRITICAL for f in findings)
        has_high = any(f.severity == RiskLevel.HIGH for f in findings)
        has_medium = any(f.severity == RiskLevel.MEDIUM for f in findings)
        has_low = any(f.severity == RiskLevel.LOW for f in findings)

        if has_critical or has_high:
            verdict = CriticVerdict.FAIL
            max_severity = RiskLevel.CRITICAL if has_critical else RiskLevel.HIGH
        elif has_medium or has_low:
            verdict = CriticVerdict.WARNING
            max_severity = RiskLevel.MEDIUM if has_medium else RiskLevel.LOW
        else:
            verdict = CriticVerdict.PASS
            max_severity = RiskLevel.LOW

        # Compute composite risk score (0-100)
        for f in findings:
            if f.severity == RiskLevel.CRITICAL:
                risk_score += 40.0
            elif f.severity == RiskLevel.HIGH:
                risk_score += 25.0
            elif f.severity == RiskLevel.MEDIUM:
                risk_score += 10.0
            elif f.severity == RiskLevel.LOW:
                risk_score += 5.0
        risk_score = min(100.0, risk_score)

        # Formulate recommended action based on iteration bounds
        if verdict == CriticVerdict.FAIL:
            if iteration < max_iter_val:
                recommended_action = (
                    f"Reject repair candidate (Iteration {iteration}/{max_iter_val}). "
                    f"Reroute to RepairPlannerAgent with tighter constraints: "
                    f"{'; '.join(f.recommended_action for f in findings if f.severity in (RiskLevel.HIGH, RiskLevel.CRITICAL))}."
                )
            else:
                recommended_action = (
                    f"CRITIC ESCALATION REQUIRED: Maximum allowed autonomous repair iterations ({max_iter_val}) reached without passing critique. "
                    f"Halt automated retries and escalate to Human Operator with defect audit trail."
                )
        elif verdict == CriticVerdict.WARNING:
            recommended_action = (
                "Pass with advisories: Non-fatal anomalies detected. Proceed with caution to ML Readiness assessment."
            )
        else:
            recommended_action = (
                "Pass: No detected statistical or structural integrity violations under the configured validation rules."
            )

        report = CriticReport(
            critic_id=critic_id,
            dataset_id=val_rep.dataset_id,
            source_version=val_rep.source_version,
            repaired_version=val_rep.repaired_version,
            verdict=verdict,
            severity=max_severity,
            risk_score=round(risk_score, 1),
            findings=findings,
            affected_columns=sorted(affected_cols_set),
            recommended_action=recommended_action,
            iteration=iteration,
            generated_at=datetime.utcnow(),
        )

        logger.info(f"Adversarial critique completed [{critic_id}]: verdict={verdict}, severity={max_severity}, risk_score={risk_score:.1f}, findings={len(findings)}")
        return report

    def _check_row_loss(
        self,
        report: ValidationReport,
        findings: list[CriticFinding],
        affected_cols: set[str],
    ) -> None:
        """Checks for excessive row loss.
        Architecture thresholds:
        - > 15% row loss -> WARNING
        - > 30% row loss -> FAIL
        """
        row_loss_pct = report.shape_comparison.row_loss_percentage

        if row_loss_pct > 30.0:
            findings.append(
                CriticFinding(
                    finding_id=f"crit_row_{uuid.uuid4().hex[:8]}",
                    finding_type="EXCESSIVE_ROW_LOSS",
                    severity=RiskLevel.CRITICAL,
                    title="Severe Row Loss Exceeds Safe Threshold",
                    description=(
                        f"The repair operations purged {row_loss_pct:.1f}% of dataset rows "
                        f"({report.shape_comparison.rows_before} -> {report.shape_comparison.rows_after}), "
                        f"exceeding the critical 30% threshold."
                    ),
                    evidence=f"{row_loss_pct:.1f}% rows removed",
                    observed_value=row_loss_pct,
                    threshold=30.0,
                    affected_operation="ROW_DROP_OR_DEDUPLICATION",
                    recommended_action="Use statistical imputation instead of row dropping; review deduplication criteria",
                )
            )
        elif row_loss_pct > 15.0:
            findings.append(
                CriticFinding(
                    finding_id=f"crit_row_{uuid.uuid4().hex[:8]}",
                    finding_type="EXCESSIVE_ROW_LOSS",
                    severity=RiskLevel.MEDIUM,
                    title="Elevated Row Loss Warning",
                    description=(
                        f"The repair operations removed {row_loss_pct:.1f}% of dataset rows "
                        f"({report.shape_comparison.rows_before} -> {report.shape_comparison.rows_after}), "
                        f"exceeding the 15% advisory threshold."
                    ),
                    evidence=f"{row_loss_pct:.1f}% rows removed",
                    observed_value=row_loss_pct,
                    threshold=15.0,
                    affected_operation="ROW_DROP_OR_DEDUPLICATION",
                    recommended_action="Verify that removed rows were genuinely corrupt and not valid minority instances",
                )
            )

    def _check_dimension_explosion(
        self,
        report: ValidationReport,
        findings: list[CriticFinding],
        affected_cols: set[str],
    ) -> None:
        """Checks for excessive column growth, especially after one-hot encoding.
        Architecture threshold:
        - > 5x dimension growth -> WARNING
        - > 10x dimension growth -> FAIL
        """
        cols_b = max(1, report.shape_comparison.columns_before)
        cols_a = report.shape_comparison.columns_after
        expansion_factor = cols_a / cols_b

        if expansion_factor > 10.0:
            findings.append(
                CriticFinding(
                    finding_id=f"crit_dim_{uuid.uuid4().hex[:8]}",
                    finding_type="DIMENSION_EXPLOSION",
                    severity=RiskLevel.HIGH,
                    title="Severe Dimensionality Explosion Detected",
                    description=(
                        f"Dataset feature space expanded by {expansion_factor:.1f}x "
                        f"({cols_b} -> {cols_a} columns), inducing extreme sparsity."
                    ),
                    evidence=f"{expansion_factor:.1f}x column expansion",
                    observed_value=expansion_factor,
                    threshold=10.0,
                    affected_operation="ONE_HOT_ENCODING",
                    recommended_action="Replace one-hot encoding with frequency encoding or binary representation",
                )
            )
        elif expansion_factor > 5.0:
            findings.append(
                CriticFinding(
                    finding_id=f"crit_dim_{uuid.uuid4().hex[:8]}",
                    finding_type="DIMENSION_EXPLOSION",
                    severity=RiskLevel.MEDIUM,
                    title="High Dimensionality Growth Advisory",
                    description=(
                        f"Dataset columns expanded by {expansion_factor:.1f}x "
                        f"({cols_b} -> {cols_a} columns), exceeding the 5x warning threshold."
                    ),
                    evidence=f"{expansion_factor:.1f}x column expansion",
                    observed_value=expansion_factor,
                    threshold=5.0,
                    affected_operation="ONE_HOT_ENCODING",
                    recommended_action="Review high-cardinality features and consider dimensionality reduction",
                )
            )

    def _check_distribution_distortion(
        self,
        report: ValidationReport,
        execution_summary: RepairPlanExecutionSummary | None,
        findings: list[CriticFinding],
        affected_cols: set[str],
    ) -> None:
        """Checks for unintended distribution distortion in numerical columns.
        Threshold:
        - mean or std shift > 0.5 sigma -> WARNING
        - extreme shift > 2.0 sigma on untransformed column -> FAIL
        """
        # Collect explicitly approved transformation columns
        transformed_cols = set()
        if execution_summary:
            for op in execution_summary.operation_results:
                if any(
                    k in op.operation_type
                    for k in (
                        "TRANSFORMATION",
                        "ROBUST_TRANSFORMATION",
                        "SCALE",
                        "OUTLIER",
                        "CLIP",
                        "WINSOR",
                        "IMPUTATION",
                        "IMPUTE",
                    )
                ):
                    transformed_cols.update(op.affected_columns)

        for dist in report.distribution_results:
            col = dist.column
            shift = dist.mean_shift_sigma
            std_ratio = dist.std_shift_ratio
            is_transformed = col in transformed_cols

            if shift > 2.0 and not is_transformed:
                affected_cols.add(col)
                findings.append(
                    CriticFinding(
                        finding_id=f"crit_dist_{uuid.uuid4().hex[:8]}",
                        finding_type="DISTRIBUTION_DISTORTION",
                        severity=RiskLevel.HIGH,
                        title=f"Severe Distribution Distortion in '{col}'",
                        description=(
                            f"Feature '{col}' mean shifted by {shift:.2f} sigma "
                            f"(before: {dist.mean_before:.2f}, after: {dist.mean_after:.2f}) "
                            f"without an approved scaling or transformation operation."
                        ),
                        evidence=f"Mean shift = {shift:.2f} sigma (Wasserstein: {dist.wasserstein_distance:.3f})",
                        observed_value=shift,
                        threshold=2.0,
                        affected_operation="IMPUTATION_OR_OUTLIER_REMEDIATION",
                        affected_columns=[col],
                        recommended_action=f"Switch to median imputation or less aggressive outlier bounds on '{col}'",
                    )
                )
            elif shift > 0.5 and not is_transformed:
                affected_cols.add(col)
                findings.append(
                    CriticFinding(
                        finding_id=f"crit_dist_{uuid.uuid4().hex[:8]}",
                        finding_type="DISTRIBUTION_DISTORTION",
                        severity=RiskLevel.MEDIUM,
                        title=f"Moderate Distribution Drift in '{col}'",
                        description=(
                            f"Feature '{col}' mean shifted by {shift:.2f} sigma "
                            f"(threshold: 0.5 sigma; Wasserstein: {dist.wasserstein_distance:.3f})."
                        ),
                        evidence=f"Mean shift = {shift:.2f} sigma",
                        observed_value=shift,
                        threshold=0.5,
                        affected_operation="IMPUTATION_OR_OUTLIER_REMEDIATION",
                        affected_columns=[col],
                        recommended_action=f"Verify that distribution shift in '{col}' aligns with cleaning objectives",
                    )
                )

            # Check extreme standard deviation collapse (variance collapse)
            if std_ratio > 0.8 and dist.std_after < dist.std_before and not is_transformed:
                affected_cols.add(col)
                findings.append(
                    CriticFinding(
                        finding_id=f"crit_var_{uuid.uuid4().hex[:8]}",
                        finding_type="DISTRIBUTION_DISTORTION",
                        severity=RiskLevel.HIGH,
                        title=f"Variance Collapse in '{col}'",
                        description=(
                            f"Standard deviation for '{col}' collapsed from {dist.std_before:.2f} to {dist.std_after:.2f} "
                            f"({std_ratio * 100:.1f}% reduction), indicating potential over-imputation or excessive clipping."
                        ),
                        evidence=f"Std reduced by {std_ratio * 100:.1f}%",
                        observed_value=std_ratio,
                        threshold=0.8,
                        affected_operation="OUTLIER_CLIPPING_OR_IMPUTATION",
                        affected_columns=[col],
                        recommended_action=f"Relax clipping bounds or use model-based imputation for '{col}'",
                    )
                )

    def _check_synthetic_anomalies(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        findings: list[CriticFinding],
        affected_cols: set[str],
    ) -> None:
        """Checks for new artificial corruptions introduced by repairs (new NaNs, Infs, impossible states)."""
        if len(df_after) == 0:
            findings.append(
                CriticFinding(
                    finding_id=f"crit_empty_{uuid.uuid4().hex[:8]}",
                    finding_type="SYNTHETIC_ANOMALY",
                    severity=RiskLevel.CRITICAL,
                    title="Repaired Dataset is Completely Empty",
                    description="The executed transformations eliminated 100% of observations.",
                    evidence="len(df_after) == 0",
                    observed_value=0,
                    threshold=1,
                    recommended_action="Halt immediately; revoke row drops and review filters",
                )
            )
            return

        # Check for newly introduced NaNs in previously non-null columns
        for col in df_before.columns:
            if col in df_after.columns:
                nulls_before = int(df_before[col].isna().sum())
                nulls_after = int(df_after[col].isna().sum())
                if nulls_before == 0 and nulls_after > 0:
                    affected_cols.add(col)
                    findings.append(
                        CriticFinding(
                            finding_id=f"crit_nan_{uuid.uuid4().hex[:8]}",
                            finding_type="SYNTHETIC_ANOMALY",
                            severity=RiskLevel.HIGH,
                            title=f"Synthetic Nulls Introduced in '{col}'",
                            description=(
                                f"Column '{col}' had 0 null values prior to repair, but now contains "
                                f"{nulls_after} missing / NaN values."
                            ),
                            evidence=f"0 -> {nulls_after} nulls",
                            observed_value=nulls_after,
                            threshold=0,
                            affected_columns=[col],
                            recommended_action=f"Investigate type coercion or failed transformation in '{col}'",
                        )
                    )

        # Check for newly introduced Infinite values
        num_cols = df_after.select_dtypes(include=[np.number]).columns
        for col in num_cols:
            if col in df_before.columns and pd.api.types.is_numeric_dtype(df_before[col]):
                inf_b = int(np.isinf(df_before[col].dropna()).sum())
            else:
                inf_b = 0

            inf_a = int(np.isinf(df_after[col].dropna()).sum())
            if inf_a > inf_b:
                affected_cols.add(col)
                findings.append(
                    CriticFinding(
                        finding_id=f"crit_inf_{uuid.uuid4().hex[:8]}",
                        finding_type="SYNTHETIC_ANOMALY",
                        severity=RiskLevel.CRITICAL,
                        title=f"Infinite Values Created in '{col}'",
                        description=f"Repair introduced {inf_a - inf_b} infinite values into feature '{col}'.",
                        evidence=f"{inf_b} -> {inf_a} infinite values",
                        observed_value=inf_a,
                        threshold=inf_b,
                        affected_columns=[col],
                        recommended_action=f"Apply robust denominator scaling or clip infinite results in '{col}'",
                    )
                )

    def _check_structural_damage(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        execution_summary: RepairPlanExecutionSummary | None,
        findings: list[CriticFinding],
        affected_cols: set[str],
    ) -> None:
        """Checks for unexpected column deletions, duplicate column headers, and accidental index columns."""
        # Check accidental index columns (e.g., Unnamed: 0, index)
        index_cols = [c for c in df_after.columns if "unnamed" in str(c).lower() or c == "level_0"]
        if index_cols:
            affected_cols.update(index_cols)
            findings.append(
                CriticFinding(
                    finding_id=f"crit_idx_{uuid.uuid4().hex[:8]}",
                    finding_type="STRUCTURAL_DAMAGE",
                    severity=RiskLevel.CRITICAL,
                    title="Accidental Index Column Persisted in Dataset",
                    description=f"Repaired dataset contains spurious index columns: {index_cols}.",
                    evidence=f"Spurious columns: {index_cols}",
                    observed_value=index_cols,
                    threshold="none",
                    affected_columns=index_cols,
                    recommended_action="Ensure serialization does not persist DataFrame indices",
                )
            )

        # Check duplicate column names
        cols_list = list(df_after.columns)
        if len(cols_list) != len(set(cols_list)):
            dups = [c for c in set(cols_list) if cols_list.count(c) > 1]
            affected_cols.update(dups)
            findings.append(
                CriticFinding(
                    finding_id=f"crit_dupcol_{uuid.uuid4().hex[:8]}",
                    finding_type="STRUCTURAL_DAMAGE",
                    severity=RiskLevel.CRITICAL,
                    title="Duplicate Column Names in Repaired Schema",
                    description=f"Repaired schema contains duplicate column headers: {dups}.",
                    evidence=f"Duplicate headers: {dups}",
                    observed_value=dups,
                    threshold="0 duplicate columns",
                    affected_columns=dups,
                    recommended_action="Ensure encoding agents prepend distinct unique prefixes",
                )
            )

        # Check for unapproved column drops
        approved_dropped = set()
        if execution_summary:
            for op in execution_summary.operation_results:
                dropped_col = getattr(op.encoding_metadata, "dropped_column", None) if op.encoding_metadata else None
                orig_col = getattr(op.encoding_metadata, "original_column", None) if op.encoding_metadata else None
                enc_gen_cols = getattr(op.encoding_metadata, "generated_columns", None) if op.encoding_metadata else None
                if any(k in op.operation_type for k in ("DROP", "CONSTANT", "ENCODING")) or dropped_col or enc_gen_cols:
                    approved_dropped.update(op.affected_columns)
                    if dropped_col:
                        approved_dropped.add(dropped_col)
                    if orig_col:
                        approved_dropped.add(orig_col)

        missing_cols = set(df_before.columns) - set(df_after.columns)
        unapproved_missing = missing_cols - approved_dropped
        if unapproved_missing:
            affected_cols.update(unapproved_missing)
            findings.append(
                CriticFinding(
                    finding_id=f"crit_drop_{uuid.uuid4().hex[:8]}",
                    finding_type="STRUCTURAL_DAMAGE",
                    severity=RiskLevel.HIGH,
                    title="Unapproved Column Dropping Detected",
                    description=(
                        f"Features {list(unapproved_missing)} dropped / disappeared from dataset "
                        f"without authorization in the approved RepairPlan."
                    ),
                    evidence=f"Dropped without plan: {list(unapproved_missing)}",
                    observed_value=list(unapproved_missing),
                    threshold="0 unapproved drops",
                    affected_columns=list(unapproved_missing),
                    recommended_action="Restore dropped columns or obtain explicit operator approval",
                )
            )

    def _check_leakage_risk(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        execution_summary: RepairPlanExecutionSummary | None,
        findings: list[CriticFinding],
        affected_cols: set[str],
    ) -> None:
        """Inspects for target leakage risks, identifier conversion into features, or target-derived columns."""
        if not execution_summary:
            return

        for op in execution_summary.operation_results:
            op_type = op.operation_type
            # Check if unsupervised target encoding was somehow executed
            if "TARGET_ENCODING" in op_type and op.status == "SUCCESS":
                findings.append(
                    CriticFinding(
                        finding_id=f"crit_leak_{uuid.uuid4().hex[:8]}",
                        finding_type="DATA_LEAKAGE_RISK",
                        severity=RiskLevel.CRITICAL,
                        title="Suspicious Target Encoding Without Leakage Isolation",
                        description=(
                            "TARGET_ENCODING was applied directly without out-of-fold cross-validation, "
                            "creating severe target leakage into feature representations."
                        ),
                        evidence=f"Operation: {op_type}",
                        affected_operation=op_type,
                        affected_columns=op.affected_columns,
                        recommended_action="Remove target encoding; use one-hot or frequency encoding instead",
                    )
                )

            # Check if an identifier column was converted into numerical features
            if "ENCODING" in op_type and op.status == "SUCCESS":
                for col in op.affected_columns:
                    col_lower = str(col).lower()
                    if col_lower in ("id", "identifier", "uuid", "guid", "row_id", "record_id") or col_lower.endswith("_id"):
                        affected_cols.add(col)
                        findings.append(
                            CriticFinding(
                                finding_id=f"crit_id_{uuid.uuid4().hex[:8]}",
                                finding_type="DATA_LEAKAGE_RISK",
                                severity=RiskLevel.HIGH,
                                title=f"Identifier Column '{col}' Was Encoded Into Feature Tensors",
                                description=(
                                    f"Identifier column '{col}' was converted into numerical predictor features. "
                                    f"This risks severe artificial memorization and downstream target leakage."
                                ),
                                evidence=f"Encoded identifier: {col}",
                                affected_operation=op_type,
                                affected_columns=[col],
                                recommended_action=f"Exclude ID column '{col}' from feature tensors via ID_COLUMN_REVIEW",
                            )
                        )

    async def execute(self, state: Any) -> Any:
        """Executes adversarial critique workflow hook for BaseAgent compliance."""
        self.logger.info("AdversarialCriticAgent executing hook for state")
        return state


# Registry-compatible alias
CriticAgent = AdversarialCriticAgent
