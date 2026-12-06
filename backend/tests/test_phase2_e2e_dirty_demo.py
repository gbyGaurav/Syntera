"""End-to-end verification test using the real syntera_dirty_demo.csv dataset."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.db_models import (
    DatasetModel,
    DatasetProfileModel,
    DatasetVersionModel,
    LineageEventModel,
    QualityReportModel,
)
from app.storage.versioning import versioning_service

client = TestClient(app)


def test_e2e_syntera_dirty_demo():
    """Verify that uploading syntera_dirty_demo.csv executes the full Phase 2 workflow:
    1. Ingestion -> saves raw and creates immutable v0.parquet
    2. Profiling -> calculates column statistics, distributions, correlations
    3. Quality Assessment -> evaluates 6 dimensions, catalogs defects with evidence
    4. Database records -> Dataset, Version, Profile, QualityReport, Lineage
    """
    demo_file_path = Path("e:/Syntera/data/samples/syntera_dirty_demo.csv")
    assert demo_file_path.exists(), f"Sample file not found at {demo_file_path}"

    with open(demo_file_path, "rb") as f:
        file_bytes = f.read()

    # 1. Post upload to FastAPI
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("syntera_dirty_demo.csv", file_bytes, "text/csv")},
    )
    assert response.status_code == 201, response.text
    data = response.json()

    dataset_id = data["dataset_id"]
    version_id = data["version_id"]

    assert data["rows"] == 22
    assert data["columns"] == 9
    assert data["status"] == "INGESTED"

    # 2. Check storage on disk
    v0_path = versioning_service.get_version_dir(dataset_id) / f"{version_id}.parquet"
    assert v0_path.exists(), f"v0 snapshot does not exist on disk: {v0_path}"
    loaded_df = versioning_service.load_version(str(v0_path))
    assert len(loaded_df) == 22
    assert len(loaded_df.columns) == 9

    # 3. Check Database state
    db = SessionLocal()
    try:
        ds_record = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        assert ds_record is not None
        assert ds_record.status == "ASSESSED"
        assert ds_record.size_bytes > 0

        version_record = (
            db.query(DatasetVersionModel)
            .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.version_tag == "v0")
            .first()
        )
        assert version_record is not None
        assert version_record.is_final is False
        assert version_record.row_count == 22

        profile_record = (
            db.query(DatasetProfileModel)
            .filter(DatasetProfileModel.dataset_id == dataset_id)
            .first()
        )
        assert profile_record is not None
        assert profile_record.profile_json["row_count"] == 22
        assert profile_record.profile_json["column_count"] == 9
        assert profile_record.profile_json["exact_duplicate_rows"] == 2

        quality_record = (
            db.query(QualityReportModel)
            .filter(QualityReportModel.dataset_id == dataset_id)
            .first()
        )
        assert quality_record is not None
        assert 0.0 <= quality_record.overall_score <= 100.0
        assert len(quality_record.issues_json) >= 5

        # Check that Lineage records exist in chronological order
        lineage_records = (
            db.query(LineageEventModel)
            .filter(LineageEventModel.dataset_id == dataset_id)
            .order_by(LineageEventModel.timestamp.asc())
            .all()
        )
        event_types = [lr.event_type for lr in lineage_records]
        assert "DATASET_CREATED" in event_types
        assert "PROFILE_GENERATED" in event_types
        assert "QUALITY_ASSESSED" in event_types
    finally:
        db.close()

    # 4. Check API endpoints for profile and quality
    prof_res = client.get(f"/api/v1/datasets/{dataset_id}/profile")
    assert prof_res.status_code == 200
    prof_data = prof_res.json()
    assert prof_data["exact_duplicate_rows"] == 2
    assert "annual_income" in prof_data["columns"]
    assert prof_data["columns"]["annual_income"]["outlier_count_iqr"] >= 1
    assert "country" in prof_data["constant_columns"]

    qual_res = client.get(f"/api/v1/datasets/{dataset_id}/quality")
    assert qual_res.status_code == 200
    qual_data = qual_res.json()
    assert qual_data["dimension_scores"]["uniqueness"] < 100.0
    assert qual_data["dimension_scores"]["accuracy_plausibility"] < 100.0
    assert qual_data["dimension_scores"]["integrity"] < 100.0
    assert len(qual_data["issues"]) > 0
