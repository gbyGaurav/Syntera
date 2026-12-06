"""Unit tests for Phase 6 Human Gate 2 governance and immutable finalization.
Verifies APPROVE, REJECT, REQUEST_CHANGES decisions, reason requirements,
lineage recording, and strict Parquet snapshot immutability (v0, v1, vFinal).
"""

from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.db_models import (
    CriticReportModel,
    DatasetModel,
    DatasetProfileModel,
    DatasetVersionModel,
    HumanApprovalModel,
    LineageEventModel,
    ReadinessReportModel,
    ValidationResultModel,
)
from app.schemas.enums import HumanGate2Status, LineageEventType
from app.schemas.human_gate import Gate2ApprovalPayload
from app.services.readiness_service import MLReadinessService
from app.storage.versioning import versioning_service


@pytest.fixture
def test_setup_gate2(db_session: Session):
    """Sets up a dataset with immutable v0, v1, validation result, and readiness report."""
    dataset_id = "ds_gate2_test"
    db_session.query(LineageEventModel).filter(LineageEventModel.dataset_id == dataset_id).delete()
    db_session.query(HumanApprovalModel).filter(HumanApprovalModel.dataset_id == dataset_id).delete()
    db_session.query(ReadinessReportModel).filter(ReadinessReportModel.dataset_id == dataset_id).delete()
    db_session.query(CriticReportModel).filter(CriticReportModel.dataset_id == dataset_id).delete()
    db_session.query(ValidationResultModel).filter(ValidationResultModel.dataset_id == dataset_id).delete()
    db_session.query(DatasetVersionModel).filter(DatasetVersionModel.dataset_id == dataset_id).delete()
    db_session.query(DatasetProfileModel).filter(DatasetProfileModel.dataset_id == dataset_id).delete()
    db_session.query(DatasetModel).filter(DatasetModel.id == dataset_id).delete()
    db_session.commit()

    # Clean local parquet files if present
    v_dir = versioning_service.get_version_dir(dataset_id)
    for p in v_dir.glob("*.parquet"):
        try:
            p.unlink()
        except Exception:
            pass

    # 1. Dataset record
    ds = DatasetModel(
        id=dataset_id,
        original_name="test_data.csv",
        file_type="csv",
        size_bytes=1024,
        sha256_hash="dummy_raw_hash",
        storage_path=str(v_dir / "raw.csv"),
        status="VALIDATED",
    )
    db_session.add(ds)

    # 2. v0 snapshot
    df_v0 = pd.DataFrame({"col_a": [1, 2, 3], "target": [0, 1, 0]})
    v0_obj = versioning_service.save_version(dataset_id, "v0", df_v0, is_final=False)
    v0_rec = DatasetVersionModel(
        id=v0_obj.version_id,
        dataset_id=dataset_id,
        version_tag="v0",
        parquet_path=v0_obj.file_path,
        sha256_hash=v0_obj.sha256_hash,
        row_count=v0_obj.row_count,
        column_count=v0_obj.column_count,
        is_final=False,
    )
    db_session.add(v0_rec)

    # 3. v1 snapshot (candidate)
    df_v1 = pd.DataFrame({"col_a": [1.0, 2.0, 3.0], "target": [0, 1, 0]})
    v1_obj = versioning_service.save_version(dataset_id, "v1", df_v1, parent_version_id=v0_rec.id, is_final=False)
    v1_rec = DatasetVersionModel(
        id=v1_obj.version_id,
        dataset_id=dataset_id,
        version_tag="v1",
        parent_version_id=v0_rec.id,
        parquet_path=v1_obj.file_path,
        sha256_hash=v1_obj.sha256_hash,
        row_count=v1_obj.row_count,
        column_count=v1_obj.column_count,
        is_final=False,
    )
    db_session.add(v1_rec)

    # 4. Phase 5 Validation Result Record
    val_rec = ValidationResultModel(
        id="val_test_gate2",
        dataset_id=dataset_id,
        input_version_id="v0",
        validated_version_id="v1",
        pre_repair_score=70.0,
        post_repair_score=95.0,
        score_delta=25.0,
        passed=True,
        details_json={"validation_id": "val_test_gate2", "overall_status": "PASS"},
    )
    db_session.add(val_rec)

    # 4b. Phase 5 Critic Report Record (Passing)
    crit_rec = CriticReportModel(
        id="crit_test_gate2",
        dataset_id=dataset_id,
        validation_id="val_test_gate2",
        source_version_id=v0_rec.id,
        repaired_version_id=v1_rec.id,
        verdict="PASS",
        severity="LOW",
        risk_score=5.0,
        iteration=1,
        findings_json=[],
        details_json={
            "critic_id": "crit_test_gate2",
            "verdict": "PASS",
            "severity": "LOW",
            "recommended_action": "Proceed with candidate",
        },
        created_at=datetime.utcnow(),
    )
    db_session.add(crit_rec)

    # 5. Phase 6 Readiness Report Record
    readiness_rec = ReadinessReportModel(
        id="readiness_test_gate2",
        dataset_id=dataset_id,
        version_id="v1",
        overall_status="READY",
        readiness_score=96.0,
        blocking_count=0,
        warning_count=0,
        report_json={
            "report_id": "readiness_test_gate2",
            "dataset_id": dataset_id,
            "evaluated_version": "v1",
            "overall_status": "READY",
            "readiness_score": 96.0,
            "blocking_issues": [],
            "warnings": [],
            "checks": [],
        },
    )
    db_session.add(readiness_rec)
    db_session.commit()

    return {
        "dataset_id": dataset_id,
        "v0_sha": v0_obj.sha256_hash,
        "v1_sha": v1_obj.sha256_hash,
        "v1_path": v1_obj.file_path,
    }


