"""ValidationAgent: Empirical differential validator comparing pre- and post-repair dataset states.
Computes shape deltas, canonical quality dimension scores, statistical distribution shift
(Wasserstein distance, KS test), categorical tensor encoding validation, and repair-specific impacts.
Strictly deterministic and read-only: never mutates input datasets.
"""

import uuid
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from app.agents.base import BaseAgent
from app.agents.profiler_agent import DataProfilingAgent
from app.agents.quality_assessor_agent import QualityAssessmentAgent
from app.core.logging import get_logger
from app.schemas.enums import QualityDimension, ValidationStatus
from app.schemas.repair import RepairPlanExecutionSummary
from app.schemas.validation import (
    DimensionValidationResult,
    DistributionValidationResult,
    EncodingValidationResult,
    RepairSpecificValidationResult,
    ShapeComparison,
    ValidationReport,
)

logger = get_logger("syntera.agents.validation")


class ValidationAgent(BaseAgent):
    """Empirical differential analysis engine comparing pre- and post-repair dataset states.
    Validates repair efficacy, assesses quality score deltas across all 6 canonical dimensions,
    quantifies distribution preservation, and verifies categorical tensor encodings.
    """

    def __init__(self) -> None:
        super().__init__(
            name="ValidationAgent",
            description="Performs empirical before/after validation, distribution drift testing, and encoding verification.",
        )
        self.default_operation = "VALIDATE_REPAIR"
        self._profiler = DataProfilingAgent()
        self._assessor = QualityAssessmentAgent()

    def validate(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        dataset_id: str,
        source_version: str = "v0",
        repaired_version: str = "v1",
        execution_summary: RepairPlanExecutionSummary | None = None,
    ) -> ValidationReport:
        """Executes full empirical differential validation between before and after dataset snapshots.
        Strictly read-only: creates isolated copies to ensure zero side-effects.
        """
        # Ensure complete isolation
        df_b = df_before.copy()
        df_a = df_after.copy()

        validation_id = f"val_{uuid.uuid4().hex[:12]}"
        logger.info(f"Starting empirical validation [{validation_id}] for dataset '{dataset_id}' ({source_version} -> {repaired_version})")

        # 1. Shape Comparison
        shape_comp = self._compare_shapes(df_b, df_a)

        # 2. Profiles and Canonical Quality Scores
        profile_b = self._profiler.profile_dataframe(df_b, dataset_id=dataset_id, version_id=source_version)
        profile_a = self._profiler.profile_dataframe(df_a, dataset_id=dataset_id, version_id=repaired_version)

        quality_b = self._assessor.assess_quality(profile_b)
        quality_a = self._assessor.assess_quality(profile_a)

        pre_score = float(quality_b.overall_score)
        post_score = float(quality_a.overall_score)
        score_delta = round(post_score - pre_score, 2)

        # 3. Canonical Six Quality Dimensions Comparison
        dimension_results = self._compare_dimensions(quality_b, quality_a, df_b, df_a)

        # 4. Distribution Preservation Analysis for Numerical Features
        distribution_results = self._analyze_distributions(df_b, df_a)

        # 5. Categorical Tensor Encoding Validation
        encoding_results = self._validate_encodings(df_b, df_a, execution_summary)

        # 6. Repair-Specific Impact Validation
        repair_results = self._validate_repair_operations(df_b, df_a, execution_summary)

        # 7. Aggregate Before vs After Empirical Metrics
        before_metrics = self._extract_empirical_metrics(df_b, profile_b, quality_b)
        after_metrics = self._extract_empirical_metrics(df_a, profile_a, quality_a)

        # 8. Synthesize Overall Status, Warnings, and Failures
        warnings: list[str] = []
        failures: list[str] = []

        # Check for significant score regressions
        if score_delta < -5.0:
            failures.append(f"Overall quality score degraded from {pre_score:.1f} to {post_score:.1f} (delta: {score_delta:.1f}).")
        elif score_delta < 0.0:
            warnings.append(f"Overall quality score slightly decreased by {abs(score_delta):.1f} points.")

        # Check dimension-level degradation
        for dr in dimension_results:
            if dr.status == ValidationStatus.FAIL:
                failures.append(f"Dimension '{dr.dimension}' failed validation: score changed from {dr.before_score:.1f} to {dr.after_score:.1f} ({dr.delta:+.1f}).")
            elif dr.status == ValidationStatus.PASS_WITH_WARNINGS:
                warnings.extend(dr.warnings)

        # Check distribution warnings
        for dist in distribution_results:
            if dist.status == ValidationStatus.PASS_WITH_WARNINGS:
                warnings.extend([f"Column '{dist.column}': {w}" for w in dist.warnings])

        # Check encoding warnings
        for enc in encoding_results:
            if enc.status == ValidationStatus.FAIL:
                failures.extend([f"Encoding for '{enc.column}': {w}" for w in enc.warnings])
            elif enc.status == ValidationStatus.PASS_WITH_WARNINGS:
                warnings.extend([f"Encoding for '{enc.column}': {w}" for w in enc.warnings])

        # Determine overall status
        if failures:
            overall_status = ValidationStatus.FAIL
        elif warnings:
            overall_status = ValidationStatus.PASS_WITH_WARNINGS
        else:
            overall_status = ValidationStatus.PASS

        report = ValidationReport(
            validation_id=validation_id,
            dataset_id=dataset_id,
            source_version=source_version,
            repaired_version=repaired_version,
            overall_status=overall_status,
            pre_repair_score=pre_score,
            post_repair_score=post_score,
            score_delta=score_delta,
            shape_comparison=shape_comp,
            before_metrics=before_metrics,
            after_metrics=after_metrics,
            dimension_results=dimension_results,
            distribution_results=distribution_results,
            encoding_results=encoding_results,
            repair_results=repair_results,
            warnings=warnings,
            failures=failures,
            generated_at=datetime.utcnow(),
        )

        logger.info(f"Validation completed [{validation_id}]: status={overall_status}, score {pre_score:.1f} -> {post_score:.1f} ({score_delta:+.1f})")
        return report

    def _compare_shapes(self, df_before: pd.DataFrame, df_after: pd.DataFrame) -> ShapeComparison:
        """Computes shape dimensions and percentage changes."""
        rows_b = int(len(df_before))
        rows_a = int(len(df_after))
        row_delta = rows_a - rows_b
        row_loss_pct = round(max(0.0, (rows_b - rows_a) / rows_b * 100.0), 2) if rows_b > 0 else 0.0

        cols_b = int(len(df_before.columns))
        cols_a = int(len(df_after.columns))
        col_delta = cols_a - cols_b
        col_growth_pct = round(max(0.0, (cols_a - cols_b) / cols_b * 100.0), 2) if cols_b > 0 else 0.0

        return ShapeComparison(
            rows_before=rows_b,
            rows_after=rows_a,
            row_delta=row_delta,
            row_loss_percentage=row_loss_pct,
            columns_before=cols_b,
            columns_after=cols_a,
            column_delta=col_delta,
            column_growth_percentage=col_growth_pct,
        )

    def _compare_dimensions(
        self,
        quality_before: Any,
        quality_after: Any,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
    ) -> list[DimensionValidationResult]:
        """Compares scores and metrics across the canonical 6 quality dimensions."""
        dims = [
            QualityDimension.COMPLETENESS,
            QualityDimension.UNIQUENESS,
            QualityDimension.VALIDITY,
            QualityDimension.CONSISTENCY,
            QualityDimension.ACCURACY_PLAUSIBILITY,
            QualityDimension.INTEGRITY,
        ]

        scores_b = quality_before.dimension_scores
        scores_a = quality_after.dimension_scores

        results: list[DimensionValidationResult] = []

        for dim in dims:
            dim_key = str(dim.value)
            score_b = float(getattr(scores_b, dim_key, 0.0))
            score_a = float(getattr(scores_a, dim_key, 0.0))
            delta = round(score_a - score_b, 2)

            evidence: dict[str, Any] = {}
            warnings: list[str] = []
            status = ValidationStatus.PASS

            # Calculate empirical dimension-specific evidence
            if dim == QualityDimension.COMPLETENESS:
                nulls_b = int(df_before.isna().sum().sum())
                nulls_a = int(df_after.isna().sum().sum())
                cells_b = max(1, df_before.size)
                cells_a = max(1, df_after.size)
                evidence = {
                    "total_missing_cells_before": nulls_b,
                    "total_missing_cells_after": nulls_a,
                    "missing_percentage_before": round(nulls_b / cells_b * 100.0, 2),
                    "missing_percentage_after": round(nulls_a / cells_a * 100.0, 2),
                    "columns_with_missing_before": int((df_before.isna().sum() > 0).sum()),
                    "columns_with_missing_after": int((df_after.isna().sum() > 0).sum()),
                }
                if delta < -5.0:
                    status = ValidationStatus.FAIL
                    warnings.append(f"Completeness degraded by {abs(delta):.1f} points.")
                elif delta < 0.0:
                    status = ValidationStatus.PASS_WITH_WARNINGS
                    warnings.append(f"Completeness decreased slightly by {abs(delta):.1f} points.")

            elif dim == QualityDimension.UNIQUENESS:
                dups_b = int(df_before.duplicated().sum())
                dups_a = int(df_after.duplicated().sum())
                evidence = {
                    "duplicate_rows_before": dups_b,
                    "duplicate_rows_after": dups_a,
                    "duplicate_percentage_before": round(dups_b / max(1, len(df_before)) * 100.0, 2),
                    "duplicate_percentage_after": round(dups_a / max(1, len(df_after)) * 100.0, 2),
                    "rows_removed": max(0, len(df_before) - len(df_after)),
                }
                if dups_a > dups_b:
                    status = ValidationStatus.FAIL
                    warnings.append(f"Duplicate rows increased from {dups_b} to {dups_a}.")
                elif delta < 0.0:
                    status = ValidationStatus.PASS_WITH_WARNINGS

            elif dim == QualityDimension.VALIDITY:
                # Count infinities and invalid floats
                inf_b = int(np.isinf(df_before.select_dtypes(include=[np.number])).sum().sum()) if not df_before.empty else 0
                inf_a = int(np.isinf(df_after.select_dtypes(include=[np.number])).sum().sum()) if not df_after.empty else 0
                evidence = {
                    "infinite_values_before": inf_b,
                    "infinite_values_after": inf_a,
                    "null_cells_after": int(df_after.isna().sum().sum()),
                }
                if inf_a > inf_b:
                    status = ValidationStatus.FAIL
                    warnings.append(f"Infinite values increased from {inf_b} to {inf_a}.")
                elif delta < -5.0:
                    status = ValidationStatus.FAIL
                elif delta < 0.0:
                    status = ValidationStatus.PASS_WITH_WARNINGS

            elif dim == QualityDimension.CONSISTENCY:
                # String casing inconsistency counts
                inconsistent_str_cols_b = 0
                inconsistent_str_cols_a = 0
                for col in df_before.select_dtypes(include=["object", "string"]).columns:
                    val_set = df_before[col].dropna().astype(str)
                    if len(val_set.unique()) > len(val_set.str.lower().str.strip().unique()):
                        inconsistent_str_cols_b += 1
                for col in df_after.select_dtypes(include=["object", "string"]).columns:
                    val_set = df_after[col].dropna().astype(str)
                    if len(val_set.unique()) > len(val_set.str.lower().str.strip().unique()):
                        inconsistent_str_cols_a += 1

                evidence = {
                    "inconsistent_casing_columns_before": inconsistent_str_cols_b,
                    "inconsistent_casing_columns_after": inconsistent_str_cols_a,
                }
                if delta < -5.0:
                    status = ValidationStatus.FAIL
                elif delta < 0.0:
                    status = ValidationStatus.PASS_WITH_WARNINGS

            elif dim == QualityDimension.ACCURACY_PLAUSIBILITY:
                # Statistical anomaly and outlier counts
                outliers_b = 0
                outliers_a = 0
                for col in df_before.select_dtypes(include=[np.number]).columns:
                    s = df_before[col].dropna()
                    if len(s) >= 4:
                        q25, q75 = s.quantile(0.25), s.quantile(0.75)
                        iqr = q75 - q25
                        if iqr > 0:
                            outliers_b += int(((s < (q25 - 1.5 * iqr)) | (s > (q75 + 1.5 * iqr))).sum())

                for col in df_after.select_dtypes(include=[np.number]).columns:
                    s = df_after[col].dropna()
                    if len(s) >= 4:
                        q25, q75 = s.quantile(0.25), s.quantile(0.75)
                        iqr = q75 - q25
                        if iqr > 0:
                            outliers_a += int(((s < (q25 - 1.5 * iqr)) | (s > (q75 + 1.5 * iqr))).sum())

                evidence = {
                    "statistical_iqr_outliers_before": outliers_b,
                    "statistical_iqr_outliers_after": outliers_a,
                    "terminology_note": "Evaluated as statistical anomaly reduction, not absolute ground-truth accuracy.",
                }
                if delta < -5.0:
                    status = ValidationStatus.FAIL
                elif delta < 0.0:
                    status = ValidationStatus.PASS_WITH_WARNINGS

            elif dim == QualityDimension.INTEGRITY:
                const_b = int((df_before.nunique(dropna=False) <= 1).sum())
                const_a = int((df_after.nunique(dropna=False) <= 1).sum())
                has_index_col = any("unnamed" in str(c).lower() for c in df_after.columns)
                evidence = {
                    "constant_columns_before": const_b,
                    "constant_columns_after": const_a,
                    "accidental_index_detected": has_index_col,
                    "duplicate_column_headers": len(df_after.columns) - len(set(df_after.columns)),
                }
                if has_index_col:
                    status = ValidationStatus.FAIL
                    warnings.append("Detected accidental index column ('Unnamed: 0') in repaired dataset.")
                elif delta < -5.0:
                    status = ValidationStatus.FAIL
                elif delta < 0.0:
                    status = ValidationStatus.PASS_WITH_WARNINGS

            results.append(
                DimensionValidationResult(
                    dimension=dim,
                    before_score=round(score_b, 2),
                    after_score=round(score_a, 2),
                    delta=delta,
                    status=status,
                    evidence=evidence,
                    warnings=warnings,
                )
            )

        return results

    def _analyze_distributions(
        self, df_before: pd.DataFrame, df_after: pd.DataFrame
    ) -> list[DistributionValidationResult]:
        """Analyzes distribution preservation for numerical columns present in both datasets.
        Uses Wasserstein distance, Kolmogorov-Smirnov test, and normalized sigma shifts.
        """
        results: list[DistributionValidationResult] = []

        num_cols_b = set(df_before.select_dtypes(include=[np.number]).columns)
        num_cols_a = set(df_after.select_dtypes(include=[np.number]).columns)
        common_cols = sorted(num_cols_b.intersection(num_cols_a))

        for col in common_cols:
            s_b = df_before[col].dropna()
            s_a = df_after[col].dropna()

            # Filter finite numbers
            s_b = s_b[np.isfinite(s_b)]
            s_a = s_a[np.isfinite(s_a)]

            if len(s_b) < 2 or len(s_a) < 2:
                continue

            mean_b = float(s_b.mean())
            mean_a = float(s_a.mean())
            std_b = float(s_b.std(ddof=1)) if len(s_b) > 1 else 0.0
            std_a = float(s_a.std(ddof=1)) if len(s_a) > 1 else 0.0
            med_b = float(s_b.median())
            med_a = float(s_a.median())

            # Mean shift normalized by std_before
            mean_shift_sigma = round(abs(mean_a - mean_b) / std_b, 4) if std_b > 1e-9 else 0.0
            std_shift_ratio = round(abs(std_a - std_b) / std_b, 4) if std_b > 1e-9 else 0.0

            # Quantiles
            q_b = {
                "p25": round(float(s_b.quantile(0.25)), 4),
                "p50": round(float(s_b.quantile(0.50)), 4),
                "p75": round(float(s_b.quantile(0.75)), 4),
            }
            q_a = {
                "p25": round(float(s_a.quantile(0.25)), 4),
                "p50": round(float(s_a.quantile(0.50)), 4),
                "p75": round(float(s_a.quantile(0.75)), 4),
            }

            # Wasserstein distance
            try:
                w_dist = float(stats.wasserstein_distance(s_b, s_a))
            except Exception:
                w_dist = 0.0

            # Kolmogorov-Smirnov test
            try:
                ks_res = stats.ks_2samp(s_b, s_a)
                ks_stat = float(ks_res.statistic)
                ks_p = float(ks_res.pvalue)
            except Exception:
                ks_stat = 0.0
                ks_p = None

            warnings: list[str] = []
            status = ValidationStatus.PASS

            # Check threshold: mean shift > 0.5 sigma
            if mean_shift_sigma > 0.5:
                status = ValidationStatus.PASS_WITH_WARNINGS
                warnings.append(f"Mean shifted by {mean_shift_sigma:.2f} sigma (> 0.5 sigma threshold).")

            if std_shift_ratio > 0.5:
                if status == ValidationStatus.PASS:
                    status = ValidationStatus.PASS_WITH_WARNINGS
                warnings.append(f"Standard deviation shifted by {std_shift_ratio * 100:.1f}%.")

            results.append(
                DistributionValidationResult(
                    column=col,
                    wasserstein_distance=round(w_dist, 4),
                    ks_statistic=round(ks_stat, 4),
                    ks_p_value=round(ks_p, 4) if ks_p is not None else None,
                    mean_before=round(mean_b, 4),
                    mean_after=round(mean_a, 4),
                    mean_shift_sigma=mean_shift_sigma,
                    std_before=round(std_b, 4),
                    std_after=round(std_a, 4),
                    std_shift_ratio=std_shift_ratio,
                    median_before=round(med_b, 4),
                    median_after=round(med_a, 4),
                    quantiles_before=q_b,
                    quantiles_after=q_a,
                    status=status,
                    warnings=warnings,
                )
            )

        return results

    def _validate_encodings(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        execution_summary: RepairPlanExecutionSummary | None,
    ) -> list[EncodingValidationResult]:
        """Validates that categorical encodings produced valid numerical tensors without corruption."""
        results: list[EncodingValidationResult] = []

        if not execution_summary:
            return results

        for op_res in execution_summary.operation_results:
            meta = op_res.encoding_metadata
            if not meta:
                continue

            col = getattr(meta, "original_column", None) or getattr(meta, "column", "")
            enc_type = getattr(meta, "encoding_strategy", None) or getattr(meta, "encoding_type", "unknown")
            gen_cols = getattr(meta, "generated_columns", None) or []
            mapping = getattr(meta, "category_mapping", None) or getattr(meta, "mapping", {})

            warnings: list[str] = []
            status = ValidationStatus.PASS
            all_valid = True

            # Determine unique categories before
            cats_before_count = 0
            orig_type = "unknown"
            if col in df_before.columns:
                cats_before_count = int(df_before[col].dropna().nunique())
                orig_type = str(df_before[col].dtype)

            # Check generated columns exist in df_after
            for gc in gen_cols:
                if gc not in df_after.columns:
                    status = ValidationStatus.FAIL
                    warnings.append(f"Generated encoding column '{gc}' is missing in repaired dataset.")
                    all_valid = False
                else:
                    # Check that values are numerical
                    if not pd.api.types.is_numeric_dtype(df_after[gc]):
                        status = ValidationStatus.FAIL
                        warnings.append(f"Generated column '{gc}' is not numeric (dtype: {df_after[gc].dtype}).")
                        all_valid = False

            # Check accidental index column
            has_index = any("unnamed" in str(c).lower() for c in gen_cols)
            if has_index:
                status = ValidationStatus.FAIL
                warnings.append("Detected index column pattern in generated encoding columns.")

            # Calculate dimension expansion ratio
            exp_ratio = float(len(gen_cols)) if gen_cols else 1.0

            results.append(
                EncodingValidationResult(
                    column=col,
                    original_type=orig_type,
                    unique_categories_before=cats_before_count,
                    generated_columns=gen_cols,
                    generated_columns_count=len(gen_cols),
                    encoding_type=enc_type,
                    mapping=mapping,
                    dimension_expansion_ratio=exp_ratio,
                    has_accidental_index=has_index,
                    all_values_valid=all_valid,
                    status=status,
                    warnings=warnings,
                )
            )

        return results

    def _validate_repair_operations(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        execution_summary: RepairPlanExecutionSummary | None,
    ) -> list[RepairSpecificValidationResult]:
        """Empirically inspects whether each executed repair achieved its intended remediation."""
        results: list[RepairSpecificValidationResult] = []

        if not execution_summary:
            return results

        for op_res in execution_summary.operation_results:
            op_type = op_res.operation_type
            targets = op_res.affected_columns
            status = ValidationStatus.PASS
            warnings: list[str] = []
            before_ev: dict[str, Any] = {}
            after_ev: dict[str, Any] = {}
            delta_summary = ""

            if "DUPLICATE" in op_type:
                dups_b = int(df_before.duplicated().sum())
                dups_a = int(df_after.duplicated().sum())
                before_ev = {"duplicate_rows": dups_b}
                after_ev = {"duplicate_rows": dups_a}
                delta_summary = f"Duplicates changed from {dups_b} to {dups_a} ({dups_b - dups_a} purged)."
                if dups_a > 0:
                    status = ValidationStatus.PASS_WITH_WARNINGS
                    warnings.append(f"{dups_a} duplicate rows remain after deduplication.")

            elif "MISSING_VALUE" in op_type:
                missing_b = int(df_before[targets].isna().sum().sum()) if all(t in df_before.columns for t in targets) else 0
                missing_a = int(df_after[targets].isna().sum().sum()) if all(t in df_after.columns for t in targets) else 0
                before_ev = {"null_count": missing_b}
                after_ev = {"null_count": missing_a}
                delta_summary = f"Missing cells in {targets} changed from {missing_b} to {missing_a}."
                if missing_a > 0 and "DROP" not in op_type:
                    status = ValidationStatus.PASS_WITH_WARNINGS
                    warnings.append(f"{missing_a} missing values remain in target columns.")

            elif "INVALID_VALUE" in op_type:
                inf_b = int(np.isinf(df_before.select_dtypes(include=[np.number])).sum().sum())
                inf_a = int(np.isinf(df_after.select_dtypes(include=[np.number])).sum().sum())
                before_ev = {"infinite_values": inf_b}
                after_ev = {"infinite_values": inf_a}
                delta_summary = f"Infinite values reduced from {inf_b} to {inf_a}."
                if inf_a > 0:
                    status = ValidationStatus.FAIL
                    warnings.append(f"{inf_a} infinite values remain.")

            elif "CONSTANT" in op_type:
                const_cols_remaining = [t for t in targets if t in df_after.columns]
                before_ev = {"constant_columns": targets}
                after_ev = {"remaining_constant_columns": const_cols_remaining}
                delta_summary = f"Dropped {len(targets) - len(const_cols_remaining)} of {len(targets)} constant columns."
                if const_cols_remaining:
                    status = ValidationStatus.FAIL
                    warnings.append(f"Constant columns {const_cols_remaining} were not successfully dropped.")

            else:
                before_ev = {"status": "pre_operation"}
                after_ev = {"status": op_res.status}
                delta_summary = op_res.changes_summary or "Operation executed."

            results.append(
                RepairSpecificValidationResult(
                    operation_type=op_type,
                    target_columns=targets,
                    status=status,
                    before_evidence=before_ev,
                    after_evidence=after_ev,
                    delta_summary=delta_summary,
                    warnings=warnings,
                )
            )

        return results

    def _extract_empirical_metrics(
        self, df: pd.DataFrame, profile: Any, quality_report: Any
    ) -> dict[str, Any]:
        """Extracts key empirical summary metrics for reporting and comparison."""
        total_cells = max(1, df.size)
        null_cells = int(df.isna().sum().sum())
        num_df = df.select_dtypes(include=[np.number])
        inf_cells = int(np.isinf(num_df).sum().sum()) if not num_df.empty else 0

        return {
            "row_count": int(len(df)),
            "column_count": int(len(df.columns)),
            "total_cells": total_cells,
            "missing_cells": null_cells,
            "missing_percentage": round(null_cells / total_cells * 100.0, 2),
            "duplicate_rows": int(df.duplicated().sum()),
            "infinite_cells": inf_cells,
            "overall_quality_score": round(float(quality_report.overall_score), 2),
            "columns": list(df.columns),
        }

    async def execute(self, state: Any) -> Any:
        """Executes validation workflow hook for BaseAgent compliance."""
        self.logger.info("ValidationAgent executing hook for state")
        return state
