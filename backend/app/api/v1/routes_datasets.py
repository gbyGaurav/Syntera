import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.agents.profiler_agent import DataProfilingAgent
from app.agents.quality_assessor_agent import QualityAssessmentAgent
from app.agents.repair_planner_agent import RepairPlannerAgent
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.db_models import (
    AgentExecutionModel,
    DatasetModel,
    DatasetProfileModel,
    DatasetVersionModel,
    HumanApprovalModel,
    LineageEventModel,
    QualityReportModel,
    RepairPlanModel,
)
from app.schemas.audit import AuditReport
from app.schemas.enums import HumanGate1Status, LineageEventType, RiskLevel
from app.schemas.human_gate import (
    FinalDatasetResponse,
    Gate1ApprovalPayload,
    Gate2ApprovalPayload,
    Gate2StatusResponse,
)
from app.schemas.ingestion import DatasetSummaryResponse, DatasetUploadResponse
from app.schemas.ml_evaluation import (
    ComparativeEvaluationResult,
    EvaluationConfig,
    MLEvaluationResponse,
)
from app.schemas.profiling import DatasetProfile
from app.schemas.quality import QualityReport
from app.schemas.readiness import ReadinessReport
from app.schemas.repair import RepairOperation, RepairPlan, RepairPlanExecutionSummary
from app.schemas.state import WorkflowState
from app.schemas.validation import CriticReport, ValidationReport
from app.services.audit_service import audit_report_generator
from app.services.ingestion_service import ingestion_service
from app.services.lineage_service import lineage_service
from app.services.ml_evaluation_service import ml_evaluation_service
from app.services.pdf_report_service import pdf_report_generator
from app.services.readiness_service import readiness_service
from app.services.repair_execution_service import repair_execution_service
from app.services.validation_service import validation_service
from app.storage.versioning import versioning_service

logger = get_logger("syntera.api.datasets")

router = APIRouter(prefix="/datasets", tags=["Datasets"])