def test_gate2_approve_and_finalize(db_session: Session, test_setup_gate2):
    """Verifies that APPROVE creates immutable vFinal snapshot with SHA-256 and lineage."""
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()

    payload = Gate2ApprovalPayload(
        decision=HumanGate2Status.APPROVED,
        reviewer_id="lead_ml_engineer",
        comments="Dataset verified clean, complete, and ML/DL ready.",
        acknowledged_risks=[],
    )

    resp = service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload, db=db_session)

    assert resp.gate_status == HumanGate2Status.APPROVED
    assert resp.is_finalized is True
    assert resp.final_version_id is not None
    assert resp.final_version_sha256 is not None
    assert Path(resp.final_parquet_path).exists()

    # Verify DB Dataset status
    ds = db_session.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    assert ds.status == "FINALIZED"

    # Verify DatasetVersionModel has vFinal
    final_v = db_session.query(DatasetVersionModel).filter(
        DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.version_tag == "vFinal"
    ).first()
    assert final_v is not None
    assert final_v.is_final is True
    assert final_v.sha256_hash == resp.final_version_sha256

    # Verify lineage events recorded
    lineage_events = (
        db_session.query(LineageEventModel)
        .filter(LineageEventModel.dataset_id == dataset_id)
        .order_by(LineageEventModel.timestamp.asc())
        .all()
    )
    event_types = [e.event_type for e in lineage_events]
    assert LineageEventType.GATE_2_APPROVED in event_types
    assert LineageEventType.DATASET_FINALIZED in event_types


def test_gate2_reject_preserves_candidate(db_session: Session, test_setup_gate2):
    """Verifies that REJECT does NOT create vFinal and preserves candidate v1 byte-for-byte."""
    dataset_id = test_setup_gate2["dataset_id"]
    v1_sha_pre = test_setup_gate2["v1_sha"]
    service = MLReadinessService()

    payload = Gate2ApprovalPayload(
        decision=HumanGate2Status.REJECTED,
        reviewer_id="lead_auditor",
        reason="Improper domain normalization in feature col_a.",
    )

    resp = service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload, db=db_session)

    assert resp.gate_status == HumanGate2Status.REJECTED
    assert resp.is_finalized is False
    assert resp.final_version_id is None

    # Candidate file must be byte-for-byte identical
    v1_sha_post = versioning_service.calculate_sha256(Path(test_setup_gate2["v1_path"]))
    assert v1_sha_pre == v1_sha_post

    # vFinal should NOT exist
    final_v = db_session.query(DatasetVersionModel).filter(
        DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.version_tag == "vFinal"
    ).first()
    assert final_v is None

    ds = db_session.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    assert ds.status == "REJECTED"


