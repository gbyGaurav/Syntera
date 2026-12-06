"""Tests for Phase 8 LangGraph workflow integration:
- Verifies StateGraph topology, nodes, and sequential transitions
- Tests execution through finalize -> ml_evaluation -> END
- Tests Gate 2 REJECTED stops before ml_evaluation
"""

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.graph.builder import build_phase8_graph
from app.graph.state import SynteraGraphState


def test_phase8_graph_structure():
    """Verifies that Phase 8 graph compiles and contains all expected nodes including ml_evaluation."""
    graph = build_phase8_graph(checkpointer=MemorySaver())
    assert graph is not None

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
        "ml_evaluation",
    }
    for node in expected_nodes:
        assert node in node_names, f"Node '{node}' missing from Phase 8 graph"


@pytest.mark.asyncio
async def test_phase8_langgraph_approved_execution():
    """Verifies end-to-end execution of Phase 8 graph with Gate 1 APPROVED and Gate 2 APPROVED."""
    graph = build_phase8_graph(checkpointer=MemorySaver())

    initial_state: SynteraGraphState = {
        "workflow_id": "wf_test_phase8_app",
        "dataset_id": "ds_test_p8_app",
        "current_version": "v0",
        "human_gate_1_status": "APPROVED",
        "human_gate_2_status": "APPROVED",
        "repair_iteration": 1,
        "max_repair_iterations": 3,
        "critic_result": {"verdict": "PASS", "risk_score": 0.0},
    }

    config = {"configurable": {"thread_id": "thread_p8_approved"}}
    final_state = await graph.ainvoke(initial_state, config=config)

    assert final_state["workflow_status"] == "EVALUATED"
    assert final_state.get("active_agent") == "DownstreamEvaluator"
    assert final_state.get("is_completed") is True


@pytest.mark.asyncio
async def test_phase8_langgraph_gate2_rejected_execution():
    """Verifies that Gate 2 REJECTED stops at END without running finalize or ml_evaluation."""
    graph = build_phase8_graph(checkpointer=MemorySaver())

    initial_state: SynteraGraphState = {
        "workflow_id": "wf_test_phase8_rej",
        "dataset_id": "ds_test_p8_rej",
        "current_version": "v0",
        "human_gate_1_status": "APPROVED",
        "human_gate_2_status": "REJECTED",
        "repair_iteration": 1,
        "max_repair_iterations": 3,
        "critic_result": {"verdict": "PASS", "risk_score": 0.0},
    }

    config = {"configurable": {"thread_id": "thread_p8_rejected"}}
    final_state = await graph.ainvoke(initial_state, config=config)

    assert final_state["workflow_status"] == "GATE_2_REJECTED"
    assert final_state["workflow_status"] != "EVALUATED"