@router.post("/upload", response_model=DatasetUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Any:
    """Accepts a raw CSV or Parquet file, creates immutable v0, runs deterministic profiling
    and quality assessment, and persists the results.
    """
    logger.info(f"Incoming dataset upload request: {file.filename}")

    # 1. Ingestion: validate, save raw file, create immutable v0, save DB records
    dataset_db, version_db, upload_response = await ingestion_service.ingest_dataset(file, db)

    # 2. Initialize workflow state for Phase 2
    state = WorkflowState(
        workflow_id=f"wf_{dataset_db.id}",
        dataset_id=dataset_db.id,
        original_file_path=dataset_db.storage_path,
        current_version="v0",
        current_version_id=version_db.id,
    )

    # 3. Deterministic Profiling
    # 3. Deterministic Data Profiling
    profiler = DataProfilingAgent()
    state = await profiler.run(state)

    # 4. Deterministic Quality Assessment
    assessor = QualityAssessmentAgent()
    state = await assessor.run(state)

    if state.quality_report:
        dataset_db.status = "ASSESSED"
        db.commit()

    logger.info(
        f"Phase 2 pipeline complete for dataset {dataset_db.id}. "
        f"Profile and QualityReport persisted at v0.",
        extra={"dataset_id": dataset_db.id, "status": "ASSESSED"},
    )

    return upload_response


@router.get("", response_model=list[DatasetSummaryResponse])
def list_datasets(limit: int = 100, db: Session = Depends(get_db)) -> Any:
    """Lists ingested datasets with summary counts and status."""
    datasets = db.query(DatasetModel).order_by(DatasetModel.created_at.desc()).limit(limit).all()
    if not datasets:
        return []

    ds_ids = [d.id for d in datasets]

    # Pre-fetch profiles and quality reports in bulk
    prof_ids = {r[0] for r in db.query(DatasetProfileModel.dataset_id).filter(DatasetProfileModel.dataset_id.in_(ds_ids)).all()}
    qual_ids = {r[0] for r in db.query(QualityReportModel.dataset_id).filter(QualityReportModel.dataset_id.in_(ds_ids)).all()}

    # Pre-fetch latest versions in bulk
    all_versions = (
        db.query(DatasetVersionModel)
        .filter(DatasetVersionModel.dataset_id.in_(ds_ids))
        .order_by(DatasetVersionModel.created_at.desc())
        .all()
    )
    latest_versions: dict[str, DatasetVersionModel] = {}
    for v in all_versions:
        if v.dataset_id not in latest_versions:
            latest_versions[v.dataset_id] = v

    results = []
    for d in datasets:
        latest_version = latest_versions.get(d.id)
        results.append(
            DatasetSummaryResponse(
                dataset_id=d.id,
                original_name=d.original_name,
                file_type=d.file_type,
                size_bytes=d.size_bytes,
                sha256_hash=d.sha256_hash,
                current_version=latest_version.version_tag if latest_version else "v0",
                row_count=latest_version.row_count if latest_version else 0,
                column_count=latest_version.column_count if latest_version else 0,
                status=d.status,
                created_at=d.created_at,
                has_profile=d.id in prof_ids,
                has_quality_report=d.id in qual_ids,
            )
        )

    return results


@router.get("/{dataset_id}", response_model=DatasetSummaryResponse)
def get_dataset(dataset_id: str, db: Session = Depends(get_db)) -> Any:
    """Retrieves dataset summary by ID."""
    dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset with ID '{dataset_id}' not found.",
        )

    latest_version = (
        db.query(DatasetVersionModel)
        .filter(DatasetVersionModel.dataset_id == dataset.id)
        .order_by(DatasetVersionModel.created_at.desc())
        .first()
    )
    has_prof = db.query(DatasetProfileModel).filter(DatasetProfileModel.dataset_id == dataset.id).first() is not None
    has_qual = db.query(QualityReportModel).filter(QualityReportModel.dataset_id == dataset.id).first() is not None

    return DatasetSummaryResponse(
        dataset_id=dataset.id,
        original_name=dataset.original_name,
        file_type=dataset.file_type,
        size_bytes=dataset.size_bytes,
        sha256_hash=dataset.sha256_hash,
        current_version=latest_version.version_tag if latest_version else "v0",
        row_count=latest_version.row_count if latest_version else 0,
        column_count=latest_version.column_count if latest_version else 0,
        status=dataset.status,
        created_at=dataset.created_at,
        has_profile=has_prof,
        has_quality_report=has_qual,
    )


@router.get("/{dataset_id}/profile", response_model=DatasetProfile)
def get_dataset_profile(dataset_id: str, db: Session = Depends(get_db)) -> Any:
    """Retrieves the persisted DatasetProfile for a given dataset."""
    profile_record = (
        db.query(DatasetProfileModel)
        .filter(DatasetProfileModel.dataset_id == dataset_id)
        .order_by(DatasetProfileModel.created_at.desc())
        .first()
    )

    if not profile_record:
        # Check if dataset exists
        dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset '{dataset_id}' not found.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Profile for dataset '{dataset_id}' has not been generated yet.",
        )

    return DatasetProfile.model_validate(profile_record.profile_json)


@router.get("/{dataset_id}/quality", response_model=QualityReport)
def get_dataset_quality(dataset_id: str, db: Session = Depends(get_db)) -> Any:
    """Retrieves the persisted QualityReport for a given dataset."""
    report_record = (
        db.query(QualityReportModel)
        .filter(QualityReportModel.dataset_id == dataset_id)
        .order_by(QualityReportModel.created_at.desc())
        .first()
    )

    if not report_record:
        dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset '{dataset_id}' not found.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quality report for dataset '{dataset_id}' has not been generated yet.",
        )

    return QualityReport(
        report_id=report_record.id,
        dataset_id=report_record.dataset_id,
        version_id=report_record.version_id or "v0",
        created_at=report_record.created_at,
        overall_score=report_record.overall_score,
        dimension_scores=report_record.dimension_scores,
        issues=report_record.issues_json,
        critical_issues_count=sum(1 for i in report_record.issues_json if i.get("severity") == "CRITICAL"),
        high_issues_count=sum(1 for i in report_record.issues_json if i.get("severity") == "HIGH"),
        summary_text=report_record.summary_text,
    )


