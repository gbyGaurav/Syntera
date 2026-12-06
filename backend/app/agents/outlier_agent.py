"""OutlierAgent: Specialized deterministic agent for statistical plausibility and outlier remediation.
Executes winsorization, IQR clipping, robust scaling, and variance-stabilizing transformations.
"""

from typing import Any

import numpy as np
import pandas as pd

from app.agents.repair_base import BaseRepairAgent
from app.schemas.enums import ExecutionStatus, RepairOperationType
from app.schemas.repair import RepairExecutionResult, RepairOperation


class OutlierAgent(BaseRepairAgent):
    """Specialized deterministic agent for resolving statistical outliers and distribution skewness.
    Adheres strictly to approved strategies (winsorization, robust scaling, log1p)
    with mathematical preconditions.
    """

    def __init__(self) -> None:
        super().__init__(
            name="OutlierAgent",
            description="Executes deterministic outlier winsorization, clipping, and transformations.",
            supported_operations=[
                RepairOperationType.OUTLIER_HANDLING,
                RepairOperationType.OUTLIER_REVIEW,
                RepairOperationType.ROBUST_TRANSFORMATION,
            ],
        )

    def _apply_repair(
        self,
        df: pd.DataFrame,
        operation: RepairOperation,
    ) -> tuple[pd.DataFrame, RepairExecutionResult]:
        rows_before = int(len(df))
        columns_before = int(len(df.columns))
        target_cols = list(operation.target_columns)
        params = operation.proposed_parameters or {}
        strat = operation.strategy or params.get("strategy", "winsorize_percentiles")
        op_type = operation.operation_type

        # =====================================================================
        # 1. Skewness / Robust Transformation (ROBUST_TRANSFORMATION)
        # =====================================================================
        if op_type == RepairOperationType.ROBUST_TRANSFORMATION:
            col = target_cols[0] if target_cols else None
            if not col or col not in df.columns:
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=False,
                    status=ExecutionStatus.FAILED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=target_cols,
                    changes_summary=f"Target column '{col}' missing for transformation.",
                    error=f"Column '{col}' does not exist in dataset.",
                    error_code="COLUMN_NOT_FOUND",
                )

            if not pd.api.types.is_numeric_dtype(df[col]):
                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=False,
                    status=ExecutionStatus.FAILED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=[col],
                    changes_summary=f"Cannot apply transformation to non-numeric column '{col}'.",
                    error=f"Column '{col}' is not numeric.",
                    error_code="INVALID_INPUT_TYPE",
                )

            if strat == "log1p" or params.get("transformation") == "log1p":
                # Guardrail: log1p requires x >= -1 (and ideally x >= 0 for safety)
                min_val = float(df[col].min())
                if min_val < 0:
                    return df, RepairExecutionResult(
                        operation_id=operation.operation_id,
                        agent_name=self.name,
                        operation_type=str(op_type),
                        success=False,
                        status=ExecutionStatus.BLOCKED,
                        rows_before=rows_before,
                        rows_after=rows_before,
                        columns_before=columns_before,
                        columns_after=columns_before,
                        affected_columns=[col],
                        changes_summary=f"log1p blocked: column '{col}' contains negative values (min = {min_val}).",
                        error=f"Cannot apply log1p to '{col}' due to negative values (minimum: {min_val}).",
                        error_code="BLOCKED_INVALID_INPUT",
                        details={"strategy": strat, "min_val": min_val},
                    )

                skew_before = float(df[col].skew())
                df[col] = np.log1p(df[col].astype(float))
                skew_after = float(df[col].skew())

                return df, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(op_type),
                    success=True,
                    status=ExecutionStatus.SUCCESS,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=[col],
                    changes_summary=f"Applied log1p transformation to '{col}'. Skewness shifted from {skew_before:.2f} to {skew_after:.2f}.",
                    metrics={
                        "transformation": "log1p",
                        "skewness_before": skew_before,
                        "skewness_after": skew_after,
                    },
                    details={"strategy": strat, "parameters": params},
                )

        # =====================================================================
        # 2. Outlier Review (OUTLIER_REVIEW)
        # =====================================================================
        if op_type == RepairOperationType.OUTLIER_REVIEW:
            return df, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(op_type),
                success=True,
                status=ExecutionStatus.SUCCESS,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_before,
                affected_columns=target_cols,
                changes_summary=f"Completed outlier review for {target_cols}; preserved raw values without modifications.",
                metrics={"action": "review_only"},
                details={"strategy": strat, "parameters": params},
            )

        # =====================================================================
        # 3. Outlier Handling (OUTLIER_HANDLING)
        # =====================================================================
        affected_total = 0
        modifications_meta: dict[str, Any] = {}

        for col in target_cols:
            if not pd.api.types.is_numeric_dtype(df[col]):
                continue

            series = df[col].dropna()
            if series.empty:
                continue

            min_before = float(series.min())
            max_before = float(series.max())

            if strat == "winsorize_percentiles":
                lower_q = float(params.get("lower_quantile", 0.01))
                upper_q = float(params.get("upper_quantile", 0.99))
                low_val = float(series.quantile(lower_q))
                high_val = float(series.quantile(upper_q))

                clipped_low = int((df[col] < low_val).sum())
                clipped_high = int((df[col] > high_val).sum())
                affected = clipped_low + clipped_high

                df[col] = df[col].clip(lower=low_val, upper=high_val)
                affected_total += affected

                modifications_meta[col] = {
                    "strategy": "winsorize",
                    "lower_bound": low_val,
                    "upper_bound": high_val,
                    "values_clipped_lower": clipped_low,
                    "values_clipped_upper": clipped_high,
                    "min_before": min_before,
                    "max_before": max_before,
                    "min_after": float(df[col].min()),
                    "max_after": float(df[col].max()),
                }

            elif strat == "iqr_clipping":
                multiplier = float(params.get("multiplier", 1.5))
                q1 = float(series.quantile(0.25))
                q3 = float(series.quantile(0.75))
                iqr = q3 - q1
                low_val = q1 - multiplier * iqr
                high_val = q3 + multiplier * iqr

                clipped_low = int((df[col] < low_val).sum())
                clipped_high = int((df[col] > high_val).sum())
                affected = clipped_low + clipped_high

                df[col] = df[col].clip(lower=low_val, upper=high_val)
                affected_total += affected

                modifications_meta[col] = {
                    "strategy": "iqr_clipping",
                    "lower_fence": low_val,
                    "upper_fence": high_val,
                    "values_clipped": affected,
                    "min_before": min_before,
                    "max_before": max_before,
                    "min_after": float(df[col].min()),
                    "max_after": float(df[col].max()),
                }

            elif strat == "retain_and_robust_scale" or params.get("scaler") == "RobustScaler":
                median = float(series.median())
                q1 = float(series.quantile(0.25))
                q3 = float(series.quantile(0.75))
                iqr = q3 - q1
                if iqr > 1e-9:
                    df[col] = (df[col] - median) / iqr
                affected_total += len(series)
                modifications_meta[col] = {
                    "strategy": "robust_scaler",
                    "median": median,
                    "iqr": iqr,
                }

        return df, RepairExecutionResult(
            operation_id=operation.operation_id,
            agent_name=self.name,
            operation_type=str(op_type),
            success=True,
            status=ExecutionStatus.SUCCESS,
            rows_before=rows_before,
            rows_after=rows_before,
            columns_before=columns_before,
            columns_after=columns_before,
            affected_columns=target_cols,
            changes_summary=f"Remediated outliers across {target_cols} using strategy '{strat}' ({affected_total} values adjusted).",
            metrics={
                "strategy": strat,
                "values_adjusted": affected_total,
                "column_details": modifications_meta,
            },
            details={"strategy": strat, "parameters": params},
        )
