"""Integration tests for Phase 7 REST API endpoints:
- GET /api/v1/datasets/{id}/audit-report
- GET /api/v1/datasets/{id}/audit-report/pdf
- GET /api/v1/datasets/{id}/lineage
- GET /api/v1/datasets/{id}/audit-events
"""

import io

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.enums import HumanGate1Status, HumanGate2Status

client = TestClient(app)


def _setup_api_dataset(name: str = "api_test.csv") -> str:
    """Helper to upload and process a dataset through Gate 2."""
    csv_bytes = b"feature_a,feature_b\n1,10\n2,\n3,30\n3,30\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": (name, io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "api_operator"},
    )
    client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")
    client.post(f"/api/v1/datasets/{dataset_id}/validate")
    client.post(f"/api/v1/datasets/{dataset_id}/readiness")
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-2",
        json={
            "decision": HumanGate2Status.APPROVED.value,
            "reviewer_id": "api_approver",
            "approval_rationale": "API verification complete.",
        },
    )
    return dataset_id


def test_api_get_audit_report():
    """Test GET /datasets/{id}/audit-report."""
    dataset_id = _setup_api_dataset("audit_api.csv")

    res = client.get(f"/api/v1/datasets/{dataset_id}/audit-report")
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["dataset_id"] == dataset_id
    assert "report_id" in data
    assert len(data["report_sha256"]) == 64
    assert data["executive_summary"]["pipeline_status"] in ("FINALIZED", "COMPLETED_APPROVED", "GATE_2_APPROVED")
    assert "initial_profile" in data
    assert "initial_quality" in data
    assert "repair_plan" in data
    assert "gate_1" in data
    assert "validation" in data
    assert "critic" in data
    assert "readiness" in data
    assert "gate_2" in data
    assert "final_certification" in data
    assert "cryptographic_audit" in data


def test_api_get_audit_report_pdf():
    """Test GET /datasets/{id}/audit-report/pdf."""
    dataset_id = _setup_api_dataset("pdf_api.csv")

    res = client.get(f"/api/v1/datasets/{dataset_id}/audit-report/pdf")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert "attachment" in res.headers.get("content-disposition", "")
    assert len(res.content) > 1000
    assert res.content.startswith(b"%PDF-")


def test_api_get_lineage():
    """Test GET /datasets/{id}/lineage."""
    dataset_id = _setup_api_dataset("lineage_api.csv")

    res = client.get(f"/api/v1/datasets/{dataset_id}/lineage")
    assert res.status_code == 200
    data = res.json()

    assert data["dataset_id"] == dataset_id
    assert data["total_events"] > 0
    assert isinstance(data["versions"], list)
    assert len(data["versions"]) >= 2  # v0 and v1/vFinal
    assert isinstance(data["events"], list)
    assert len(data["events"]) >= 5


def test_api_get_audit_events():
    """Test GET /datasets/{id}/audit-events."""
    dataset_id = _setup_api_dataset("events_api.csv")

    res = client.get(f"/api/v1/datasets/{dataset_id}/audit-events")
    assert res.status_code == 200
    events = res.json()

    assert isinstance(events, list)
    assert len(events) > 0
    first = events[0]
    assert "id" in first
    assert "event_type" in first
    assert "agent_name" in first
    assert "timestamp" in first


def test_api_phase7_not_found():
    """Test 404 behavior for non-existent datasets."""
    non_existent = "ds_non_existent_12345"

    assert client.get(f"/api/v1/datasets/{non_existent}/audit-report").status_code == 404
    assert client.get(f"/api/v1/datasets/{non_existent}/audit-report/pdf").status_code == 404
    assert client.get(f"/api/v1/datasets/{non_existent}/lineage").status_code == 404
    assert client.get(f"/api/v1/datasets/{non_existent}/audit-events").status_code == 404
