"""MLReadinessAgent: Evaluates dataset suitability for downstream ML/DL workflows.
Performs deterministic, library-based checks across missingness, infinities, data types,
categorical encoding, feature cardinality, zero-variance degeneracy, target readiness,
feature/target separation, scaling status, data leakage risks, and schema integrity.
Strictly deterministic and read-only: zero LLM hallucination, never mutates datasets.
"""

import uuid
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd

from app.agents.base import BaseAgent
from app.core.logging import get_logger
from app.schemas.enums import ReadinessStatus, RiskLevel
from app.schemas.profiling import DatasetProfile
from app.schemas.readiness import (
    EncodingSummary,
    LeakageRisk,
    ReadinessCheck,
    ReadinessReport,
    ScalingSummary,
    TargetInformation,
)
from app.schemas.state import WorkflowState
from app.schemas.validation import CriticReport, ValidationReport

logger = get_logger("syntera.agents.readiness")


class MLReadinessAgent(BaseAgent):
    """Deterministic empirical evaluator assessing dataset readiness for Machine Learning and Deep Learning.
    Audits feature tensors, target validity, categorical representations, and information leakage.
    """

    def __init__(self) -> None:
        super().__init__(
            name="MLReadinessAgent",
            description="Evaluates dataset suitability for downstream ML/DL workflows using deterministic empirical checks.",
        )
        self.default_operation = "EVALUATE_READINESS"

    def evaluate(
        self,
        df: pd.DataFrame,
        dataset_id: str,
        evaluated_version: str,
        parent_version: str | None = None,
        profile: DatasetProfile | None = None,
        validation_report: ValidationReport | None = None,
        critic_report: CriticReport | None = None,
        target_column: str | None = None,
    ) -> ReadinessReport:
        """Executes full deterministic ML/DL readiness assessment on an immutable candidate dataset snapshot.
        Strictly read-only: works on an isolated copy to guarantee zero mutation.
        """
        df_work = df.copy()
        report_id = f"readiness_{uuid.uuid4().hex[:12]}"
        logger.info(
            f"Starting ML/DL readiness evaluation [{report_id}] for dataset '{dataset_id}' (version: {evaluated_version})"
        )

        checks: list[ReadinessCheck] = []
        blocking_issues: list[str] = []
        warnings: list[str] = []
        leakage_risks: list[LeakageRisk] = []
        deductions: list[dict[str, Any]] = []

        # Identify target column candidate
        target_candidate = self._resolve_target_candidate(df_work, target_column, profile)

        # 1. Missing Values Check
        chk_missing = self._check_missing_values(df_work)
        checks.append(chk_missing)
        if chk_missing.is_blocking:
            blocking_issues.append(chk_missing.description)

        # 2. NaN / Infinite Values Check
        chk_inf = self._check_nan_infinite(df_work)
        checks.append(chk_inf)
        if chk_inf.is_blocking:
            blocking_issues.append(chk_inf.description)

        # 3. Data Type Readiness Check
        chk_types = self._check_data_types(df_work, target_candidate)
        checks.append(chk_types)
        if chk_types.is_blocking:
            blocking_issues.append(chk_types.description)

        # 4. Categorical Encoding Readiness Check
        chk_encoding, enc_summary = self._check_categorical_encoding(df_work, target_candidate)
        checks.append(chk_encoding)
        if chk_encoding.is_blocking:
            blocking_issues.append(chk_encoding.description)

        # 5. Feature Cardinality & Dimensionality Check
        chk_cardinality = self._check_feature_cardinality(df_work)
        checks.append(chk_cardinality)
        if chk_cardinality.is_blocking:
            blocking_issues.append(chk_cardinality.description)
        elif chk_cardinality.status == "WARNING":
            warnings.append(chk_cardinality.description)

        # 6. Constant / Degenerate Features Check
        chk_constant = self._check_constant_features(df_work)
        checks.append(chk_constant)
        if chk_constant.is_blocking:
            blocking_issues.append(chk_constant.description)
        elif chk_constant.status == "WARNING":
            warnings.append(chk_constant.description)

        # 7. Target / Label Readiness Check
        chk_target, target_info = self._check_target_readiness(df_work, target_candidate)
        checks.append(chk_target)
        if chk_target.is_blocking:
            blocking_issues.append(chk_target.description)
        elif chk_target.status == "WARNING":
            warnings.append(chk_target.description)

        # 8. Feature / Target Separation Check
        chk_separation = self._check_feature_target_separation(df_work, target_candidate, profile)
        checks.append(chk_separation)
        if chk_separation.is_blocking:
            blocking_issues.append(chk_separation.description)
        elif chk_separation.status == "WARNING":
            warnings.append(chk_separation.description)

        # 9. Scaling Readiness Check
        chk_scaling, scaling_summary = self._check_scaling_readiness(df_work, target_candidate)
        checks.append(chk_scaling)
        if chk_scaling.status == "WARNING":
            warnings.append(chk_scaling.description)

        # 10. Data Leakage Risk Check
        chk_leakage, found_leakages = self._check_data_leakage(df_work, target_candidate)
        checks.append(chk_leakage)
        leakage_risks.extend(found_leakages)
        if chk_leakage.is_blocking:
            blocking_issues.append(chk_leakage.description)
        elif chk_leakage.status == "WARNING":
            warnings.append(chk_leakage.description)

        # 11. Schema & Structural Integrity Check
        chk_schema = self._check_schema_integrity(df_work)
        checks.append(chk_schema)
        if chk_schema.is_blocking:
            blocking_issues.append(chk_schema.description)

        # Calculate Explainable Readiness Score and Component Scores
        readiness_score, component_scores, deduction_list = self._calculate_explainable_score(
            checks=checks,
            df=df_work,
            target_info=target_info,
            enc_summary=enc_summary,
            scaling_summary=scaling_summary,
            leakage_risks=leakage_risks,
        )
        deductions.extend(deduction_list)

        # Determine Overall Status
        if len(blocking_issues) > 0:
            overall_status = ReadinessStatus.NOT_READY
        elif any(c.status == "REVIEW_REQUIRED" for c in checks):
            overall_status = ReadinessStatus.REVIEW_REQUIRED
        elif len(warnings) > 0:
            overall_status = ReadinessStatus.READY_WITH_WARNINGS
        else:
            overall_status = ReadinessStatus.READY

        # Exclude target from predictive feature count if target exists
        feature_count = df_work.shape[1] - (1 if target_candidate and target_candidate in df_work.columns else 0)

        report = ReadinessReport(
            report_id=report_id,
            dataset_id=dataset_id,
            evaluated_version=evaluated_version,
            parent_version=parent_version,
            overall_status=overall_status,
            readiness_score=readiness_score,
            component_scores=component_scores,
            deductions=deductions,
            blocking_issues=blocking_issues,
            warnings=warnings,
            checks=checks,
            feature_count=max(0, feature_count),
            row_count=df_work.shape[0],
            target_information=target_info,
            encoding_summary=enc_summary,
            scaling_summary=scaling_summary,
            leakage_risks=leakage_risks,
            generated_at=datetime.utcnow(),
        )

        logger.info(
            f"Completed ML/DL readiness evaluation for '{dataset_id}': status={report.overall_status}, score={report.readiness_score:.1f}, "
            f"blocking={len(report.blocking_issues)}, warnings={len(report.warnings)}"
        )
        return report

    # -------------------------------------------------------------------------
    # Helper Resolution Methods
    # -------------------------------------------------------------------------

    def _resolve_target_candidate(
        self,
        df: pd.DataFrame,
        explicit_target: str | None,
        profile: DatasetProfile | None,
    ) -> str | None:
        """Deterministically locates target column candidate using metadata or explicit naming."""
        if explicit_target and explicit_target in df.columns:
            return explicit_target

        if profile and profile.potential_target_column and profile.potential_target_column in df.columns:
            return profile.potential_target_column

        # Naming convention heuristics (lowercased)
        standard_target_names = {"target", "label", "class", "outcome", "survived", "y"}
        for col in df.columns:
            if str(col).lower() in standard_target_names:
                return str(col)

        return None

    # -------------------------------------------------------------------------
    # Granular Check Implementations
    # -------------------------------------------------------------------------

    def _check_missing_values(self, df: pd.DataFrame) -> ReadinessCheck:
        """Check A: Verifies zero unexpected unresolved missing values in feature set."""
        total_cells = df.shape[0] * df.shape[1]
        missing_cells = int(df.isna().sum().sum())
        missing_cols = [str(col) for col in df.columns if df[col].isna().sum() > 0]
        missing_pct = (missing_cells / total_cells * 100.0) if total_cells > 0 else 0.0

        if missing_cells == 0:
            return ReadinessCheck(
                check_name="Missing Values",
                status="PASS",
                severity=RiskLevel.LOW,
                description="Zero missing values detected across feature tensor.",
                observed_value=0,
                threshold=0,
                affected_columns=[],
                evidence="Complete dataset: 0 null/NaN cells found.",
                recommendation="No action needed.",
                is_blocking=False,
            )
        else:
            return ReadinessCheck(
                check_name="Missing Values",
                status="FAIL",
                severity=RiskLevel.CRITICAL,
                description=f"Unresolved missing values: {missing_cells} cells ({missing_pct:.2f}%) across {len(missing_cols)} column(s).",
                observed_value=missing_cells,
                threshold=0,
                affected_columns=missing_cols,
                evidence=f"{missing_cells} null cells in columns: {', '.join(missing_cols[:5])}{'...' if len(missing_cols) > 5 else ''}.",
                recommendation="All missing values must be imputed or pruned prior to downstream ML/DL training.",
                is_blocking=True,
            )

    def _check_nan_infinite(self, df: pd.DataFrame) -> ReadinessCheck:
        """Check B: Verifies zero infinite float values (+inf / -inf)."""
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        inf_cols = []
        total_infs = 0

        for col in numeric_cols:
            inf_count = int(np.isinf(df[col]).sum())
            if inf_count > 0:
                inf_cols.append(str(col))
                total_infs += inf_count

        if total_infs == 0:
            return ReadinessCheck(
                check_name="Infinite Numerical Values",
                status="PASS",
                severity=RiskLevel.LOW,
                description="Zero infinite values (+inf / -inf) found in numeric features.",
                observed_value=0,
                threshold=0,
                affected_columns=[],
                evidence="Numeric columns are bounded and contain no +/- infinity representations.",
                recommendation="No action needed.",
                is_blocking=False,
            )
        else:
            return ReadinessCheck(
                check_name="Infinite Numerical Values",
                status="FAIL",
                severity=RiskLevel.CRITICAL,
                description=f"Infinite numerical values detected: {total_infs} occurrences in {len(inf_cols)} column(s).",
                observed_value=total_infs,
                threshold=0,
                affected_columns=inf_cols,
                evidence=f"{total_infs} infinite float values detected in: {', '.join(inf_cols)}.",
                recommendation="Remediate infinite values via clipping, winsorization, or finite replacement.",
                is_blocking=True,
            )

    def _check_data_types(self, df: pd.DataFrame, target_col: str | None) -> ReadinessCheck:
        """Check C: Verifies all non-target feature columns are valid ML numbers/tensors."""
        unsupported_cols = []
        datetime_cols = []

        for col in df.columns:
            if col == target_col:
                continue
            dtype = df[col].dtype
            if pd.api.types.is_datetime64_any_dtype(dtype):
                datetime_cols.append(str(col))
            elif not pd.api.types.is_numeric_dtype(dtype) and not pd.api.types.is_bool_dtype(dtype):
                unsupported_cols.append(str(col))

        if unsupported_cols:
            return ReadinessCheck(
                check_name="Data Type Compatibility",
                status="FAIL",
                severity=RiskLevel.HIGH,
                description=f"Raw unencoded string/object features detected: {len(unsupported_cols)} column(s).",
                observed_value=len(unsupported_cols),
                threshold=0,
                affected_columns=unsupported_cols,
                evidence=f"Columns {', '.join(unsupported_cols[:5])} have dtype '{df[unsupported_cols[0]].dtype}'. Standard ML estimators require numeric float/int representations.",
                recommendation="Encode non-numeric columns via one-hot, binary, or ordinal transformations.",
                is_blocking=True,
            )
        elif datetime_cols:
            return ReadinessCheck(
                check_name="Data Type Compatibility",
                status="WARNING",
                severity=RiskLevel.MEDIUM,
                description=f"Raw datetime column(s) detected: {len(datetime_cols)} column(s).",
                observed_value=len(datetime_cols),
                threshold=0,
                affected_columns=datetime_cols,
                evidence=f"Datetime column(s) {', '.join(datetime_cols)} require feature engineering (year/month/day/hour) before ingestion.",
                recommendation="Extract numerical calendar/timestamp features from datetime columns.",
                is_blocking=False,
            )
        else:
            return ReadinessCheck(
                check_name="Data Type Compatibility",
                status="PASS",
                severity=RiskLevel.LOW,
                description="All predictive features conform to valid numeric ML datatypes (float/int/bool).",
                observed_value=0,
                threshold=0,
                affected_columns=[],
                evidence="100% of feature columns are numeric.",
                recommendation="No action needed.",
                is_blocking=False,
            )

    def _check_categorical_encoding(
        self,
        df: pd.DataFrame,
        target_col: str | None,
    ) -> tuple[ReadinessCheck, EncodingSummary]:
        """Check D: Evaluates categorical encoding status and summary."""
        encoded_cols = []
        remaining_categorical = []
        excessive_cardinality = []
        encoding_types: dict[str, str] = {}

        for col in df.columns:
            if col == target_col:
                continue

            # Check if binary encoded indicator (only 0 and 1)
            if pd.api.types.is_numeric_dtype(df[col].dtype) or pd.api.types.is_bool_dtype(df[col].dtype):
                unique_vals = set(df[col].dropna().unique())
                if unique_vals.issubset({0, 1}) and len(unique_vals) <= 2:
                    if "_" in str(col):
                        encoded_cols.append(str(col))
                        encoding_types[str(col)] = "ONE_HOT_OR_BINARY"
            else:
                # Still object/categorical
                remaining_categorical.append(str(col))
                card = int(df[col].nunique())
                if card > 50:
                    excessive_cardinality.append(str(col))

        is_complete = len(remaining_categorical) == 0

        summary = EncodingSummary(
            encoded_columns=encoded_cols,
            remaining_categorical_columns=remaining_categorical,
            encoding_types=encoding_types,
            is_encoding_complete=is_complete,
            excessive_cardinality_columns=excessive_cardinality,
        )

        if not is_complete:
            check = ReadinessCheck(
                check_name="Categorical Encoding",
                status="FAIL",
                severity=RiskLevel.HIGH,
                description=f"Unencoded categorical feature(s) remain: {len(remaining_categorical)} column(s).",
                observed_value=len(remaining_categorical),
                threshold=0,
                affected_columns=remaining_categorical,
                evidence=f"Columns {', '.join(remaining_categorical)} are non-numeric strings and require numerical tensor conversion.",
                recommendation="Apply categorical encoding (One-Hot or Binary) to convert text to numeric matrices.",
                is_blocking=True,
            )
        else:
            check = ReadinessCheck(
                check_name="Categorical Encoding",
                status="PASS",
                severity=RiskLevel.LOW,
                description=f"Categorical features are appropriately encoded into numerical representations ({len(encoded_cols)} indicator features).",
                observed_value=len(encoded_cols),
                threshold=0,
                affected_columns=[],
                evidence=f"Zero unencoded string features. {len(encoded_cols)} binary/dummy feature columns verified.",
                recommendation="No action needed.",
                is_blocking=False,
            )

        return check, summary

    def _check_feature_cardinality(self, df: pd.DataFrame) -> ReadinessCheck:
        """Check E: Verifies absence of high-cardinality dimensionality explosion ($p > n$)."""
        n_rows, n_cols = df.shape

        if n_rows > 0 and n_cols > n_rows:
            return ReadinessCheck(
                check_name="Feature Dimensionality",
                status="WARNING",
                severity=RiskLevel.HIGH,
                description=f"High dimensionality warning: feature count ({n_cols}) exceeds sample count ({n_rows}).",
                observed_value=n_cols,
                threshold=n_rows,
                affected_columns=[],
                evidence=f"The dataset is wide (p={n_cols} > n={n_rows}), posing high risk of overfitting in standard estimators.",
                recommendation="Apply dimensionality reduction, L1 feature selection, or acquire additional sample observations.",
                is_blocking=False,
            )
        else:
            return ReadinessCheck(
                check_name="Feature Dimensionality",
                status="PASS",
                severity=RiskLevel.LOW,
                description=f"Dimensionality is mathematically well-conditioned ({n_cols} features for {n_rows} rows).",
                observed_value=n_cols,
                threshold=n_rows,
                affected_columns=[],
                evidence=f"Sample-to-feature ratio: {n_rows / max(1, n_cols):.1f}:1.",
                recommendation="No action needed.",
                is_blocking=False,
            )

    def _check_constant_features(self, df: pd.DataFrame) -> ReadinessCheck:
        """Check F: Detects zero-variance or constant columns."""
        constant_cols = []

        for col in df.columns:
            # Check unique values
            if df[col].nunique(dropna=False) <= 1:
                constant_cols.append(str(col))
            elif pd.api.types.is_numeric_dtype(df[col].dtype):
                val_std = float(df[col].std(ddof=0))
                if np.isnan(val_std) or val_std == 0.0:
                    constant_cols.append(str(col))

        constant_cols = sorted(set(constant_cols))

        if constant_cols:
            return ReadinessCheck(
                check_name="Degenerate / Constant Features",
                status="WARNING",
                severity=RiskLevel.MEDIUM,
                description=f"Zero-variance constant feature(s) detected: {len(constant_cols)} column(s).",
                observed_value=len(constant_cols),
                threshold=0,
                affected_columns=constant_cols,
                evidence=f"Columns {', '.join(constant_cols)} have zero variance and contain no discriminatory information.",
                recommendation="Drop constant features to eliminate redundant model parameters.",
                is_blocking=False,
            )
        else:
            return ReadinessCheck(
                check_name="Degenerate / Constant Features",
                status="PASS",
                severity=RiskLevel.LOW,
                description="Zero constant features detected. All features exhibit non-zero variance.",
                observed_value=0,
                threshold=0,
                affected_columns=[],
                evidence="All columns possess variability.",
                recommendation="No action needed.",
                is_blocking=False,
            )

    def _check_target_readiness(
        self,
        df: pd.DataFrame,
        target_col: str | None,
    ) -> tuple[ReadinessCheck, TargetInformation]:
        """Check G: Evaluates target / label existence, integrity, and class balance."""
        if not target_col or target_col not in df.columns:
            target_info = TargetInformation(
                target_column=None,
                target_type=None,
                status="TARGET_REVIEW_REQUIRED",
                recommendation="Dataset can be utilized for unsupervised tasks; specify ground-truth target column for supervised tasks.",
            )
            check = ReadinessCheck(
                check_name="Target / Label Readiness",
                status="REVIEW_REQUIRED",
                severity=RiskLevel.LOW,
                description="No supervised target column identified.",
                observed_value=None,
                threshold=None,
                affected_columns=[],
                evidence="Dataset is suitable for unsupervised learning (clustering/embeddings). Supervised workflows require explicit target definition.",
                recommendation="Specify target column if supervised learning is intended.",
                is_blocking=False,
            )
            return check, target_info

        # Target column exists in DataFrame
        target_series = df[target_col]
        missing_count = int(target_series.isna().sum())

        if missing_count > 0:
            target_info = TargetInformation(
                target_column=target_col,
                target_type="unresolved",
                status="NOT_READY",
                recommendation="Supervised learning strictly prohibits missing target values.",
            )
            check = ReadinessCheck(
                check_name="Target / Label Readiness",
                status="FAIL",
                severity=RiskLevel.CRITICAL,
                description=f"Target column '{target_col}' contains {missing_count} unresolved missing values.",
                observed_value=missing_count,
                threshold=0,
                affected_columns=[target_col],
                evidence=f"Target '{target_col}' has {missing_count} nulls. Supervised ML algorithms cannot learn from unlabelled records.",
                recommendation="Drop unlabelled rows or acquire ground-truth labels before supervised training.",
                is_blocking=True,
            )
            return check, target_info

        # Infer target type and balance
        n_unique = int(target_series.nunique())
        is_numeric = pd.api.types.is_numeric_dtype(target_series.dtype)

        if n_unique == 2:
            target_type = "binary_classification"
            counts = target_series.value_counts().to_dict()
            counts_str = {str(k): int(v) for k, v in counts.items()}
            sorted_counts = sorted(counts.values(), reverse=True)
            imbalance = float(sorted_counts[0] / max(1, sorted_counts[1]))
        elif 3 <= n_unique <= 20 or not is_numeric:
            target_type = "multiclass_classification"
            counts = target_series.value_counts().to_dict()
            counts_str = {str(k): int(v) for k, v in counts.items()}
            sorted_counts = sorted(counts.values(), reverse=True)
            imbalance = float(sorted_counts[0] / max(1, sorted_counts[-1]))
        else:
            target_type = "regression"
            counts_str = None
            imbalance = None

        target_info = TargetInformation(
            target_column=target_col,
            target_type=target_type,
            status="IDENTIFIED",
            class_distribution=counts_str,
            class_imbalance_ratio=imbalance,
            is_target_separated=True,
        )

        if imbalance is not None and imbalance > 10.0:
            check = ReadinessCheck(
                check_name="Target / Label Readiness",
                status="WARNING",
                severity=RiskLevel.MEDIUM,
                description=f"Target '{target_col}' has severe class imbalance (ratio {imbalance:.1f}:1).",
                observed_value=round(imbalance, 2),
                threshold=10.0,
                affected_columns=[target_col],
                evidence=f"Majority class has {sorted_counts[0]} samples vs minority {sorted_counts[-1]} samples.",
                recommendation="Employ stratified sampling, class-weighted loss functions, or resampled batches.",
                is_blocking=False,
            )
        else:
            check = ReadinessCheck(
                check_name="Target / Label Readiness",
                status="PASS",
                severity=RiskLevel.LOW,
                description=f"Target '{target_col}' is complete and valid for {target_type}.",
                observed_value=target_type,
                threshold=None,
                affected_columns=[target_col],
                evidence=f"Valid target '{target_col}' (type: {target_type}, complete: 100%).",
                recommendation="No action needed.",
                is_blocking=False,
            )

        return check, target_info

    def _check_feature_target_separation(
        self,
        df: pd.DataFrame,
        target_col: str | None,
        profile: DatasetProfile | None,
    ) -> ReadinessCheck:
        """Check H: Verifies identifier columns are protected and excluded from feature tensors."""
        id_cols = []

        # Find identifier columns from profile or heuristics
        if profile and profile.potential_identifiers:
            for ident in profile.potential_identifiers:
                if ident in df.columns and ident != target_col:
                    id_cols.append(str(ident))

        # Additional naming heuristics for IDs
        for col in df.columns:
            if col == target_col or col in id_cols:
                continue
            lower_col = str(col).lower()
            if (
                lower_col in {"id", "uuid", "guid", "record_id", "patient_id", "customer_id", "user_id"}
                or lower_col.endswith("_id")
            ):
                if df[col].nunique() > 0.8 * df.shape[0]:  # high unique density
                    id_cols.append(str(col))

        if id_cols:
            return ReadinessCheck(
                check_name="Feature / Target Separation & ID Protection",
                status="WARNING",
                severity=RiskLevel.HIGH,
                description=f"Predictive identifier column(s) detected: {', '.join(id_cols)}.",
                observed_value=len(id_cols),
                threshold=0,
                affected_columns=id_cols,
                evidence=f"Column(s) {', '.join(id_cols)} appear to be entity identifiers. Including IDs as features causes memorization and leakage.",
                recommendation="Exclude identifier features from training matrices X.",
                is_blocking=False,
            )
        else:
            return ReadinessCheck(
                check_name="Feature / Target Separation & ID Protection",
                status="PASS",
                severity=RiskLevel.LOW,
                description="Identifiers and target variables are cleanly separated from predictive feature tensors.",
                observed_value=0,
                threshold=0,
                affected_columns=[],
                evidence="No unexcluded primary keys or ID features detected in feature set.",
                recommendation="No action needed.",
                is_blocking=False,
            )

    def _check_scaling_readiness(
        self,
        df: pd.DataFrame,
        target_col: str | None,
    ) -> tuple[ReadinessCheck, ScalingSummary]:
        """Check I: Assesses feature scale distribution without performing mutation."""
        numeric_cols = [col for col in df.select_dtypes(include=[np.number]).columns if col != target_col]
        # Exclude binary dummy columns from scaling check
        continuous_cols = [
            col for col in numeric_cols if not set(df[col].dropna().unique()).issubset({0, 1})
        ]

        if not continuous_cols:
            summary = ScalingSummary(
                scaling_status="NOT_REQUIRED",
                features_needing_scaling=[],
                evidence="All features are binary encoded indicators; scaling not required.",
            )
            check = ReadinessCheck(
                check_name="Scaling Readiness",
                status="PASS",
                severity=RiskLevel.LOW,
                description="Features do not require numerical scaling (all binary indicators).",
                observed_value="NOT_REQUIRED",
                threshold=None,
                affected_columns=[],
                evidence="All features in [0, 1] domain.",
                recommendation="No action needed.",
                is_blocking=False,
            )
            return check, summary

        # Compare ranges across continuous features
        ranges = {}
        for col in continuous_cols:
            c_min = float(df[col].min())
            c_max = float(df[col].max())
            ranges[col] = abs(c_max - c_min)

        max_range = max(ranges.values()) if ranges else 1.0
        min_range = min(ranges.values()) if ranges else 1.0
        range_ratio = (max_range / max(1e-6, min_range)) if min_range > 0 else 1.0

        if range_ratio > 100.0:
            needing_scaling = [col for col, r in ranges.items() if r > 10.0]
            summary = ScalingSummary(
                scaling_status="NOT_SCALED",
                features_needing_scaling=needing_scaling,
                evidence=f"Feature scales vary by a factor of {range_ratio:.1f}x (min range: {min_range:.2f}, max range: {max_range:.2f}).",
            )
            check = ReadinessCheck(
                check_name="Scaling Readiness",
                status="WARNING",
                severity=RiskLevel.MEDIUM,
                description=f"Features exhibit heterogeneous scales ({range_ratio:.1f}x span). Normalization recommended for linear/neural models.",
                observed_value=round(range_ratio, 2),
                threshold=100.0,
                affected_columns=needing_scaling[:5],
                evidence=f"Feature scales differ widely across columns: {', '.join(needing_scaling[:3])}...",
                recommendation="Apply StandardScaler or MinMaxScaler for gradient-based models. Tree algorithms can proceed as-is.",
                is_blocking=False,
            )
        else:
            summary = ScalingSummary(
                scaling_status="SCALED",
                features_needing_scaling=[],
                evidence=f"Feature ranges are reasonably homogeneous (ratio: {range_ratio:.1f}x).",
            )
            check = ReadinessCheck(
                check_name="Scaling Readiness",
                status="PASS",
                severity=RiskLevel.LOW,
                description="Numerical features exhibit homogeneous scales.",
                observed_value=round(range_ratio, 2),
                threshold=100.0,
                affected_columns=[],
                evidence="Scales are well-behaved.",
                recommendation="No action needed.",
                is_blocking=False,
            )

        return check, summary

    def _check_data_leakage(
        self,
        df: pd.DataFrame,
        target_col: str | None,
    ) -> tuple[ReadinessCheck, list[LeakageRisk]]:
        """Check J: Identifies obvious empirical data leakage risks (near-perfect correlation, duplicate target)."""
        leakages: list[LeakageRisk] = []

        if target_col and target_col in df.columns and pd.api.types.is_numeric_dtype(df[target_col].dtype):
            numeric_cols = [c for c in df.select_dtypes(include=[np.number]).columns if c != target_col]
            for col in numeric_cols:
                # Pairwise correlation with target
                valid_mask = df[target_col].notna() & df[col].notna()
                if valid_mask.sum() > 5 and df[col].std() > 0 and df[target_col].std() > 0:
                    corr = float(np.corrcoef(df.loc[valid_mask, col], df.loc[valid_mask, target_col])[0, 1])
                    if abs(corr) >= 0.99:
                        leakage = LeakageRisk(
                            risk_type="NEAR_PERFECT_TARGET_CORRELATION",
                            severity=RiskLevel.HIGH,
                            affected_columns=[str(col), str(target_col)],
                            description=f"Feature '{col}' has near-perfect correlation (r = {corr:.4f}) with target '{target_col}'.",
                            evidence=f"Pearson r = {corr:.4f}. This strongly indicates proxy label or post-outcome leakage.",
                        )
                        leakages.append(leakage)

        # Check for exact duplicate columns
        dup_cols: list[str] = []
        col_list = list(df.columns)
        for i in range(len(col_list)):
            for j in range(i + 1, len(col_list)):
                c1, c2 = col_list[i], col_list[j]
                if df[c1].dtype == df[c2].dtype and df[c1].equals(df[c2]):
                    dup_cols.append(f"{c1} == {c2}")

        if dup_cols:
            leakage = LeakageRisk(
                risk_type="IDENTICAL_FEATURE_DUPLICATION",
                severity=RiskLevel.MEDIUM,
                affected_columns=dup_cols,
                description=f"Identical duplicate column pairs found: {', '.join(dup_cols[:3])}.",
                evidence=f"Columns have identical values across all {df.shape[0]} rows.",
            )
            leakages.append(leakage)

        if leakages:
            high_risks = [lk for lk in leakages if lk.severity == RiskLevel.HIGH]
            check = ReadinessCheck(
                check_name="Data Leakage Risk",
                status="WARNING",
                severity=RiskLevel.HIGH if high_risks else RiskLevel.MEDIUM,
                description=f"Data leakage risk(s) identified: {len(leakages)} potential concern(s).",
                observed_value=len(leakages),
                threshold=0,
                affected_columns=[col for lk in leakages for col in lk.affected_columns][:5],
                evidence="; ".join(lk.evidence for lk in leakages[:2]),
                recommendation="Audit suspicious features to verify they represent information known prior to outcome prediction.",
                is_blocking=False,
            )
        else:
            check = ReadinessCheck(
                check_name="Data Leakage Risk",
                status="PASS",
                severity=RiskLevel.LOW,
                description="Zero obvious data leakage indicators or identical duplicate features detected.",
                observed_value=0,
                threshold=0,
                affected_columns=[],
                evidence="No near-perfect target correlation or duplicate columns detected.",
                recommendation="No action needed.",
                is_blocking=False,
            )

        return check, leakages

    def _check_schema_integrity(self, df: pd.DataFrame) -> ReadinessCheck:
        """Check K: Verifies valid dataset dimensions, unique headers, and structural stability."""
        n_rows, n_cols = df.shape
        duplicate_headers = df.columns[df.columns.duplicated()].tolist()
        spurious_indices = [col for col in df.columns if str(col).lower() in {"unnamed: 0", "index"}]

        if n_rows == 0 or n_cols == 0:
            return ReadinessCheck(
                check_name="Schema & Structural Integrity",
                status="FAIL",
                severity=RiskLevel.CRITICAL,
                description="Dataset is empty (zero rows or zero columns).",
                observed_value=0,
                threshold=1,
                affected_columns=[],
                evidence=f"Shape is ({n_rows}, {n_cols}).",
                recommendation="Verify ingestion and transformation steps did not drop all rows.",
                is_blocking=True,
            )

        if duplicate_headers:
            return ReadinessCheck(
                check_name="Schema & Structural Integrity",
                status="FAIL",
                severity=RiskLevel.CRITICAL,
                description=f"Duplicate column header names detected: {', '.join(duplicate_headers)}.",
                observed_value=len(duplicate_headers),
                threshold=0,
                affected_columns=duplicate_headers,
                evidence=f"Columns {duplicate_headers} are defined multiple times in DataFrame schema.",
                recommendation="Ensure column names are strictly unique strings.",
                is_blocking=True,
            )

        if spurious_indices:
            return ReadinessCheck(
                check_name="Schema & Structural Integrity",
                status="WARNING",
                severity=RiskLevel.LOW,
                description=f"Spurious index column(s) detected: {', '.join(spurious_indices)}.",
                observed_value=len(spurious_indices),
                threshold=0,
                affected_columns=spurious_indices,
                evidence="Export artifact left index columns in feature set.",
                recommendation="Drop spurious index columns before model consumption.",
                is_blocking=False,
            )

        return ReadinessCheck(
            check_name="Schema & Structural Integrity",
            status="PASS",
            severity=RiskLevel.LOW,
            description="Schema is intact with valid column names and non-empty rows.",
            observed_value=f"({n_rows}, {n_cols})",
            threshold=None,
            affected_columns=[],
            evidence=f"Shape ({n_rows}, {n_cols}) with {n_cols} unique column names.",
            recommendation="No action needed.",
            is_blocking=False,
        )

    # -------------------------------------------------------------------------
    # Explainable Score & Status Calculation
    # -------------------------------------------------------------------------

    def _calculate_explainable_score(
        self,
        checks: list[ReadinessCheck],
        df: pd.DataFrame,
        target_info: TargetInformation,
        enc_summary: EncodingSummary,
        scaling_summary: ScalingSummary,
        leakage_risks: list[LeakageRisk],
    ) -> tuple[float, dict[str, float], list[dict[str, Any]]]:
        """Calculates an explainable ML/DL readiness score across 5 core component dimensions.
        Exposes weights, component scores, and itemized deductions.
        """
        deductions: list[dict[str, Any]] = []

        # 1. Missingness & Invalids (Weight: 25.0)
        c_missing = 25.0
        missing_cells = int(df.isna().sum().sum())
        if missing_cells > 0:
            deduct = 20.0
            c_missing = max(0.0, c_missing - deduct)
            deductions.append({
                "component": "missingness_integrity",
                "deduction": deduct,
                "reason": f"Unresolved missing values ({missing_cells} cells)",
            })

        numeric_cols = df.select_dtypes(include=[np.number]).columns
        has_inf = any(np.isinf(df[col]).sum() > 0 for col in numeric_cols)
        if has_inf:
            deduct = 15.0
            c_missing = max(0.0, c_missing - deduct)
            deductions.append({
                "component": "missingness_integrity",
                "deduction": deduct,
                "reason": "Infinite float values (+inf / -inf) present in numeric features",
            })

        # 2. Data Typing & Encoding (Weight: 25.0)
        c_encoding = 25.0
        if not enc_summary.is_encoding_complete:
            deduct = 20.0
            c_encoding = max(0.0, c_encoding - deduct)
            deductions.append({
                "component": "typing_encoding",
                "deduction": deduct,
                "reason": f"{len(enc_summary.remaining_categorical_columns)} unencoded categorical features remain",
            })

        # 3. Structural Validity & Cardinality (Weight: 20.0)
        c_structural = 20.0
        constant_check = next((c for c in checks if c.check_name == "Degenerate / Constant Features"), None)
        if constant_check and constant_check.status == "WARNING":
            deduct = 5.0
            c_structural = max(0.0, c_structural - deduct)
            deductions.append({
                "component": "structural_validity",
                "deduction": deduct,
                "reason": "Zero-variance constant feature(s) detected",
            })

        dim_check = next((c for c in checks if c.check_name == "Feature Dimensionality"), None)
        if dim_check and dim_check.status == "WARNING":
            deduct = 8.0
            c_structural = max(0.0, c_structural - deduct)
            deductions.append({
                "component": "structural_validity",
                "deduction": deduct,
                "reason": "Feature count exceeds sample count (p > n)",
            })

        # 4. Leakage & ID Safety (Weight: 15.0)
        c_leakage = 15.0
        id_check = next((c for c in checks if c.check_name == "Feature / Target Separation & ID Protection"), None)
        if id_check and id_check.status == "WARNING":
            deduct = 5.0
            c_leakage = max(0.0, c_leakage - deduct)
            deductions.append({
                "component": "leakage_safety",
                "deduction": deduct,
                "reason": "Identifier features included in predictive columns",
            })

        high_leakages = [lk for lk in leakage_risks if lk.severity == RiskLevel.HIGH]
        if high_leakages:
            deduct = 10.0
            c_leakage = max(0.0, c_leakage - deduct)
            deductions.append({
                "component": "leakage_safety",
                "deduction": deduct,
                "reason": "Near-perfect correlation between feature and target (leakage risk)",
            })

        # 5. Target Readiness & Task Suitability (Weight: 15.0)
        c_target = 15.0
        if target_info.status == "NOT_READY":
            deduct = 15.0
            c_target = max(0.0, c_target - deduct)
            deductions.append({
                "component": "target_readiness",
                "deduction": deduct,
                "reason": "Target column has unresolved missing values",
            })
        elif target_info.status == "TARGET_REVIEW_REQUIRED":
            deduct = 3.0
            c_target = max(0.0, c_target - deduct)
            deductions.append({
                "component": "target_readiness",
                "deduction": deduct,
                "reason": "No target specified; dataset evaluated for unsupervised learning",
            })
        elif target_info.class_imbalance_ratio and target_info.class_imbalance_ratio > 10.0:
            deduct = 4.0
            c_target = max(0.0, c_target - deduct)
            deductions.append({
                "component": "target_readiness",
                "deduction": deduct,
                "reason": f"Severe class imbalance in target ({target_info.class_imbalance_ratio:.1f}:1)",
            })

        # Scale penalty (advisory: 2 pts if heterogenous)
        if scaling_summary.scaling_status == "NOT_SCALED":
            deduct = 2.0
            c_structural = max(0.0, c_structural - deduct)
            deductions.append({
                "component": "structural_validity",
                "deduction": deduct,
                "reason": "Features exhibit heterogeneous scale spans (>100x)",
            })

        component_scores = {
            "missingness_integrity": round(c_missing, 1),
            "typing_encoding": round(c_encoding, 1),
            "structural_validity": round(c_structural, 1),
            "leakage_safety": round(c_leakage, 1),
            "target_readiness": round(c_target, 1),
        }

        total_score = max(0.0, min(100.0, sum(component_scores.values())))
        return round(total_score, 1), component_scores, deductions

    # -------------------------------------------------------------------------
    # BaseAgent execute() Hook
    # -------------------------------------------------------------------------

    async def execute(self, state: WorkflowState) -> WorkflowState:
        """Executes the agent within the LangGraph state lifecycle."""
        from app.storage.versioning import versioning_service

        dataset_id = state.dataset_id
        candidate_version = state.current_version

        parquet_path = versioning_service.get_version_dir(dataset_id) / f"{candidate_version}.parquet"
        if not parquet_path.exists():
            raise FileNotFoundError(f"Candidate dataset version '{candidate_version}' not found at {parquet_path}")

        df = versioning_service.load_version(str(parquet_path))

        report = self.evaluate(
            df=df,
            dataset_id=dataset_id,
            evaluated_version=candidate_version,
            parent_version=state.metadata.get("parent_version", "v0"),
            profile=state.profile,
            validation_report=state.validation_results if isinstance(state.validation_results, ValidationReport) else None,
            critic_report=state.critic_result if isinstance(state.critic_result, CriticReport) else None,
            target_column=state.metadata.get("target_column"),
        )

        state.ml_readiness = report
        state.metadata["readiness_status"] = report.overall_status.value
        state.metadata["readiness_score"] = report.readiness_score
        return state
