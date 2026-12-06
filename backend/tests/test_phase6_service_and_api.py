"""Integration tests for Phase 6 Readiness Service and REST API endpoints:
- POST /api/v1/datasets/{id}/readiness
- GET /api/v1/datasets/{id}/readiness-report
- POST /api/v1/datasets/{id}/gate-2
- GET /api/v1/datasets/{id}/gate-2
- GET /api/v1/datasets/{id}/final
- Prerequisite validation and error enforcement
"""

import io

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.enums import HumanGate1Status, HumanGate2Status

client = TestClient(app)


def _upload_execute_and_validate(sample_name: str = "phase6_demo.csv") -> str:
    """Helper to upload a dataset, run repairs, execute, and validate through Phase 5."""
    csv_bytes = (
        b"id,age,income,tier\n"
        b"1,25,50000,Gold\n"
        b"2,30,60000,Silver\n"
        b"3,35,,Gold\n"  # missing income
        b"4,40,80000,Silver\n"
        b"4,40,80000,Silver\n"  # duplicate
    )
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": (sample_name, io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201, up_res.text
    dataset_id = up_res.json()["dataset_id"]

    # Plan
    plan_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert plan_res.status_code == 200, plan_res.text

    # Gate 1 Approve
    gate_res = client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "phase6_runner"},
    )
    assert gate_res.status_code == 200, gate_res.text

    # Execute Repairs -> creates v1
    exec_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")
    assert exec_res.status_code == 200, exec_res.text

    # Validate -> Phase 5
    val_res = client.post(f"/api/v1/datasets/{dataset_id}/validate")
    assert val_res.status_code == 200, val_res.text

    return dataset_id


def test_api_readiness_assessment_and_report_retrieval():
    """Verifies POST /readiness and GET /readiness-report return valid report and scores."""
    dataset_id = _upload_execute_and_validate("readiness_api_test.csv")

    # POST /readiness
    res = client.post(f"/api/v1/datasets/{dataset_id}/readiness")
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["dataset_id"] == dataset_id
    assert data["evaluated_version"] == "v1"
    assert "overall_status" in data
    assert "readiness_score" in data
    assert isinstance(data["checks"], list)
    assert len(data["checks"]) >= 8
    assert "component_scores" in data

    # GET /readiness-report
    get_res = client.get(f"/api/v1/datasets/{dataset_id}/readiness-report")
    assert get_res.status_code == 200, get_res.text
    get_data = get_res.json()
    assert get_data["report_id"] == data["report_id"]
    assert get_data["readiness_score"] == data["readiness_score"]


def test_api_gate2_submission_and_final_dataset():
    """Verifies POST /gate-2, GET /gate-2, and GET /final complete full lifecycle."""
    dataset_id = _upload_execute_and_validate("gate2_api_test.csv")

    # 1. Run readiness
    r_res = client.post(f"/api/v1/datasets/{dataset_id}/readiness")
    assert r_res.status_code == 200, r_res.text

    # 2. Check initial Gate 2 status (PENDING)
    g_res = client.get(f"/api/v1/datasets/{dataset_id}/gate-2")
    assert g_res.status_code == 200, g_res.text
    assert g_res.json()["gate_status"] == HumanGate2Status.PENDING
    assert g_res.json()["is_finalized"] is False

    # 3. GET /final before approval must return 404
    f_early = client.get(f"/api/v1/datasets/{dataset_id}/final")
    assert f_early.status_code == 404

    # 4. POST /gate-2 APPROVE
    app_res = client.post(
        f"/api/v1/datasets/{dataset_id}/gate-2",
        json={
            "decision": HumanGate2Status.APPROVED.value,
            "reviewer_id": "dr_lead_scientist",
            "comments": "Dataset approved for production transformer training.",
            "acknowledged_risks": [],
        },
    )
    assert app_res.status_code == 200, app_res.text
    app_data = app_res.json()
    assert app_data["gate_status"] == HumanGate2Status.APPROVED
    assert app_data["is_finalized"] is True
    assert app_data["final_version_sha256"] is not None

    # 5. GET /gate-2 reflects APPROVED
    g_after = client.get(f"/api/v1/datasets/{dataset_id}/gate-2")
    assert g_after.status_code == 200
    assert g_after.json()["gate_status"] == HumanGate2Status.APPROVED
    assert g_after.json()["is_finalized"] is True

    # 6. GET /final returns finalized snapshot
    f_res = client.get(f"/api/v1/datasets/{dataset_id}/final")
    assert f_res.status_code == 200, f_res.text
    f_data = f_res.json()
    assert f_data["version_tag"] == "vFinal"
    assert f_data["is_final"] is True
    assert f_data["sha256_hash"] == app_data["final_version_sha256"]


def test_api_readiness_prerequisite_enforcement():
    """Verifies that running readiness on an unvalidated dataset returns HTTP 400."""
    csv_bytes = b"id,val\n1,10\n2,20\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("unvalidated.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    # Try running readiness directly on v0 without repairs / validation
    res = client.post(f"/api/v1/datasets/{dataset_id}/readiness")
    assert res.status_code == 400
    assert "requires" in res.json()["detail"].lower()
