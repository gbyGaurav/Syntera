"""Tests for Phase 3 Human Gate 1:
Verifies human gate authorization, plan customization/overrides,
rejection preserving v0, audit lineage, and LangGraph workflow boundary.
"""

import io

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.graph.builder import build_phase3_graph
from app.main import app
from app.models.db_models import (
    DatasetModel,
    DatasetVersionModel,
    HumanApprovalModel,
    LineageEventModel,
    RepairPlanModel,
)
from app.schemas.enums import HumanGate1Status, LineageEventType

client = TestClient(app)


def _upload_and_plan(sample_name: str = "gate1_sample.csv") -> dict:
    """Helper to upload a dataset and generate a repair plan via API."""
    csv_bytes = (
        b"id,name,age,salary,dept\n"
        b"1,Alice,25,50000,Sales\n"
        b"2,Bob,30,60000,Engineering\n"
        b"2,Bob,30,60000,Engineering\n"  # Duplicate row
        b"3,Charlie,,70000,Sales\n"       # Missing age
        b"4,David,45,999999,HR\n"         # Outlier salary
    )
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": (sample_name, io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201, up_res.text
    ds_data = up_res.json()
    dataset_id = ds_data["dataset_id"]

    plan_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert plan_res.status_code == 200, plan_res.text
    plan_data = plan_res.json()

    return {"dataset_id": dataset_id, "plan": plan_data}


def test_human_gate1_full_approval():
    """Verify that an APPROVED decision at Gate 1 authorizes the plan,
    preserves immutable snapshot v0, records HumanApprovalModel, and emits Lineage event.
    """
    ctx = _upload_and_plan("approval_test.csv")
    dataset_id = ctx["dataset_id"]

    # 1. Submit Gate 1 approval
    payload = {
        "decision": HumanGate1Status.APPROVED.value,
        "reviewer_id": "lead_dq_engineer_01",
        "comments": "Plan thoroughly reviewed and verified. Approved for execution.",
    }
    gate_res = client.post(f"/api/v1/datasets/{dataset_id}/gate-1", json=payload)
    assert gate_res.status_code == 200, gate_res.text
    decision_info = gate_res.json()
    assert decision_info["status"] == "APPROVED"
    assert decision_info["dataset_id"] == dataset_id

    # 2. Check Database records
    db = SessionLocal()
    try:
        # Check Dataset status
        ds = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        assert ds.status == "GATE_1_APPROVED"

        # Check RepairPlan status
        plan = db.query(RepairPlanModel).filter(RepairPlanModel.dataset_id == dataset_id).first()
        assert plan.status == HumanGate1Status.APPROVED

        # Check HumanApproval record
        approval = (
            db.query(HumanApprovalModel)
            .filter(HumanApprovalModel.dataset_id == dataset_id, HumanApprovalModel.gate_number == 1)
            .first()
        )
        assert approval is not None
        assert approval.decision == HumanGate1Status.APPROVED
        assert approval.reviewer_id == "lead_dq_engineer_01"
        assert approval.comments == "Plan thoroughly reviewed and verified. Approved for execution."

        # Verify Lineage event
        lineage_events = (
            db.query(LineageEventModel)
            .filter(LineageEventModel.dataset_id == dataset_id)
            .all()
        )
        event_types = [e.event_type for e in lineage_events]
        assert LineageEventType.HUMAN_APPROVAL_GATE_1 in event_types

        # Verify v0 snapshot remains immutable and pristine
        v0 = (
            db.query(DatasetVersionModel)
            .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.version_tag == "v0")
            .first()
        )
        assert v0 is not None
        assert v0.is_final is False
    finally:
        db.close()


