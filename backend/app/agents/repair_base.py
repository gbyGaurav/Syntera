"""Base abstraction for all specialized deterministic repair agents in Phase 4.
Enforces dataframe isolation, structured execution results, parameter validation,
and strict immutability.
"""

from abc import abstractmethod

import pandas as pd

from app.agents.base import BaseAgent
from app.schemas.enums import ExecutionStatus, RepairOperationType
from app.schemas.repair import RepairExecutionResult, RepairOperation
from app.schemas.state import WorkflowState


class BaseRepairAgent(BaseAgent):
    """Abstract base class for deterministic repair agents.
    All repair agents must:
    1. Operate on an isolated copy of the DataFrame (never mutate in-place).
    2. Execute only operations present in the approved RepairPlan.
    3. Return a validated, structured RepairExecutionResult.
    4. Guard against unintended column or row corruptions.
    """

    def __init__(self, name: str, description: str, supported_operations: list[RepairOperationType]) -> None:
        super().__init__(name=name, description=description)
        self.supported_operations = supported_operations

    def can_execute(self, operation: RepairOperation) -> bool:
        """Determines whether this agent is capable of executing the specified repair operation."""
        op_type = operation.operation_type
        if isinstance(op_type, str):
            try:
                op_type = RepairOperationType(op_type)
            except ValueError:
                return False
        return op_type in self.supported_operations

    def execute_repair(
        self,
        df: pd.DataFrame,
        operation: RepairOperation,
    ) -> tuple[pd.DataFrame, RepairExecutionResult]:
        """Template execution method for deterministic DataFrame transformations.
        Guarantees:
        - Source DataFrame isolation (df.copy())
        - Pre-execution column validation
        - Before/after shape and metric accounting
        - Clean error handling with structured failure results
        """
        # 1. Dataframe isolation
        df_isolated = df.copy()
        rows_before = int(len(df_isolated))
        columns_before = int(len(df_isolated.columns))
        target_cols = list(operation.target_columns) if operation.target_columns else []

        # 2. Check operation support
        if not self.can_execute(operation):
            return df_isolated, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(operation.operation_type),
                success=False,
                status=ExecutionStatus.FAILED,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_before,
                affected_columns=target_cols,
                changes_summary=f"Agent {self.name} cannot execute operation {operation.operation_type}.",
                error=f"Operation type '{operation.operation_type}' is not supported by {self.name}.",
                error_code="UNSUPPORTED_OPERATION",
            )

        # 3. Check target columns existence (if specified and not full-dataset operations like DUPLICATE_REMOVAL)
        if target_cols:
            missing_cols = [c for c in target_cols if c not in df_isolated.columns]
            if missing_cols:
                return df_isolated, RepairExecutionResult(
                    operation_id=operation.operation_id,
                    agent_name=self.name,
                    operation_type=str(operation.operation_type),
                    success=False,
                    status=ExecutionStatus.FAILED,
                    rows_before=rows_before,
                    rows_after=rows_before,
                    columns_before=columns_before,
                    columns_after=columns_before,
                    affected_columns=target_cols,
                    changes_summary=f"Target column(s) {missing_cols} not found in dataset.",
                    error=f"Target column(s) {missing_cols} do not exist in the active DataFrame.",
                    error_code="COLUMN_NOT_FOUND",
                )

        # 4. Execute specialized repair logic
        try:
            transformed_df, result = self._apply_repair(df_isolated, operation)
            return transformed_df, result
        except Exception as e:
            self.logger.error(
                f"Error executing {operation.operation_type} on {target_cols}: {e}",
                exc_info=True,
            )
            return df_isolated, RepairExecutionResult(
                operation_id=operation.operation_id,
                agent_name=self.name,
                operation_type=str(operation.operation_type),
                success=False,
                status=ExecutionStatus.FAILED,
                rows_before=rows_before,
                rows_after=rows_before,
                columns_before=columns_before,
                columns_after=columns_before,
                affected_columns=target_cols,
                changes_summary=f"Execution failed: {str(e)}",
                error=str(e),
                error_code="TRANSFORMATION_FAILED",
            )

    @abstractmethod
    def _apply_repair(
        self,
        df: pd.DataFrame,
        operation: RepairOperation,
    ) -> tuple[pd.DataFrame, RepairExecutionResult]:
        """Subclass implementation of the specific transformation."""
        pass

    async def execute(self, state: WorkflowState) -> WorkflowState:
        """Fallback implementation for BaseAgent workflow execution."""
        return state