@router.post("/{dataset_id}/repair-plan", response_model=RepairPlan)
async def generate_dataset_repair_plan(dataset_id: str, db: Session = Depends(get_db)) -> Any:
    """Consumes the persisted DatasetProfile and QualityReport for a dataset and synthesizes
    an explainable, structured RepairPlan with alternatives, risk ratings, and dependencies.
    """
    dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )

    profile_record = (
        db.query(DatasetProfileModel)
        .filter(DatasetProfileModel.dataset_id == dataset_id)
        .order_by(DatasetProfileModel.created_at.desc())
        .first()
    )
    quality_record = (
        db.query(QualityReportModel)
        .filter(QualityReportModel.dataset_id == dataset_id)
        .order_by(QualityReportModel.created_at.desc())
        .first()
    )

    if not profile_record or not quality_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dataset '{dataset_id}' must be profiled and quality-assessed before repair planning.",
        )

    profile = DatasetProfile.model_validate(profile_record.profile_json)
    quality = QualityReport(
        report_id=quality_record.id,
        dataset_id=quality_record.dataset_id,
        version_id=quality_record.version_id or "v0",
        created_at=quality_record.created_at,
        overall_score=quality_record.overall_score,
        dimension_scores=quality_record.dimension_scores,
        issues=quality_record.issues_json,
        summary_text=quality_record.summary_text,
    )

    planner = RepairPlannerAgent()
    plan = planner.plan_repairs(profile, quality)

    # Upsert in DB
    db_plan = db.query(RepairPlanModel).filter(RepairPlanModel.dataset_id == dataset_id).first()
    if db_plan:
        db_plan.version_id = plan.version_id
        db_plan.status = plan.status
        db_plan.recommendations_json = [op.model_dump(mode="json") for op in plan.operations]
        db_plan.total_operations = plan.total_operations
        db_plan.high_risk_count = plan.high_risk_count
        db_plan.created_at = datetime.utcnow()
    else:
        db_plan = RepairPlanModel(
            id=plan.plan_id,
            dataset_id=dataset_id,
            version_id=plan.version_id,
            status=plan.status,
            recommendations_json=[op.model_dump(mode="json") for op in plan.operations],
            total_operations=plan.total_operations,
            high_risk_count=plan.high_risk_count,
            created_at=datetime.utcnow(),
        )
        db.add(db_plan)

    dataset.status = "PLAN_GENERATED"
    db.commit()

    # Record Lineage event
    lineage_service.record_event(
        dataset_id=dataset_id,
        event_type=LineageEventType.REPAIR_PLANNED,
        agent_name="RepairPlannerAgent",
        operation="PLAN_REPAIRS",
        source_version_id=plan.version_id,
        resulting_version_id=None,
        parameters={"total_operations": plan.total_operations, "high_risk_count": plan.high_risk_count},
        metadata={"plan_id": plan.plan_id, "quality_score": plan.quality_score},
        db_session=db,
    )

    logger.info(
        f"Generated RepairPlan {plan.plan_id} for dataset {dataset_id} "
        f"({plan.total_operations} operations, {plan.high_risk_count} high-risk)."
    )
    return plan


@router.get("/{dataset_id}/repair-plan", response_model=RepairPlan)
def get_dataset_repair_plan(dataset_id: str, db: Session = Depends(get_db)) -> Any:
    """Retrieves the persisted RepairPlan for a given dataset."""
    plan_record = (
        db.query(RepairPlanModel)
        .filter(RepairPlanModel.dataset_id == dataset_id)
        .order_by(RepairPlanModel.created_at.desc())
        .first()
    )

    if not plan_record:
        dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset '{dataset_id}' not found.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repair plan for dataset '{dataset_id}' has not been generated yet.",
        )

    ops = [RepairOperation.model_validate(op) for op in plan_record.recommendations_json]
    high_risk = sum(1 for op in ops if op.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL))

    return RepairPlan(
        plan_id=plan_record.id,
        dataset_id=plan_record.dataset_id,
        version_id=plan_record.version_id,
        source_version=plan_record.version_id,
        created_at=plan_record.created_at,
        generated_at=plan_record.created_at,
        operations=ops,
        recommendations=ops,
        status=HumanGate1Status(plan_record.status) if plan_record.status in HumanGate1Status.__members__.values() else HumanGate1Status.PENDING,
        total_operations=len(ops),
        high_risk_count=high_risk,
    )


