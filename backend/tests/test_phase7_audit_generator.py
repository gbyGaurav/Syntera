"""Tests for Phase 7 AuditReportGenerator.

Verifies:
- Complete pipeline audit report compilation across all 18 sections
- Partial pipeline audit report (upload-only and Gate 1 rejected)
- Cryptographic hash calculation and snapshot immutability verification
- Canonical six data-quality dimensions (no deprecated dimensions)
- Audit report persistence and database retrieval
"""

import io

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.db_models import AuditReportModel, DatasetVersionModel
from app.schemas.enums import HumanGate1Status, HumanGate2Status
from app.services.audit_service import audit_report_generator

client = TestClient(app)


def _create_full_pipeline_dataset(filename: str = "audit_full_test.csv") -> str:
    """Helper to run a complete pipeline from upload to Gate 2 approval."""
    csv_bytes = (
        b"id,name,age,salary,dept\n"
        b"1,Alice,28,60000,Engineering\n"
        b"2,Bob,32,70000,Sales\n"
        b"3,Charlie,45,,Marketing\n"  # missing salary
        b"4,David,29,55000,Engineering\n"
        b"4,David,29,55000,Engineering\n"  # duplicate
    )
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201, up_res.text
    dataset_id = up_res.json()["dataset_id"]

    # Plan
    plan_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert plan_res.status_code == 200, plan_res.text

    # Gate 1 Approve
    gate1_res = client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "auditor_one"},
    )
    assert gate1_res.status_code == 200, gate1_res.text

    # Execute Repairs
    exec_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")
    assert exec_res.status_code == 200, exec_res.text

    # Validate (Phase 5)
    val_res = client.post(f"/api/v1/datasets/{dataset_id}/validate")
    assert val_res.status_code == 200, val_res.text

    # Readiness (Phase 6)
    read_res = client.post(f"/api/v1/datasets/{dataset_id}/readiness")
    assert read_res.status_code == 200, read_res.text

    # Gate 2 Approve
    gate2_res = client.post(
        f"/api/v1/datasets/{dataset_id}/gate-2",
        json={
            "decision": HumanGate2Status.APPROVED.value,
            "reviewer_id": "senior_auditor",
            "approval_rationale": "Meets all enterprise readiness standards.",
        },
    )
    assert gate2_res.status_code == 200, gate2_res.text

    return dataset_id


def test_full_pipeline_audit_report_all_18_sections():
    """Verifies that all 18 sections of the AuditReport are correctly populated for a completed dataset."""
    dataset_id = _create_full_pipeline_dataset("audit_18_sections.csv")

    db = SessionLocal()
    try:
        report = audit_report_generator.generate_report(dataset_id=dataset_id, db=db)

        # Basic report identity & fingerprint
        assert report.dataset_id == dataset_id
        assert report.report_id.startswith("audit_")
        assert len(report.report_sha256) == 64  # SHA-256 hex string

        # 1. Executive Summary
        exec_sum = report.executive_summary
        assert exec_sum.pipeline_status in ("FINALIZED", "COMPLETED_APPROVED", "GATE_2_APPROVED")
        assert exec_sum.human_gate_1_decision == "APPROVED"
        assert exec_sum.human_gate_2_decision == "APPROVED"
        assert exec_sum.original_dqs is not None
        assert exec_sum.post_repair_dqs is not None
        assert exec_sum.readiness_score is not None

        # 2. Dataset Overview
        overview = report.dataset_overview
        assert overview.dataset_id == dataset_id
        assert overview.filename == "audit_18_sections.csv"
        assert overview.initial_row_count == 5

        # 3. Initial Data Profile
        profile = report.initial_profile
        assert profile.total_rows == 5
        assert profile.total_columns == 5
        assert len(profile.columns) == 5

        # 4. Initial Quality Assessment
        init_qa = report.initial_quality
        assert init_qa.overall_score is not None
        # Canonical six dimensions
        dim_keys = {k.upper() for k in init_qa.dimension_scores.keys()}
        expected_dims = {
            "COMPLETENESS",
            "UNIQUENESS",
            "VALIDITY",
            "CONSISTENCY",
            "ACCURACY_PLAUSIBILITY",
            "INTEGRITY",
        }
        assert expected_dims.issubset(dim_keys)
        assert "OUTLIER_QUALITY" not in dim_keys
        assert "SCHEMA_QUALITY" not in dim_keys

        # 5. Repair Plan Audit
        plan = report.repair_plan
        assert plan.plan_id is not None
        assert plan.total_operations >= 1

        # 6. Human Gate 1 Audit
        g1 = report.gate_1
        assert g1.decision == "APPROVED"
        assert g1.reviewer_id == "auditor_one"

        # 7. Repair Execution & Lineage
        rep_exec = report.repair_execution_and_lineage
        assert len(rep_exec.versions) >= 2
        assert rep_exec.total_versions_count >= 2

        # 8. Validation Audit
        val = report.validation
        assert val.has_validation is True
        assert len(val.dimension_results) >= 1

        # 9. Critic Audit
        critic = report.critic
        assert critic.has_critic is True
        assert critic.verdict in ("PASS", "WARNING", "FAIL", "ACCEPT", "VALIDATED", "ESCALATED")

        # 10. Readiness Audit
        readiness = report.readiness
        assert readiness.has_readiness is True
        assert readiness.readiness_score is not None
        assert len(readiness.checks) >= 8

        # 11. Human Gate 2 Audit
        g2 = report.gate_2
        assert g2.decision == "APPROVED"
        assert g2.reviewer_id == "senior_auditor"

        # 12. Final Artifact Certification
        cert = report.final_certification
        assert cert.is_finalized is True
        assert cert.vfinal_id is not None
        assert len(cert.sha256_hash or "") == 64

        # 13. Lineage Timeline
        timeline = report.lineage_timeline
        assert len(timeline) >= 6
        assert timeline[0].event_type == "DATASET_CREATED"

        # 14. Agent Execution Audit
        agents = report.agent_executions
        assert len(agents) >= 3

        # 15. Quality Comparison
        comp = report.quality_comparison
        assert len(comp) >= 6
        dim_comp_names = {row.dimension.upper() for row in comp}
        assert expected_dims.issubset(dim_comp_names)

        # 16. Repair Impact Summary
        impact = report.repair_impact
        assert impact.overall_impact_verdict in ("IMPROVED", "UNCHANGED", "CHANGED", "WARNING")

        # 17. Risk & Exception Summary
        risk = report.risk_and_exceptions
        assert isinstance(risk.known_limitations, list)

        # 18. Immutability & Cryptographic Audit
        crypto = report.cryptographic_audit
        assert crypto.all_snapshots_immutable is True
        assert len(crypto.snapshots) >= 2
        for snap in crypto.snapshots:
            assert snap.is_immutable is True
            assert snap.file_exists is True

        # Persisted AuditReportModel check
        db_rep = (
            db.query(AuditReportModel)
            .filter(AuditReportModel.dataset_id == dataset_id)
            .first()
        )
        assert db_rep is not None
        assert db_rep.report_sha256 == report.report_sha256
    finally:
        db.close()


