import time
import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from app.core.logging import get_logger
from app.schemas.enums import ExecutionStatus
from app.schemas.lineage import AgentExecution
from app.schemas.state import WorkflowState

logger = get_logger("syntera.agents.base")


class BaseAgent(ABC):
    """Abstract Base Class for all SYNTERA specialized agents.
    Enforces standardized execution hooks, lifecycle telemetry, and error handling.
    """

    def __init__(self, name: str, description: str = "") -> None:
        self.name = name
        self.description = description
        self.logger = get_logger(f"syntera.agents.{name.lower()}")

    @abstractmethod
    async def execute(self, state: WorkflowState) -> WorkflowState:
        """Core agent logic to be implemented by specialized subclasses.
        MUST accept a WorkflowState and return the updated WorkflowState.
        """
        pass

    async def run(self, state: WorkflowState, parameters: dict[str, Any] | None = None) -> WorkflowState:
        """Template method wrapping execute with automated telemetry, execution logging, and safety guards."""
        execution_id = f"exec_{uuid.uuid4().hex[:12]}"
        start_time = datetime.utcnow()
        start_mono = time.monotonic()
        params = parameters or {}

        self.logger.info(
            f"Agent [{self.name}] starting execution {execution_id}",
            extra={
                "dataset_id": state.dataset_id,
                "version_id": state.current_version,
                "agent_name": self.name,
                "execution_id": execution_id,
                "operation": "agent_start",
            },
        )

        input_version = state.current_version_id or state.current_version
        error_msg: str | None = None
        status = ExecutionStatus.SUCCESS

        try:
            state.active_agent = self.name
            updated_state = await self.execute(state)
            return updated_state

        except Exception as e:
            status = ExecutionStatus.FAILED
            error_msg = str(e)
            self.logger.error(
                f"Agent [{self.name}] failed with error: {error_msg}",
                exc_info=True,
                extra={
                    "dataset_id": state.dataset_id,
                    "agent_name": self.name,
                    "execution_id": execution_id,
                    "status": "FAILED",
                },
            )
            state.errors.append(f"[{self.name}] {error_msg}")
            return state

        finally:
            end_time = datetime.utcnow()
            duration_ms = (time.monotonic() - start_mono) * 1000.0
            output_version = state.current_version_id or state.current_version

            execution_log = AgentExecution(
                execution_id=execution_id,
                workflow_id=state.workflow_id,
                agent_name=self.name,
                operation=getattr(self, "default_operation", "EXECUTE"),
                status=status,
                start_time=start_time,
                end_time=end_time,
                duration_ms=round(duration_ms, 2),
                input_version_id=input_version,
                output_version_id=output_version,
                parameters=params,
                errors=error_msg,
            )

            state.agent_executions.append(execution_log)
            state.updated_at = end_time

            # Persist execution telemetry record to DB
            try:
                from app.db.session import SessionLocal
                from app.models.db_models import AgentExecutionModel
                with SessionLocal() as db_session:
                    db_exec = AgentExecutionModel(
                        id=execution_id,
                        workflow_id=state.workflow_id,
                        agent_name=self.name,
                        operation=getattr(self, "default_operation", "EXECUTE"),
                        status=status.value,
                        start_time=start_time,
                        end_time=end_time,
                        duration_ms=round(duration_ms, 2),
                        input_version_id=input_version,
                        output_version_id=output_version,
                        rows_affected=0,
                        parameters_json=params,
                        error_message=error_msg,
                    )
                    db_session.add(db_exec)
                    db_session.commit()
            except Exception as ex:
                self.logger.warning(f"Could not persist agent execution to DB: {ex}")

            self.logger.info(
                f"Agent [{self.name}] completed execution in {duration_ms:.1f}ms with status {status.value}",
                extra={
                    "dataset_id": state.dataset_id,
                    "agent_name": self.name,
                    "execution_id": execution_id,
                    "duration_ms": duration_ms,
                    "status": status.value,
                },
            )
