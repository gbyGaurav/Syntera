"""FeatureProcessingAgent: Specialized deterministic agent for feature integrity and structural cleanup.
Executes approved constant column removals and structural feature preparation.
"""

import pandas as pd

from app.agents.repair_base import BaseRepairAgent
from app.schemas.enums import ExecutionStatus, RepairOperationType
from app.schemas.repair import RepairExecutionResult, RepairOperation


class FeatureProcessingAgent(BaseRepairAgent):
    """Specialized deterministic agent for resolving integrity defects and structural cleanups.
    Executes constant column removal and approved feature modifications without introducing arbitrary feature engineering.
    """

    def __init__(self) -> None:
        super().__init__(
            name="FeatureProcessingAgent",
            description="Executes deterministic constant column removals and structural feature preparation.",
            supported_operations=[
                RepairOperationType.CONSTANT_COLUMN_REMOVAL,
                RepairOperationType.STRUCTURAL_CLEANUP,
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
        strat = operation.strategy or "drop_constant_column"
        op_type = operation.operation_type

        # =====================================================================
        # 1. Constant Column Removal
        # =====================================================================
        if op_type == RepairOperationType.CONSTANT_COLUMN_REMOVAL:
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
                changes_summary=f"Removed zero-variance constant column(s) {cols_to_drop} to optimize feature space.",
                metrics={
                    "removed_columns": cols_to_drop,
                    "columns_removed_count": len(cols_to_drop),
                },
                details={"strategy": strat, "parameters": params},
            )

        # =====================================================================
        # 2. Structural Cleanup
        # =====================================================================
        elif op_type == RepairOperationType.STRUCTURAL_CLEANUP:
            # Strip trailing/leading spaces from column names
            new_cols = {c: c.strip() for c in df.columns}
            df = df.rename(columns=new_cols)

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
                affected_columns=list(df.columns),
                changes_summary="Executed structural cleanup on dataset schema.",
                metrics={"action": "cleanup_column_names"},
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
            changes_summary=f"Unsupported feature processing operation '{op_type}'.",
            error=f"Operation '{op_type}' is not supported.",
            error_code="UNSUPPORTED_OPERATION",
        )
