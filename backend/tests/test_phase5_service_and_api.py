"""Integration tests for Phase 5 Validation & Adversarial Critic Service and API endpoints:
- POST /api/v1/datasets/{dataset_id}/validate
- GET /api/v1/datasets/{dataset_id}/validation-report
- GET /api/v1/datasets/{dataset_id}/critic-report
- Strict SHA-256 Parquet snapshot immutability verification
- Lineage & telemetry persistence verification
"""

import hashlib
import io
from pathlib import Path

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.db_models import AgentExecutionModel, DatasetVersionModel, LineageEventModel
from app.schemas.enums import HumanGate1Status, LineageEventType

client = TestClient(app)


def _upload_approve_and_execute(sample_name: str = "phase5_demo.csv") -> str:
    """Helper to upload a dataset, generate a repair plan, approve at Gate 1, and execute repairs."""
    csv_bytes = (
        b"id,name,score,tier,dept\n"
        b"1,Alice,85,Gold,Sales\n"
        b"2,Bob,,Silver,Sales\n"
        b"3,Charlie,92,Gold,Engineering\n"
        b"3,Charlie,92,Gold,Engineering\n"  # Duplicate
        b"4,David,999,Platinum,Support\n"    # Outlier score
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
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "phase5_operator"},
    )
    assert gate_res.status_code == 200, gate_res.text

    # Execute Repairs -> creates v1
    exec_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")
    assert exec_res.status_code == 200, exec_res.text

    return dataset_id


def test_post_validate_and_critique_success():
    """Verify POST /api/v1/datasets/{dataset_id}/validate executes both ValidationAgent and AdversarialCriticAgent."""
    dataset_id = _upload_approve_and_execute("val_crit_success.csv")

    res = client.post(f"/api/v1/datasets/{dataset_id}/validate")
    assert res.status_code == 200, res.text
    data = res.json()

    # 1. Check validation report structure
    assert "validation_report" in data
    val = data["validation_report"]
    assert val["dataset_id"] == dataset_id
    assert val["source_version"] == "v0"
    assert val["repaired_version"] == "v1"
    assert "overall_status" in val
    assert "pre_repair_score" in val
    assert "post_repair_score" in val
    assert "score_delta" in val

    # Verify Shape Comparison
    shape = val["shape_comparison"]
    assert shape["rows_before"] >= shape["rows_after"]
    assert shape["columns_before"] > 0
    assert shape["columns_after"] > 0

    # Verify Canonical Six Dimensions
    dim_names = {d["dimension"].upper() for d in val["dimension_results"]}
    expected_dims = {
        "COMPLETENESS",
        "UNIQUENESS",
        "VALIDITY",
        "CONSISTENCY",
        "ACCURACY_PLAUSIBILITY",
        "INTEGRITY",
    }
    assert expected_dims.issubset(dim_names)

    # 2. Check critic report structure
    assert "critic_report" in data
    crit = data["critic_report"]
    assert crit["dataset_id"] == dataset_id
    assert crit["source_version"] == "v0"
    assert crit["repaired_version"] == "v1"
    assert crit["verdict"] in ("PASS", "WARNING", "FAIL")
    assert "severity" in crit
    assert "risk_score" in crit
    assert "recommended_action" in crit
    assert crit["iteration"] == 1


def test_get_validation_report_endpoint():
    """Verify GET /api/v1/datasets/{dataset_id}/validation-report returns persisted validation report."""
    dataset_id = _upload_approve_and_execute("get_val_rep.csv")
    client.post(f"/api/v1/datasets/{dataset_id}/validate")

    res = client.get(f"/api/v1/datasets/{dataset_id}/validation-report")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["dataset_id"] == dataset_id
    assert "dimension_results" in data
    assert "shape_comparison" in data


def test_get_critic_report_endpoint():
    """Verify GET /api/v1/datasets/{dataset_id}/critic-report returns persisted critic report."""
    dataset_id = _upload_approve_and_execute("get_crit_rep.csv")
    client.post(f"/api/v1/datasets/{dataset_id}/validate")

    res = client.get(f"/api/v1/datasets/{dataset_id}/critic-report")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["dataset_id"] == dataset_id
    assert "verdict" in data
    assert "findings" in data
    assert "risk_score" in data


def test_validation_strict_parquet_immutability():
    """Verify that neither v0 nor v1 Parquet files are altered during validation and critique."""
    dataset_id = _upload_approve_and_execute("immut_val.csv")

    with SessionLocal() as db:
        versions = db.query(DatasetVersionModel).filter(DatasetVersionModel.dataset_id == dataset_id).all()
        v0 = next(v for v in versions if v.version_tag == "v0")
        v1 = next(v for v in versions if v.version_tag == "v1")
        v0_path = Path(v0.parquet_path)
        v1_path = Path(v1.parquet_path)

        def _get_hash(path: Path) -> str:
            return hashlib.sha256(path.read_bytes()).hexdigest()

        hash_v0_before = _get_hash(v0_path)
        hash_v1_before = _get_hash(v1_path)

    # Trigger Validation & Critic
    res = client.post(f"/api/v1/datasets/{dataset_id}/validate")
    assert res.status_code == 200

    # Re-hash
    hash_v0_after = _get_hash(v0_path)
    hash_v1_after = _get_hash(v1_path)

    assert hash_v0_before == hash_v0_after, "v0 Parquet file was mutated during validation!"
    assert hash_v1_before == hash_v1_after, "v1 Parquet file was mutated during validation!"


def test_validation_lineage_and_telemetry():
    """Verify that Lineage events and Agent Execution Telemetry are recorded for both agents."""
    dataset_id = _upload_approve_and_execute("lineage_val.csv")
    client.post(f"/api/v1/datasets/{dataset_id}/validate")

    with SessionLocal() as db:
        lineage_events = (
            db.query(LineageEventModel)
            .filter(LineageEventModel.dataset_id == dataset_id)
            .order_by(LineageEventModel.timestamp.asc())
            .all()
        )
        event_types = [e.event_type for e in lineage_events]

        assert LineageEventType.VALIDATION_STARTED in event_types
        assert LineageEventType.VALIDATION_COMPLETED in event_types
        assert LineageEventType.CRITIC_STARTED in event_types
        assert (
            LineageEventType.CRITIC_COMPLETED in event_types
            or LineageEventType.CRITIC_FAILED in event_types
        )

        telemetry = (
            db.query(AgentExecutionModel)
            .filter(AgentExecutionModel.workflow_id == f"wf_{dataset_id}")
            .all()
        )
        agents_run = {t.agent_name for t in telemetry}
        assert "ValidationAgent" in agents_run
        assert "AdversarialCriticAgent" in agents_run


def test_validation_bad_requests():
    """Verify proper 404 and 400 responses for invalid calls."""
    # 404 for unknown dataset
    res_404 = client.post("/api/v1/datasets/ds_non_existent_9999/validate")
    assert res_404.status_code == 404

    # 400 when dataset only has v0 (no repairs executed yet)
    csv_bytes = b"id,val\n1,10\n2,20\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("v0_only.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    ds_v0_only = up_res.json()["dataset_id"]

    res_400 = client.post(f"/api/v1/datasets/{ds_v0_only}/validate")
    assert res_400.status_code == 400
    assert "requires at least one repaired version" in res_400.json()["detail"].lower()
