"""Tests for Phase 6 LangGraph workflow integration:
- Verifies StateGraph topology, nodes, and conditional edges
- Tests Critic PASS -> ml_readiness -> human_gate_2 -> finalize -> END
- Tests Gate 2 REJECT -> END
- Tests Gate 2 REQUEST_CHANGES -> END
- Tests Gate 2 PENDING -> AWAITING_GATE_2 -> END
- Verifies no infinite loops and proper state termination
"""

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.graph.builder import (
    build_phase6_graph,
    route_critic_phase6,
    route_gate_2,
)
from app.graph.state import SynteraGraphState


def test_phase6_graph_structure():
    """Verifies that Phase 6 graph compiles and contains all expected nodes."""
    graph = build_phase6_graph(checkpointer=MemorySaver())
    assert graph is not None

    # Inspect nodes in compiled graph
    node_names = set(graph.nodes.keys())
    expected_nodes = {
        "ingestion",
        "profiling",
        "quality_assessment",
        "repair_planning",
        "human_gate_1",
        "repair_execution",
        "validation",
        "critic",
        "ml_readiness",
        "human_gate_2",
        "finalize",
    }
    for node in expected_nodes:
        assert node in node_names, f"Node '{node}' missing from Phase 6 graph"


def test_route_critic_phase6():
    """Verifies routing logic from Critic to ML Readiness or Replan/Escalate."""
    # Critic PASS -> routes to ml_readiness
    state_pass: SynteraGraphState = {
        "critic_result": {"verdict": "PASS", "risk_score": 5.0},
        "repair_iteration": 1,
        "max_repair_iterations": 3,
    }
    assert route_critic_phase6(state_pass) == "ml_readiness"

    # Critic WARNING -> routes to ml_readiness
    state_warn: SynteraGraphState = {
        "critic_result": {"verdict": "WARNING", "risk_score": 25.0},
        "repair_iteration": 1,
        "max_repair_iterations": 3,
    }
    assert route_critic_phase6(state_warn) == "ml_readiness"

    # Critic FAIL with iteration < max -> routes to repair_planning
    state_fail_retry: SynteraGraphState = {
        "critic_result": {"verdict": "FAIL", "risk_score": 60.0},
        "repair_iteration": 1,
        "max_repair_iterations": 3,
    }
    assert route_critic_phase6(state_fail_retry) == "repair_planning"

    # Critic FAIL with iteration >= max -> routes to END (escalated)
    state_fail_max: SynteraGraphState = {
        "critic_result": {"verdict": "FAIL", "risk_score": 85.0},
        "repair_iteration": 3,
        "max_repair_iterations": 3,
    }
    assert route_critic_phase6(state_fail_max) == "END"


def test_route_gate_2():
    """Verifies routing logic from Human Gate 2."""
    state_approved: SynteraGraphState = {"human_gate_2_status": "APPROVED"}
    assert route_gate_2(state_approved) == "finalize"

    state_rejected: SynteraGraphState = {"human_gate_2_status": "REJECTED"}
    assert route_gate_2(state_rejected) == "END"

    state_changes: SynteraGraphState = {"human_gate_2_status": "REQUEST_CHANGES"}
    assert route_gate_2(state_changes) == "END"

    state_pending: SynteraGraphState = {"human_gate_2_status": "PENDING"}
    assert route_gate_2(state_pending) == "END"

    # Critic FAIL strictly blocks routing to finalize even if APPROVED
    state_critic_fail: SynteraGraphState = {
        "human_gate_2_status": "APPROVED",
        "critic_result": {"verdict": "FAIL"},
    }
    assert route_gate_2(state_critic_fail) == "END"


@pytest.mark.asyncio
async def test_phase6_langgraph_approved_execution():
    """Verifies end-to-end execution of Phase 6 graph with Gate 1 APPROVED and Gate 2 APPROVED."""
    graph = build_phase6_graph(checkpointer=MemorySaver())

    initial_state: SynteraGraphState = {
        "workflow_id": "wf_test_phase6_app",
        "dataset_id": "ds_test_p6_app",
        "current_version": "v0",
        "human_gate_1_status": "APPROVED",
        "human_gate_2_status": "APPROVED",
        "repair_iteration": 1,
        "max_repair_iterations": 3,
        "critic_result": {"verdict": "PASS", "risk_score": 0.0},
    }

    config = {"configurable": {"thread_id": "thread_p6_approved"}}
    final_state = await graph.ainvoke(initial_state, config=config)

    assert final_state["workflow_status"] == "FINALIZED"
    assert final_state.get("is_completed") is True
    assert final_state.get("final_version_id") is not None


@pytest.mark.asyncio
async def test_phase6_langgraph_rejected_execution():
    """Verifies that Gate 2 REJECTED stops at END without running finalization."""
    graph = build_phase6_graph(checkpointer=MemorySaver())

    initial_state: SynteraGraphState = {
        "workflow_id": "wf_test_phase6_rej",
        "dataset_id": "ds_test_p6_rej",
        "current_version": "v0",
        "human_gate_1_status": "APPROVED",
        "human_gate_2_status": "REJECTED",
        "repair_iteration": 1,
        "max_repair_iterations": 3,
        "critic_result": {"verdict": "PASS", "risk_score": 0.0},
    }

    config = {"configurable": {"thread_id": "thread_p6_rejected"}}
    final_state = await graph.ainvoke(initial_state, config=config)

    assert final_state["workflow_status"] == "GATE_2_REJECTED"
    assert final_state.get("workflow_status") != "FINALIZED"


@pytest.mark.asyncio
async def test_phase6_langgraph_request_changes_execution():
    """Verifies that Gate 2 REQUEST_CHANGES stops at END without running finalization."""
    graph = build_phase6_graph(checkpointer=MemorySaver())

    initial_state: SynteraGraphState = {
        "workflow_id": "wf_test_phase6_changes",
        "dataset_id": "ds_test_p6_changes",
        "current_version": "v0",
        "human_gate_1_status": "APPROVED",
        "human_gate_2_status": "REQUEST_CHANGES",
        "repair_iteration": 1,
        "max_repair_iterations": 3,
        "critic_result": {"verdict": "PASS", "risk_score": 0.0},
    }

    config = {"configurable": {"thread_id": "thread_p6_changes"}}
    final_state = await graph.ainvoke(initial_state, config=config)

    assert final_state["workflow_status"] == "GATE_2_REQUEST_CHANGES"
    assert final_state.get("workflow_status") != "FINALIZED"
