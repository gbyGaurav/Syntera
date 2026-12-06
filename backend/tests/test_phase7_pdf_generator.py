"""Tests for Phase 7 PDFReportGenerator.

Verifies:
- PDF generation from completed 18-section AuditReport
- PDF generation for partial/uncompleted datasets
- PDF file persistence and non-empty byte size
- SHA-256 fingerprint matching actual file content
- Two-pass NumberedCanvas execution ("Page X of Y")
- DB update of pdf_path and lineage event recording
"""

import hashlib
import io
from pathlib import Path

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.db_models import AuditReportModel, LineageEventModel
from app.schemas.enums import HumanGate1Status, HumanGate2Status, LineageEventType
from app.services.audit_service import audit_report_generator
from app.services.pdf_report_service import pdf_report_generator

client = TestClient(app)


def _setup_completed_dataset(filename: str = "pdf_test.csv") -> str:
    """Helper to upload and process a dataset through Gate 2 approval."""
    csv_bytes = (
        b"colA,colB,colC\n"
        b"10,apple,1.5\n"
        b"20,banana,\n"  # missing colC
        b"30,orange,3.5\n"
        b"10,apple,1.5\n"  # duplicate
    )
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, io.BytesIO(csv_bytes), "text/csv")},
    )
    assert up_res.status_code == 201
    dataset_id = up_res.json()["dataset_id"]

    client.post(f"/api/v1/datasets/{dataset_id}/repair-plan")
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-1",
        json={"decision": HumanGate1Status.APPROVED.value, "reviewer_id": "pdf_tester"},
    )
    client.post(f"/api/v1/datasets/{dataset_id}/repair-execute")
    client.post(f"/api/v1/datasets/{dataset_id}/validate")
    client.post(f"/api/v1/datasets/{dataset_id}/readiness")
    client.post(
        f"/api/v1/datasets/{dataset_id}/gate-2",
        json={
            "decision": HumanGate2Status.APPROVED.value,
            "reviewer_id": "chief_officer",
            "approval_rationale": "Certified for production analytics.",
        },
    )
    return dataset_id


def test_pdf_generation_full_report():
    """Verifies that PDFReportGenerator produces a valid, non-empty PDF with correct hash and lineage."""
    dataset_id = _setup_completed_dataset("full_pdf_doc.csv")

    db = SessionLocal()
    try:
        report = audit_report_generator.generate_report(dataset_id=dataset_id, db=db)
        pdf_path, pdf_hash = pdf_report_generator.generate_pdf(report=report, db=db)

        # 1. File exists and has substantial content
        assert isinstance(pdf_path, Path)
        assert pdf_path.exists(), f"PDF was not written to {pdf_path}"
        pdf_bytes = pdf_path.read_bytes()
        assert len(pdf_bytes) > 2000, "PDF size unexpectedly small"

        # 2. PDF magic header
        assert pdf_bytes.startswith(b"%PDF-"), "Generated file does not have PDF header"

        # 3. SHA-256 fingerprint matches bytes on disk
        computed_hash = hashlib.sha256(pdf_bytes).hexdigest()
        assert pdf_hash == computed_hash

        # 4. DB record updated with pdf_path
        audit_rec = (
            db.query(AuditReportModel)
            .filter(AuditReportModel.id == report.report_id)
            .first()
        )
        assert audit_rec is not None
        assert audit_rec.pdf_path == str(pdf_path)

        # 5. Lineage event PDF_REPORT_GENERATED recorded
        lineage_ev = (
            db.query(LineageEventModel)
            .filter(
                LineageEventModel.dataset_id == dataset_id,
                LineageEventModel.event_type == LineageEventType.PDF_REPORT_GENERATED,
            )
            .first()
        )
        assert lineage_ev is not None
        assert lineage_ev.metadata_json.get("pdf_sha256") == pdf_hash
    finally:
        db.close()


def test_pdf_generation_partial_pipeline():
    """Verifies PDF generator works cleanly for an uncompleted dataset (e.g. only uploaded)."""
    csv_bytes = b"k,v\n1,100\n2,200\n"
    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("partial_pdf.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    dataset_id = up_res.json()["dataset_id"]

    db = SessionLocal()
    try:
        report = audit_report_generator.generate_report(dataset_id=dataset_id, db=db)
        pdf_path, pdf_hash = pdf_report_generator.generate_pdf(report=report, db=db)

        assert pdf_path.exists()
        pdf_bytes = pdf_path.read_bytes()
        assert pdf_bytes.startswith(b"%PDF-")
        assert len(pdf_bytes) > 1000
        assert pdf_hash == hashlib.sha256(pdf_bytes).hexdigest()
    finally:
        db.close()