def test_gate2_request_changes_preserves_candidate(db_session: Session, test_setup_gate2):
    """Verifies that REQUEST_CHANGES records audit request and preserves candidate snapshot."""
    dataset_id = test_setup_gate2["dataset_id"]
    v1_sha_pre = test_setup_gate2["v1_sha"]
    service = MLReadinessService()

    payload = Gate2ApprovalPayload(
        decision=HumanGate2Status.REQUEST_CHANGES,
        reviewer_id="operator_bob",
        reason="Please convert col_a to standard scaled representation.",
    )

    resp = service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload, db=db_session)

    assert resp.gate_status == HumanGate2Status.REQUEST_CHANGES
    assert resp.is_finalized is False

    # Candidate v1 preserved
    v1_sha_post = versioning_service.calculate_sha256(Path(test_setup_gate2["v1_path"]))
    assert v1_sha_pre == v1_sha_post

    # Lineage recorded
    lineage_events = (
        db_session.query(LineageEventModel)
        .filter(LineageEventModel.dataset_id == dataset_id)
        .all()
    )
    assert any(e.event_type == LineageEventType.GATE_2_CHANGES_REQUESTED for e in lineage_events)


def test_gate2_missing_reason_validation_error(db_session: Session, test_setup_gate2):
    """Verifies that REJECT or REQUEST_CHANGES without reason raises HTTP 400."""
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()

    # Reject without reason
    payload_reject = Gate2ApprovalPayload(
        decision=HumanGate2Status.REJECTED,
        reviewer_id="auditor",
        reason=None,
        comments=None,
    )
    with pytest.raises(HTTPException) as exc_info:
        service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload_reject, db=db_session)
    assert exc_info.value.status_code == 400
    assert "reason is strictly required" in exc_info.value.detail.lower()

    # Request changes without reason
    payload_changes = Gate2ApprovalPayload(
        decision=HumanGate2Status.REQUEST_CHANGES,
        reviewer_id="auditor",
        reason="",
        comments="",
    )
    with pytest.raises(HTTPException) as exc_info2:
        service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload_changes, db=db_session)
    assert exc_info2.value.status_code == 400


# =============================================================================
# PHASE 5/6 GOVERNANCE REGRESSION TESTS (Tests A, B, C, D)
# =============================================================================

def test_governance_test_a_critic_fail_blocks_gate2_approval(db_session: Session, test_setup_gate2):
    """Test A: Validation PASS + Critic FAIL (severity HIGH) + ML Readiness READY.
    - Gate 2 APPROVE must be rejected with HTTP 400 Bad Request.
    - Rejection message must explicitly mention Adversarial Critic verdict FAIL.
    - No vFinal dataset version created.
    - Dataset status is NOT FINALIZED.
    - Gate 2 status returns can_approve=False and blocking_reasons.
    """
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()

    # Update critic record to FAIL
    crit = db_session.query(CriticReportModel).filter(CriticReportModel.dataset_id == dataset_id).first()
    crit.verdict = "FAIL"
    crit.severity = "HIGH"
    crit.risk_score = 75.0
    crit.details_json = {
        "critic_id": crit.id,
        "verdict": "FAIL",
        "severity": "HIGH",
        "recommended_action": "Reject repair candidate",
    }
    db_session.commit()

    # 1. Gate 2 status check
    status_resp = service.get_gate_2_status(dataset_id=dataset_id, db=db_session)
    assert status_resp.can_approve is False
    assert status_resp.is_finalized is False
    assert status_resp.critic_verdict == "FAIL"
    assert status_resp.critic_severity == "HIGH"
    assert status_resp.validation_status == "PASS"
    assert any("critic" in r.lower() for r in status_resp.blocking_reasons)

    # 2. Gate 2 APPROVE attempt must raise HTTP 400
    payload = Gate2ApprovalPayload(
        decision=HumanGate2Status.APPROVED,
        reviewer_id="tester",
        comments="Attempting approval despite failed critic",
    )
    with pytest.raises(HTTPException) as exc:
        service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload, db=db_session)

    assert exc.value.status_code == 400
    assert "critic" in exc.value.detail.lower()

    # 3. Ensure no vFinal snapshot was created
    final_v = (
        db_session.query(DatasetVersionModel)
        .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.is_final.is_(True))
        .first()
    )
    assert final_v is None

    # 4. Ensure dataset status is NOT FINALIZED
    ds = db_session.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
    assert ds.status != "FINALIZED"