def test_human_gate1_customization_and_overrides():
    """Verify that an operator can customize operations:
    - Disable an operation (e.g. Reject outlier handling)
    - Override strategy (e.g. Mean imputation -> Median imputation)
    - Add per-operation rationale comments.
    """
    ctx = _upload_and_plan("customization_test.csv")
    dataset_id = ctx["dataset_id"]
    plan = ctx["plan"]
    operations = plan["operations"]
    assert len(operations) >= 2

    first_op = operations[0]
    second_op = operations[1]

    payload = {
        "decision": HumanGate1Status.MODIFIED.value,
        "reviewer_id": "operator_specialist",
        "comments": "Modified outlier strategy and disabled duplicate deletion for external review.",
        "modifications": [
            {
                "recommendation_id": first_op["operation_id"],
                "action": HumanGate1Status.REJECTED.value,
                "comments": "Rejecting this operation; leave rows as-is.",
            },
            {
                "recommendation_id": second_op["operation_id"],
                "action": HumanGate1Status.APPROVED.value,
                "override_strategy": "custom_override_strat",
                "override_parameters": {"custom_param": 42},
                "comments": "Custom override applied.",
            },
        ],
    }

    gate_res = client.post(f"/api/v1/datasets/{dataset_id}/gate-1", json=payload)
    assert gate_res.status_code == 200, gate_res.text
    res_data = gate_res.json()
    assert res_data["status"] == "MODIFIED"

    # Query updated plan
    plan_get = client.get(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert plan_get.status_code == 200
    updated_plan = plan_get.json()
    assert updated_plan["status"] == "MODIFIED"

    updated_ops = {op["operation_id"]: op for op in updated_plan["operations"]}
    op1_updated = updated_ops[first_op["operation_id"]]
    assert op1_updated["user_status"] == HumanGate1Status.REJECTED.value
    assert op1_updated["is_enabled"] is False

    op2_updated = updated_ops[second_op["operation_id"]]
    assert op2_updated["user_status"] == HumanGate1Status.APPROVED.value
    assert op2_updated["strategy"] == "custom_override_strat"
    assert op2_updated["proposed_parameters"] == {"custom_param": 42}


def test_human_gate1_rejection_preserves_v0():
    """Verify that a REJECTED decision halts execution, preserves v0,
    and updates status without corrupting state.
    """
    ctx = _upload_and_plan("rejection_test.csv")
    dataset_id = ctx["dataset_id"]

    payload = {
        "decision": HumanGate1Status.REJECTED.value,
        "reviewer_id": "auditor_99",
        "comments": "Rejecting repair plan due to unacceptable data loss risks.",
    }

    gate_res = client.post(f"/api/v1/datasets/{dataset_id}/gate-1", json=payload)
    assert gate_res.status_code == 200
    res = gate_res.json()
    assert res["status"] == "REJECTED"
    assert "v0 remains untouched" in res["message"]

    # Verify status in DB
    db = SessionLocal()
    try:
        ds = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        assert ds.status == "GATE_1_REJECTED"

        plan = db.query(RepairPlanModel).filter(RepairPlanModel.dataset_id == dataset_id).first()
        assert plan.status == HumanGate1Status.REJECTED
    finally:
        db.close()

    # Verify Gate 1 status endpoint
    status_res = client.get(f"/api/v1/datasets/{dataset_id}/gate-1")
    assert status_res.status_code == 200
    stat = status_res.json()
    assert stat["status"] == "REJECTED"
    assert stat["has_decision"] is True
    assert stat["comments"] == "Rejecting repair plan due to unacceptable data loss risks."


@pytest.mark.asyncio
async def test_phase3_langgraph_workflow_boundary():
    """Verify that the Phase 3 LangGraph compiles and stops cleanly at Human Gate 1,
    producing an explainable repair plan without executing Phase 4 transformations.
    """
    graph = build_phase3_graph()
    assert graph is not None

    # Upload dataset first to guarantee v0.parquet exists on disk
    csv_bytes = (
        b"id,name,age,salary\n"
        b"1,Alice,25,50000\n"
        b"2,Bob,,60000\n"
        b"2,Bob,,60000\n"
    )
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("boundary_demo.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    # Run graph with initial state
    initial_state = {
        "workflow_id": f"wf_{dataset_id}",
        "dataset_id": dataset_id,
        "current_version": "v0",
        "file_name": "boundary_demo.csv",
        "file_format": "csv",
        "agent_executions": [],
        "workflow_status": "PENDING",
    }

    config = {"configurable": {"thread_id": "test_phase3_thread"}}
    final_state = await graph.ainvoke(initial_state, config=config)

    # Assert workflow reached repair_planning and human_gate_1
    assert final_state["workflow_status"] == "AT_HUMAN_GATE_1"
    assert final_state.get("repair_plan") is not None
    assert "operations" in final_state["repair_plan"]
    assert len(final_state["repair_plan"]["operations"]) > 0

    # Ensure no Phase 4 repair executions occurred
    executed_agents = [ex["agent_name"] for ex in final_state.get("agent_executions", [])]
    assert "RepairPlannerAgent" in executed_agents
    assert "MissingValueAgent" not in executed_agents
    assert "DuplicateAgent" not in executed_agents
    assert "OutlierAgent" not in executed_agents
    assert "EncodingAgent" not in executed_agents
