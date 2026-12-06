"""Service layer for Phase 8 Downstream ML Evaluation.
Coordinates prerequisite validation, data loading with zero mutation checks,
cross-validation evaluation execution, database persistence, and lineage tracking.
"""

import uuid
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.agents.downstream_evaluator import downstream_evaluator
from app.core.logging import get_logger
from app.models.db_models import DatasetModel, DatasetVersionModel, MLEvaluationModel
from app.schemas.enums import LineageEventType
from app.schemas.ml_evaluation import (
    ComparativeEvaluationResult,
    DatasetAlignmentReport,
    DatasetEvaluationResult,
    EvaluationConfig,
    MLEvaluationResponse,
)
from app.services.lineage_service import lineage_service
from app.storage.versioning import versioning_service

logger = get_logger("syntera.services.ml_evaluation")


class DownstreamEvaluationService:
    """Orchestrates controlled empirical benchmarking between raw v0 and trusted vFinal snapshots."""

    def validate_prerequisites(
        self,
        dataset_id: str,
        db: Session,
    ) -> tuple[DatasetModel, DatasetVersionModel, DatasetVersionModel]:
        """Validates that dataset, baseline v0, and certified vFinal artifact exist."""
        dataset = db.query(DatasetModel).filter(DatasetModel.id == dataset_id).first()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset with ID '{dataset_id}' not found.",
            )

        v0_rec = (
            db.query(DatasetVersionModel)
            .filter(DatasetVersionModel.dataset_id == dataset_id, DatasetVersionModel.version_tag == "v0")
            .first()
        )
        if not v0_rec:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Raw baseline snapshot 'v0' not found for dataset '{dataset_id}'.",
            )

        # Look for version marked is_final or tagged vFinal
        vfinal_rec = (
            db.query(DatasetVersionModel)
            .filter(
                DatasetVersionModel.dataset_id == dataset_id,
                (DatasetVersionModel.is_final.is_(True)) | (DatasetVersionModel.version_tag == "vFinal"),
            )
            .order_by(DatasetVersionModel.created_at.desc())
            .first()
        )
        if not vfinal_rec:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="ML evaluation cannot start because no Human Gate 2 approved v_final artifact exists.",
            )

        return dataset, v0_rec, vfinal_rec

    def evaluate_dataset(
        self,
        dataset_id: str,
        config: EvaluationConfig,
        db: Session,
    ) -> MLEvaluationResponse:
        """Executes full reproducible downstream ML evaluation and persists results."""
        logger.info(f"Starting downstream ML evaluation for dataset {dataset_id} on target '{config.target_column}'")

        # 1. Validate Prerequisites
        dataset, v0_rec, vfinal_rec = self.validate_prerequisites(dataset_id=dataset_id, db=db)

        # 2. Check Parquet Snapshots & Pre-evaluation SHA-256
        v0_path = Path(v0_rec.parquet_path)
        vfinal_path = Path(vfinal_rec.parquet_path)

        if not v0_path.exists():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Raw snapshot file '{v0_path}' missing from storage lake.",
            )
        if not vfinal_path.exists():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Trusted snapshot file '{vfinal_path}' missing from storage lake.",
            )

        pre_v0_sha = versioning_service.calculate_sha256(v0_path)
        pre_vfinal_sha = versioning_service.calculate_sha256(vfinal_path)

        # Record evaluation start lineage
        eval_id = f"mleval_{uuid.uuid4().hex[:10]}"
        lineage_service.record_event(
            dataset_id=dataset_id,
            event_type=LineageEventType.ML_EVALUATION_STARTED,
            agent_name="DownstreamEvaluator",
            operation="EVALUATE_DOWNSTREAM_ML",
            source_version_id="v0",
            resulting_version_id=vfinal_rec.version_tag,
            parameters=config.model_dump(),
            metadata={"evaluation_id": eval_id, "target_column": config.target_column},
            db_session=db,
        )

        try:
            # 3. Load Datasets
            df_raw = versioning_service.load_version(str(v0_path))
            df_final = versioning_service.load_version(str(vfinal_path))

            # 4. Execute Alignment, Dual-Snapshot CV, and Comparative Analysis
            alignment, raw_res, final_res, comparison = downstream_evaluator.evaluate_and_compare(
                df_raw=df_raw,
                df_final=df_final,
                raw_version_id=v0_rec.id,
                final_version_id=vfinal_rec.id,
                raw_sha256=v0_rec.sha256_hash,
                final_sha256=vfinal_rec.sha256_hash,
                config=config,
            )

            # 5. Zero-Mutation Verification
            post_v0_sha = versioning_service.calculate_sha256(v0_path)
            post_vfinal_sha = versioning_service.calculate_sha256(vfinal_path)

            if post_v0_sha != pre_v0_sha or post_vfinal_sha != pre_vfinal_sha:
                logger.error(f"Immutability violation detected during ML evaluation for {dataset_id}!")
                raise RuntimeError("Dataset snapshots mutated during downstream evaluation.")

            # 6. Persist MLEvaluationModel
            eval_model = MLEvaluationModel(
                id=eval_id,
                dataset_id=dataset_id,
                raw_version_id=v0_rec.id,
                final_version_id=vfinal_rec.id,
                target_column=config.target_column,
                task_type=str(config.task_type),
                model_name=raw_res.model_name,
                cv_folds=config.cv_folds,
                random_state=config.random_state,
                preprocessing_policy=config.preprocessing_policy,
                config_json=config.model_dump(),
                alignment_json=alignment.model_dump(),
                raw_result_json=raw_res.model_dump(),
                final_result_json=final_res.model_dump(),
                comparison_json=comparison.model_dump(),
                overall_conclusion=str(comparison.overall_conclusion),
                created_at=datetime.utcnow(),
            )
            db.add(eval_model)
            db.commit()

            # 7. Record Completion Lineage
            lineage_service.record_event(
                dataset_id=dataset_id,
                event_type=LineageEventType.ML_EVALUATION_COMPLETED,
                agent_name="DownstreamEvaluator",
                operation="EVALUATE_DOWNSTREAM_ML",
                source_version_id="v0",
                resulting_version_id=vfinal_rec.version_tag,
                parameters={"evaluation_id": eval_id, "conclusion": str(comparison.overall_conclusion)},
                metadata={
                    "metric_differences": comparison.metric_differences,
                    "improvement_percentages": comparison.improvement_percentages,
                    "winner_by_metric": comparison.winner_by_metric,
                },
                db_session=db,
            )

            logger.info(
                f"Downstream evaluation completed for {dataset_id}: conclusion='{comparison.overall_conclusion}'"
            )

            return MLEvaluationResponse(
                id=eval_id,
                evaluation_id=eval_id,
                dataset_id=dataset_id,
                raw_version="v0",
                final_version=vfinal_rec.version_tag,
                target_column=config.target_column,
                task_type=str(config.task_type),
                model_name=raw_res.model_name,
                cv_folds=config.cv_folds,
                random_state=config.random_state,
                preprocessing_policy=config.preprocessing_policy,
                zero_mutation_verified=True,
                raw_sha256_pre=pre_v0_sha,
                raw_sha256_post=post_v0_sha,
                final_sha256_pre=pre_vfinal_sha,
                final_sha256_post=post_vfinal_sha,
                config=config,
                alignment=alignment,
                raw_result=raw_res,
                final_result=final_res,
                comparison=comparison,
                overall_conclusion=str(comparison.overall_conclusion),
                created_at=eval_model.created_at,
            )

        except Exception as e:
            logger.error(f"Downstream evaluation failed for dataset {dataset_id}: {e}", exc_info=True)
            lineage_service.record_event(
                dataset_id=dataset_id,
                event_type=LineageEventType.ML_EVALUATION_FAILED,
                agent_name="DownstreamEvaluator",
                operation="EVALUATE_DOWNSTREAM_ML",
                parameters={"error": str(e)},
                db_session=db,
            )
            if isinstance(e, HTTPException):
                raise e
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Downstream evaluation failed: {str(e)}",
            ) from e

    def get_latest_evaluation(self, dataset_id: str, db: Session) -> MLEvaluationResponse:
        """Retrieves the most recent downstream ML evaluation record for a dataset."""
        model = (
            db.query(MLEvaluationModel)
            .filter(MLEvaluationModel.dataset_id == dataset_id)
            .order_by(MLEvaluationModel.created_at.desc())
            .first()
        )
        if not model:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No downstream ML evaluation found for dataset '{dataset_id}'. Run POST /ml-evaluation first.",
            )

        return MLEvaluationResponse(
            id=model.id,
            evaluation_id=model.id,
            dataset_id=model.dataset_id,
            raw_version="v0",
            final_version="vFinal",
            target_column=model.target_column,
            task_type=model.task_type,
            model_name=model.model_name,
            cv_folds=model.cv_folds,
            random_state=model.random_state,
            preprocessing_policy=model.preprocessing_policy,
            config=EvaluationConfig.model_validate(model.config_json),
            alignment=DatasetAlignmentReport.model_validate(model.alignment_json),
            raw_result=DatasetEvaluationResult.model_validate(model.raw_result_json),
            final_result=DatasetEvaluationResult.model_validate(model.final_result_json),
            comparison=ComparativeEvaluationResult.model_validate(model.comparison_json),
            overall_conclusion=model.overall_conclusion,
            created_at=model.created_at,
        )

    def get_evaluation_by_id(self, dataset_id: str, evaluation_id: str, db: Session) -> MLEvaluationResponse:
        """Retrieves a specific evaluation record by ID."""
        model = (
            db.query(MLEvaluationModel)
            .filter(MLEvaluationModel.dataset_id == dataset_id, MLEvaluationModel.id == evaluation_id)
            .first()
        )
        if not model:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Evaluation '{evaluation_id}' not found for dataset '{dataset_id}'.",
            )

        return MLEvaluationResponse(
            id=model.id,
            evaluation_id=model.id,
            dataset_id=model.dataset_id,
            raw_version="v0",
            final_version="vFinal",
            target_column=model.target_column,
            task_type=model.task_type,
            model_name=model.model_name,
            cv_folds=model.cv_folds,
            random_state=model.random_state,
            preprocessing_policy=model.preprocessing_policy,
            config=EvaluationConfig.model_validate(model.config_json),
            alignment=DatasetAlignmentReport.model_validate(model.alignment_json),
            raw_result=DatasetEvaluationResult.model_validate(model.raw_result_json),
            final_result=DatasetEvaluationResult.model_validate(model.final_result_json),
            comparison=ComparativeEvaluationResult.model_validate(model.comparison_json),
            overall_conclusion=model.overall_conclusion,
            created_at=model.created_at,
        )


ml_evaluation_service = DownstreamEvaluationService()
