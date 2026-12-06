import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.config import settings
from app.core.logging import get_logger
from app.schemas.lineage import DatasetVersion

logger = get_logger("syntera.storage.versioning")


class VersioningService:
    """Manages immutable dataset versions persisted as Parquet files with SHA-256 fingerprinting."""

    def __init__(self, base_path: Path | None = None) -> None:
        self.base_path = base_path or settings.versions_dir

    def calculate_sha256(self, file_path: Path) -> str:
        """Calculates cryptographic SHA-256 checksum of a file on disk."""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(65536), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    def get_version_dir(self, dataset_id: str) -> Path:
        """Returns and ensures directory exists for a specific dataset's versions."""
        version_dir = self.base_path / dataset_id
        version_dir.mkdir(parents=True, exist_ok=True)
        return version_dir

    def save_version(
        self,
        dataset_id: str,
        version_tag: str,
        df: pd.DataFrame,
        parent_version_id: str | None = None,
        is_final: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> DatasetVersion:
        """Saves a DataFrame as an immutable Parquet snapshot.
        Enforces strict immutability: raises FileExistsError if target version already exists.
        """
        version_dir = self.get_version_dir(dataset_id)
        target_path = version_dir / f"{version_tag}.parquet"

        # IMMUTABILITY ENFORCEMENT
        if target_path.exists():
            raise FileExistsError(
                f"Immutable version violation: Version '{version_tag}' for dataset '{dataset_id}' "
                f"already exists at {target_path}. Dataset snapshots must never be overwritten."
            )

        # Write to Parquet using PyArrow engine
        df.to_parquet(target_path, engine="pyarrow", index=False)

        # Compute fingerprint
        sha256 = self.calculate_sha256(target_path)
        version_id = f"{dataset_id}_{version_tag}_{sha256[:8]}"

        version_record = DatasetVersion(
            version_id=version_id,
            dataset_id=dataset_id,
            version_tag=version_tag,
            parent_version_id=parent_version_id,
            file_path=str(target_path.resolve()),
            sha256_hash=sha256,
            row_count=len(df),
            column_count=len(df.columns),
            created_at=datetime.utcnow(),
            is_final=is_final,
            metadata=metadata or {},
        )

        logger.info(
            f"Saved immutable version {version_tag} for dataset {dataset_id}",
            extra={
                "dataset_id": dataset_id,
                "version_id": version_id,
                "operation": "save_version",
                "status": "SUCCESS",
            },
        )
        return version_record

    def load_version(self, file_path: str) -> pd.DataFrame:
        """Loads a Parquet dataset version into a DataFrame."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Version snapshot not found: {file_path}")
        return pd.read_parquet(path, engine="pyarrow")

    def get_version_metadata(self, file_path: str) -> dict[str, Any]:
        """Inspects parquet metadata without loading the entire payload into RAM."""
        import pyarrow.parquet as pq
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Version snapshot not found: {file_path}")

        parquet_file = pq.ParquetFile(path)
        return {
            "row_count": parquet_file.metadata.num_rows,
            "column_count": parquet_file.metadata.num_columns,
            "column_names": parquet_file.schema.names,
            "serialized_size": parquet_file.metadata.serialized_size,
        }


# Global singleton instance
versioning_service = VersioningService()
