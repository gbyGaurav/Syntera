"""Integration tests for Phase 4 API endpoints:
- POST /api/v1/datasets/{dataset_id}/repair-execute
- GET /api/v1/datasets/{dataset_id}/repair-executions
"""

import io

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.enums import HumanGate1Status

client = TestClient(app)


def _upload_and_approve(sample_name: str = "api_repair_test.csv") -> str:
    """Helper to upload a dataset, generate a repair plan, and approve it at Gate 1."""
    csv_bytes = (
        b"id,name,score,tier,dept\n"
        b"1,Alice,85,Gold,Sales\n"
        b"2,Bob,,Silver,Sales\n"
        b"3,Charlie,92,Gold,Engineering\n"
        b"3,Charlie,92,Gold,Engineering\n"  # Duplicate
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
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "test_operator"},
    )
    assert gate_res.status_code == 200, gate_res.text

    return dataset_id


def test_post_repair_execute_success():
    """Verify POST /api/v1/datasets/{dataset_id}/repair-execute executes approved plan and returns summary."""
    dataset_id = _upload_and_approve("exec_success.csv")

    res = client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")
    assert res.status_code == 200, res.text
    summary = res.json()

    assert summary["dataset_id"] == dataset_id
    assert summary["status"] in ("COMPLETED", "PARTIALLY_COMPLETED")
    assert summary["source_version"] == "v0"
    assert summary["resulting_version"] == "v1"
    assert summary["total_operations"] > 0
    assert summary["executed_operations"] > 0
    assert len(summary["operation_results"]) > 0

    # Verify first operation result structure
    first_res = summary["operation_results"][0]
    assert "operation_id" in first_res
    assert "agent_name" in first_res
    assert "success" in first_res
    assert "status" in first_res
    assert "affected_columns" in first_res
    assert "changes_summary" in first_res


def test_post_repair_execute_unapproved_conflict():
    """Verify POST /repair-execute returns 409 Conflict if Gate 1 was not approved."""
    csv_bytes = b"id,val\n1,10\n2,20\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("unapproved.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    dataset_id = up_res.json()["dataset_id"]
    client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")

    # Call execute without Gate 1 approval -> 409
    res = client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")
    assert res.status_code == 409
    assert "blocked" in res.json()["detail"].lower()


def test_post_repair_execute_not_found():
    """Verify 404 response for nonexistent dataset."""
    res = client.post("/api/v1/datasets/nonexistent_ds_999/repair-execute")
    assert res.status_code == 404


def test_get_repair_executions_history():
    """Verify GET /api/v1/datasets/{dataset_id}/repair-executions retrieves versions and telemetry."""
    dataset_id = _upload_and_approve("history_test.csv")
    client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")

    res = client.get(f"/api/v1/datasets/{dataset_id}/repair-executions")
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["dataset_id"] == dataset_id
    assert data["current_version"] == "v1"
    assert len(data["versions"]) >= 2
    tags = [v["version_tag"] for v in data["versions"]]
    assert "v0" in tags
    assert "v1" in tags
    assert data["telemetry_count"] > 0
