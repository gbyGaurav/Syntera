"""DuplicateAgent: Specialized deterministic agent for duplicate detection and remediation.
Removes exact duplicate rows according to approved repair plan specifications.
"""

import pandas as pd

from app.agents.repair_base import BaseRepairAgent
from app.schemas.enums import ExecutionStatus, RepairOperationType
from app.schemas.repair import RepairExecutionResult, RepairOperation


class DuplicateAgent(BaseRepairAgent):
    """Specialized deterministic agent for resolving duplicate records.
    Executes DUPLICATE_REMOVAL strictly according to approved parameters (e.g. keep='first').
    """

    def __init__(self) -> None:
        super().__init__(
            name="DuplicateAgent",
            description="Executes deterministic exact duplicate record removal.",
            supported_operations=[
                RepairOperationType.DUPLICATE_REMOVAL,
            ],
        )

    def _apply_repair(
        self,
        df: pd.DataFrame,
        operation: RepairOperation,
    ) -> tuple[pd.DataFrame, RepairExecutionResult]:
        rows_before = int(len(df))
        columns_before = int(len(df.columns))
        params = operation.proposed_parameters or {}
        strat = operation.strategy or "drop_exact_duplicates"

        # Check for alternative strategy: flag_duplicates_only
        if strat == "flag_duplicates_only" or params.get("add_indicator_column"):
            # Add boolean indicator without dropping rows
            indicator_col = "_is_duplicate"
            df[indicator_col] = df.duplicated(keep="first")
            columns_after = int(len(df.columns))
            dup_count = int(df[indicator_col].sum())

            return df, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(operation.operation_type),
                success=True,
                status=ExecutionStatus.SUCCESS,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_after,
                affected_columns=[indicator_col],
                changes_summary=f"Added '{indicator_col}' indicator column flagging {dup_count} duplicate row(s); preserved all records.",
                metrics={
                    "duplicates_flagged": dup_count,
                    "rows_retained": rows_before,
                    "indicator_column": indicator_col,
                },
                details={"strategy": strat, "parameters": params},
            )

        # Standard drop_exact_duplicates
        keep = params.get("keep", "first")
        if keep not in ("first", "last", False):
            keep = "first"

        subset = list(operation.target_columns) if operation.target_columns else None
        df = df.drop_duplicates(subset=subset, keep=keep)
        rows_after = int(len(df))
        dropped_rows = rows_before - rows_after

        return df, RepairExecutionResult(
            operation_id=operation.operation_id,
            agent_name=self.name,
            operation_type=str(operation.operation_type),
            success=True,
            status=ExecutionStatus.SUCCESS,
            rows_before=rows_before,
            rows_after=rows_after,
            columns_before=columns_before,
            columns_after=columns_before,
            affected_columns=subset or list(df.columns),
            changes_summary=f"Deduplicated dataset: removed {dropped_rows} redundant row(s) (preserved {keep} occurrence).",
            metrics={
                "duplicates_removed": dropped_rows,
                "rows_remaining": rows_after,
                "keep_strategy": keep,
            },
            details={"strategy": strat, "parameters": params},
        )