def test_governance_test_b_critic_fail_with_readiness_warnings(db_session: Session, test_setup_gate2):
    """Test B: Validation PASS + Critic FAIL + Readiness READY_WITH_WARNINGS.
    Verifies READY_WITH_WARNINGS does NOT override a failed Critic.
    """
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()

    # Set critic to FAIL
    crit = db_session.query(CriticReportModel).filter(CriticReportModel.dataset_id == dataset_id).first()
    crit.verdict = "FAIL"
    crit.severity = "HIGH"
    crit.details_json = {
        "verdict": "FAIL",
        "severity": "HIGH",
        "recommended_action": "Reject repair candidate",
    }

    # Set readiness to READY_WITH_WARNINGS (0 blocking issues)
    rr = db_session.query(ReadinessReportModel).filter(ReadinessReportModel.dataset_id == dataset_id).first()
    rr.overall_status = "READY_WITH_WARNINGS"
    rr.readiness_score = 93.0
    rr.blocking_count = 0
    rr.warning_count = 2
    db_session.commit()

    # Gate 2 APPROVE must still be rejected
    payload = Gate2ApprovalPayload(
        decision=HumanGate2Status.APPROVED,
        reviewer_id="tester",
    )
    with pytest.raises(HTTPException) as exc:
        service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload, db=db_session)

    assert exc.value.status_code == 400
    assert "critic" in exc.value.detail.lower()

    final_v = (
        db_session.query(DatasetVersionModel)
        .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.is_final.is_(True))
        .first()
    )
    assert final_v is None


def test_governance_test_c_critic_pass_allows_approval(db_session: Session, test_setup_gate2):
    """Test C: Validation PASS + Critic PASS + Readiness READY.
    Gate 2 APPROVE succeeds and creates vFinal.
    """
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()

    payload = Gate2ApprovalPayload(
        decision=HumanGate2Status.APPROVED,
        reviewer_id="lead_verifier",
        comments="All checks verified passing.",
    )
    resp = service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload, db=db_session)

    assert resp.is_finalized is True
    assert resp.can_approve is True
    assert len(resp.blocking_reasons) == 0

    final_v = (
        db_session.query(DatasetVersionModel)
        .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.is_final.is_(True))
        .first()
    )
    assert final_v is not None
    assert final_v.version_tag == "vFinal"


def test_governance_test_d_readiness_warnings_zero_blockers_allows_approval(db_session: Session, test_setup_gate2):
    """Test D: Validation PASS + Critic PASS + Readiness READY_WITH_WARNINGS (0 blocking issues).
    Gate 2 APPROVE succeeds when Critic PASS even with non-blocking warnings.
    """
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()

    # Set readiness to READY_WITH_WARNINGS (0 blocking issues)
    rr = db_session.query(ReadinessReportModel).filter(ReadinessReportModel.dataset_id == dataset_id).first()
    rr.overall_status = "READY_WITH_WARNINGS"
    rr.readiness_score = 88.0
    rr.blocking_count = 0
    rr.warning_count = 3
    db_session.commit()

    payload = Gate2ApprovalPayload(
        decision=HumanGate2Status.APPROVED,
        reviewer_id="lead_verifier",
        comments="Acknowledged non-blocking warnings, approving.",
        acknowledged_risks=["High skew in feature_b"],
    )
    resp = service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload, db=db_session)

    assert resp.is_finalized is True
    assert resp.gate_status == HumanGate2Status.APPROVED

    final_v = (
        db_session.query(DatasetVersionModel)
        .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.is_final.is_(True))
        .first()
    )
    assert final_v is not None
    assert final_v.version_tag == "vFinal"


