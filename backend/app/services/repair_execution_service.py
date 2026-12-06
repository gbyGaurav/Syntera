"""RepairExecutionService: Deterministic coordinator for Phase 4 repair plan execution.
Enforces Human Gate 1 authorization, dependency sequencing, agent dispatching,
pre-commit sanity validation, immutable version generation, lineage, and telemetry.
"""

import time
import uuid
from datetime import datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.agents.duplicate_agent import DuplicateAgent
from app.agents.encoding_agent import EncodingAgent
from app.agents.feature_processing_agent import FeatureProcessingAgent
from app.agents.missing_value_agent import MissingValueAgent
from app.agents.outlier_agent import OutlierAgent
from app.agents.transformation_agent import TransformationAgent
from app.core.logging import get_logger
from app.models.db_models import (
    AgentExecutionModel,
    DatasetModel,
    DatasetVersionModel,
    HumanApprovalModel,
    RepairPlanModel,
)
from app.schemas.enums import ExecutionStatus, HumanGate1Status, LineageEventType, RepairOperationType
from app.schemas.repair import (
    RepairExecutionResult,
    RepairOperation,
    RepairPlanExecutionSummary,
)
from app.services.lineage_service import lineage_service
from app.storage.versioning import versioning_service

logger = get_logger("syntera.services.repair_execution")


