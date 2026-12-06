"""Tests for Phase 4 LangGraph integration and Human Gate 1 conditional routing:
- Human Gate 1 REJECTED -> stops at END, no repair execution occurs.
- Human Gate 1 APPROVED -> routes to repair_execution_node, executes approved plan, creates v1.
"""

import io

import pytest
from fastapi.testclient import TestClient

from app.graph.builder import build_phase4_graph
from app.graph.state import SynteraGraphState
from app.main import app
from app.schemas.enums import HumanGate1Status

client = TestClient(app)


def _setup_dataset(sample_name: str = "langgraph_phase4.csv") -> str:
    """Helper to upload a dataset and prepare plan."""
    csv_bytes = (
        b"id,name,score,tier\n"
        b"1,Alice,85,Gold\n"
        b"2,Bob,,Silver\n"
        b"3,Charlie,92,Gold\n"
        b"3,Charlie,92,Gold\n"  # Duplicate
    )
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": (sample_name, io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    # Generate plan
    plan_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert plan_res.status_code == 200

    return dataset_id


@pytest.mark.asyncio
async def test_phase4_langgraph_gate1_rejected_terminates():
    """Verify that when Human Gate 1 is REJECTED, the workflow terminates at END
    and never reaches repair_execution.
    """
    dataset_id = _setup_dataset("lg_rejected.csv")

    # Reject plan at Gate 1
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.REJECTED.value, "comments": "Rejected by operator."},
    )

    graph = build_phase4_graph()
    initial_state: SynteraGraphState = {
        "workflow_id": f"wf_{dataset_id}",
        "dataset_id": dataset_id,
        "current_version": "v0",
        "human_gate_1_status": "REJECTED",
        "agent_executions": [],
        "workflow_status": "PENDING",
    }

    config = {"configurable": {"thread_id": f"thread_{dataset_id}"}}
    final_state = await graph.ainvoke(initial_state, config=config)

    # Workflow must have stopped after human_gate_1 without executing repairs
    assert final_state.get("workflow_status") == "AT_HUMAN_GATE_1"
    assert final_state.get("current_version") == "v0"
    assert "repair_execution_summary" not in final_state


@pytest.mark.asyncio
async def test_phase4_langgraph_gate1_approved_executes():
    """Verify that when Human Gate 1 is APPROVED, the workflow routes to repair_execution,
    executes repairs, and produces v1.
    """
    dataset_id = _setup_dataset("lg_approved.csv")

    # Approve plan at Gate 1
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "lg_tester"},
    )

    graph = build_phase4_graph()
    initial_state: SynteraGraphState = {
        "workflow_id": f"wf_{dataset_id}",
        "dataset_id": dataset_id,
        "current_version": "v0",
        "human_gate_1_status": "APPROVED",
        "agent_executions": [],
        "workflow_status": "PENDING",
    }

    config = {"configurable": {"thread_id": f"thread_{dataset_id}"}}
    final_state = await graph.ainvoke(initial_state, config=config)

    # Workflow must have executed repairs and produced v1
    assert final_state.get("workflow_status") == "REPAIRS_EXECUTED"
    assert final_state.get("current_version") == "v1"
    assert final_state.get("repair_execution_summary") is not None
    summary = final_state["repair_execution_summary"]
    assert summary["executed_operations"] > 0