def test_partial_pipeline_report_upload_only():
    """Verifies AuditReportGenerator generates a clean report for a dataset with only v0 uploaded."""
    csv_bytes = b"col1,col2\n10,20\n30,40\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("upload_only.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    db = SessionLocal()
    try:
        report = audit_report_generator.generate_report(dataset_id=dataset_id, db=db)
        assert report.dataset_id == dataset_id
        assert report.executive_summary.pipeline_status in ("INGESTED", "PROFILED", "IN_PROGRESS", "ACTIVE", "ASSESSED")
        assert report.executive_summary.human_gate_1_decision == "PENDING"
        assert report.executive_summary.human_gate_2_decision == "PENDING"
        assert report.final_certification.is_finalized is False
        assert report.cryptographic_audit.all_snapshots_immutable is True
    finally:
        db.close()


def test_gate1_rejected_pipeline_report():
    """Verifies that a dataset rejected at Gate 1 generates a report detailing the rejection and v0 immutability."""
    csv_bytes = b"a,b\n1,2\n,4\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("rejected_gate1.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    # Plan
    plan_res = client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    assert plan_res.status_code == 200

    # Gate 1 Reject
    gate_res = client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.REJECTED.value, "reviewer_id": "strict_auditor"},
    )
    assert gate_res.status_code == 200

    db = SessionLocal()
    try:
        report = audit_report_generator.generate_report(dataset_id=dataset_id, db=db)
        assert report.executive_summary.pipeline_status == "GATE_1_REJECTED"
        assert report.gate_1.decision == "REJECTED"
        assert report.gate_1.reviewer_id == "strict_auditor"
        assert report.final_certification.is_finalized is False
        # v0 snapshot must still be verified and immutable
        assert report.cryptographic_audit.all_snapshots_immutable is True
    finally:
        db.close()


def test_snapshot_immutability_verification():
    """Verifies that the immutability audit accurately verifies stored parquet files without mutation."""
    csv_bytes = b"x,y\n1,2\n3,4\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("immutability_test.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    db = SessionLocal()
    try:
        report = audit_report_generator.generate_report(dataset_id=dataset_id, db=db)
        v0_item = report.cryptographic_audit.snapshots[0]
        assert v0_item.version_tag == "v0"
        assert v0_item.is_immutable is True
        assert v0_item.file_exists is True

        # Check DB model version hash directly
        v0_db = (
            db.query(DatasetVersionModel)
            .filter(
                DatasetVersionModel.dataset_id == dataset_id,
                DatasetVersionModel.version_tag == "v0",
            )
            .first()
        )
        assert v0_db is not None
        assert v0_db.sha256_hash == v0_item.sha256_hash
    finally:
        db.close()
