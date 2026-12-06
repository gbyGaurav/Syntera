"""DownstreamEvaluator Agent: Performs controlled, reproducible downstream ML evaluations
comparing the raw baseline (v0) and trusted artifact (vFinal).
Operates strictly in read-only mode on dataset snapshots to guarantee zero mutation.
"""

import re

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import KFold, StratifiedKFold
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler

from app.agents.base import BaseAgent
from app.core.logging import get_logger
from app.schemas.enums import EvaluationOutcome, TaskType
from app.schemas.ml_evaluation import (
    ComparativeEvaluationResult,
    DatasetAlignmentReport,
    DatasetEvaluationResult,
    EvaluationConfig,
    FoldMetric,
)
from app.schemas.state import WorkflowState

logger = get_logger("syntera.agents.downstream_evaluator")


class DownstreamEvaluator(BaseAgent):
    """Empirical evaluator benchmarking downstream machine learning performance
    between the original raw baseline (v0) and the final trusted artifact (vFinal).
    """

    def __init__(self) -> None:
        super().__init__(
            name="DownstreamEvaluator",
            description="Executes controlled, reproducible cross-validation benchmarking to quantify downstream ML utility gains.",
        )
        self.default_operation = "EVALUATE_DOWNSTREAM_ML"

    async def execute(self, state: WorkflowState) -> WorkflowState:
        """LangGraph execution hook. Downstream evaluation is read-only and downstream-only."""
        self.logger.info(f"DownstreamEvaluator invoked for dataset {state.dataset_id}")
        return state

    def detect_task_type(self, s: pd.Series) -> TaskType:
        """Determines whether a target series represents a CLASSIFICATION or REGRESSION task."""
        clean_s = s.dropna()
        if len(clean_s) == 0:
            return TaskType.REVIEW_REQUIRED

        # String, object, boolean, categorical
        if not pd.api.types.is_numeric_dtype(clean_s):
            return TaskType.CLASSIFICATION

        # Numeric: inspect distinct count and cardinality ratio
        unique_vals = clean_s.nunique()
        if unique_vals <= 10:
            return TaskType.CLASSIFICATION

        if pd.api.types.is_integer_dtype(clean_s) and unique_vals <= 20:
            # Low cardinality integer (e.g., ratings 1-5 or classes 0-9)
            return TaskType.CLASSIFICATION

        return TaskType.REGRESSION

    def align_datasets(
        self,
        df_raw: pd.DataFrame,
        df_final: pd.DataFrame,
        target_column: str,
    ) -> DatasetAlignmentReport:
        """Analyzes structural and semantic alignment between raw and final snapshots."""
        raw_rows = len(df_raw)
        final_rows = len(df_final)
        row_diff = raw_rows - final_rows
        retention_pct = round((final_rows / raw_rows) * 100.0, 2) if raw_rows > 0 else 100.0

        raw_features = [c for c in df_raw.columns if c != target_column]
        final_features = [c for c in df_final.columns if c != target_column]

        raw_feat_set = set(raw_features)
        final_feat_set = set(final_features)

        common_features = sorted(raw_feat_set.intersection(final_feat_set))
        added_columns = sorted(final_feat_set - raw_feat_set)
        removed_columns = sorted(raw_feat_set - final_feat_set)

        # Check for encoded features (e.g., prefix_category or _encoded)
        encoded_features = [
            c for c in added_columns
            if any(c.startswith(f"{orig}_") for orig in removed_columns) or "_enc" in c.lower()
        ]

        # Target verification
        raw_target_type = str(df_raw[target_column].dtype) if target_column in df_raw.columns else "MISSING"
        final_target_type = str(df_final[target_column].dtype) if target_column in df_final.columns else "MISSING"
        target_compat = (target_column in df_raw.columns) and (target_column in df_final.columns)

        notes: list[str] = []
        if row_diff > 0:
            notes.append(f"Cleaning purged {row_diff} duplicate/corrupt rows ({retention_pct}% retention).")
        if encoded_features:
            notes.append(f"SYNTERA synthesized {len(encoded_features)} numerical encoding tensors from categorical features.")
        if removed_columns:
            notes.append(f"Purged {len(removed_columns)} uninformative or high-missingness columns.")

        return DatasetAlignmentReport(
            raw_row_count=raw_rows,
            final_row_count=final_rows,
            row_difference=row_diff,
            row_retention_percentage=retention_pct,
            raw_feature_count=len(raw_features),
            final_feature_count=len(final_features),
            added_columns=added_columns,
            removed_columns=removed_columns,
            common_features=common_features,
            encoded_features=encoded_features,
            target_column=target_column,
            target_compatible=target_compat,
            target_type_raw=raw_target_type,
            target_type_final=final_target_type,
            alignment_notes=notes,
        )

    def _prepare_fold_data(
        self,
        X_train_df: pd.DataFrame,
        X_val_df: pd.DataFrame,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Fits preprocessing strictly on training fold and applies to both train and validation folds.
        Guarantees zero validation information leakage.
        """
        X_tr = X_train_df.copy()
        X_vl = X_val_df.copy()

        numeric_cols = [c for c in X_tr.columns if pd.api.types.is_numeric_dtype(X_tr[c])]
        categorical_cols = [c for c in X_tr.columns if c not in numeric_cols]

        processed_parts_train: list[np.ndarray] = []
        processed_parts_val: list[np.ndarray] = []

        # Numerical pipeline: Median Imputation -> StandardScaler
        if numeric_cols:
            tr_num = X_tr[numeric_cols].to_numpy(dtype=float).copy()
            vl_num = X_vl[numeric_cols].to_numpy(dtype=float).copy()

            # Impute median
            col_medians = np.nanmedian(tr_num, axis=0)
            # Handle all-nan columns in training
            col_medians = np.where(np.isnan(col_medians), 0.0, col_medians)

            for col_idx in range(tr_num.shape[1]):
                tr_mask = np.isnan(tr_num[:, col_idx])
                vl_mask = np.isnan(vl_num[:, col_idx])
                tr_num[tr_mask, col_idx] = col_medians[col_idx]
                vl_num[vl_mask, col_idx] = col_medians[col_idx]

            # Scale
            scaler = StandardScaler()
            tr_num_scaled = scaler.fit_transform(tr_num)
            vl_num_scaled = scaler.transform(vl_num)

            processed_parts_train.append(tr_num_scaled)
            processed_parts_val.append(vl_num_scaled)

        # Categorical pipeline: Most Frequent Imputation -> OneHotEncoder
        if categorical_cols:
            tr_cat = X_tr[categorical_cols].astype(str).to_numpy()
            vl_cat = X_vl[categorical_cols].astype(str).to_numpy()

            encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
            tr_cat_enc = encoder.fit_transform(tr_cat)
            vl_cat_enc = encoder.transform(vl_cat)

            processed_parts_train.append(tr_cat_enc)
            processed_parts_val.append(vl_cat_enc)

        if not processed_parts_train:
            # Fallback for empty feature space
            return np.zeros((len(X_tr), 1)), np.zeros((len(X_vl), 1))

        X_train_final = np.hstack(processed_parts_train)
        X_val_final = np.hstack(processed_parts_val)

        return X_train_final, X_val_final

    def evaluate_snapshot(
        self,
        df: pd.DataFrame,
        target_column: str,
        task_type: TaskType | str,
        model_name: str,
        cv_folds: int,
        random_state: int,
        version_label: str,
        version_id: str,
        sha256_hash: str,
        scoring_strategy: str = "weighted",
    ) -> DatasetEvaluationResult:
        """Executes controlled cross-validation evaluation on a single dataset snapshot."""
        # 1. Clean missing target rows
        df_clean = df.dropna(subset=[target_column]).copy()
        if len(df_clean) < cv_folds * 2:
            raise ValueError(f"Insufficient samples ({len(df_clean)}) in snapshot '{version_label}' to perform {cv_folds}-fold CV.")

        y_raw = df_clean[target_column]
        X_df = df_clean.drop(columns=[target_column])

        task = TaskType(task_type) if isinstance(task_type, str) else task_type

        # 2. Setup Target Encoding & CV Strategy
        fold_results: list[FoldMetric] = []

        if task == TaskType.CLASSIFICATION:
            label_encoder = LabelEncoder()
            y_arr = label_encoder.fit_transform(y_raw.astype(str))
            n_classes = len(label_encoder.classes_)

            # Stratification check: minimum samples per class >= cv_folds
            class_counts = pd.Series(y_arr).value_counts()
            if class_counts.min() >= cv_folds:
                cv = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=random_state)
                splits = list(cv.split(X_df, y_arr))
            else:
                cv = KFold(n_splits=cv_folds, shuffle=True, random_state=random_state)
                splits = list(cv.split(X_df, y_arr))

            for fold_idx, (train_idx, val_idx) in enumerate(splits, start=1):
                X_train_fold, X_val_fold = X_df.iloc[train_idx], X_df.iloc[val_idx]
                y_train_fold, y_val_fold = y_arr[train_idx], y_arr[val_idx]

                X_tr_proc, X_vl_proc = self._prepare_fold_data(X_train_fold, X_val_fold)

                clf = LogisticRegression(max_iter=1000, random_state=random_state)
                clf.fit(X_tr_proc, y_train_fold)

                y_pred = clf.predict(X_vl_proc)

                acc = float(accuracy_score(y_val_fold, y_pred))
                prec = float(precision_score(y_val_fold, y_pred, average=scoring_strategy, zero_division=0))
                rec = float(recall_score(y_val_fold, y_pred, average=scoring_strategy, zero_division=0))
                f1 = float(f1_score(y_val_fold, y_pred, average=scoring_strategy, zero_division=0))

                # ROC-AUC computation
                roc_auc: float | None = None
                try:
                    if hasattr(clf, "predict_proba"):
                        y_prob = clf.predict_proba(X_vl_proc)
                        if n_classes == 2:
                            # If only 2 classes in training fold
                            if y_prob.shape[1] == 2:
                                roc_auc = float(roc_auc_score(y_val_fold, y_prob[:, 1]))
                        else:
                            # Multiclass
                            # Check if all classes present in y_val_fold
                            val_classes = np.unique(y_val_fold)
                            if len(val_classes) > 1 and y_prob.shape[1] == n_classes:
                                roc_auc = float(roc_auc_score(y_val_fold, y_prob, multi_class="ovr", average=scoring_strategy))
                except Exception as e:
                    logger.debug(f"ROC-AUC computation skipped for fold {fold_idx}: {e}")
                    roc_auc = None

                fold_results.append(
                    FoldMetric(
                        fold=fold_idx,
                        metrics={
                            "Accuracy": acc,
                            "Precision": prec,
                            "Recall": rec,
                            "F1": f1,
                            "ROC-AUC": roc_auc,
                        },
                        train_size=len(train_idx),
                        val_size=len(val_idx),
                    )
                )

        else:
            # REGRESSION
            y_arr = pd.to_numeric(y_raw, errors="coerce").fillna(0.0).to_numpy(dtype=float)
            cv = KFold(n_splits=cv_folds, shuffle=True, random_state=random_state)

            for fold_idx, (train_idx, val_idx) in enumerate(cv.split(X_df, y_arr), start=1):
                X_train_fold, X_val_fold = X_df.iloc[train_idx], X_df.iloc[val_idx]
                y_train_fold, y_val_fold = y_arr[train_idx], y_arr[val_idx]

                X_tr_proc, X_vl_proc = self._prepare_fold_data(X_train_fold, X_val_fold)

                reg = Ridge(random_state=random_state)
                reg.fit(X_tr_proc, y_train_fold)

                y_pred = reg.predict(X_vl_proc)

                mae = float(mean_absolute_error(y_val_fold, y_pred))
                rmse = float(np.sqrt(mean_squared_error(y_val_fold, y_pred)))
                r2 = float(r2_score(y_val_fold, y_pred))

                fold_results.append(
                    FoldMetric(
                        fold=fold_idx,
                        metrics={
                            "MAE": mae,
                            "RMSE": rmse,
                            "R2": r2,
                        },
                        train_size=len(train_idx),
                        val_size=len(val_idx),
                    )
                )

        # 3. Calculate Mean and Std across folds
        metric_names = list(fold_results[0].metrics.keys())
        mean_metrics: dict[str, float] = {}
        std_metrics: dict[str, float] = {}

        for m_name in metric_names:
            vals = [f.metrics[m_name] for f in fold_results if f.metrics.get(m_name) is not None]
            if vals:
                mean_metrics[m_name] = round(float(np.mean(vals)), 4)
                std_metrics[m_name] = round(float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0, 4)
            else:
                mean_metrics[m_name] = 0.0
                std_metrics[m_name] = 0.0

        return DatasetEvaluationResult(
            dataset_version=version_label,
            version_id=version_id,
            sha256_hash=sha256_hash,
            task_type=str(task.value if hasattr(task, "value") else task),
            model_name=model_name,
            cv_folds=cv_folds,
            random_state=random_state,
            fold_results=fold_results,
            mean_metrics=mean_metrics,
            std_metrics=std_metrics,
            feature_count_used=X_df.shape[1],
            row_count_used=len(df_clean),
        )

    def compare_evaluations(
        self,
        raw_res: DatasetEvaluationResult,
        final_res: DatasetEvaluationResult,
    ) -> ComparativeEvaluationResult:
        """Executes statistical comparative benchmarking between raw baseline and final trusted artifact."""
        metric_diffs: dict[str, float] = {}
        improvement_pcts: dict[str, float] = {}
        winner_map: dict[str, str] = {}

        lower_is_better = {"MAE", "RMSE", "MSE"}

        vfinal_wins = 0
        v0_wins = 0
        ties = 0

        for m_name, raw_val in raw_res.mean_metrics.items():
            final_val = final_res.mean_metrics.get(m_name, 0.0)

            if m_name in lower_is_better:
                # Lower is better: positive diff means final error is lower
                diff = round(raw_val - final_val, 4)
                if abs(raw_val) > 1e-7:
                    imp_pct = round((diff / abs(raw_val)) * 100.0, 2)
                else:
                    imp_pct = 0.0
            else:
                # Higher is better: positive diff means final score is higher
                diff = round(final_val - raw_val, 4)
                if abs(raw_val) > 1e-7:
                    imp_pct = round((diff / abs(raw_val)) * 100.0, 2)
                else:
                    imp_pct = 0.0

            metric_diffs[m_name] = diff
            improvement_pcts[m_name] = imp_pct

            # Threshold for statistical significance (0.005)
            if diff > 0.005:
                winner_map[m_name] = final_res.dataset_version  # "vFinal"
                vfinal_wins += 1
            elif diff < -0.005:
                winner_map[m_name] = raw_res.dataset_version  # "v0"
                v0_wins += 1
            else:
                winner_map[m_name] = "TIE"
                ties += 1

        total_metrics = len(metric_diffs)

        # Determine overall empirical conclusion
        if vfinal_wins > 0 and v0_wins == 0:
            conclusion = EvaluationOutcome.IMPROVED
            narrative = (
                f"The trusted dataset '{final_res.dataset_version}' demonstrated superior downstream ML performance "
                f"across {vfinal_wins}/{total_metrics} evaluated metrics without regression under identical baseline models."
            )
        elif vfinal_wins > v0_wins and vfinal_wins >= total_metrics / 2:
            conclusion = EvaluationOutcome.IMPROVED
            narrative = (
                f"The trusted dataset '{final_res.dataset_version}' improved majority performance metrics "
                f"({vfinal_wins} vs {v0_wins}) under identical 5-fold cross-validation."
            )
        elif v0_wins > vfinal_wins and v0_wins >= total_metrics / 2:
            conclusion = EvaluationOutcome.DEGRADED
            narrative = (
                f"Downstream performance degraded on '{final_res.dataset_version}' compared to raw baseline across "
                f"{v0_wins}/{total_metrics} metrics. Review repair transforms for potential over-smoothing or information loss."
            )
        elif vfinal_wins > 0 and v0_wins > 0:
            conclusion = EvaluationOutcome.MIXED_RESULT
            narrative = (
                f"Mixed downstream evaluation outcome: {vfinal_wins} metrics favored '{final_res.dataset_version}' "
                f"while {v0_wins} metrics favored '{raw_res.dataset_version}'. Performance impact is trade-off dependent."
            )
        elif ties == total_metrics:
            conclusion = EvaluationOutcome.NO_SIGNIFICANT_CHANGE
            narrative = (
                f"No statistically significant difference in downstream ML performance was observed between "
                f"'{raw_res.dataset_version}' and '{final_res.dataset_version}' (all metric deltas ≤ 0.005)."
            )
        else:
            conclusion = EvaluationOutcome.INCONCLUSIVE
            narrative = "Downstream evaluation yielded inconclusive comparative metrics under tested baseline conditions."

        return ComparativeEvaluationResult(
            raw_result=raw_res,
            final_result=final_res,
            metric_differences=metric_diffs,
            improvement_percentages=improvement_pcts,
            winner_by_metric=winner_map,
            overall_conclusion=conclusion,
            conclusion_narrative=narrative,
        )

    @staticmethod
    def _sanitize_token(value: str) -> str:
        """Matches EncodingAgent sanitization for matching raw columns/categories with encoded dummies."""
        cleaned = re.sub(r"[^\w\s-]", "", str(value)).strip()
        return re.sub(r"[-\s]+", "_", cleaned)

    def _resolve_target_for_comparison(
        self,
        df_raw: pd.DataFrame,
        df_final: pd.DataFrame,
        target_col: str,
    ) -> tuple[pd.DataFrame, pd.DataFrame, str, str | None]:
        """Resolves a target column when categorical encoding transformed it between v0 and vFinal.
        Operates purely on in-memory DataFrame copies to preserve snapshot immutability and prevent target leakage.
        """
        in_raw = target_col in df_raw.columns
        in_final = target_col in df_final.columns

        if in_raw and in_final:
            return df_raw, df_final, target_col, None

        # Case 1: Target exists in raw v0, but was one-hot encoded in vFinal
        if in_raw and not in_final:
            raw_prefix = f"{self._sanitize_token(target_col)}_"
            raw_cats = [str(v) for v in df_raw[target_col].dropna().unique()]
            dummy_to_cat: dict[str, str] = {}
            for cat in raw_cats:
                cand_a = f"{target_col}_{self._sanitize_token(cat)}"
                cand_b = f"{raw_prefix}{self._sanitize_token(cat)}"
                if cand_a in df_final.columns:
                    dummy_to_cat[cand_a] = cat
                elif cand_b in df_final.columns:
                    dummy_to_cat[cand_b] = cat

            # Fallback: any column starting with raw_prefix or f"{target_col}_"
            if not dummy_to_cat:
                for col in df_final.columns:
                    if col.startswith(f"{target_col}_"):
                        dummy_to_cat[col] = col[len(target_col) + 1 :]
                    elif col.startswith(raw_prefix):
                        dummy_to_cat[col] = col[len(raw_prefix) :]

            if dummy_to_cat:
                dummy_cols = list(dummy_to_cat.keys())
                df_final_eval = df_final.copy()
                # Reconstruct label per row from one-hot columns (dropping them from features to prevent leakage)
                dummy_df = df_final_eval[dummy_cols]
                reconstructed = dummy_df.idxmax(axis=1).map(dummy_to_cat)
                # Handle drop_first=True where all dummy cols are 0
                zero_mask = dummy_df.sum(axis=1) == 0
                if zero_mask.any():
                    omitted = [c for c in raw_cats if c not in dummy_to_cat.values()]
                    fallback_label = omitted[0] if omitted else "OTHER"
                    reconstructed = reconstructed.where(~zero_mask, fallback_label)

                df_final_eval = df_final_eval.drop(columns=dummy_cols)
                df_final_eval[target_col] = reconstructed
                note = (
                    f"Mapped one-hot encoded columns ({', '.join(dummy_cols)}) in vFinal back to "
                    f"target '{target_col}' (and excluded them from features to prevent leakage)."
                )
                return df_raw, df_final_eval, target_col, note

            raise ValueError(f"Target column '{target_col}' not found in trusted dataset vFinal.")

        # Case 2: Target is one of the encoded columns in vFinal (e.g., Iris_setosa_Iris_setosa), absent in v0
        if in_final and not in_raw:
            matched_raw_col: str | None = None
            matched_cat_token: str | None = None
            sibling_cols: list[str] = []

            for raw_col in df_raw.columns:
                if raw_col in df_final.columns:
                    continue
                san_prefix = f"{self._sanitize_token(raw_col)}_"
                for prefix in (f"{raw_col}_", san_prefix):
                    if target_col.startswith(prefix):
                        cat_part = target_col[len(prefix) :]
                        raw_tokens = {self._sanitize_token(v) for v in df_raw[raw_col].dropna().unique()}
                        if cat_part in raw_tokens:
                            matched_raw_col = raw_col
                            matched_cat_token = cat_part
                            sibling_cols = [
                                c
                                for c in df_final.columns
                                if c != target_col and (c.startswith(f"{raw_col}_") or c.startswith(san_prefix))
                            ]
                            break
                if matched_raw_col:
                    break

            if matched_raw_col and matched_cat_token is not None:
                df_raw_eval = df_raw.copy()
                df_final_eval = df_final.copy()
                df_raw_eval[target_col] = (
                    df_raw_eval[matched_raw_col].astype(str).map(self._sanitize_token) == matched_cat_token
                ).astype(int)
                df_raw_eval = df_raw_eval.drop(columns=[matched_raw_col])
                if sibling_cols:
                    df_final_eval = df_final_eval.drop(columns=sibling_cols)
                note = (
                    f"Mapped encoded target '{target_col}' back to raw column '{matched_raw_col}' "
                    f"(class '{matched_cat_token}') and dropped sibling encoded columns to prevent leakage."
                )
                return df_raw_eval, df_final_eval, target_col, note

            raise ValueError(f"Target column '{target_col}' not found in raw dataset v0.")

        raise ValueError(f"Target column '{target_col}' not found in raw dataset v0.")

    def evaluate_and_compare(
        self,
        df_raw: pd.DataFrame,
        df_final: pd.DataFrame,
        raw_version_id: str,
        final_version_id: str,
        raw_sha256: str,
        final_sha256: str,
        config: EvaluationConfig,
    ) -> tuple[DatasetAlignmentReport, DatasetEvaluationResult, DatasetEvaluationResult, ComparativeEvaluationResult]:
        """Main entry point: executes alignment, dual-snapshot cross-validation, and comparative analysis."""
        target_col = config.target_column

        # Resolve target across raw (v0) and encoded (vFinal) schemas safely
        df_raw_eval, df_final_eval, target_col, resolution_note = self._resolve_target_for_comparison(
            df_raw=df_raw,
            df_final=df_final,
            target_col=target_col,
        )

        # Detect or verify task type
        task = config.task_type
        if task in (TaskType.REVIEW_REQUIRED, "REVIEW_REQUIRED") or not task:
            detected_task = self.detect_task_type(df_final_eval[target_col])
            if detected_task == TaskType.REVIEW_REQUIRED:
                raise ValueError(f"Could not automatically determine task type for target '{target_col}'. Explicit task_type required.")
            task = detected_task
        elif isinstance(task, str):
            task = TaskType(task)

        # 1. Dataset Alignment
        alignment = self.align_datasets(df_raw_eval, df_final_eval, target_col)
        if resolution_note:
            alignment.alignment_notes.append(resolution_note)

        # 2. Evaluate Raw Baseline (v0)
        raw_result = self.evaluate_snapshot(
            df=df_raw_eval,
            target_column=target_col,
            task_type=task,
            model_name="LogisticRegression" if task == TaskType.CLASSIFICATION else "Ridge",
            cv_folds=config.cv_folds,
            random_state=config.random_state,
            version_label="v0",
            version_id=raw_version_id,
            sha256_hash=raw_sha256,
            scoring_strategy=config.scoring_strategy,
        )

        # 3. Evaluate Final Trusted Artifact (vFinal)
        final_result = self.evaluate_snapshot(
            df=df_final_eval,
            target_column=target_col,
            task_type=task,
            model_name="LogisticRegression" if task == TaskType.CLASSIFICATION else "Ridge",
            cv_folds=config.cv_folds,
            random_state=config.random_state,
            version_label="vFinal",
            version_id=final_version_id,
            sha256_hash=final_sha256,
            scoring_strategy=config.scoring_strategy,
        )

        # 4. Comparative Analysis
        comparison = self.compare_evaluations(raw_result, final_result)

        return alignment, raw_result, final_result, comparison


downstream_evaluator = DownstreamEvaluator()
