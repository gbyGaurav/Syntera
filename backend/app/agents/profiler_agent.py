import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from sqlalchemy.orm import Session

from app.agents.base import BaseAgent
from app.core.config import settings
from app.core.logging import get_logger
from app.models.db_models import DatasetProfileModel
from app.schemas.enums import ColumnDataType, LineageEventType
from app.schemas.profiling import ColumnProfile, DatasetProfile
from app.schemas.state import WorkflowState
from app.services.lineage_service import lineage_service
from app.storage.versioning import versioning_service

logger = get_logger("syntera.agents.profiler")


class DataProfilingAgent(BaseAgent):
    """Deterministic agent that extracts structural, statistical, distribution,
    and missingness profiles from a dataset snapshot without using an LLM.
    """

    def __init__(self) -> None:
        super().__init__(
            name="DataProfilingAgent",
            description="Extracts granular statistical distributions, column semantics, and missingness metrics.",
        )
        self.default_operation = "PROFILE_DATASET"

    def infer_column_type(self, series: pd.Series, col_name: str) -> tuple[ColumnDataType, dict[str, bool]]:
        """Infers semantic data type and boolean categorical/numeric flags."""
        total_count = len(series)
        unique_count = int(series.nunique(dropna=True))
        dtype_str = str(series.dtype).lower()

        flags = {
            "is_numeric": False,
            "is_categorical": False,
            "is_datetime": False,
            "is_boolean": False,
            "is_constant": unique_count <= 1,
            "is_primary_key_candidate": False,
        }

        # Check for potential identifier column (e.g. ID, UUID)
        name_lower = col_name.lower().strip()
        is_id_name = (
            name_lower == "id"
            or name_lower.endswith("_id")
            or name_lower.startswith("id_")
            or "uuid" in name_lower
            or "guid" in name_lower
        )
        uniqueness_ratio = unique_count / total_count if total_count > 0 else 0.0

        if is_id_name and (uniqueness_ratio >= settings.IDENTIFIER_UNIQUENESS_THRESHOLD or uniqueness_ratio >= 0.85):
            flags["is_primary_key_candidate"] = True
            return ColumnDataType.IDENTIFIER, flags

        # Boolean
        if pd.api.types.is_bool_dtype(series) or (
            unique_count <= 2 and set(series.dropna().unique()).issubset({True, False, "0", "1", "true", "false", "True", "False"})
        ):
            flags["is_boolean"] = True
            return ColumnDataType.BOOLEAN, flags

        # Datetime
        if pd.api.types.is_datetime64_any_dtype(series):
            flags["is_datetime"] = True
            return ColumnDataType.DATETIME, flags

        # Attempt datetime parsing on object/string series if sample values match dates
        if dtype_str == "object" or pd.api.types.is_string_dtype(series):
            sample_non_null = series.dropna().head(15)
            if len(sample_non_null) > 0 and len(sample_non_null.astype(str).str.strip().iloc[0]) >= 8:
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    try:
                        pd.to_datetime(sample_non_null, format="mixed", errors="raise")
                        flags["is_datetime"] = True
                        return ColumnDataType.DATETIME, flags
                    except Exception:
                        pass

        # Numeric (Float or Integer)
        if pd.api.types.is_numeric_dtype(series):
            flags["is_numeric"] = True
            # Discrete vs Continuous
            if pd.api.types.is_integer_dtype(series) or (unique_count < 20 and unique_count > 1):
                return ColumnDataType.NUMERICAL_DISCRETE, flags
            return ColumnDataType.NUMERICAL_CONTINUOUS, flags

        # Categorical vs Text
        flags["is_categorical"] = True
        if total_count > 0 and (unique_count / total_count) > 0.8 and unique_count > 50:
            return ColumnDataType.TEXT, flags
        return ColumnDataType.CATEGORICAL_NOMINAL, flags

    def profile_column(self, series: pd.Series, col_name: str) -> ColumnProfile:
        """Computes comprehensive statistical distributions for a single column."""
        total_count = int(len(series))
        null_count = int(series.isna().sum())
        null_pct = round((null_count / total_count * 100.0) if total_count > 0 else 0.0, 2)
        unique_count = int(series.nunique(dropna=True))
        cardinality_ratio = round((unique_count / total_count) if total_count > 0 else 0.0, 4)
        unique_pct = round(cardinality_ratio * 100.0, 2)

        inferred_type, flags = self.infer_column_type(series, col_name)

        # Base column profile
        col_prof = ColumnProfile(
            name=col_name,
            inferred_type=inferred_type,
            python_type=str(series.dtype),
            total_count=total_count,
            null_count=null_count,
            null_percentage=null_pct,
            missing_count=null_count,
            missing_percentage=null_pct,
            unique_count=unique_count,
            cardinality=unique_count,
            cardinality_ratio=cardinality_ratio,
            unique_percentage=unique_pct,
            is_constant=flags["is_constant"],
            is_primary_key_candidate=flags["is_primary_key_candidate"],
            is_numeric=flags["is_numeric"],
            is_categorical=flags["is_categorical"],
            is_datetime=flags["is_datetime"],
            is_boolean=flags["is_boolean"],
            sample_values=[v if not pd.isna(v) else None for v in series.dropna().head(5).tolist()],
        )

        # Statistical calculations for Numeric features
        if flags["is_numeric"]:
            clean_series = series.dropna()
            # Infinite count check
            try:
                inf_count = int(np.isinf(clean_series).sum())
                col_prof.infinite_count = inf_count
                clean_finite = clean_series[~np.isinf(clean_series)]
            except Exception:
                clean_finite = clean_series

            if len(clean_finite) > 0:
                col_prof.mean = round(float(clean_finite.mean()), 4)
                col_prof.median = round(float(clean_finite.median()), 4)
                col_prof.std = round(float(clean_finite.std()), 4) if len(clean_finite) > 1 else 0.0
                col_prof.min = round(float(clean_finite.min()), 4)
                col_prof.max = round(float(clean_finite.max()), 4)

                q25 = float(clean_finite.quantile(0.25))
                q75 = float(clean_finite.quantile(0.75))
                iqr = q75 - q25

                col_prof.q1 = round(q25, 4)
                col_prof.q25 = round(q25, 4)
                col_prof.q3 = round(q75, 4)
                col_prof.q75 = round(q75, 4)
                col_prof.iqr = round(iqr, 4)

                # Skewness and Kurtosis
                if len(clean_finite) > 2 and col_prof.std and col_prof.std > 0:
                    try:
                        col_prof.skewness = round(float(stats.skew(clean_finite, bias=False)), 4)
                        col_prof.kurtosis = round(float(stats.kurtosis(clean_finite, bias=False)), 4)
                    except Exception:
                        col_prof.skewness = round(float(clean_finite.skew()), 4)

                # Outlier detection via IQR boundaries [Q1 - 1.5*IQR, Q3 + 1.5*IQR]
                if iqr > 0:
                    lower_bound = q25 - 1.5 * iqr
                    upper_bound = q75 + 1.5 * iqr
                    outliers = clean_finite[(clean_finite < lower_bound) | (clean_finite > upper_bound)]
                    outlier_count = int(len(outliers))
                    col_prof.outlier_count_iqr = outlier_count
                    col_prof.outlier_percentage_iqr = round((outlier_count / len(clean_finite)) * 100.0, 2)
                else:
                    col_prof.outlier_count_iqr = 0
                    col_prof.outlier_percentage_iqr = 0.0

        # Categorical statistics
        if flags["is_categorical"] or flags["is_boolean"] or inferred_type in [ColumnDataType.CATEGORICAL_NOMINAL, ColumnDataType.TEXT]:
            clean_series = series.dropna()
            if len(clean_series) > 0:
                # Top 10 frequencies
                top_counts = clean_series.value_counts().head(10).to_dict()
                col_prof.top_categories = {str(k): int(v) for k, v in top_counts.items()}
                mode_val = clean_series.mode()
                if len(mode_val) > 0:
                    col_prof.mode = str(mode_val.iloc[0])

        return col_prof

    def compute_correlations(self, df: pd.DataFrame, numeric_cols: list[str]) -> list[dict[str, Any]]:
        """Calculates pairwise correlations for numeric features, returning top relationships above threshold."""
        if len(numeric_cols) < 2:
            return []

        try:
            num_df = df[numeric_cols].dropna()
            if len(num_df) < 5:
                return []

            corr_matrix = num_df.corr(method="pearson")
            pairs: list[dict[str, Any]] = []

            for i in range(len(numeric_cols)):
                for j in range(i + 1, len(numeric_cols)):
                    col_a = numeric_cols[i]
                    col_b = numeric_cols[j]
                    val = corr_matrix.loc[col_a, col_b]
                    if not pd.isna(val) and abs(val) >= settings.CORRELATION_THRESHOLD:
                        pairs.append({
                            "column_a": col_a,
                            "column_b": col_b,
                            "correlation": round(float(val), 4),
                            "relationship": "strong_positive" if val > 0 else "strong_negative",
                        })

            # Sort by absolute correlation strength descending, top 20
            pairs.sort(key=lambda x: abs(x["correlation"]), reverse=True)
            return pairs[:20]

        except Exception as e:
            logger.warning(f"Could not compute correlation matrix: {e}")
            return []

    def profile_dataframe(
        self,
        df: pd.DataFrame,
        dataset_id: str,
        version_id: str,
        file_name: str = "dataset.csv",
        file_size_bytes: int = 0,
        sha256_hash: str = "",
        file_format: str = "csv",
    ) -> DatasetProfile:
        """Profiles an entire DataFrame deterministically."""
        row_count = int(len(df))
        column_count = int(len(df.columns))

        # Duplicate row analysis
        dup_count = int(df.duplicated().sum())
        dup_pct = round((dup_count / row_count * 100.0) if row_count > 0 else 0.0, 2)

        # Missing cells analysis
        total_cells = row_count * column_count
        missing_cells = int(df.isna().sum().sum())
        missing_cells_pct = round((missing_cells / total_cells * 100.0) if total_cells > 0 else 0.0, 2)

        # Memory usage in MB
        memory_mb = round(float(df.memory_usage(deep=True).sum()) / (1024 * 1024), 2)

        # Profile columns
        columns_profile: dict[str, ColumnProfile] = {}
        constant_cols: list[str] = []
        high_missing_cols: list[str] = []
        identifiers: list[str] = []
        numeric_cols: list[str] = []
        cat_count = 0
        date_count = 0
        bool_count = 0

        for col in df.columns:
            col_prof = self.profile_column(df[col], str(col))
            columns_profile[str(col)] = col_prof

            if col_prof.is_constant:
                constant_cols.append(str(col))
            if col_prof.missing_percentage >= settings.MISSING_HIGH_THRESHOLD:
                high_missing_cols.append(str(col))
            if col_prof.is_primary_key_candidate:
                identifiers.append(str(col))

            if col_prof.is_numeric:
                numeric_cols.append(str(col))
            elif col_prof.is_categorical:
                cat_count += 1
            elif col_prof.is_datetime:
                date_count += 1
            elif col_prof.is_boolean:
                bool_count += 1

        # Check for potential target column candidate
        target_candidate = None
        for col_name in df.columns:
            lower = str(col_name).lower()
            if lower in ["target", "label", "class", "churn", "survived", "outcome", "status", "price", "revenue"]:
                target_candidate = str(col_name)
                break

        # Strong correlations
        strong_corrs = self.compute_correlations(df, numeric_cols)

        return DatasetProfile(
            dataset_id=dataset_id,
            version_id=version_id,
            file_name=file_name,
            file_size_bytes=file_size_bytes,
            sha256_hash=sha256_hash,
            file_format=file_format,
            row_count=row_count,
            column_count=column_count,
            columns=columns_profile,
            exact_duplicate_rows=dup_count,
            duplicate_row_count=dup_count,
            duplicate_row_percentage=dup_pct,
            missing_cell_count=missing_cells,
            missing_cell_percentage=missing_cells_pct,
            memory_usage_mb=memory_mb,
            numeric_column_count=len(numeric_cols),
            categorical_column_count=cat_count,
            datetime_column_count=date_count,
            boolean_column_count=bool_count,
            constant_column_count=len(constant_cols),
            potential_target_column=target_candidate,
            constant_columns=constant_cols,
            high_missing_columns=high_missing_cols,
            potential_identifiers=identifiers,
            strong_correlations=strong_corrs,
            generated_at=datetime.utcnow(),
        )

    async def execute(self, state: WorkflowState, db_session: Session | None = None) -> WorkflowState:
        """Executes profiling on the current dataset version loaded from immutable parquet storage."""
        dataset_id = state.dataset_id
        version_id = state.current_version or "v0"

        # Determine path to parquet version
        version_path = versioning_service.get_version_dir(dataset_id) / f"{version_id}.parquet"
        if not version_path.exists():
            raise FileNotFoundError(f"Version snapshot {version_id} not found for dataset {dataset_id}")

        df = versioning_service.load_version(str(version_path))
        sha256 = versioning_service.calculate_sha256(version_path)
        size_bytes = version_path.stat().st_size

        profile = self.profile_dataframe(
            df=df,
            dataset_id=dataset_id,
            version_id=version_id,
            file_name=Path(state.original_file_path).name if state.original_file_path else "dataset.csv",
            file_size_bytes=size_bytes,
            sha256_hash=sha256,
            file_format="parquet",
        )

        state.profile = profile

        # Persist to database and record lineage
        db_to_close = None
        db = db_session
        if db is None:
            try:
                from app.db.session import SessionLocal
                db = SessionLocal()
                db_to_close = db
            except Exception:
                db = None

        if db:
            try:
                prof_id = f"prof_{uuid.uuid4().hex[:12]}"
                db_profile = DatasetProfileModel(
                    id=prof_id,
                    dataset_id=dataset_id,
                    version_id=version_id,
                    profile_json=profile.model_dump(mode="json"),
                    created_at=datetime.utcnow(),
                )
                db.add(db_profile)
                db.commit()

                # Record Lineage event
                params = {
                    "rows": profile.row_count,
                    "columns": profile.column_count,
                    "missing_pct": profile.missing_cell_percentage,
                    "duplicate_pct": profile.duplicate_row_percentage,
                }
                meta = {
                    "row_count": profile.row_count,
                    "column_count": profile.column_count,
                    "missing_cell_percentage": profile.missing_cell_percentage,
                }
                lineage_service.record_event(
                    dataset_id=dataset_id,
                    event_type=LineageEventType.PROFILE_GENERATED,
                    agent_name=self.name,
                    operation=self.default_operation,
                    source_version_id=version_id,
                    resulting_version_id=None,
                    parameters=params,
                    metadata=meta,
                    db_session=db,
                )
            except Exception as e:
                logger.warning(f"Could not persist profile or lineage: {e}")
            finally:
                if db_to_close:
                    db_to_close.close()

        logger.info(
            f"DataProfilingAgent completed profiling {dataset_id} ({version_id}): "
            f"{profile.row_count} rows, {profile.column_count} cols",
            extra={
                "dataset_id": dataset_id,
                "version_id": version_id,
                "agent_name": self.name,
                "operation": self.default_operation,
            },
        )
        return state