@router.post("/{dataset_id}/gate-1")
def submit_gate1_decision(
    dataset_id: str,
    payload: Gate1ApprovalPayload,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Processes a human operator's decision at Human Gate 1: APPROVE, MODIFIED, or REJECT."""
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

    decision = payload.decision
    if decision not in (
        HumanGate1Status.APPROVED,
        HumanGate1Status.MODIFIED,
        HumanGate1Status.EDITED_AND_APPROVED,
        HumanGate1Status.REJECTED,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid Gate 1 decision '{decision}'. Must be APPROVED, MODIFIED, or REJECTED.",
        )

    # Process per-operation modifications or approvals
    ops = list(plan_record.recommendations_json)
    if payload.modifications:
        mod_map = {m.recommendation_id: m for m in payload.modifications}
        for op in ops:
            op_id = op.get("operation_id") or op.get("recommendation_id")
            if op_id in mod_map:
                mod = mod_map[op_id]
                op["user_status"] = mod.action
                if mod.override_strategy:
                    op["user_override_strategy"] = mod.override_strategy
                    op["strategy"] = mod.override_strategy
                if mod.override_parameters:
                    op["user_override_parameters"] = mod.override_parameters
                    op["proposed_parameters"] = mod.override_parameters
                if mod.comments:
                    op["user_comments"] = mod.comments
                if mod.action == HumanGate1Status.REJECTED:
                    op["is_enabled"] = False
        plan_record.recommendations_json = ops
    elif decision == HumanGate1Status.APPROVED:
        for op in ops:
            op["user_status"] = HumanGate1Status.APPROVED
            op["is_enabled"] = True
        plan_record.recommendations_json = ops

    plan_record.status = decision
    flag_modified(plan_record, "recommendations_json")

    if decision == HumanGate1Status.REJECTED:
        dataset.status = "GATE_1_REJECTED"
        message = f"Repair plan for dataset '{dataset_id}' has been rejected. Dataset v0 remains untouched and immutable."
    elif decision in (HumanGate1Status.MODIFIED, HumanGate1Status.EDITED_AND_APPROVED):
        dataset.status = "GATE_1_APPROVED"
        message = f"Repair plan for dataset '{dataset_id}' has been modified and approved for Phase 4 execution."
    else:
        dataset.status = "GATE_1_APPROVED"
        message = f"Repair plan for dataset '{dataset_id}' has been approved for Phase 4 execution."

    # Record HumanApprovalModel
    approval_id = f"appr_{uuid.uuid4().hex[:10]}"
    approval = HumanApprovalModel(
        id=approval_id,
        workflow_id=f"wf_{dataset_id}",
        dataset_id=dataset_id,
        gate_number=1,
        decision=decision,
        reviewer_id=payload.reviewer_id or "human_operator",
        comments=payload.comments,
        payload_json=payload.model_dump(mode="json"),
        decided_at=datetime.utcnow(),
    )
    db.add(approval)
    db.commit()

    # Record Lineage event
    lineage_service.record_event(
        dataset_id=dataset_id,
        event_type=LineageEventType.HUMAN_APPROVAL_GATE_1,
        agent_name="OrchestratorAgent",
        operation="GATE_1_DECISION",
        source_version_id=plan_record.version_id,
        resulting_version_id=None,
        parameters={"decision": decision, "reviewer_id": payload.reviewer_id},
        metadata={"comments": payload.comments, "approval_id": approval_id},
        db_session=db,
    )

    logger.info(f"Human Gate 1 decision recorded for {dataset_id}: {decision} by {payload.reviewer_id}.")
    return {
        "status": decision,
        "dataset_id": dataset_id,
        "plan_id": plan_record.id,
        "approval_id": approval_id,
        "message": message,
        "decided_at": approval.decided_at.isoformat(),
    }


@router.get("/{dataset_id}/gate-1")
def get_gate1_status(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Retrieves the current Human Gate 1 decision and status for a dataset."""
    dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )

    approval = (
        db.query(HumanApprovalModel)
        .filter(HumanApprovalModel.dataset_id == dataset_id, HumanApprovalModel.gate_number == 1)
        .order_by(HumanApprovalModel.decided_at.desc())
        .first()
    )

    plan = (
        db.query(RepairPlanModel)
        .filter(RepairPlanModel.dataset_id == dataset_id)
        .order_by(RepairPlanModel.created_at.desc())
        .first()
    )

    if not approval:
        return {
            "dataset_id": dataset_id,
            "gate_number": 1,
            "status": plan.status if plan else "PENDING",
            "plan_id": plan.id if plan else None,
            "reviewer_id": None,
            "decided_at": None,
            "comments": None,
            "has_decision": False,
        }

    return {
        "dataset_id": dataset_id,
        "gate_number": 1,
        "status": approval.decision,
        "plan_id": plan.id if plan else None,
        "reviewer_id": approval.reviewer_id,
        "decided_at": approval.decided_at.isoformat(),
        "comments": approval.comments,
        "has_decision": True,
        "payload": approval.payload_json,
    }


@router.post("/{dataset_id}/repair-execute", response_model=RepairPlanExecutionSummary)
def execute_dataset_repairs(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Executes the approved repair plan for a dataset using Phase 4 specialized agents.
    Enforces Human Gate 1 approval: blocked if gate is PENDING or REJECTED.
    Creates a new immutable Parquet version snapshot (e.g. v1) and records lineage.
    """
    return repair_execution_service.execute_repair_plan(dataset_id=dataset_id, db=db)


@router.get("/{dataset_id}/repair-executions")
def get_dataset_repair_executions(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves all immutable versions and execution telemetry history for a dataset."""
    dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )

    versions = (
        db.query(DatasetVersionModel)
        .filter(DatasetVersionModel.dataset_id == dataset_id)
        .order_by(DatasetVersionModel.created_at.asc())
        .all()
    )

    executions = (
        db.query(AgentExecutionModel)
        .filter(AgentExecutionModel.workflow_id == f"wf_{dataset_id}")
        .order_by(AgentExecutionModel.start_time.asc())
        .all()
    )

    latest_tag = versions[-1].version_tag if versions else "v0"

    return {
        "dataset_id": dataset_id,
        "current_version": latest_tag,
        "status": dataset.status,
        "versions": [
            {
                "version_id": v.id,
                "version_tag": v.version_tag,
                "parent_version_id": v.parent_version_id,
                "sha256_hash": v.sha256_hash,
                "row_count": v.row_count,
                "column_count": v.column_count,
                "created_at": v.created_at.isoformat(),
                "metadata": v.metadata_json,
            }
            for v in versions
        ],
        "telemetry_count": len(executions),
    }


@router.post("/{dataset_id}/validate")
def validate_and_critique_dataset(
    dataset_id: str,
    target_version: str | None = None,
    iteration: int = 1,
    db: Session = Depends(get_db),
) -> Any:
    """Executes empirical differential validation and adversarial critique between parent and repaired snapshots.
    Guarantees strict read-only immutability of both versions.
    """
    val_report, crit_report = validation_service.validate_and_critique(
        dataset_id=dataset_id,
        db=db,
        target_version_tag=target_version,
        iteration=iteration,
    )
    return {
        "dataset_id": dataset_id,
        "validation_report": val_report,
        "critic_report": crit_report,
    }


@router.get("/{dataset_id}/validation-report", response_model=ValidationReport)
def get_dataset_validation_report(
    dataset_id: str,
    target_version: str | None = None,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves the latest ValidationReport for a dataset, optionally filtered by target version."""
    report = validation_service.get_latest_validation_report(dataset_id=dataset_id, db=db, target_version_tag=target_version)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No validation report found for dataset '{dataset_id}'. Run validation first.",
        )
    return report


@router.get("/{dataset_id}/critic-report", response_model=CriticReport)
def get_dataset_critic_report(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves the latest CriticReport for a dataset."""
    report = validation_service.get_latest_critic_report(dataset_id=dataset_id, db=db)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No critic report found for dataset '{dataset_id}'. Run validation first.",
        )
    return report


@router.post("/{dataset_id}/readiness", response_model=ReadinessReport)
def assess_dataset_readiness(
    dataset_id: str,
    target_version: str | None = None,
    target_column: str | None = None,
    db: Session = Depends(get_db),
) -> Any:
    """Executes deterministic ML/DL readiness assessment on candidate dataset snapshot.
    Evaluates missingness, infinities, categorical encodings, zero-variance degeneracy,
    target integrity, scaling necessity, and data leakage risks.
    """
    return readiness_service.assess_readiness(
        dataset_id=dataset_id,
        db=db,
        target_version_tag=target_version,
        target_column=target_column,
    )


@router.get("/{dataset_id}/readiness-report", response_model=ReadinessReport)
def get_dataset_readiness_report(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves the latest persisted ML/DL readiness report for a dataset."""
    return readiness_service.get_latest_readiness_report(dataset_id=dataset_id, db=db)


@router.post("/{dataset_id}/gate-2", response_model=Gate2StatusResponse)
def submit_gate2_decision(
    dataset_id: str,
    payload: Gate2ApprovalPayload,
    db: Session = Depends(get_db),
) -> Any:
    """Applies Human Gate 2 governance.
    - APPROVE: Finalizes trusted dataset as immutable vFinal with SHA-256 fingerprint and lineage.
    - REJECT: Preserves candidate snapshot without modification; records audit reason.
    - REQUEST_CHANGES: Preserves candidate snapshot; records request for subsequent replanning.
    """
    return readiness_service.submit_gate_2_decision(
        dataset_id=dataset_id,
        payload=payload,
        db=db,
    )


@router.get("/{dataset_id}/gate-2", response_model=Gate2StatusResponse)
def get_gate2_status(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves current Human Gate 2 review status, approval rationale, and finalization details."""
    return readiness_service.get_gate_2_status(dataset_id=dataset_id, db=db)


@router.get("/{dataset_id}/final", response_model=FinalDatasetResponse)
def get_finalized_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves finalized trusted dataset metadata (vFinal snapshot, SHA-256, lineage)."""
    return readiness_service.get_final_dataset(dataset_id=dataset_id, db=db)


@router.get("/{dataset_id}/download")
def download_finalized_dataset(
    dataset_id: str,
    format: str = "csv",
    db: Session = Depends(get_db),
) -> Any:
    """Downloads the Human Gate 2 certified vFinal dataset in CSV or Parquet format."""
    fmt = format.strip().lower()
    if fmt not in {"csv", "parquet"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported export format '{format}'. Use 'csv' or 'parquet'.",
        )

    dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )

    gate2 = readiness_service.get_gate_2_status(dataset_id=dataset_id, db=db)
    if not gate2.is_finalized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has not been finalized at Human Gate 2 yet.",
        )

    final_meta = readiness_service.get_final_dataset(dataset_id=dataset_id, db=db)
    parquet_path = Path(final_meta.parquet_path)
    if not parquet_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Finalized Parquet snapshot file not found on disk.",
        )

    raw_stem = Path(dataset.original_name or dataset_id).stem or dataset_id
    safe_stem = re.sub(r"[^A-Za-z0-9._-]", "_", raw_stem)

    if fmt == "parquet":
        return FileResponse(
            path=str(parquet_path),
            filename=f"{safe_stem}_clean.parquet",
            media_type="application/octet-stream",
        )

    df = versioning_service.load_version(str(parquet_path))
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_stem}_clean.csv"'},
    )