def test_gate2_status_validation_status_populated_when_critic_fails(db_session: Session, test_setup_gate2):
    """Verifies Gate 2 status retains validation_status='PASS' even when Critic verdict is FAIL and readiness is None."""
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()

    # Configure Critic FAIL
    crit = db_session.query(CriticReportModel).filter(CriticReportModel.dataset_id == dataset_id).first()
    crit.verdict = "FAIL"
    crit.severity = "HIGH"
    # Remove readiness report to simulate scenario where Critic blocked readiness
    db_session.query(ReadinessReportModel).filter(ReadinessReportModel.dataset_id == dataset_id).delete()
    db_session.commit()

    resp = service.get_gate_2_status(dataset_id=dataset_id, db=db_session)
    assert resp.validation_status == "PASS"
    assert resp.critic_verdict == "FAIL"
    assert resp.critic_severity == "HIGH"
    assert resp.readiness_status is None
    assert resp.can_approve is False
    assert resp.version == "v1"


def test_gate2_status_validation_status_none_when_no_validation_record(db_session: Session, test_setup_gate2):
    """Verifies Gate 2 status returns validation_status=None when no validation record exists."""
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()

    db_session.query(ValidationResultModel).filter(ValidationResultModel.dataset_id == dataset_id).delete()
    db_session.commit()

    resp = service.get_gate_2_status(dataset_id=dataset_id, db=db_session)
    assert resp.validation_status is None
    assert resp.can_approve is False


def test_gate2_status_validation_status_fail_when_validation_failed(db_session: Session, test_setup_gate2):
    """Verifies Gate 2 status returns validation_status='FAIL' when validation failed."""
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()

    val = db_session.query(ValidationResultModel).filter(ValidationResultModel.dataset_id == dataset_id).first()
    val.passed = False
    val.details_json = {"overall_status": "FAIL"}
    db_session.commit()

    resp = service.get_gate_2_status(dataset_id=dataset_id, db=db_session)
    assert resp.validation_status == "FAIL"
    assert resp.can_approve is False


def test_download_blocked_before_gate2_finalization(test_client, db_session: Session, test_setup_gate2):
    """Verifies /download rejects export before Human Gate 2 finalization."""
    dataset_id = test_setup_gate2["dataset_id"]
    res = test_client.get(f"/api/v1/datasets/{dataset_id}/download?format=csv")
    assert res.status_code == 400


def test_download_rejects_invalid_format(test_client, db_session: Session, test_setup_gate2):
    """Verifies /download rejects unsupported export formats."""
    dataset_id = test_setup_gate2["dataset_id"]
    res = test_client.get(f"/api/v1/datasets/{dataset_id}/download?format=xlsx")
    assert res.status_code == 400


def test_download_finalized_dataset_csv_and_parquet(test_client, db_session: Session, test_setup_gate2):
    """Verifies finalized vFinal dataset downloads cleanly as CSV and Parquet."""
    dataset_id = test_setup_gate2["dataset_id"]
    service = MLReadinessService()
    payload = Gate2ApprovalPayload(
        decision=HumanGate2Status.APPROVED,
        reviewer_id="lead_verifier",
        comments="Finalized for export.",
    )
    resp = service.submit_gate_2_decision(dataset_id=dataset_id, payload=payload, db=db_session)
    assert resp.is_finalized is True

    csv_res = test_client.get(f"/api/v1/datasets/{dataset_id}/download?format=csv")
    assert csv_res.status_code == 200
    assert "attachment;" in csv_res.headers.get("content-disposition", "")
    assert "test_data_clean.csv" in csv_res.headers.get("content-disposition", "")
    assert "col_a,target" in csv_res.text

    pq_res = test_client.get(f"/api/v1/datasets/{dataset_id}/download?format=parquet")
    assert pq_res.status_code == 200
    assert "test_data_clean.parquet" in pq_res.headers.get("content-disposition", "")
    assert pq_res.content[:4] == b"PAR1"
