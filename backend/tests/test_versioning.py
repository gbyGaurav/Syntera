from pathlib import Path

import pandas as pd
import pytest

from app.storage.versioning import VersioningService


def test_versioning_save_and_load(temp_storage):
    """Test saving a DataFrame to an immutable Parquet version and loading it back."""
    service = VersioningService(base_path=temp_storage)

    df = pd.DataFrame({
        "id": [1, 2, 3],
        "name": ["Alice", "Bob", "Charlie"],
        "score": [85.5, 92.0, 78.5],
    })

    version = service.save_version(
        dataset_id="ds_test",
        version_tag="v0",
        df=df,
        parent_version_id=None,
    )

    assert version.dataset_id == "ds_test"
    assert version.version_tag == "v0"
    assert version.row_count == 3
    assert version.column_count == 3
    assert len(version.sha256_hash) == 64
    assert Path(version.file_path).exists()

    # Load version back
    loaded_df = service.load_version(version.file_path)
    pd.testing.assert_frame_equal(df, loaded_df)


def test_versioning_immutability_enforced(temp_storage):
    """Test that attempting to overwrite an existing version raises FileExistsError."""
    service = VersioningService(base_path=temp_storage)

    df1 = pd.DataFrame({"col": [1, 2, 3]})
    df2 = pd.DataFrame({"col": [4, 5, 6]})

    # Save v0
    service.save_version(dataset_id="ds_immutability", version_tag="v0", df=df1)

    # Attempt to overwrite v0 -> Must raise FileExistsError
    with pytest.raises(FileExistsError) as exc_info:
        service.save_version(dataset_id="ds_immutability", version_tag="v0", df=df2)

    assert "Immutable version violation" in str(exc_info.value)


def test_versioning_metadata_inspection(temp_storage):
    """Test inspecting Parquet metadata without loading whole payload into RAM."""
    service = VersioningService(base_path=temp_storage)

    df = pd.DataFrame({
        "feature_a": [10, 20, 30, 40],
        "feature_b": ["x", "y", "z", "w"],
    })

    version = service.save_version(dataset_id="ds_meta", version_tag="v1", df=df)

    metadata = service.get_version_metadata(version.file_path)
    assert metadata["row_count"] == 4
    assert metadata["column_count"] == 2
    assert "feature_a" in metadata["column_names"]
    assert "feature_b" in metadata["column_names"]
