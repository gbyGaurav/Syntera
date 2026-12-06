"""Tests for Phase 2 Lineage and Telemetry tracking during ingestion, profiling, and assessment."""

import io

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.graph.builder import build_phase2_graph
from app.main import app
from app.models.db_models import AgentExecutionModel, LineageEventModel
from app.schemas.state import WorkflowState
from app.services.lineage_service import lineage_service

client = TestClient(app)


def test_lineage_events_created_via_api():
    """Verify that IngestionService, ProfilerAgent, and QualityAssessmentAgent record lineage in DB."""
    csv_content = b"col_a,col_b\n10,20\n30,40\n"

    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("lineage_test.csv", io.BytesIO(csv_content), "text/csv")},
    )
    assert response.status_code == 201
    dataset_id = response.json()["dataset_id"]

    db = SessionLocal()
    try:
        events = lineage_service.get_dataset_lineage(dataset_id=dataset_id, db_session=db)
        event_types = [e.event_type.value for e in events]

        assert "DATASET_CREATED" in event_types
        assert "PROFILE_GENERATED" in event_types
        assert "QUALITY_ASSESSED" in event_types

        # Verify lineage event details
        profile_event = next(e for e in events if e.event_type.value == "PROFILE_GENERATED")
        assert profile_event.agent_name == "DataProfilingAgent"
        assert profile_event.metadata.get("column_count") == 2
        assert profile_event.metadata.get("row_count") == 2

        quality_event = next(e for e in events if e.event_type.value == "QUALITY_ASSESSED")
        assert quality_event.agent_name == "QualityAssessmentAgent"
        assert "overall_score" in quality_event.metadata

        # Verify DB records
        db_records = (
            db.query(LineageEventModel)
            .filter(LineageEventModel.dataset_id == dataset_id)
            .all()
        )
        assert len(db_records) >= 3

        # Verify Agent Execution Telemetry DB records
        telemetry_records = (
            db.query(AgentExecutionModel)
            .filter(AgentExecutionModel.agent_name.in_(["DataProfilingAgent", "QualityAssessmentAgent"]))
            .all()
        )
        assert len(telemetry_records) >= 2
    finally:
        db.close()


@pytest.mark.asyncio
async def test_langgraph_phase2_execution_telemetry():
    """Verify LangGraph Phase 2 graph records execution telemetry in WorkflowState."""
    csv_content = b"x,y\n1,2\n3,4\n"
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("graph_test.csv", io.BytesIO(csv_content), "text/csv")},
    )
    assert response.status_code == 201
    dataset_id = response.json()["dataset_id"]
    version_id = response.json()["version_id"]

    graph = build_phase2_graph()
    initial_state = WorkflowState(
        workflow_id="wf_test_telemetry",
        dataset_id=dataset_id,
        original_file_path="graph_test.csv",
        current_version_id=version_id,
        current_version="v0",
    )

    final_state_dict = await graph.ainvoke(
        initial_state.model_dump(),
        config={"configurable": {"thread_id": "test_thread_telemetry"}},
    )
    assert final_state_dict["profile"] is not None
    assert final_state_dict["quality_report"] is not None

    agent_executions = final_state_dict.get("agent_executions", [])
    executed_agent_names = [ex["agent_name"] for ex in agent_executions]

    assert "DataProfilingAgent" in executed_agent_names
    assert "QualityAssessmentAgent" in executed_agent_names

    for ex in agent_executions:
        assert ex["status"] == "SUCCESS"
        assert ex["duration_ms"] >= 0
