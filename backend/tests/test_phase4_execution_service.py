"""Integration tests for Phase 4 RepairExecutionService:
Verifies Human Gate 1 authorization enforcement, strict v0 immutability,
new immutable version creation, parent-child lineage tracing, and execution telemetry.
"""

import io

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.db_models import (
    AgentExecutionModel,
    DatasetVersionModel,
    LineageEventModel,
)
from app.schemas.enums import HumanGate1Status, LineageEventType
from app.services.repair_execution_service import repair_execution_service
from app.storage.versioning import versioning_service

client = TestClient(app)


def _setup_dataset_and_plan(sample_name: str = "execution_test.csv") -> dict:
    """Helper to upload a dataset and generate its RepairPlan."""
    csv_bytes = (
        b"id,name,age,salary,dept,constant_flag\n"
        b"1,Alice,25,50000,Sales,CONST\n"
        b"2,Bob,30,60000,Engineering,CONST\n"
        b"2,Bob,30,60000,Engineering,CONST\n"  # Duplicate
        b"3,Charlie,,70000,Sales,CONST\n"       # Missing age
        b"4,David,45,999999,HR,CONST\n"         # Outlier salary
    )
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": (sample_name, io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201, up_res.text
    dataset_id = up_res.json()["dataset_id"]

    plan_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert plan_res.status_code == 200, plan_res.text
    plan_data = plan_res.json()

    return {"dataset_id": dataset_id, "plan": plan_data}


def test_gate1_rejection_blocks_execution():
    """Requirement: If Human Gate 1 is REJECTED, then NO repair agent may execute."""
    ctx = _setup_dataset_and_plan("gate1_block_test.csv")
    dataset_id = ctx["dataset_id"]

    # 1. Submit REJECTED at Human Gate 1
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.REJECTED.value, "comments": "Rejecting plan."},
    )

    db = SessionLocal()
    try:
        # 2. Attempt execution via service -> must raise HTTPException 409
        with pytest.raises(HTTPException) as exc_info:
            repair_execution_service.execute_repair_plan(dataset_id=dataset_id, db=db)
        assert exc_info.value.status_code == 409
        assert "Execution blocked" in exc_info.value.detail
    finally:
        db.close()


def test_gate1_pending_blocks_execution():
    """Requirement: Unapproved plan in PENDING status cannot execute."""
    ctx = _setup_dataset_and_plan("gate1_pending_block_test.csv")
    dataset_id = ctx["dataset_id"]

    db = SessionLocal()
    try:
        with pytest.raises(HTTPException) as exc_info:
            repair_execution_service.execute_repair_plan(dataset_id=dataset_id, db=db)
        assert exc_info.value.status_code == 409
    finally:
        db.close()


def test_immutability_and_lineage_of_v0():
    """MANDATORY IMMUTABILITY & LINEAGE TEST (Sections 38 & 39):
    1. Compute SHA-256 of v0 before repairs (H0).
    2. Execute approved repairs to create v1.
    3. Recompute SHA-256 of v0 (H0').
    4. Assert H0 == H0' (source snapshot remains byte-for-byte identical).
    5. Verify parent-child lineage: v0 -> v1.
    """
    ctx = _setup_dataset_and_plan("immutability_test.csv")
    dataset_id = ctx["dataset_id"]

    # 1. Verify v0 on disk and compute H0
    v0_path = versioning_service.get_version_dir(dataset_id) / "v0.parquet"
    assert v0_path.exists(), f"v0 does not exist at {v0_path}"
    h0_before = versioning_service.calculate_sha256(v0_path)

    # 2. Approve plan at Human Gate 1
    gate_res = client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "auditor_lead"},
    )
    assert gate_res.status_code == 200

    # 3. Execute approved repairs
    db = SessionLocal()
    try:
        summary = repair_execution_service.execute_repair_plan(dataset_id=dataset_id, db=db)
        assert summary.status in ("COMPLETED", "PARTIALLY_COMPLETED")
        assert summary.resulting_version == "v1"
        assert summary.executed_operations > 0

        # 4. Mandatory Immutability Assertion: H0' == H0
        h0_after = versioning_service.calculate_sha256(v0_path)
        assert h0_before == h0_after, "CRITICAL VIOLATION: v0 snapshot was modified during repair execution!"

        # 5. Check v1 snapshot exists and is distinct
        v1_path = versioning_service.get_version_dir(dataset_id) / "v1.parquet"
        assert v1_path.exists(), "v1.parquet was not created!"
        h1 = versioning_service.calculate_sha256(v1_path)
        assert h1 != h0_before, "v1 snapshot should have different hash from dirty v0"

        # 6. Check Lineage relationships in DB (v0 -> v1)
        v0_rec = db.query(DatasetVersionModel).filter(
            DatasetVersionModel.dataset_id == dataset_id,
            DatasetVersionModel.version_tag == "v0",
        ).first()
        v1_rec = db.query(DatasetVersionModel).filter(
            DatasetVersionModel.dataset_id == dataset_id,
            DatasetVersionModel.version_tag == "v1",
        ).first()

        assert v0_rec is not None
        assert v1_rec is not None
        assert v1_rec.parent_version_id == v0_rec.id

        # Verify REPAIR_EXECUTED lineage event
        lineage_ev = (
            db.query(LineageEventModel)
            .filter(
                LineageEventModel.dataset_id == dataset_id,
                LineageEventModel.event_type == LineageEventType.REPAIR_EXECUTED.value,
            )
            .first()
        )
        assert lineage_ev is not None
        assert lineage_ev.source_version_id == v0_rec.id
        assert lineage_ev.resulting_version_id == v1_rec.id

        # 7. Check Telemetry records exist
        telemetry_records = (
            db.query(AgentExecutionModel)
            .filter(AgentExecutionModel.workflow_id == f"wf_{dataset_id}")
            .all()
        )
        assert len(telemetry_records) >= summary.executed_operations
    finally:
        db.close()


def test_customized_plan_execution():
    """Verify that customized operations from Gate 1 are executed instead of original plan."""
    ctx = _setup_dataset_and_plan("customized_exec.csv")
    dataset_id = ctx["dataset_id"]
    plan = ctx["plan"]
    ops = plan["operations"]

    # Find the duplicate operation and constant column operation
    dup_op = next((op for op in ops if op["operation_type"] == "DUPLICATE_REMOVAL"), None)
    assert dup_op is not None

    # Customize: reject duplicate removal (leave duplicates), approve rest
    payload = {
        "decision": HumanGate1Status.MODIFIED.value,
        "reviewer_id": "operator_customizer",
        "modifications": [
            {
                "recommendation_id": dup_op["operation_id"],
                "action": HumanGate1Status.REJECTED.value,
                "comments": "Do not delete duplicates for this run.",
            }
        ],
    }
    client.post(f"/api/v1/datasets/{dataset_id}/gate-1", json=payload)

    # Execute
    db = SessionLocal()
    try:
        summary = repair_execution_service.execute_repair_plan(dataset_id=dataset_id, db=db)
        # Duplicate removal should NOT be among executed operations
        executed_op_types = [
            r.operation_type for r in summary.operation_results
            if r.status.value == "SUCCESS"
        ]
        assert "DUPLICATE_REMOVAL" not in executed_op_types
    finally:
        db.close()