class RepairExecutionService:
    """Orchestrates deterministic repair execution according to the approved RepairPlan.
    Strictly plan-driven: executes only operations explicitly approved at Human Gate 1.
    """

    def __init__(self) -> None:
        self.duplicate_agent = DuplicateAgent()
        self.missing_value_agent = MissingValueAgent()
        self.encoding_agent = EncodingAgent()
        self.outlier_agent = OutlierAgent()
        self.transformation_agent = TransformationAgent()
        self.feature_processing_agent = FeatureProcessingAgent()

    def _resolve_agent(self, operation: RepairOperation):
        """Resolves the specialized agent for a given operation type."""
        op_type = operation.operation_type
        if isinstance(op_type, str):
            try:
                op_type = RepairOperationType(op_type)
            except ValueError:
                pass

        if op_type == RepairOperationType.DUPLICATE_REMOVAL:
            return self.duplicate_agent
        elif op_type in (
            RepairOperationType.MISSING_VALUE_IMPUTATION,
            RepairOperationType.MISSING_VALUE_COLUMN_DROP,
            RepairOperationType.MISSING_VALUE_ROW_DROP,
        ):
            return self.missing_value_agent
        elif op_type in (
            RepairOperationType.BINARY_ENCODING,
            RepairOperationType.ONE_HOT_ENCODING,
            RepairOperationType.ORDINAL_ENCODING,
            RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW,
            RepairOperationType.ID_COLUMN_REVIEW,
        ):
            return self.encoding_agent
        elif op_type in (
            RepairOperationType.OUTLIER_HANDLING,
            RepairOperationType.OUTLIER_REVIEW,
            RepairOperationType.ROBUST_TRANSFORMATION,
        ):
            return self.outlier_agent
        elif op_type in (
            RepairOperationType.TYPE_CORRECTION,
            RepairOperationType.INVALID_VALUE_HANDLING,
            RepairOperationType.VALUE_NORMALIZATION,
            RepairOperationType.CATEGORY_NORMALIZATION,
            RepairOperationType.STRING_NORMALIZATION,
            RepairOperationType.FORMAT_NORMALIZATION,
        ):
            return self.transformation_agent
        elif op_type in (
            RepairOperationType.CONSTANT_COLUMN_REMOVAL,
            RepairOperationType.STRUCTURAL_CLEANUP,
        ):
            return self.feature_processing_agent

        # Fallback to feature processing agent
        return self.feature_processing_agent

    def _get_topological_priority(self, op_type: Any) -> int:
        """Assigns default topological sequence order for dependency-free operations."""
        if op_type == RepairOperationType.DUPLICATE_REMOVAL:
            return 1
        elif op_type in (RepairOperationType.INVALID_VALUE_HANDLING, RepairOperationType.TYPE_CORRECTION):
            return 2
        elif op_type in (
            RepairOperationType.MISSING_VALUE_COLUMN_DROP,
            RepairOperationType.MISSING_VALUE_ROW_DROP,
            RepairOperationType.MISSING_VALUE_IMPUTATION,
        ):
            return 3
        elif op_type in (
            RepairOperationType.CATEGORY_NORMALIZATION,
            RepairOperationType.STRING_NORMALIZATION,
            RepairOperationType.FORMAT_NORMALIZATION,
            RepairOperationType.VALUE_NORMALIZATION,
        ):
            return 4
        elif op_type in (RepairOperationType.OUTLIER_HANDLING, RepairOperationType.ROBUST_TRANSFORMATION):
            return 5
        elif op_type in (
            RepairOperationType.ID_COLUMN_REVIEW,
            RepairOperationType.BINARY_ENCODING,
            RepairOperationType.ONE_HOT_ENCODING,
            RepairOperationType.ORDINAL_ENCODING,
            RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW,
        ):
            return 6
        elif op_type in (RepairOperationType.CONSTANT_COLUMN_REMOVAL, RepairOperationType.STRUCTURAL_CLEANUP):
            return 7
        return 8

    def execute_repair_plan(
        self,
        dataset_id: str,
        db: Session,
        reviewer_id: str | None = None,
    ) -> RepairPlanExecutionSummary:
        """Executes an approved repair plan on dataset v0 and commits v1.
        Enforces:
        - Human Gate 1 approval check (rejects if pending or rejected)
        - Source DataFrame isolation
        - Sequential agent dispatch
        - Pre-commit sanity validation
        - Parquet persistence & SHA-256 fingerprinting
        - Lineage and telemetry recording
        """
        start_time = time.monotonic()

        # 1. Fetch Dataset & RepairPlan
        dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset '{dataset_id}' not found.",
            )

        plan_record = (
            db.query(RepairPlanModel)
            .filter(RepairPlanModel.dataset_id == dataset_id)
            .order_by(RepairPlanModel.created_at.desc())
            .first()
        )
        if not plan_record:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No repair plan found for dataset '{dataset_id}'. Generate a plan first.",
            )

        # 2. Gate 1 Authorization Check
        gate_approval = (
            db.query(HumanApprovalModel)
            .filter(HumanApprovalModel.dataset_id == dataset_id, HumanApprovalModel.gate_number == 1)
            .order_by(HumanApprovalModel.decided_at.desc())
            .first()
        )

        plan_status = plan_record.status
        is_authorized = plan_status in (
            HumanGate1Status.APPROVED,
            HumanGate1Status.MODIFIED,
            HumanGate1Status.EDITED_AND_APPROVED,
        ) or (gate_approval and gate_approval.decision in (
            HumanGate1Status.APPROVED,
            HumanGate1Status.MODIFIED,
            HumanGate1Status.EDITED_AND_APPROVED,
        ))

        if not is_authorized:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Execution blocked: Human Gate 1 decision is '{plan_status}'. "
                    f"Repairs may only execute after explicit Human Gate 1 approval."
                ),
            )

        # 3. Load source immutable version snapshot (v0)
        version_record = (
            db.query(DatasetVersionModel)
            .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.version_tag == "v0")
            .first()
        )
        if not version_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Source version 'v0' not found for dataset '{dataset_id}'.",
            )

        source_parquet_path = version_record.parquet_path
        try:
            df = versioning_service.load_version(source_parquet_path)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to load source version parquet file: {e}",
            ) from e

        rows_before = int(len(df))
        columns_before = int(len(df.columns))

        # 4. Filter and order approved operations
        raw_ops = [RepairOperation.model_validate(op) for op in plan_record.recommendations_json]
        active_ops: list[RepairOperation] = [
            op for op in raw_ops
            if op.is_enabled and op.user_status != HumanGate1Status.REJECTED
        ]

        # Sort by dependency graph and topological priority
        active_ops.sort(key=lambda op: self._get_topological_priority(op.operation_type))

        # 5. Execute operations sequentially
        operation_results: list[RepairExecutionResult] = []
        executed_count = 0
        blocked_count = 0
        failed_count = 0
        warnings: list[str] = []

        for op in active_ops:
            agent = self._resolve_agent(op)
            op_start = datetime.utcnow()

            # Execute repair deterministically
            df, op_res = agent.execute_repair(df, op)
            op_end = datetime.utcnow()
            op_duration = (op_end - op_start).total_seconds() * 1000.0

            operation_results.append(op_res)

            # Record telemetry
            telemetry = AgentExecutionModel(
                id=f"exec_{uuid.uuid4().hex[:12]}",
                workflow_id=f"wf_{dataset_id}",
                agent_name=agent.name,
                operation=str(op.operation_type),
                status=op_res.status.value,
                start_time=op_start,
                end_time=op_end,
                duration_ms=op_duration,
                input_version_id=version_record.id,
                output_version_id=None,
                rows_affected=abs(op_res.rows_before - op_res.rows_after),
                parameters_json=op.proposed_parameters or {},
                error_message=op_res.error,
            )
            db.add(telemetry)

            if op_res.status == ExecutionStatus.SUCCESS:
                executed_count += 1
            elif op_res.status in (ExecutionStatus.BLOCKED, ExecutionStatus.REVIEW_REQUIRED):
                blocked_count += 1
                warnings.append(f"Operation '{op.operation_type}' on {op.target_columns} blocked: {op_res.error}")
            elif op_res.status == ExecutionStatus.FAILED:
                failed_count += 1
                # Abort subsequent operations to prevent cascade distortion
                warnings.append(f"Operation '{op.operation_type}' failed: {op_res.error}. Aborting subsequent repairs.")
                break

        # 6. Check for catastrophic failure
        if failed_count > 0:
            db.commit()
            lineage_service.record_event(
                dataset_id=dataset_id,
                event_type=LineageEventType.REPAIR_FAILED,
                agent_name="RepairExecutionService",
                operation="EXECUTE_REPAIR_PLAN",
                source_version_id=version_record.id,
                resulting_version_id=None,
                parameters={"failed_operations": failed_count},
                metadata={"plan_id": plan_record.id, "error": operation_results[-1].error},
                db_session=db,
            )
            return RepairPlanExecutionSummary(
                dataset_id=dataset_id,
                plan_id=plan_record.id,
                source_version="v0",
                resulting_version=None,
                source_version_id=version_record.id,
                status="FAILED",
                total_operations=len(active_ops),
                executed_operations=executed_count,
                blocked_operations=blocked_count,
                failed_operations=failed_count,
                skipped_operations=len(active_ops) - (executed_count + blocked_count + failed_count),
                rows_before=rows_before,
                rows_after=int(len(df)),
                columns_before=columns_before,
                columns_after=int(len(df.columns)),
                operation_results=operation_results,
                duration_ms=(time.monotonic() - start_time) * 1000.0,
                warnings=warnings,
                error=operation_results[-1].error,
            )

        # 7. Pre-commit Sanity Validation (Section 32)
        rows_after = int(len(df))
        columns_after = int(len(df.columns))

        if rows_after == 0:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Pre-commit sanity check failed: dataset has 0 rows remaining after repairs.",
            )

        # Check for duplicate column names
        if len(df.columns) != len(set(df.columns)):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Pre-commit sanity check failed: generated duplicate column names.",
            )

        # Check for accidental index column
        if "Unnamed: 0" in df.columns:
            df = df.drop(columns=["Unnamed: 0"])
            columns_after = int(len(df.columns))

        # 8. Commit New Immutable Version (v1, v2, ...)
        existing_versions = db.query(DatasetVersionModel).filter(DatasetVersionModel.dataset_id == dataset_id).all()
        existing_tags = {v.version_tag for v in existing_versions}
        next_idx = 1
        while f"v{next_idx}" in existing_tags:
            next_idx += 1
        target_version_tag = f"v{next_idx}"
        new_version = versioning_service.save_version(
            dataset_id=dataset_id,
            version_tag=target_version_tag,
            df=df,
            parent_version_id=version_record.id,
            is_final=False,
            metadata={
                "parent_version": "v0",
                "plan_id": plan_record.id,
                "executed_operations": executed_count,
                "blocked_operations": blocked_count,
                "reviewer_id": reviewer_id or "human_operator",
            },
        )

        # Persist version in DB
        db_version = DatasetVersionModel(
            id=new_version.version_id,
            dataset_id=dataset_id,
            version_tag=target_version_tag,
            parent_version_id=version_record.id,
            parquet_path=new_version.file_path,
            sha256_hash=new_version.sha256_hash,
            row_count=rows_after,
            column_count=columns_after,
            is_final=False,
            created_at=datetime.utcnow(),
            metadata_json=new_version.metadata,
        )
        db.add(db_version)

        # Update dataset status
        dataset.status = "REPAIRED" if blocked_count == 0 else "PARTIALLY_REPAIRED"
        db.commit()

        # 9. Record Lineage Event (REPAIR_EXECUTED)
        lineage_service.record_event(
            dataset_id=dataset_id,
            event_type=LineageEventType.REPAIR_EXECUTED,
            agent_name="RepairExecutionService",
            operation="EXECUTE_REPAIR_PLAN",
            source_version_id=version_record.id,
            resulting_version_id=new_version.version_id,
            parameters={
                "total_operations": len(active_ops),
                "executed_operations": executed_count,
                "blocked_operations": blocked_count,
            },
            metadata={
                "plan_id": plan_record.id,
                "resulting_version": target_version_tag,
                "rows_before": rows_before,
                "rows_after": rows_after,
                "columns_before": columns_before,
                "columns_after": columns_after,
            },
            db_session=db,
        )

        overall_status = "COMPLETED" if blocked_count == 0 else "PARTIALLY_COMPLETED"
        duration_ms = (time.monotonic() - start_time) * 1000.0

        logger.info(
            f"Repair execution completed for {dataset_id}: created {target_version_tag} "
            f"({executed_count} executed, {blocked_count} blocked, rows: {rows_before}->{rows_after}, "
            f"cols: {columns_before}->{columns_after})."
        )

        summary = RepairPlanExecutionSummary(
            dataset_id=dataset_id,
            plan_id=plan_record.id,
            source_version="v0",
            resulting_version=target_version_tag,
            source_version_id=version_record.id,
            resulting_version_id=new_version.version_id,
            status=overall_status,
            total_operations=len(active_ops),
            executed_operations=executed_count,
            blocked_operations=blocked_count,
            failed_operations=failed_count,
            skipped_operations=0,
            rows_before=rows_before,
            rows_after=rows_after,
            columns_before=columns_before,
            columns_after=columns_after,
            operation_results=operation_results,
            duration_ms=duration_ms,
            warnings=warnings,
            executed_at=datetime.utcnow(),
        )

        exec_telemetry = AgentExecutionModel(
            id=f"exec_{uuid.uuid4().hex[:12]}",
            workflow_id=f"wf_{dataset_id}",
            agent_name="RepairExecutionService",
            operation="EXECUTE_REPAIR_PLAN",
            status=ExecutionStatus.SUCCESS.value,
            start_time=datetime.utcnow(),
            end_time=datetime.utcnow(),
            duration_ms=round(duration_ms, 2),
            input_version_id=version_record.id,
            output_version_id=new_version.version_id,
            rows_affected=abs(rows_after - rows_before),
            parameters_json=summary.model_dump(mode="json"),
        )
        db.add(exec_telemetry)
        db.commit()

        return summary


repair_execution_service = RepairExecutionService()
