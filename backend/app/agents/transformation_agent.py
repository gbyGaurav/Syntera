"""TransformationAgent: Specialized deterministic agent for feature transformations,
casing normalizations, and mathematical validity enforcement.
"""

import numpy as np
import pandas as pd

from app.agents.repair_base import BaseRepairAgent
from app.schemas.enums import ExecutionStatus, RepairOperationType
from app.schemas.repair import RepairExecutionResult, RepairOperation


class TransformationAgent(BaseRepairAgent):
    """Specialized deterministic agent executing format normalization, type corrections,
    and invalid mathematical value remediations.
    """

    def __init__(self) -> None:
        super().__init__(
            name="TransformationAgent",
            description="Executes deterministic category normalization, type casting, and infinity coercion.",
            supported_operations=[
                RepairOperationType.TYPE_CORRECTION,
                RepairOperationType.INVALID_VALUE_HANDLING,
                RepairOperationType.VALUE_NORMALIZATION,
                RepairOperationType.CATEGORY_NORMALIZATION,
                RepairOperationType.STRING_NORMALIZATION,
                RepairOperationType.FORMAT_NORMALIZATION,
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
        strat = operation.strategy or params.get("operation", "lower_strip")
        op_type = operation.operation_type

        # =====================================================================
        # 1. Invalid Value Handling (Infinity Coercion)
        # =====================================================================
        if op_type == RepairOperationType.INVALID_VALUE_HANDLING:
            inf_count = 0
            for col in target_cols:
                if pd.api.types.is_numeric_dtype(df[col]):
                    is_inf = np.isinf(df[col])
                    count = int(is_inf.sum())
                    if count > 0:
                        inf_count += count
                        df.loc[is_inf, col] = np.nan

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
                changes_summary=f"Coerced {inf_count} infinite values (+inf/-inf) to NaN across {target_cols}.",
                metrics={"infinite_values_coerced": inf_count},
                details={"strategy": strat, "parameters": params},
            )

        # =====================================================================
        # 2. String & Category Normalization (Casing & Whitespace)
        # =====================================================================
        elif op_type in (
            RepairOperationType.CATEGORY_NORMALIZATION,
            RepairOperationType.STRING_NORMALIZATION,
            RepairOperationType.VALUE_NORMALIZATION,
            RepairOperationType.FORMAT_NORMALIZATION,
        ):
            affected_cols: list[str] = []
            for col in target_cols:
                if col not in df.columns:
                    continue

                if strat in ("lower_strip", "lower_and_strip"):
                    # Preserve NaNs while stripping and lowercasing non-null strings
                    mask = df[col].notna()
                    df.loc[mask, col] = df.loc[mask, col].astype(str).str.strip().str.lower()
                    affected_cols.append(col)

                elif strat in ("title_strip", "title_case"):
                    mask = df[col].notna()
                    df.loc[mask, col] = df.loc[mask, col].astype(str).str.strip().str.title()
                    affected_cols.append(col)

                elif strat == "upper_strip":
                    mask = df[col].notna()
                    df.loc[mask, col] = df.loc[mask, col].astype(str).str.strip().str.upper()
                    affected_cols.append(col)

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
                affected_columns=affected_cols,
                changes_summary=f"Normalized string representations for {affected_cols} using '{strat}'.",
                metrics={"normalized_columns": affected_cols, "strategy": strat},
                details={"strategy": strat, "parameters": params},
            )

        # =====================================================================
        # 3. Type Correction
        # =====================================================================
        elif op_type == RepairOperationType.TYPE_CORRECTION:
            target_type = params.get("target_type", "float")
            coerced_cols: list[str] = []
            for col in target_cols:
                if col not in df.columns:
                    continue
                try:
                    if target_type in ("numeric", "float"):
                        df[col] = pd.to_numeric(df[col], errors="coerce")
                    elif target_type in ("int", "integer"):
                        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
                    elif target_type in ("datetime", "timestamp"):
                        df[col] = pd.to_datetime(df[col], errors="coerce")
                    elif target_type in ("str", "string"):
                        df[col] = df[col].astype(str)
                    coerced_cols.append(col)
                except Exception as e:
                    self.logger.warning(f"Could not cast {col} to {target_type}: {e}")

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
                affected_columns=coerced_cols,
                changes_summary=f"Cast columns {coerced_cols} to '{target_type}'.",
                metrics={"coerced_columns": coerced_cols, "target_type": target_type},
                details={"strategy": strat, "parameters": params},
            )

        # Fallback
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
            changes_summary=f"Unsupported transformation operation '{op_type}'.",
            error=f"Operation '{op_type}' is not supported.",
            error_code="UNSUPPORTED_OPERATION",
        )
