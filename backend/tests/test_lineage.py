from app.schemas.enums import LineageEventType
from app.services.lineage_service import LineageService


def test_lineage_event_recording():
    """Test append-only lineage recording and retrieval."""
    service = LineageService()
    dataset_id = "ds_lineage_01"

    # Event 1: Dataset creation
    e1 = service.record_event(
        dataset_id=dataset_id,
        event_type=LineageEventType.DATASET_CREATED,
        agent_name="OrchestratorAgent",
        operation="INGEST",
        resulting_version_id="ver_v0",
    )
    assert e1.dataset_id == dataset_id
    assert e1.resulting_version_id == "ver_v0"

    # Event 2: Quality assessed
    e2 = service.record_event(
        dataset_id=dataset_id,
        event_type=LineageEventType.QUALITY_ASSESSED,
        agent_name="QualityAssessmentAgent",
        operation="ASSESS_QUALITY",
        source_version_id="ver_v0",
        parameters={"completeness_score": 82.5},
    )
    assert e2.source_version_id == "ver_v0"

    # Event 3: Human Gate 1 approval
    e3 = service.record_event(
        dataset_id=dataset_id,
        event_type=LineageEventType.HUMAN_APPROVAL_GATE_1,
        agent_name="HumanOperator",
        operation="APPROVE_PLAN",
        source_version_id="ver_v0",
        parameters={"decision": "APPROVED"},
    )
    assert e3.event_type == LineageEventType.HUMAN_APPROVAL_GATE_1

    # Retrieve all lineage for dataset
    history = service.get_dataset_lineage(dataset_id)
    assert len(history) == 3
    assert history[0].event_type == LineageEventType.DATASET_CREATED
    assert history[1].event_type == LineageEventType.QUALITY_ASSESSED
    assert history[2].event_type == LineageEventType.HUMAN_APPROVAL_GATE_1
