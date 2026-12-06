"""MissingValueAgent: Specialized deterministic agent for missing value imputation and deletion.
Supports numerical (mean, median), categorical (mode, constant), column dropping, and row dropping.
"""

from typing import Any

import pandas as pd

from app.agents.repair_base import BaseRepairAgent
from app.schemas.enums import ExecutionStatus, RepairOperationType
from app.schemas.repair import RepairExecutionResult, RepairOperation


class MissingValueAgent(BaseRepairAgent):
    """Specialized deterministic agent for resolving missing values.
    Executes:
    - MISSING_VALUE_IMPUTATION (median, mean, mode, constant)
    - MISSING_VALUE_COLUMN_DROP (permanent removal of features exceeding threshold)
    - MISSING_VALUE_ROW_DROP (removal of rows with null entries)
    """

    def __init__(self) -> None:
        super().__init__(
            name="MissingValueAgent",
            description="Executes deterministic missing value imputation and drop operations.",
            supported_operations=[
                RepairOperationType.MISSING_VALUE_IMPUTATION,
                RepairOperationType.MISSING_VALUE_COLUMN_DROP,
                RepairOperationType.MISSING_VALUE_ROW_DROP,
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
        strat = operation.strategy or params.get("strategy", "median")
        op_type = operation.operation_type

        # =====================================================================
        # 1. Column Drop
        # =====================================================================
        if op_type == RepairOperationType.MISSING_VALUE_COLUMN_DROP:
            cols_to_drop = [c for c in target_cols if c in df.columns]
            df = df.drop(columns=cols_to_drop)
            columns_after = int(len(df.columns))

            return df, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(op_type),
                success=True,
                status=ExecutionStatus.SUCCESS,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_after,
                affected_columns=cols_to_drop,
                changes_summary=f"Dropped column(s) {cols_to_drop} due to excessive missingness.",
                metrics={
                    "dropped_columns": cols_to_drop,
                    "columns_removed": len(cols_to_drop),
                },
                details={"strategy": strat, "parameters": params},
            )

        # =====================================================================
        # 2. Row Drop
        # =====================================================================
        elif op_type == RepairOperationType.MISSING_VALUE_ROW_DROP:
            df = df.dropna(subset=target_cols)
            rows_after = int(len(df))
            dropped_rows = rows_before - rows_after

            return df, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(op_type),
                success=True,
                status=ExecutionStatus.SUCCESS,
                rows_before=rows_before,
                rows_after=rows_after,
                columns_before=columns_before,
                columns_after=columns_before,
                affected_columns=target_cols,
                changes_summary=f"Dropped {dropped_rows} row(s) containing missing values in {target_cols}.",
                metrics={
                    "rows_dropped": dropped_rows,
                    "rows_remaining": rows_after,
                },
                details={"strategy": strat, "parameters": params},
            )

        # =====================================================================
        # 3. Imputation (Mean, Median, Mode, Constant)
        # =====================================================================
        imputed_counts: dict[str, int] = {}
        imputed_values: dict[str, Any] = {}
        warnings: list[str] = []

        for col in target_cols:
            null_count = int(df[col].isna().sum())
            if null_count == 0:
                continue

            is_numeric = pd.api.types.is_numeric_dtype(df[col])

            if strat == "median" or (strat.startswith("median") and is_numeric):
                if not is_numeric:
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
                        changes_summary=f"Cannot apply median imputation to non-numeric column '{col}'.",
                        error=f"Column '{col}' is non-numeric; median imputation is invalid.",
                        error_code="INVALID_INPUT_TYPE",
                    )
                fill_val = float(df[col].median())
                if pd.isna(fill_val):
                    fill_val = 0.0
                    warnings.append(f"Median for '{col}' was NaN; defaulted to 0.0.")
                df[col] = df[col].fillna(fill_val)
                imputed_values[col] = fill_val
                imputed_counts[col] = null_count

            elif strat == "mean" or (strat.startswith("mean") and is_numeric):
                if not is_numeric:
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
                        changes_summary=f"Cannot apply mean imputation to non-numeric column '{col}'.",
                        error=f"Column '{col}' is non-numeric; mean imputation is invalid.",
                        error_code="INVALID_INPUT_TYPE",
                    )
                fill_val = float(df[col].mean())
                if pd.isna(fill_val):
                    fill_val = 0.0
                    warnings.append(f"Mean for '{col}' was NaN; defaulted to 0.0.")
                df[col] = df[col].fillna(fill_val)
                imputed_values[col] = fill_val
                imputed_counts[col] = null_count

            elif strat in ("mode", "most_frequent"):
                modes = df[col].mode(dropna=True)
                if not modes.empty:
                    fill_val = modes.iloc[0]
                else:
                    fill_val = "Missing" if not is_numeric else 0
                    warnings.append(f"No mode found for '{col}'; defaulted to '{fill_val}'.")
                df[col] = df[col].fillna(fill_val)
                imputed_values[col] = str(fill_val)
                imputed_counts[col] = null_count

            elif strat in ("constant", "constant_unknown", "indicator_and_median"):
                fill_val = params.get("fill_value", "Unknown" if not is_numeric else 0)
                df[col] = df[col].fillna(fill_val)
                imputed_values[col] = fill_val
                imputed_counts[col] = null_count

            else:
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
                    changes_summary=f"Unsupported imputation strategy '{strat}' on column '{col}'.",
                    error=f"Strategy '{strat}' is not recognized or supported by MissingValueAgent.",
                    error_code="INVALID_PARAMETER",
                )

        # Verify no remaining NaNs in target columns
        remaining_nulls = {c: int(df[c].isna().sum()) for c in target_cols if c in df.columns}
        if any(cnt > 0 for cnt in remaining_nulls.values()):
            warnings.append(f"Some missing values remained in target columns: {remaining_nulls}")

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
            changes_summary=f"Imputed missing entries in {target_cols} using strategy '{strat}'.",
            warnings=warnings,
            metrics={
                "strategy": strat,
                "imputed_counts": imputed_counts,
                "imputed_fill_values": imputed_values,
                "total_imputed_cells": sum(imputed_counts.values()),
            },
            details={"strategy": strat, "parameters": params},
        )
