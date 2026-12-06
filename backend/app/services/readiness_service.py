"""MLReadinessService: Coordinator for Phase 6 ML/DL readiness assessment and Human Gate 2 finalization.
Loads validated candidate Parquet snapshots, dispatches MLReadinessAgent, persists reports,
handles Human Gate 2 governance (APPROVE, REJECT, REQUEST_CHANGES), and finalizes trusted
datasets as immutable vFinal snapshots.
Strictly non-mutating: guarantees byte-for-byte dataset immutability prior to explicit approval.
"""

import time
import uuid
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.agents.readiness_agent import MLReadinessAgent
from app.core.logging import get_logger
from app.models.db_models import (
    AgentExecutionModel,
    CriticReportModel,
    DatasetModel,
    DatasetProfileModel,
    DatasetVersionModel,
    HumanApprovalModel,
    ReadinessReportModel,
    ValidationResultModel,
)
from app.schemas.enums import ExecutionStatus, HumanGate2Status, LineageEventType
from app.schemas.human_gate import FinalDatasetResponse, Gate2ApprovalPayload, Gate2StatusResponse
from app.schemas.profiling import DatasetProfile
from app.schemas.readiness import ReadinessReport
from app.schemas.validation import CriticReport, ValidationReport
from app.services.lineage_service import lineage_service
from app.storage.versioning import versioning_service

logger = get_logger("syntera.services.readiness")


def is_critic_blocking(critic_rec: CriticReportModel | None) -> tuple[bool, str]:
    """Evaluates whether the latest Phase 5 Adversarial Critic report strictly blocks certification."""
    if critic_rec is None:
        return True, "Phase 5 Adversarial Safety Critic evaluation has not been completed."
    verdict = (critic_rec.verdict or "").upper()
    if verdict in ["FAIL", "REJECT"]:
        action = ""
        if critic_rec.details_json and isinstance(critic_rec.details_json, dict):
            action = critic_rec.details_json.get("recommended_action") or ""
        reason = (
            f"Adversarial Critic verdict is FAIL ('{action or 'Reject repair candidate'}'). "
            "A failed critic evaluation blocks dataset certification and trusted finalization."
        )
        return True, reason
    severity = (critic_rec.severity or "").upper()
    if severity in ["HIGH", "CRITICAL"] and verdict != "PASS":
        return True, f"Adversarial Critic reported {severity} severity findings blocking certification."
    return False, ""


def is_validation_blocking(val_rec: ValidationResultModel | None) -> tuple[bool, str]:
    """Evaluates whether the latest Phase 5 Differential Validation strictly blocks certification."""
    if val_rec is None:
        return True, "Phase 5 Empirical Differential Validation has not been completed."
    if not val_rec.passed:
        return True, "Phase 5 Differential Validation failed quality standards."
    if val_rec.details_json and isinstance(val_rec.details_json, dict):
        status_val = (val_rec.details_json.get("overall_status") or "").upper()
        if status_val in ["FAIL", "FAILED", "REJECTED"]:
            return True, "Phase 5 Differential Validation status is FAIL."
    return False, ""


def is_readiness_blocking(report_rec: ReadinessReportModel | None) -> tuple[bool, str]:
    """Evaluates whether the latest Phase 6 ML/DL Readiness Assessment strictly blocks certification."""
    if report_rec is None:
        return True, "Phase 6 ML/DL Readiness Assessment has not been completed."
    status_val = (report_rec.overall_status or "").upper()
    if status_val in ["NOT_READY", "FAILED", "REJECTED"]:
        return True, f"ML/DL Readiness status is {status_val} with blocking issues."
    if report_rec.blocking_count and report_rec.blocking_count > 0:
        return True, f"ML/DL Readiness report contains {report_rec.blocking_count} blocking issues."
    return False, ""


