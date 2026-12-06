"""Integration tests for Phase 3 REST API endpoints:
- POST /api/v1/datasets/{dataset_id}/repair-plan
- GET /api/v1/datasets/{dataset_id}/repair-plan
- POST /api/v1/datasets/{dataset_id}/gate-1
- GET /api/v1/datasets/{dataset_id}/gate-1
"""

import io

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.enums import HumanGate1Status

client = TestClient(app)


def _upload_dataset(name: str = "api_test.csv") -> str:
    """Helper to upload a dataset and return its dataset_id."""
    csv_bytes = (
        b"id,name,score,tier,country\n"
        b"1,Alpha,85,Gold,US\n"
        b"2,Beta,,Silver,US\n"
        b"3,Gamma,92,Gold,US\n"
        b"4,Delta,12,Bronze,US\n"
        b"4,Delta,12,Bronze,US\n"
    )
    res = client.post(
        "/api/v1/datasets/upload",
        files={"file": (name, io.BytesIO(csv_bytes), "text/csv")},
    )
    assert res.status_code == 201, res.text
    return res.json()["dataset_id"]


def test_post_repair_plan_success():
    """Verify POST /datasets/{dataset_id}/repair-plan generates and persists a valid plan."""
    dataset_id = _upload_dataset("plan_gen_test.csv")

    res = client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["dataset_id"] == dataset_id
    assert data["status"] == HumanGate1Status.PENDING.value
    assert data["total_operations"] > 0
    assert "operations" in data
    assert len(data["operations"]) == data["total_operations"]

    # Verify first operation has explainability structure
    op = data["operations"][0]
    assert "operation_id" in op
    assert "quality_dimension" in op
    assert "operation_type" in op
    assert "strategy" in op
    assert "reason" in op
    assert "evidence" in op
    assert "risk_level" in op
    assert "expected_effect" in op
    assert "alternatives" in op


def test_post_repair_plan_not_found():
    """Verify 404 response when generating a plan for a nonexistent dataset."""
    res = client.post("/api/v1/datasets/nonexistent_dataset_id_123/repair-plan")
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()


def test_get_repair_plan():
    """Verify GET /datasets/{dataset_id}/repair-plan retrieves previously generated plan."""
    dataset_id = _upload_dataset("plan_retrieve_test.csv")

    # Before generating plan -> 404
    res_before = client.get(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert res_before.status_code == 404
    assert "has not been generated yet" in res_before.json()["detail"].lower()

    # Generate plan
    client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")

    # After generating plan -> 200
    res_after = client.get(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert res_after.status_code == 200
    plan = res_after.json()
    assert plan["dataset_id"] == dataset_id
    assert plan["total_operations"] > 0


def test_gate1_status_before_decision():
    """Verify GET /datasets/{dataset_id}/gate-1 returns has_decision=False before operator input."""
    dataset_id = _upload_dataset("gate1_pending_test.csv")
    client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")

    res = client.get(f"/api/v1/datasets/{dataset_id}/gate-1")
    assert res.status_code == 200
    data = res.json()
    assert data["dataset_id"] == dataset_id
    assert data["gate_number"] == 1
    assert data["has_decision"] is False
    assert data["status"] == HumanGate1Status.PENDING.value


def test_post_gate1_decision_approve():
    """Verify POST /datasets/{dataset_id}/gate-1 approves plan and GET reflects decision."""
    dataset_id = _upload_dataset("gate1_approve_api.csv")
    client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")

    payload = {
        "decision": HumanGate1Status.APPROVED.value,
        "reviewer_id": "api_tester",
        "comments": "Approved via automated API test.",
    }
    res = client.post(f"/api/v1/datasets/{dataset_id}/gate-1", json=payload)
    assert res.status_code == 200
    result = res.json()
    assert result["status"] == "APPROVED"
    assert result["dataset_id"] == dataset_id
    assert "approval_id" in result

    # Check GET status endpoint
    status_res = client.get(f"/api/v1/datasets/{dataset_id}/gate-1")
    assert status_res.status_code == 200
    stat = status_res.json()
    assert stat["has_decision"] is True
    assert stat["status"] == "APPROVED"
    assert stat["reviewer_id"] == "api_tester"
    assert stat["comments"] == "Approved via automated API test."


def test_post_gate1_decision_modified_with_overrides():
    """Verify POST /datasets/{dataset_id}/gate-1 supports per-operation overrides."""
    dataset_id = _upload_dataset("gate1_modify_api.csv")
    plan_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    plan = plan_res.json()
    first_op_id = plan["operations"][0]["operation_id"]

    payload = {
        "decision": HumanGate1Status.MODIFIED.value,
        "reviewer_id": "senior_architect",
        "comments": "Applying specialized override to first operation.",
        "modifications": [
            {
                "recommendation_id": first_op_id,
                "action": HumanGate1Status.APPROVED.value,
                "override_strategy": "custom_imputation",
                "override_parameters": {"custom_k": 7},
                "comments": "Switched to custom k=7 imputation.",
            }
        ],
    }
    res = client.post(f"/api/v1/datasets/{dataset_id}/gate-1", json=payload)
    assert res.status_code == 200
    assert res.json()["status"] == "MODIFIED"

    # Verify plan shows updated parameters
    updated_plan_res = client.get(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert updated_plan_res.status_code == 200
    updated_plan = updated_plan_res.json()
    first_op = updated_plan["operations"][0]
    assert first_op["strategy"] == "custom_imputation"
    assert first_op["proposed_parameters"] == {"custom_k": 7}


def test_post_gate1_invalid_decision():
    """Verify 400 error on invalid Gate 1 decision."""
    dataset_id = _upload_dataset("gate1_bad_decision.csv")
    client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")

    payload = {
        "decision": "INVALID_DECISION_VALUE",
        "reviewer_id": "tester",
    }
    res = client.post(f"/api/v1/datasets/{dataset_id}/gate-1", json=payload)
    assert res.status_code == 422 or res.status_code == 400
