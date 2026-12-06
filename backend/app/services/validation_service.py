"""ValidationService: Coordinator for Phase 5 empirical validation and adversarial critique.
Resolves parent-child version lineage, loads immutable Parquet snapshots, dispatches
ValidationAgent and AdversarialCriticAgent, persists reports, logs telemetry, and records lineage.
Strictly non-mutating: guarantees byte-for-byte dataset immutability.
"""

import time
import uuid
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.agents.critic_agent import AdversarialCriticAgent
from app.agents.validation_agent import ValidationAgent
from app.core.config import settings
from app.core.logging import get_logger
from app.models.db_models import (
    AgentExecutionModel,
    CriticReportModel,
    DatasetModel,
    DatasetVersionModel,
    ValidationResultModel,
)
from app.schemas.enums import CriticVerdict, ExecutionStatus, LineageEventType, ValidationStatus
from app.schemas.repair import RepairPlanExecutionSummary
from app.schemas.validation import CriticReport, ValidationReport
from app.services.lineage_service import lineage_service
from app.storage.versioning import versioning_service

logger = get_logger("syntera.services.validation")


class ValidationService:
    """Service orchestrating empirical validation and adversarial critique."""

    def __init__(self) -> None:
        self.validation_agent = ValidationAgent()
        self.critic_agent = AdversarialCriticAgent()

    def validate_and_critique(
        self,
        dataset_id: str,
        db: Session,
        target_version_tag: str | None = None,
        iteration: int = 1,
    ) -> tuple[ValidationReport, CriticReport]:
        """Loads parent and candidate version snapshots, runs empirical validation and adversarial critique,
        persists reports, logs telemetry, and appends lineage records.
        """
        logger.info(f"Initiating validation & critique workflow for dataset '{dataset_id}' (target={target_version_tag}, iteration={iteration})")

        # 1. Verify Dataset exists
        dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset with ID '{dataset_id}' not found.",
            )

        # 2. Resolve Repaired (Candidate) Version Snapshot
        versions = (
            db.query(DatasetVersionModel)
            .filter(DatasetVersionModel.dataset_id == dataset_id)
            .order_by(DatasetVersionModel.created_at.asc())
            .all()
        )
        if not versions:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No dataset versions found for dataset '{dataset_id}'.",
            )

        # Find target repaired version
        repaired_version_rec: DatasetVersionModel | None = None
        if target_version_tag:
            repaired_version_rec = next((v for v in versions if v.version_tag == target_version_tag), None)
            if not repaired_version_rec:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Candidate version '{target_version_tag}' not found for dataset '{dataset_id}'.",
                )
            if repaired_version_rec.version_tag == "v0" and not repaired_version_rec.parent_version_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Validation requires at least one repaired version (e.g. v1) to compare against source version for dataset '{dataset_id}'.",
                )
        else:
            # Pick latest non-v0 version
            repaired_versions = [v for v in versions if v.version_tag != "v0"]
            if not repaired_versions:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Validation requires at least one repaired version (e.g. v1) to compare against source version for dataset '{dataset_id}'.",
                )
            repaired_version_rec = repaired_versions[-1]

        # 3. Resolve Parent (Source) Version Snapshot via Lineage Pointer
        source_version_rec: DatasetVersionModel | None = None
        if repaired_version_rec.parent_version_id:
            source_version_rec = next((v for v in versions if v.id == repaired_version_rec.parent_version_id), None)

        if not source_version_rec:
            # Fall back to v0 or first version
            source_version_rec = next((v for v in versions if v.version_tag == "v0"), versions[0])

        source_version_tag = source_version_rec.version_tag
        repaired_version_tag = repaired_version_rec.version_tag

        # 4. Load DataFrames from Immutable Parquet Snapshots
        try:
            df_before = versioning_service.load_version(source_version_rec.parquet_path)
            df_after = versioning_service.load_version(repaired_version_rec.parquet_path)
        except Exception as e:
            logger.error(f"Failed to load dataset Parquet snapshots: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to load Parquet version snapshots: {e}",
            ) from e

        # 5. Extract latest RepairPlanExecutionSummary if available
        execution_summary: RepairPlanExecutionSummary | None = None
        latest_repair_exec = (
            db.query(AgentExecutionModel)
            .filter(
                AgentExecutionModel.agent_name == "RepairExecutionService",
                AgentExecutionModel.status == ExecutionStatus.SUCCESS.value,
            )
            .order_by(AgentExecutionModel.start_time.desc())
            .first()
        )
        if latest_repair_exec and latest_repair_exec.parameters_json:
            try:
                execution_summary = RepairPlanExecutionSummary.model_validate(latest_repair_exec.parameters_json)
            except Exception:
                execution_summary = None

        workflow_id = f"wf_{dataset_id}"

        # =====================================================================
        # 6. Execute ValidationAgent
        # =====================================================================
        val_start_time = datetime.utcnow()
        t0_val = time.time()
        val_exec_id = f"exec_val_{uuid.uuid4().hex[:8]}"

        lineage_service.record_event(
            dataset_id=dataset_id,
            event_type=LineageEventType.VALIDATION_STARTED,
            agent_name=self.validation_agent.name,
            operation=self.validation_agent.default_operation,
            source_version_id=source_version_rec.id,
            resulting_version_id=repaired_version_rec.id,
            execution_id=val_exec_id,
            parameters={"source_version": source_version_tag, "repaired_version": repaired_version_tag},
            metadata={},
            db_session=db,
        )

        try:
            val_report = self.validation_agent.validate(
                df_before=df_before,
                df_after=df_after,
                dataset_id=dataset_id,
                source_version=source_version_tag,
                repaired_version=repaired_version_tag,
                execution_summary=execution_summary,
            )
            val_duration_ms = round((time.time() - t0_val) * 1000.0, 2)
            val_end_time = datetime.utcnow()

            # Record Lineage event: VALIDATION_COMPLETED
            lineage_service.record_event(
                dataset_id=dataset_id,
                event_type=LineageEventType.VALIDATION_COMPLETED,
                agent_name=self.validation_agent.name,
                operation=self.validation_agent.default_operation,
                source_version_id=source_version_rec.id,
                resulting_version_id=repaired_version_rec.id,
                execution_id=val_exec_id,
                parameters={
                    "validation_id": val_report.validation_id,
                    "overall_status": val_report.overall_status.value,
                    "pre_repair_score": val_report.pre_repair_score,
                    "post_repair_score": val_report.post_repair_score,
                    "score_delta": val_report.score_delta,
                },
                metadata={"validation_report_id": val_report.validation_id},
                db_session=db,
            )

            # Record Telemetry for ValidationAgent
            db_val_telemetry = AgentExecutionModel(
                id=val_exec_id,
                workflow_id=workflow_id,
                agent_name=self.validation_agent.name,
                operation=self.validation_agent.default_operation,
                status=ExecutionStatus.SUCCESS.value,
                start_time=val_start_time,
                end_time=val_end_time,
                duration_ms=val_duration_ms,
                input_version_id=source_version_rec.id,
                output_version_id=repaired_version_rec.id,
                rows_affected=val_report.shape_comparison.row_delta,
                parameters_json=val_report.model_dump(mode="json"),
                error_message=None,
            )
            db.add(db_val_telemetry)

            # Persist ValidationResultModel
            db_val_result = ValidationResultModel(
                id=val_report.validation_id,
                dataset_id=dataset_id,
                input_version_id=source_version_rec.id,
                validated_version_id=repaired_version_rec.id,
                pre_repair_score=val_report.pre_repair_score,
                post_repair_score=val_report.post_repair_score,
                score_delta=val_report.score_delta,
                passed=val_report.overall_status != ValidationStatus.FAIL,
                details_json=val_report.model_dump(mode="json"),
                created_at=datetime.utcnow(),
            )
            db.add(db_val_result)
            db.commit()

        except Exception as e:
            logger.error(f"ValidationAgent execution failed: {e}")
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"ValidationAgent failed: {e}",
            ) from e

        # =====================================================================
        # 7. Execute AdversarialCriticAgent
        # =====================================================================
        crit_start_time = datetime.utcnow()
        t0_crit = time.time()
        crit_exec_id = f"exec_crit_{uuid.uuid4().hex[:8]}"

        lineage_service.record_event(
            dataset_id=dataset_id,
            event_type=LineageEventType.CRITIC_STARTED,
            agent_name=self.critic_agent.name,
            operation=self.critic_agent.default_operation,
            source_version_id=source_version_rec.id,
            resulting_version_id=repaired_version_rec.id,
            execution_id=crit_exec_id,
            parameters={"iteration": iteration, "validation_id": val_report.validation_id},
            metadata={},
            db_session=db,
        )

        try:
            max_iter = getattr(settings, "MAX_REPAIR_ITERATIONS", 3)
            critic_report = self.critic_agent.critique(
                validation_report=val_report,
                df_before=df_before,
                df_after=df_after,
                execution_summary=execution_summary,
                iteration=iteration,
                max_iterations=max_iter,
            )
            crit_duration_ms = round((time.time() - t0_crit) * 1000.0, 2)
            crit_end_time = datetime.utcnow()

            # Record appropriate Lineage event based on verdict
            if critic_report.verdict in (CriticVerdict.PASS, CriticVerdict.WARNING):
                crit_event_type = LineageEventType.CRITIC_COMPLETED
            elif iteration >= max_iter:
                crit_event_type = LineageEventType.CRITIC_ESCALATED
            else:
                crit_event_type = LineageEventType.CRITIC_FAILED

            lineage_service.record_event(
                dataset_id=dataset_id,
                event_type=crit_event_type,
                agent_name=self.critic_agent.name,
                operation=self.critic_agent.default_operation,
                source_version_id=source_version_rec.id,
                resulting_version_id=repaired_version_rec.id,
                execution_id=crit_exec_id,
                parameters={
                    "critic_id": critic_report.critic_id,
                    "verdict": critic_report.verdict.value,
                    "severity": critic_report.severity.value,
                    "risk_score": critic_report.risk_score,
                    "findings_count": len(critic_report.findings),
                    "iteration": iteration,
                },
                metadata={"critic_report_id": critic_report.critic_id},
                db_session=db,
            )

            # Record Telemetry for AdversarialCriticAgent
            db_crit_telemetry = AgentExecutionModel(
                id=crit_exec_id,
                workflow_id=workflow_id,
                agent_name=self.critic_agent.name,
                operation=self.critic_agent.default_operation,
                status=ExecutionStatus.SUCCESS.value,
                start_time=crit_start_time,
                end_time=crit_end_time,
                duration_ms=crit_duration_ms,
                input_version_id=source_version_rec.id,
                output_version_id=repaired_version_rec.id,
                rows_affected=0,
                parameters_json=critic_report.model_dump(mode="json"),
                error_message=None if critic_report.verdict != CriticVerdict.FAIL else critic_report.recommended_action,
            )
            db.add(db_crit_telemetry)

            # Persist CriticReportModel
            db_crit_report = CriticReportModel(
                id=critic_report.critic_id,
                dataset_id=dataset_id,
                validation_id=val_report.validation_id,
                source_version_id=source_version_rec.id,
                repaired_version_id=repaired_version_rec.id,
                verdict=critic_report.verdict.value,
                severity=critic_report.severity.value,
                risk_score=critic_report.risk_score,
                iteration=iteration,
                findings_json=[f.model_dump(mode="json") for f in critic_report.findings],
                details_json=critic_report.model_dump(mode="json"),
                created_at=datetime.utcnow(),
            )
            db.add(db_crit_report)

            # Update dataset status based on critic & validation outcomes
            if critic_report.verdict == CriticVerdict.FAIL:
                dataset.status = "CRITIC_FAILED"
            elif val_report.overall_status == ValidationStatus.FAIL:
                dataset.status = "VALIDATION_FAILED"
            else:
                dataset.status = "VALIDATED"

            db.commit()

        except Exception as e:
            logger.error(f"AdversarialCriticAgent execution failed: {e}")
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"AdversarialCriticAgent failed: {e}",
            ) from e

        return val_report, critic_report

    def get_latest_validation_report(
        self,
        dataset_id: str,
        db: Session,
        target_version_tag: str | None = None,
    ) -> ValidationReport | None:
        """Retrieves the most recent ValidationReport for a dataset, optionally matching target_version_tag."""
        query = db.query(ValidationResultModel).filter(ValidationResultModel.dataset_id == dataset_id)

        rec: ValidationResultModel | None = None
        if target_version_tag:
            ver_obj = (
                db.query(DatasetVersionModel)
                .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.version_tag == target_version_tag)
                .first()
            )
            ver_ids = [target_version_tag]
            if ver_obj:
                ver_ids.append(ver_obj.id)
            rec = (
                query.filter(
                    (ValidationResultModel.validated_version_id.in_(ver_ids))
                    | (ValidationResultModel.details_json["repaired_version"].as_string() == target_version_tag)
                )
                .order_by(ValidationResultModel.created_at.desc())
                .first()
            )

        if not rec:
            rec = query.order_by(ValidationResultModel.created_at.desc()).first()

        if not rec:
            return None
        data = dict(rec.details_json) if isinstance(rec.details_json, dict) else {}
        if "validation_id" not in data:
            data["validation_id"] = rec.id
        if "dataset_id" not in data:
            data["dataset_id"] = rec.dataset_id
        if "source_version" not in data:
            data["source_version"] = rec.input_version_id or "v0"
        if "repaired_version" not in data or not data["repaired_version"]:
            ver_rec = db.query(DatasetVersionModel).filter(DatasetVersionModel.id == rec.validated_version_id).first()
            data["repaired_version"] = ver_rec.version_tag if ver_rec else (rec.validated_version_id or "v1")
        if "overall_status" not in data:
            data["overall_status"] = "PASS" if rec.passed else "FAIL"
        if "pre_repair_score" not in data:
            data["pre_repair_score"] = rec.pre_repair_score
        if "post_repair_score" not in data:
            data["post_repair_score"] = rec.post_repair_score
        if "score_delta" not in data:
            data["score_delta"] = rec.score_delta
        if "shape_comparison" not in data:
            data["shape_comparison"] = {
                "rows_before": 0,
                "rows_after": 0,
                "row_delta": 0,
                "row_loss_percentage": 0.0,
                "row_retention_ratio": 1.0,
                "columns_before": 0,
                "columns_after": 0,
                "column_delta": 0,
                "column_growth_percentage": 0.0,
                "memory_before_mb": 0.0,
                "memory_after_mb": 0.0,
                "memory_delta_mb": 0.0,
                "has_accidental_index": False,
                "has_duplicate_columns": False,
            }
        try:
            return ValidationReport.model_validate(data)
        except Exception as e:
            logger.warning(f"Failed to validate ValidationReport details_json: {e}")
            return None

    def get_latest_critic_report(self, dataset_id: str, db: Session) -> CriticReport | None:
        """Retrieves the most recent CriticReport for a dataset."""
        rec = (
            db.query(CriticReportModel)
            .filter(CriticReportModel.dataset_id == dataset_id)
            .order_by(CriticReportModel.created_at.desc())
            .first()
        )
        if not rec:
            return None
        data = dict(rec.details_json) if isinstance(rec.details_json, dict) else {}
        if "critic_id" not in data:
            data["critic_id"] = rec.id
        if "dataset_id" not in data:
            data["dataset_id"] = rec.dataset_id
        if "source_version" not in data:
            data["source_version"] = rec.source_version_id or "v0"
        if "repaired_version" not in data:
            data["repaired_version"] = rec.repaired_version_id or "v1"
        if "verdict" not in data:
            data["verdict"] = rec.verdict
        if "severity" not in data:
            data["severity"] = rec.severity
        if "risk_score" not in data:
            data["risk_score"] = rec.risk_score
        if "iteration" not in data:
            data["iteration"] = rec.iteration
        if "recommended_action" not in data:
            data["recommended_action"] = "Reject repair candidate" if rec.verdict == "FAIL" else "Proceed with candidate"
        if "findings" not in data and rec.findings_json:
            data["findings"] = rec.findings_json
        try:
            return CriticReport.model_validate(data)
        except Exception as e:
            logger.warning(f"Failed to validate CriticReport details_json: {e}")
            return None


validation_service = ValidationService()