class MLReadinessService:
    """Service managing ML/DL readiness assessments, Human Gate 2, and immutable finalization."""

    def __init__(self) -> None:
        self.readiness_agent = MLReadinessAgent()

    def assess_readiness(
        self,
        dataset_id: str,
        db: Session,
        target_version_tag: str | None = None,
        target_column: str | None = None,
    ) -> ReadinessReport:
        """Loads validated candidate Parquet snapshot, evaluates ML/DL readiness, logs telemetry,
        and records lineage events.
        """
        logger.info(
            f"Initiating ML/DL readiness assessment for dataset '{dataset_id}' "
            f"(target_version={target_version_tag}, target_column={target_column})"
        )

        # 1. Verify Dataset exists
        dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset with ID '{dataset_id}' not found.",
            )

        # 2. Resolve Candidate Dataset Version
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

        candidate_version_rec: DatasetVersionModel | None = None
        if target_version_tag:
            candidate_version_rec = next((v for v in versions if v.version_tag == target_version_tag), None)
            if not candidate_version_rec:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Candidate version '{target_version_tag}' not found for dataset '{dataset_id}'.",
                )
        else:
            # Pick latest non-v0 version
            repaired_versions = [v for v in versions if v.version_tag != "v0" and not v.is_final]
            if not repaired_versions:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"ML/DL readiness assessment requires a repaired candidate dataset version from Phase 4/5 for dataset '{dataset_id}'.",
                )
            candidate_version_rec = repaired_versions[-1]

        # 3. Enforce Phase 5 Validation Prerequisite
        # Check if validation report exists for this dataset
        val_rec = (
            db.query(ValidationResultModel)
            .filter(ValidationResultModel.dataset_id == dataset_id)
            .order_by(ValidationResultModel.created_at.desc())
            .first()
        )
        if not val_rec:
            logger.warning(f"No validation record found for '{dataset_id}'. Enforcing Phase 5 prerequisite.")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Phase 6 readiness requires a completed Phase 5 empirical differential validation for dataset '{dataset_id}'.",
            )

        critic_rec = (
            db.query(CriticReportModel)
            .filter(CriticReportModel.dataset_id == dataset_id)
            .order_by(CriticReportModel.created_at.desc())
            .first()
        )

        profile_rec = (
            db.query(DatasetProfileModel)
            .filter(DatasetProfileModel.dataset_id == dataset_id)
            .order_by(DatasetProfileModel.created_at.desc())
            .first()
        )
        profile_obj = (
            DatasetProfile.model_validate(profile_rec.profile_json)
            if profile_rec and profile_rec.profile_json
            else None
        )

        val_report_obj = (
            ValidationReport.model_validate(val_rec.details_json)
            if val_rec and val_rec.details_json and "validation_id" in val_rec.details_json
            else None
        )

        critic_report_obj = (
            CriticReport.model_validate(critic_rec.details_json)
            if critic_rec and critic_rec.details_json and "verdict" in critic_rec.details_json
            else None
        )

        # 4. Load Parquet snapshot with zero-mutation verification
        parquet_path = candidate_version_rec.parquet_path
        sha_pre = versioning_service.calculate_sha256(versioning_service.get_version_dir(dataset_id) / f"{candidate_version_rec.version_tag}.parquet")
        df_candidate = versioning_service.load_version(parquet_path)

        # 5. Record READINESS_STARTED lineage
        lineage_service.record_event(
            dataset_id=dataset_id,
            event_type=LineageEventType.READINESS_STARTED,
            agent_name="MLReadinessAgent",
            operation="EVALUATE_READINESS",
            source_version_id=candidate_version_rec.version_tag,
            parameters={"target_column": target_column},
            metadata={"evaluated_version": candidate_version_rec.version_tag},
            db_session=db,
        )

        # 6. Execute MLReadinessAgent
        t0 = time.monotonic()
        report = self.readiness_agent.evaluate(
            df=df_candidate,
            dataset_id=dataset_id,
            evaluated_version=candidate_version_rec.version_tag,
            parent_version=candidate_version_rec.parent_version_id,
            profile=profile_obj,
            validation_report=val_report_obj,
            critic_report=critic_report_obj,
            target_column=target_column,
        )
        elapsed_ms = (time.monotonic() - t0) * 1000.0

        # Verify candidate file immutability post-evaluation
        sha_post = versioning_service.calculate_sha256(versioning_service.get_version_dir(dataset_id) / f"{candidate_version_rec.version_tag}.parquet")
        if sha_pre != sha_post:
            raise RuntimeError(
                f"IMMUTABILITY VIOLATION: Candidate version '{candidate_version_rec.version_tag}' was mutated during readiness check!"
            )

        # 7. Persist ReadinessReportModel
        readiness_db = ReadinessReportModel(
            id=report.report_id,
            dataset_id=dataset_id,
            version_id=candidate_version_rec.version_tag,
            overall_status=report.overall_status.value,
            readiness_score=report.readiness_score,
            blocking_count=len(report.blocking_issues),
            warning_count=len(report.warnings),
            report_json=report.model_dump(mode="json"),
            created_at=datetime.utcnow(),
        )
        db.add(readiness_db)

        # 8. Record Telemetry (AgentExecutionModel)
        exec_telemetry = AgentExecutionModel(
            id=f"exec_{uuid.uuid4().hex[:12]}",
            workflow_id=f"wf_{dataset_id}",
            agent_name="MLReadinessAgent",
            operation="EVALUATE_READINESS",
            status=ExecutionStatus.SUCCESS.value,
            start_time=datetime.utcnow(),
            end_time=datetime.utcnow(),
            duration_ms=round(elapsed_ms, 2),
            input_version_id=candidate_version_rec.version_tag,
            output_version_id=candidate_version_rec.version_tag,
            rows_affected=0,
            parameters_json={
                "target_column": target_column,
                "readiness_status": report.overall_status.value,
                "readiness_score": report.readiness_score,
                "blocking_issues_count": len(report.blocking_issues),
                "warnings_count": len(report.warnings),
            },
        )
        db.add(exec_telemetry)

        # 9. Record READINESS_COMPLETED lineage
        lineage_service.record_event(
            dataset_id=dataset_id,
            event_type=LineageEventType.READINESS_COMPLETED,
            agent_name="MLReadinessAgent",
            operation="EVALUATE_READINESS",
            resulting_version_id=candidate_version_rec.version_tag,
            metadata={
                "report_id": report.report_id,
                "overall_status": report.overall_status.value,
                "readiness_score": report.readiness_score,
                "blocking_count": len(report.blocking_issues),
                "warning_count": len(report.warnings),
            },
            db_session=db,
        )

        # Update dataset status: preserve CRITIC_FAILED or VALIDATION_FAILED if blocking
        crit_blocked, _ = is_critic_blocking(critic_rec)
        val_blocked, _ = is_validation_blocking(val_rec)
        if crit_blocked:
            dataset.status = "CRITIC_FAILED"
        elif val_blocked:
            dataset.status = "VALIDATION_FAILED"
        else:
            dataset.status = "READINESS_ASSESSED"
        db.commit()

        return report

    def get_latest_readiness_report(self, dataset_id: str, db: Session) -> ReadinessReport:
        """Retrieves the latest persisted ML/DL readiness report for a dataset."""
        report_rec = (
            db.query(ReadinessReportModel)
            .filter(ReadinessReportModel.dataset_id == dataset_id)
            .order_by(ReadinessReportModel.created_at.desc())
            .first()
        )
        if not report_rec:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No readiness report found for dataset '{dataset_id}'. Run POST /api/v1/datasets/{dataset_id}/readiness first.",
            )
        data = dict(report_rec.report_json) if isinstance(report_rec.report_json, dict) else {}
        if "report_id" not in data:
            data["report_id"] = report_rec.id
        if "dataset_id" not in data:
            data["dataset_id"] = report_rec.dataset_id
        if "evaluated_version" not in data:
            data["evaluated_version"] = report_rec.version_id
        if "overall_status" not in data:
            data["overall_status"] = report_rec.overall_status
        if "readiness_score" not in data:
            data["readiness_score"] = report_rec.readiness_score
        return ReadinessReport.model_validate(data)

    def submit_gate_2_decision(
        self,
        dataset_id: str,
        payload: Gate2ApprovalPayload,
        db: Session,
    ) -> Gate2StatusResponse:
        """Applies Human Gate 2 governance.
        If APPROVED: Finalizes trusted dataset snapshot vFinal, records SHA-256 and lineage.
        If REJECTED or REQUEST_CHANGES: Preserves candidate snapshot without modification, records audit rationale.
        """
        logger.info(f"Processing Human Gate 2 decision for dataset '{dataset_id}': {payload.decision}")

        # 1. Verify Dataset
        dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset with ID '{dataset_id}' not found.",
            )

        # 2. Verify Readiness Report Prerequisite
        report_rec = (
            db.query(ReadinessReportModel)
            .filter(ReadinessReportModel.dataset_id == dataset_id)
            .order_by(ReadinessReportModel.created_at.desc())
            .first()
        )
        if not report_rec:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Human Gate 2 review requires a completed ML/DL Readiness Assessment for dataset '{dataset_id}'.",
            )

        # 3. Enforce Reason for REJECTED and REQUEST_CHANGES
        if payload.decision in [HumanGate2Status.REJECTED, HumanGate2Status.REQUEST_CHANGES]:
            reason = payload.reason or payload.comments
            if not reason or not reason.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"A justification reason is strictly required when selecting {payload.decision} at Human Gate 2.",
                )

        candidate_version_tag = report_rec.version_id
        candidate_rec = (
            db.query(DatasetVersionModel)
            .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.version_tag == candidate_version_tag)
            .first()
        )
        if not candidate_rec:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Evaluated dataset version '{candidate_version_tag}' not found in storage registry.",
            )

        # 4. Handle Decision
        final_version_rec: DatasetVersionModel | None = None
        is_finalized = False

        # Check Phase 5 empirical validation and critic prerequisites & governance rules
        val_rec = (
            db.query(ValidationResultModel)
            .filter(ValidationResultModel.dataset_id == dataset_id)
            .order_by(ValidationResultModel.created_at.desc())
            .first()
        )
        critic_rec = (
            db.query(CriticReportModel)
            .filter(CriticReportModel.dataset_id == dataset_id)
            .order_by(CriticReportModel.created_at.desc())
            .first()
        )
        val_blocked, val_reason = is_validation_blocking(val_rec)
        crit_blocked, crit_reason = is_critic_blocking(critic_rec)
        ready_blocked, ready_reason = is_readiness_blocking(report_rec)

        if payload.decision == HumanGate2Status.APPROVED:
            if val_blocked:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Human Gate 2 APPROVE rejected: {val_reason}",
                )
            if crit_blocked:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Human Gate 2 APPROVE rejected: {crit_reason}",
                )
            if ready_blocked:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Human Gate 2 APPROVE rejected: {ready_reason}",
                )

            # Check if already finalized to avoid duplicate finalization
            existing_final = (
                db.query(DatasetVersionModel)
                .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.is_final.is_(True))
                .first()
            )
            if existing_final:
                final_version_rec = existing_final
                is_finalized = True
                logger.info(f"Dataset '{dataset_id}' is already finalized as '{existing_final.version_tag}'.")
            else:
                # Load candidate DataFrame and save as immutable vFinal
                df_candidate = versioning_service.load_version(candidate_rec.parquet_path)

                version_obj = versioning_service.save_version(
                    dataset_id=dataset_id,
                    version_tag="vFinal",
                    df=df_candidate,
                    parent_version_id=candidate_rec.id,
                    is_final=True,
                    metadata={
                        "approved_by": payload.reviewer_id or "human_operator",
                        "readiness_score": report_rec.readiness_score,
                        "readiness_status": report_rec.overall_status,
                        "acknowledged_risks": payload.acknowledged_risks,
                    },
                )

                final_version_rec = DatasetVersionModel(
                    id=version_obj.version_id,
                    dataset_id=dataset_id,
                    version_tag="vFinal",
                    parent_version_id=candidate_rec.id,
                    parquet_path=version_obj.file_path,
                    sha256_hash=version_obj.sha256_hash,
                    row_count=version_obj.row_count,
                    column_count=version_obj.column_count,
                    is_final=True,
                    created_at=datetime.utcnow(),
                    metadata_json=version_obj.metadata,
                )
                db.add(final_version_rec)
                dataset.status = "FINALIZED"
                is_finalized = True

                # Record lineage events
                lineage_service.record_event(
                    dataset_id=dataset_id,
                    event_type=LineageEventType.GATE_2_APPROVED,
                    agent_name="HumanGate2",
                    operation="GATE_2_APPROVAL",
                    source_version_id=candidate_version_tag,
                    resulting_version_id="vFinal",
                    metadata={
                        "reviewer_id": payload.reviewer_id or "human_operator",
                        "acknowledged_risks": payload.acknowledged_risks,
                    },
                    db_session=db,
                )
                lineage_service.record_event(
                    dataset_id=dataset_id,
                    event_type=LineageEventType.DATASET_FINALIZED,
                    agent_name="HumanGate2",
                    operation="DATASET_FINALIZATION",
                    source_version_id=candidate_version_tag,
                    resulting_version_id="vFinal",
                    metadata={
                        "final_version_id": version_obj.version_id,
                        "sha256_hash": version_obj.sha256_hash,
                        "rows": version_obj.row_count,
                        "columns": version_obj.column_count,
                    },
                    db_session=db,
                )

        elif payload.decision == HumanGate2Status.REJECTED:
            dataset.status = "REJECTED"
            is_finalized = False
            lineage_service.record_event(
                dataset_id=dataset_id,
                event_type=LineageEventType.GATE_2_REJECTED,
                agent_name="HumanGate2",
                operation="GATE_2_REJECTION",
                source_version_id=candidate_version_tag,
                metadata={
                    "reviewer_id": payload.reviewer_id or "human_operator",
                    "reason": payload.reason or payload.comments,
                },
                db_session=db,
            )

        elif payload.decision == HumanGate2Status.REQUEST_CHANGES:
            dataset.status = "AWAITING_GATE_2"
            is_finalized = False
            lineage_service.record_event(
                dataset_id=dataset_id,
                event_type=LineageEventType.GATE_2_CHANGES_REQUESTED,
                agent_name="HumanGate2",
                operation="GATE_2_REQUEST_CHANGES",
                source_version_id=candidate_version_tag,
                metadata={
                    "reviewer_id": payload.reviewer_id or "human_operator",
                    "reason": payload.reason or payload.comments,
                },
                db_session=db,
            )

        # 5. Record HumanApprovalModel audit record
        approval_rec = HumanApprovalModel(
            id=f"gate2_{uuid.uuid4().hex[:12]}",
            workflow_id=f"wf_{dataset_id}",
            dataset_id=dataset_id,
            gate_number=2,
            decision=payload.decision.value,
            reviewer_id=payload.reviewer_id or "human_operator",
            comments=payload.reason or payload.comments,
            payload_json=payload.model_dump(mode="json"),
            decided_at=datetime.utcnow(),
        )
        db.add(approval_rec)
        db.commit()

        return Gate2StatusResponse(
            dataset_id=dataset_id,
            version=candidate_version_tag,
            gate_status=payload.decision,
            decision=payload.decision.value,
            reviewer_id=payload.reviewer_id or "human_operator",
            reason=payload.reason or payload.comments,
            comments=payload.comments,
            readiness_status=report_rec.overall_status,
            readiness_score=report_rec.readiness_score,
            is_finalized=is_finalized,
            final_version_id=final_version_rec.id if final_version_rec else None,
            final_version_sha256=final_version_rec.sha256_hash if final_version_rec else None,
            final_parquet_path=final_version_rec.parquet_path if final_version_rec else None,
            decided_at=approval_rec.decided_at,
            can_approve=not (val_blocked or crit_blocked or ready_blocked),
            blocking_reasons=[r for b, r in [(val_blocked, val_reason), (crit_blocked, crit_reason), (ready_blocked, ready_reason)] if b],
            critic_verdict=critic_rec.verdict if critic_rec else None,
            critic_severity=critic_rec.severity if critic_rec else None,
            validation_status=(
                str(val_rec.details_json.get("overall_status")).upper()
                if (val_rec and isinstance(val_rec.details_json, dict) and "overall_status" in val_rec.details_json)
                else ("PASS" if (val_rec and val_rec.passed) else ("FAIL" if val_rec else None))
            ),
        )

    def get_gate_2_status(self, dataset_id: str, db: Session) -> Gate2StatusResponse:
        """Retrieves current Gate 2 audit status and finalization outcome."""
        dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset with ID '{dataset_id}' not found.",
            )

        approval_rec = (
            db.query(HumanApprovalModel)
            .filter(HumanApprovalModel.dataset_id == dataset_id, HumanApprovalModel.gate_number == 2)
            .order_by(HumanApprovalModel.decided_at.desc())
            .first()
        )

        final_version_rec = (
            db.query(DatasetVersionModel)
            .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.is_final.is_(True))
            .first()
        )

        report_rec = (
            db.query(ReadinessReportModel)
            .filter(ReadinessReportModel.dataset_id == dataset_id)
            .order_by(ReadinessReportModel.created_at.desc())
            .first()
        )

        val_rec = (
            db.query(ValidationResultModel)
            .filter(ValidationResultModel.dataset_id == dataset_id)
            .order_by(ValidationResultModel.created_at.desc())
            .first()
        )

        critic_rec = (
            db.query(CriticReportModel)
            .filter(CriticReportModel.dataset_id == dataset_id)
            .order_by(CriticReportModel.created_at.desc())
            .first()
        )

        val_blocked, val_reason = is_validation_blocking(val_rec)
        crit_blocked, crit_reason = is_critic_blocking(critic_rec)
        ready_blocked, ready_reason = is_readiness_blocking(report_rec)

        blocking_reasons: list[str] = []
        if val_blocked:
            blocking_reasons.append(val_reason)
        if crit_blocked:
            blocking_reasons.append(crit_reason)
        if ready_blocked:
            blocking_reasons.append(ready_reason)

        can_approve = len(blocking_reasons) == 0

        # If critic or validation is blocking, candidate is NOT finalized and cannot be certified
        is_finalized = (final_version_rec is not None) and can_approve

        val_status: str | None = None
        if val_rec:
            if isinstance(val_rec.details_json, dict) and "overall_status" in val_rec.details_json:
                val_status = str(val_rec.details_json["overall_status"]).upper()
            elif val_rec.passed is not None:
                val_status = "PASS" if val_rec.passed else "FAIL"

        current_version = "v1"
        if final_version_rec and is_finalized:
            current_version = final_version_rec.version_tag
        elif report_rec and report_rec.version_id:
            current_version = report_rec.version_id
        elif val_rec:
            if val_rec.details_json and isinstance(val_rec.details_json, dict) and val_rec.details_json.get("repaired_version"):
                current_version = val_rec.details_json["repaired_version"]
            elif val_rec.validated_version_id:
                ver_obj = db.query(DatasetVersionModel).filter(DatasetVersionModel.id == val_rec.validated_version_id).first()
                current_version = ver_obj.version_tag if ver_obj else val_rec.validated_version_id
        elif critic_rec:
            if critic_rec.repaired_version_id:
                ver_obj = db.query(DatasetVersionModel).filter(DatasetVersionModel.id == critic_rec.repaired_version_id).first()
                current_version = ver_obj.version_tag if ver_obj else critic_rec.repaired_version_id

        if not approval_rec:
            return Gate2StatusResponse(
                dataset_id=dataset_id,
                version=current_version,
                gate_status=HumanGate2Status.PENDING,
                readiness_status=report_rec.overall_status if report_rec else None,
                readiness_score=report_rec.readiness_score if report_rec else None,
                is_finalized=is_finalized,
                final_version_id=final_version_rec.id if (final_version_rec and is_finalized) else None,
                final_version_sha256=final_version_rec.sha256_hash if (final_version_rec and is_finalized) else None,
                final_parquet_path=final_version_rec.parquet_path if (final_version_rec and is_finalized) else None,
                can_approve=can_approve,
                blocking_reasons=blocking_reasons,
                critic_verdict=critic_rec.verdict if critic_rec else None,
                critic_severity=critic_rec.severity if critic_rec else None,
                validation_status=val_status,
            )

        gate_status = (
            HumanGate2Status(approval_rec.decision)
            if (can_approve or approval_rec.decision != HumanGate2Status.APPROVED.value)
            else HumanGate2Status.PENDING
        )

        return Gate2StatusResponse(
            dataset_id=dataset_id,
            version=current_version,
            gate_status=gate_status,
            decision=approval_rec.decision if (can_approve or approval_rec.decision != HumanGate2Status.APPROVED.value) else None,
            reviewer_id=approval_rec.reviewer_id,
            reason=approval_rec.comments,
            comments=approval_rec.comments,
            readiness_status=report_rec.overall_status if report_rec else None,
            readiness_score=report_rec.readiness_score if report_rec else None,
            is_finalized=is_finalized,
            final_version_id=final_version_rec.id if (final_version_rec and is_finalized) else None,
            final_version_sha256=final_version_rec.sha256_hash if (final_version_rec and is_finalized) else None,
            final_parquet_path=final_version_rec.parquet_path if (final_version_rec and is_finalized) else None,
            decided_at=approval_rec.decided_at,
            can_approve=can_approve,
            blocking_reasons=blocking_reasons,
            critic_verdict=critic_rec.verdict if critic_rec else None,
            critic_severity=critic_rec.severity if critic_rec else None,
            validation_status=val_status,
        )

    def get_final_dataset(self, dataset_id: str, db: Session) -> FinalDatasetResponse:
        """Retrieves finalized trusted dataset metadata."""
        final_v = (
            db.query(DatasetVersionModel)
            .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.is_final.is_(True))
            .first()
        )
        if not final_v:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset '{dataset_id}' has not been finalized yet. Complete Human Gate 2 approval first.",
            )

        critic_rec = (
            db.query(CriticReportModel)
            .filter(CriticReportModel.dataset_id == dataset_id)
            .order_by(CriticReportModel.created_at.desc())
            .first()
        )
        crit_blocked, crit_reason = is_critic_blocking(critic_rec)
        if crit_blocked:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dataset '{dataset_id}' cannot be served as final: {crit_reason}",
            )

        report_rec = (
            db.query(ReadinessReportModel)
            .filter(ReadinessReportModel.dataset_id == dataset_id)
            .order_by(ReadinessReportModel.created_at.desc())
            .first()
        )

        approval_rec = (
            db.query(HumanApprovalModel)
            .filter(HumanApprovalModel.dataset_id == dataset_id, HumanApprovalModel.gate_number == 2)
            .order_by(HumanApprovalModel.decided_at.desc())
            .first()
        )

        return FinalDatasetResponse(
            dataset_id=dataset_id,
            version_id=final_v.id,
            version_tag=final_v.version_tag,
            parent_version_id=final_v.parent_version_id or "candidate",
            sha256_hash=final_v.sha256_hash,
            row_count=final_v.row_count,
            column_count=final_v.column_count,
            parquet_path=final_v.parquet_path,
            is_final=True,
            finalized_at=final_v.created_at,
            readiness_score=report_rec.readiness_score if report_rec else None,
            readiness_status=report_rec.overall_status if report_rec else None,
            approved_by=approval_rec.reviewer_id if approval_rec else "human_operator",
        )


readiness_service = MLReadinessService()
