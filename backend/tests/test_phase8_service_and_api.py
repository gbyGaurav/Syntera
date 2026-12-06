"""Integration tests for Phase 8 Downstream ML Evaluation Service and REST API endpoints:
- Prerequisite validation (cannot evaluate before Gate 2 / vFinal exists)
- POST /api/v1/datasets/{dataset_id}/ml-evaluation
- GET /api/v1/datasets/{dataset_id}/ml-evaluation
- GET /api/v1/datasets/{dataset_id}/ml-evaluation/{evaluation_id}
- GET /api/v1/datasets/{dataset_id}/ml-evaluation/{evaluation_id}/comparison
- Zero-mutation verification (assert pre and post SHA-256 matches)
- Section 19 inclusion in Audit Report and PDF Report
"""

import io

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.enums import HumanGate1Status, HumanGate2Status, TaskType

client = TestClient(app)


def _upload_and_finalize_dataset(sample_name: str = "phase8_eval_sample.csv") -> str:
    """Helper to upload a dataset and advance it all the way through Gate 2 approval to create vFinal."""
    # Generate CSV with 50 rows, numeric & categorical features, and a binary target
    lines = ["id,age,income,score,department,churn"]
    for i in range(1, 51):
        age = 20 + (i % 40)
        income = 30000 + (i * 1200)
        # Add some missing values in raw
        income_str = "" if i in [5, 15, 25] else str(income)
        score = 50.0 + (i * 0.8)
        dept = ["Sales", "Engineering", "Marketing"][i % 3]
        churn = 1 if (i % 2 == 0) else 0
        lines.append(f"{i},{age},{income_str},{score},{dept},{churn}")

    csv_bytes = "\n".join(lines).encode("utf-8")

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
    gate1_res = client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "phase8_tester"},
    )
    assert gate1_res.status_code == 200, gate1_res.text

    # Execute Repairs -> creates v1
    exec_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")
    assert exec_res.status_code == 200, exec_res.text

    # Validate -> Phase 5
    val_res = client.post(f"/api/v1/datasets/{dataset_id}/validate")
    assert val_res.status_code == 200, val_res.text

    # Readiness -> Phase 6
    read_res = client.post(f"/api/v1/datasets/{dataset_id}/readiness")
    assert read_res.status_code == 200, read_res.text

    # Gate 2 Approve -> creates vFinal
    gate2_res = client.post(
        f"/api/v1/datasets/{dataset_id}/gate-2",
        json={
            "decision": HumanGate2Status.APPROVED.value,
            "reviewer_id": "dr_lead_evaluator",
            "comments": "Approved for Phase 8 downstream ML evaluation.",
            "acknowledged_risks": [],
        },
    )
    assert gate2_res.status_code == 200, gate2_res.text
    assert gate2_res.json()["is_finalized"] is True

    return dataset_id


def test_ml_evaluation_prerequisite_enforcement():
    """Verifies that calling ML evaluation before vFinal exists returns HTTP 400."""
    csv_bytes = b"id,x,target\n1,10,0\n2,20,1\n3,30,0\n4,40,1\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("unapproved_phase8.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    eval_payload = {
        "target_column": "target",
        "task_type": "CLASSIFICATION",
        "cv_folds": 2,
    }
    res = client.post(f"/api/v1/datasets/{dataset_id}/ml-evaluation", json=eval_payload)
    assert res.status_code == 400
    assert "ML evaluation cannot start because no Human Gate 2 approved v_final artifact exists" in res.json()["detail"]


def test_full_ml_evaluation_api_lifecycle():
    """Verifies complete Phase 8 evaluation API lifecycle and reporting."""
    dataset_id = _upload_and_finalize_dataset("full_eval_test.csv")

    eval_config = {
        "target_column": "churn",
        "task_type": TaskType.CLASSIFICATION.value,
        "cv_folds": 5,
        "random_state": 42,
    }

    # 1. POST /ml-evaluation
    post_res = client.post(f"/api/v1/datasets/{dataset_id}/ml-evaluation", json=eval_config)
    assert post_res.status_code == 200, post_res.text
    data = post_res.json()

    assert data["dataset_id"] == dataset_id
    assert "evaluation_id" in data
    eval_id = data["evaluation_id"]

    # Verify zero-mutation invariant
    assert data["zero_mutation_verified"] is True
    assert data["raw_sha256_pre"] == data["raw_sha256_post"]
    assert data["final_sha256_pre"] == data["final_sha256_post"]

    # Verify alignment report
    alignment = data["alignment"]
    assert alignment["raw_row_count"] == 50
    assert alignment["final_row_count"] == 50
    assert alignment["target_column"] == "churn"
    assert alignment["target_compatible"] is True

    # Verify raw and final evaluations
    raw_eval = data["raw_result"]
    final_eval = data["final_result"]
    assert raw_eval["dataset_version"] == "v0"
    assert final_eval["dataset_version"] == "vFinal"
    assert "Accuracy" in raw_eval["mean_metrics"]
    assert "Accuracy" in final_eval["mean_metrics"]

    # Verify comparative analysis
    comp = data["comparison"]
    assert "metric_differences" in comp
    assert "overall_conclusion" in comp
    assert comp["overall_conclusion"] in [
        "IMPROVED",
        "NO_SIGNIFICANT_CHANGE",
        "DEGRADED",
        "MIXED_RESULT",
        "INCONCLUSIVE",
    ]

    # 2. GET /ml-evaluation (latest)
    latest_res = client.get(f"/api/v1/datasets/{dataset_id}/ml-evaluation")
    assert latest_res.status_code == 200, latest_res.text
    assert latest_res.json()["evaluation_id"] == eval_id

    # 3. GET /ml-evaluation/{id}
    by_id_res = client.get(f"/api/v1/datasets/{dataset_id}/ml-evaluation/{eval_id}")
    assert by_id_res.status_code == 200, by_id_res.text
    assert by_id_res.json()["evaluation_id"] == eval_id

    # 4. GET /ml-evaluation/{id}/comparison
    comp_res = client.get(f"/api/v1/datasets/{dataset_id}/ml-evaluation/{eval_id}/comparison")
    assert comp_res.status_code == 200, comp_res.text
    assert comp_res.json()["overall_conclusion"] == comp["overall_conclusion"]

    # 5. Verify Section 19 in Audit Report JSON
    audit_res = client.get(f"/api/v1/datasets/{dataset_id}/audit-report")
    assert audit_res.status_code == 200, audit_res.text
    audit_json = audit_res.json()
    assert "downstream_ml_evaluation" in audit_json
    assert audit_json["downstream_ml_evaluation"] is not None
    assert audit_json["downstream_ml_evaluation"]["overall_conclusion"] == comp["overall_conclusion"]
    assert "metric_differences" in audit_json["downstream_ml_evaluation"]

    # 6. Verify Section 19 in PDF Generation
    pdf_res = client.get(f"/api/v1/datasets/{dataset_id}/audit-report/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")
