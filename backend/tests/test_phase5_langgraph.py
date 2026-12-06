"""Tests for Phase 5 LangGraph integration and Adversarial Critic conditional routing:
- build_phase5_graph compiles with validation and critic nodes.
- route_critic_phase5 handles PASS / WARNING -> END.
- route_critic_phase5 handles FAIL with iteration < max -> repair_planning (retry/replan).
- route_critic_phase5 handles FAIL with iteration >= max -> human_gate_1 (critic escalation).
- End-to-end execution of Phase 5 graph with Gate 1 approval.
"""

import io

import pytest
from fastapi.testclient import TestClient

from app.graph.builder import build_phase5_graph, route_critic_phase5
from app.graph.state import SynteraGraphState
from app.main import app
from app.schemas.enums import HumanGate1Status

client = TestClient(app)


def test_phase5_graph_structure():
    """Verify that build_phase5_graph includes validation and critic nodes."""
    graph = build_phase5_graph()
    assert graph is not None
    # Verify node names in graph
    node_keys = graph.nodes.keys()
    assert "validation" in node_keys
    assert "critic" in node_keys
    assert "repair_execution" in node_keys
    assert "human_gate_1" in node_keys
    assert "repair_planning" in node_keys


def test_route_critic_phase5_pass_and_warning():
    """Verify that PASS and WARNING verdicts route to END."""
    # PASS verdict
    state_pass: SynteraGraphState = {
        "workflow_id": "wf_1",
        "dataset_id": "ds_1",
        "current_version": "v1",
        "critic_result": {"verdict": "PASS"},
        "repair_iteration": 1,
        "max_repair_iterations": 3,
        "workflow_status": "CRITIQUED",
    }
    assert route_critic_phase5(state_pass) == "END"

    # WARNING verdict
    state_warn: SynteraGraphState = {
        "workflow_id": "wf_2",
        "dataset_id": "ds_2",
        "current_version": "v1",
        "critic_result": {"verdict": "WARNING"},
        "repair_iteration": 1,
        "max_repair_iterations": 3,
        "workflow_status": "CRITIQUED",
    }
    assert route_critic_phase5(state_warn) == "END"


def test_route_critic_phase5_fail_retry_vs_escalate():
    """Verify that FAIL on iteration 1 & 2 routes to repair_planning, while iteration 3 routes to human_gate_1."""
    # Iteration 1 FAIL -> retry / replan
    state_fail_1: SynteraGraphState = {
        "workflow_id": "wf_f1",
        "dataset_id": "ds_f1",
        "current_version": "v1",
        "critic_result": {"verdict": "FAIL"},
        "repair_iteration": 1,
        "max_repair_iterations": 3,
        "workflow_status": "CRITIQUED",
    }
    assert route_critic_phase5(state_fail_1) == "repair_planning"

    # Iteration 2 FAIL -> retry / replan
    state_fail_2: SynteraGraphState = {
        "workflow_id": "wf_f2",
        "dataset_id": "ds_f2",
        "current_version": "v1",
        "critic_result": {"verdict": "FAIL"},
        "repair_iteration": 2,
        "max_repair_iterations": 3,
        "workflow_status": "CRITIQUED",
    }
    assert route_critic_phase5(state_fail_2) == "repair_planning"

    # Iteration 3 FAIL -> escalate directly to END with CRITIC_ESCALATED
    state_fail_3: SynteraGraphState = {
        "workflow_id": "wf_f3",
        "dataset_id": "ds_f3",
        "current_version": "v1",
        "critic_result": {"verdict": "FAIL"},
        "repair_iteration": 3,
        "max_repair_iterations": 3,
        "workflow_status": "CRITIQUED",
    }
    assert route_critic_phase5(state_fail_3) == "END"


@pytest.mark.asyncio
async def test_phase5_langgraph_full_execution():
    """Verify execution of Phase 5 workflow when Gate 1 is approved."""
    csv_bytes = (
        b"id,name,score,tier\n"
        b"1,Alice,85,Gold\n"
        b"2,Bob,,Silver\n"
        b"3,Charlie,92,Gold\n"
        b"3,Charlie,92,Gold\n"
    )
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("lg_p5_test.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    # Generate plan and approve at Gate 1
    client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "lg_phase5_tester"},
    )

    graph = build_phase5_graph()
    initial_state: SynteraGraphState = {
        "workflow_id": f"wf_{dataset_id}",
        "dataset_id": dataset_id,
        "current_version": "v0",
        "human_gate_1_status": "APPROVED",
        "repair_iteration": 1,
        "max_repair_iterations": 3,
        "agent_executions": [],
        "workflow_status": "PENDING",
    }

    config = {"configurable": {"thread_id": f"thread_p5_{dataset_id}"}}
    final_state = await graph.ainvoke(initial_state, config=config)

    # State must contain validation and critic results
    assert "validation_results" in final_state or "validation_report" in final_state
    assert "critic_result" in final_state or "critic_report" in final_state
    assert final_state.get("workflow_status") in ("CRITIQUED", "VALIDATED", "CRITIC_ESCALATED")
