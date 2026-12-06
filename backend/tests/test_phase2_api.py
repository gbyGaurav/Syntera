"""Tests for Phase 2 API Endpoints: Upload, Datasets listing, Profile retrieval, and Quality retrieval."""

import io

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_upload_and_retrieve_dataset():
    """Test full upload workflow through FastAPI TestClient and subsequent profile/quality queries."""
    csv_content = (
        b"id,name,age,salary,country\n"
        b"1,Alice,25,50000,USA\n"
        b"2,Bob,30,60000,USA\n"
        b"3,Charlie,,70000,USA\n"
        b"4,David,40,80000,USA\n"
        b"5,Eve,45,999999,USA\n"
    )

    # 1. Upload dataset
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("staff.csv", io.BytesIO(csv_content), "text/csv")},
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["rows"] == 5
    assert data["columns"] == 5

    dataset_id = data["dataset_id"]
    version_id = data["version_id"]

    # 2. List datasets
    list_res = client.get("/api/v1/datasets")
    assert list_res.status_code == 200
    datasets = list_res.json()
    assert any(ds["dataset_id"] == dataset_id for ds in datasets)

    # 3. Retrieve dataset summary
    detail_res = client.get(f"/api/v1/datasets/{dataset_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["dataset_id"] == dataset_id
    assert detail["row_count"] == 5
    assert detail["column_count"] == 5

    # 4. Retrieve dataset profile
    profile_res = client.get(f"/api/v1/datasets/{dataset_id}/profile")
    assert profile_res.status_code == 200
    profile = profile_res.json()
    assert profile["dataset_id"] == dataset_id
    assert profile["version_id"] == version_id
    assert len(profile["columns"]) == 5
    assert "age" in profile["columns"]
    assert profile["columns"]["age"]["missing_count"] == 1

    # 5. Retrieve quality report
    quality_res = client.get(f"/api/v1/datasets/{dataset_id}/quality")
    assert quality_res.status_code == 200
    report = quality_res.json()
    assert report["dataset_id"] == dataset_id
    assert report["version_id"] == version_id
    assert 0.0 <= report["overall_score"] <= 100.0
    assert len(report["issues"]) > 0


def test_api_not_found():
    """Verify 404 responses for non-existent dataset query endpoints."""
    bad_id = "ds_nonexistent_999"

    res1 = client.get(f"/api/v1/datasets/{bad_id}")
    assert res1.status_code == 404

    res2 = client.get(f"/api/v1/datasets/{bad_id}/profile")
    assert res2.status_code == 404

    res3 = client.get(f"/api/v1/datasets/{bad_id}/quality")
    assert res3.status_code == 404