# Phase 7: Audit Report, Lineage & PDF Reporting Endpoints
@router.get("/{dataset_id}/audit-report", response_model=AuditReport)
def get_dataset_audit_report(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves or generates the comprehensive 18-section SYNTERA Audit Report."""
    dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )
    return audit_report_generator.get_audit_report(dataset_id=dataset_id, db=db)


@router.get("/{dataset_id}/audit-report/pdf")
def get_dataset_audit_report_pdf(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Generates and downloads the publication-grade PDF Audit Report."""
    dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )
    report = audit_report_generator.get_audit_report(dataset_id=dataset_id, db=db)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate audit report structure.",
        )
    pdf_path, _ = pdf_report_generator.generate_pdf(report=report, db=db)
    return FileResponse(
        path=str(pdf_path),
        filename=f"syntera_audit_{dataset_id}.pdf",
        media_type="application/pdf",
    )


@router.get("/{dataset_id}/lineage")
def get_dataset_lineage(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves the full chronological lineage history and version DAG for a dataset."""
    dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )
    events = lineage_service.get_dataset_lineage(dataset_id=dataset_id, db_session=db)
    versions = (
        db.query(DatasetVersionModel)
        .filter(DatasetVersionModel.dataset_id == dataset_id)
        .order_by(DatasetVersionModel.created_at.asc())
        .all()
    )
    return {
        "dataset_id": dataset_id,
        "total_events": len(events),
        "versions": [
            {
                "version_id": v.id,
                "version_tag": v.version_tag,
                "parent_version_id": v.parent_version_id,
                "sha256_hash": v.sha256_hash,
                "row_count": v.row_count,
                "column_count": v.column_count,
                "is_final": v.is_final,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ],
        "events": [
            {
                "event_id": e.event_id,
                "event_type": e.event_type.value if hasattr(e.event_type, "value") else str(e.event_type),
                "agent_name": e.agent_name,
                "operation": e.operation,
                "source_version_id": e.source_version_id,
                "resulting_version_id": e.resulting_version_id,
                "timestamp": e.timestamp.isoformat(),
                "metadata": e.metadata,
            }
            for e in events
        ],
    }


@router.get("/{dataset_id}/audit-events")
def get_dataset_audit_events(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves raw audit event logs for compliance and governance verification."""
    dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )
    events = (
        db.query(LineageEventModel)
        .filter(LineageEventModel.dataset_id == dataset_id)
        .order_by(LineageEventModel.timestamp.asc())
        .all()
    )
    return [
        {
            "id": e.id,
            "dataset_id": e.dataset_id,
            "event_type": e.event_type,
            "agent_name": e.agent_name,
            "operation": e.operation,
            "source_version_id": e.source_version_id,
            "resulting_version_id": e.resulting_version_id,
            "execution_id": e.execution_id,
            "parameters": e.parameters_json,
            "metadata": e.metadata_json,
            "timestamp": e.timestamp.isoformat(),
        }
        for e in events
    ]


