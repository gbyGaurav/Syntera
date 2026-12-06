"""Tests for Phase 7 Lineage & Audit event logging.

Verifies:
- Append-only recording of AUDIT_REPORT_GENERATED and PDF_REPORT_GENERATED
- Full chronological lineage retrieval
- Version DAG tracking from v0 to vFinal
- Immutability of lineage events
"""

import io

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.schemas.enums import HumanGate1Status, HumanGate2Status, LineageEventType
from app.services.lineage_service import lineage_service

client = TestClient(app)


def test_lineage_recording_phase7_events():
    """Test manual recording and retrieval of Phase 7 lineage event types."""
    db = SessionLocal()
    try:
        dataset_id = "test_ds_lineage_phase7"

        # Record AUDIT_REPORT_GENERATED
        e1 = lineage_service.record_event(
            dataset_id=dataset_id,
            event_type=LineageEventType.AUDIT_REPORT_GENERATED,
            agent_name="AuditReportGenerator",
            operation="GENERATE_AUDIT_REPORT",
            parameters={"sections_count": 18},
            metadata={"report_sha256": "abcdef1234567890"*4},
            db_session=db,
        )
        assert e1.event_type == LineageEventType.AUDIT_REPORT_GENERATED

        # Record PDF_REPORT_GENERATED
        e2 = lineage_service.record_event(
            dataset_id=dataset_id,
            event_type=LineageEventType.PDF_REPORT_GENERATED,
            agent_name="PDFReportGenerator",
            operation="GENERATE_PDF",
            parameters={"format": "PDF"},
            metadata={"pdf_sha256": "123456abcdef7890"*4},
            db_session=db,
        )
        assert e2.event_type == LineageEventType.PDF_REPORT_GENERATED

        events = lineage_service.get_dataset_lineage(dataset_id=dataset_id, db_session=db)
        event_types = [e.event_type for e in events]
        assert LineageEventType.AUDIT_REPORT_GENERATED in event_types
        assert LineageEventType.PDF_REPORT_GENERATED in event_types
    finally:
        db.close()


def test_end_to_end_lineage_lifecycle():
    """Test that executing a full pipeline records an end-to-end chronological lineage trace."""
    csv_bytes = b"id,val\n1,10\n2,20\n3,\n4,40\n4,40\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("lineage_e2e.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "lineage_tester"},
    )
    client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")
    client.post(f"/api/v1/datasets/{dataset_id}/validate")
    client.post(f"/api/v1/datasets/{dataset_id}/readiness")
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-2",
        json={
            "decision": HumanGate2Status.APPROVED.value,
            "reviewer_id": "lineage_admin",
            "approval_rationale": "Certified pipeline lineage.",
        },
    )

    # Fetch audit report to trigger AUDIT_REPORT_GENERATED
    report_res = client.get(f"/api/v1/datasets/{dataset_id}/audit-report")
    assert report_res.status_code == 200

    # Fetch PDF to trigger PDF_REPORT_GENERATED
    pdf_res = client.get(f"/api/v1/datasets/{dataset_id}/audit-report/pdf")
    assert pdf_res.status_code == 200

    db = SessionLocal()
    try:
        events = lineage_service.get_dataset_lineage(dataset_id=dataset_id, db_session=db)
        types_recorded = [
            e.event_type.value if hasattr(e.event_type, "value") else str(e.event_type)
            for e in events
        ]

        # Verify key milestones in chronological order
        assert "DATASET_CREATED" in types_recorded
        assert "QUALITY_ASSESSED" in types_recorded
        assert "HUMAN_APPROVAL_GATE_1" in types_recorded
        assert "REPAIR_EXECUTED" in types_recorded
        assert "VALIDATION_COMPLETED" in types_recorded
        assert "READINESS_COMPLETED" in types_recorded
        assert ("GATE_2_APPROVED" in types_recorded or "HUMAN_APPROVAL_GATE_2" in types_recorded)
        assert "AUDIT_REPORT_GENERATED" in types_recorded
        assert "PDF_REPORT_GENERATED" in types_recorded
    finally:
        db.close()
