import pytest

from app.graph.builder import (
    build_syntera_graph,
    route_critic,
    route_gate_1,
    route_gate_2,
)
from app.graph.state import SynteraGraphState


def test_graph_compilation():
    """Verify that LangGraph workflow compiles cleanly."""
    graph = build_syntera_graph()
    assert graph is not None


def test_routing_gate_1():
    """Test routing decisions at Human Gate 1."""
    # When Approved -> proceed to repair execution
    state_approved: SynteraGraphState = {"human_gate_1_status": "APPROVED"}
    assert route_gate_1(state_approved) == "repair_execution"

    # When Modified -> proceed to repair execution
    state_modified: SynteraGraphState = {"human_gate_1_status": "MODIFIED"}
    assert route_gate_1(state_modified) == "repair_execution"

    # When Rejected -> terminate at END
    state_rejected: SynteraGraphState = {"human_gate_1_status": "REJECTED"}
    assert route_gate_1(state_rejected) == "END"


def test_routing_critic():
    """Test routing decisions for Critic Agent results (Pass vs Loop vs Escalation)."""
    # 1. Critic PASS -> proceed to ml_readiness
    state_pass: SynteraGraphState = {
        "critic_result": {"verdict": "PASS", "risk_score": 10.0},
        "repair_iteration": 0,
        "max_repair_iterations": 3,
    }
    assert route_critic(state_pass) == "ml_readiness"

    # 2. Critic WARNING -> proceed to ml_readiness
    state_warning: SynteraGraphState = {
        "critic_result": {"verdict": "WARNING", "risk_score": 25.0},
        "repair_iteration": 0,
        "max_repair_iterations": 3,
    }
    assert route_critic(state_warning) == "ml_readiness"

    # 3. Critic FAIL with iteration < 3 -> loop back to repair_planning
    state_fail_loop: SynteraGraphState = {
        "critic_result": {"verdict": "FAIL", "risk_score": 65.0},
        "repair_iteration": 1,
        "max_repair_iterations": 3,
    }
    assert route_critic(state_fail_loop) == "repair_planning"

    # 4. Critic FAIL with iteration >= 3 -> escalate to Human Gate 1 (Stop infinite loop!)
    state_fail_escalate: SynteraGraphState = {
        "critic_result": {"verdict": "FAIL", "risk_score": 65.0},
        "repair_iteration": 3,
        "max_repair_iterations": 3,
    }
    assert route_critic(state_fail_escalate) == "human_gate_1"


def test_routing_gate_2():
    """Test routing decisions at Human Gate 2."""
    # When Approved -> proceed to finalize (create v_final)
    state_approved: SynteraGraphState = {"human_gate_2_status": "APPROVED"}
    assert route_gate_2(state_approved) == "finalize"

    # When Rejected -> preserve candidate version, do not finalize, end cycle
    state_rejected: SynteraGraphState = {"human_gate_2_status": "REJECTED"}
    assert route_gate_2(state_rejected) == "END"


@pytest.mark.asyncio
async def test_graph_execution_flow():
    """Test step execution through the graph up to Human Gate 1."""
    graph = build_syntera_graph()

    initial_state: SynteraGraphState = {
        "workflow_id": "wf_test_001",
        "dataset_id": "ds_test_001",
        "original_file_path": "/data/test.csv",
        "repair_iteration": 0,
        "max_repair_iterations": 3,
        "human_gate_1_status": "APPROVED",
        "human_gate_2_status": "APPROVED",
    }

    config = {"configurable": {"thread_id": "test_thread_1"}}
    final_output = await graph.ainvoke(initial_state, config=config)

    assert final_output["workflow_status"] == "COMPLETED"
    assert final_output["current_version"] == "vFinal"
    assert final_output["is_completed"] is True