# Phase 8: Downstream Machine Learning Evaluation & Comparative Benchmarking Endpoints
@router.post("/{dataset_id}/ml-evaluation", response_model=MLEvaluationResponse)
def run_downstream_ml_evaluation(
    dataset_id: str,
    payload: EvaluationConfig,
    db: Session = Depends(get_db),
) -> Any:
    """Executes controlled, reproducible cross-validation benchmarking between raw v0 and trusted vFinal snapshots."""
    return ml_evaluation_service.evaluate_dataset(dataset_id=dataset_id, config=payload, db=db)


@router.get("/{dataset_id}/ml-evaluation", response_model=MLEvaluationResponse)
def get_latest_downstream_ml_evaluation(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves the most recent downstream ML evaluation report for a dataset."""
    return ml_evaluation_service.get_latest_evaluation(dataset_id=dataset_id, db=db)


@router.get("/{dataset_id}/ml-evaluation/{evaluation_id}", response_model=MLEvaluationResponse)
def get_downstream_ml_evaluation_by_id(
    dataset_id: str,
    evaluation_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves a specific downstream ML evaluation record by ID."""
    return ml_evaluation_service.get_evaluation_by_id(dataset_id=dataset_id, evaluation_id=evaluation_id, db=db)


@router.get("/{dataset_id}/ml-evaluation/{evaluation_id}/comparison", response_model=ComparativeEvaluationResult)
def get_downstream_ml_evaluation_comparison(
    dataset_id: str,
    evaluation_id: str,
    db: Session = Depends(get_db),
) -> Any:
    """Retrieves only the comparative benchmarking analysis for an evaluation."""
    eval_res = ml_evaluation_service.get_evaluation_by_id(dataset_id=dataset_id, evaluation_id=evaluation_id, db=db)
    return eval_res.comparison





