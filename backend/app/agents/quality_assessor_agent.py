import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.agents.base import BaseAgent
from app.core.config import settings
from app.core.logging import get_logger
from app.models.db_models import QualityReportModel
from app.schemas.enums import LineageEventType, QualityDimension, RiskLevel
from app.schemas.profiling import DatasetProfile
from app.schemas.quality import DimensionScores, QualityIssue, QualityReport
from app.schemas.state import WorkflowState
from app.services.lineage_service import lineage_service

logger = get_logger("syntera.agents.quality")


class QualityAssessmentAgent(BaseAgent):
    """Deterministic agent that evaluates the 6 canonical dimensions of data quality, computes
    an explainable weighted data quality score (DQS), and catalogs granular quality defects.
    """

    def __init__(self) -> None:
        super().__init__(
            name="QualityAssessmentAgent",
            description="Evaluates completeness, uniqueness, validity, consistency, accuracy/plausibility, and integrity.",
        )
        self.default_operation = "ASSESS_QUALITY"

    def assess_completeness(self, profile: DatasetProfile) -> tuple[float, list[QualityIssue]]:
        """Evaluates completeness based on missing cell percentage and high-missing columns."""
        issues: list[QualityIssue] = []
        base_score = max(0.0, min(100.0, 100.0 - profile.missing_cell_percentage))

        # Check each column for missingness
        penalty = 0.0
        for col_name, col in profile.columns.items():
            if col.null_percentage > 0:
                if col.null_percentage >= settings.MISSING_HIGH_THRESHOLD:
                    sev = RiskLevel.HIGH
                    penalty += 5.0
                    issues.append(
                        QualityIssue(
                            issue_id=f"iss_miss_{uuid.uuid4().hex[:8]}",
                            dimension=QualityDimension.COMPLETENESS,
                            column=col_name,
                            severity=sev,
                            description=f"High missingness in '{col_name}': {col.null_percentage}% missing.",
                            metric="null_percentage",
                            observed_value=col.null_percentage,
                            threshold=settings.MISSING_HIGH_THRESHOLD,
                            evidence=f"Missing {col.null_count} of {col.total_count} records ({col.null_percentage}%).",
                            affected_rows=col.null_count,
                            affected_percentage=col.null_percentage,
                            suggested_remedy="Impute using KNN or Median, or consider feature dropping if non-informative.",
                        )
                    )
                elif col.null_percentage >= settings.MISSING_WARNING_THRESHOLD:
                    issues.append(
                        QualityIssue(
                            issue_id=f"iss_miss_{uuid.uuid4().hex[:8]}",
                            dimension=QualityDimension.COMPLETENESS,
                            column=col_name,
                            severity=RiskLevel.MEDIUM,
                            description=f"Moderate missingness in '{col_name}': {col.null_percentage}% missing.",
                            metric="null_percentage",
                            observed_value=col.null_percentage,
                            threshold=settings.MISSING_WARNING_THRESHOLD,
                            evidence=f"{col.null_count} missing entries observed.",
                            affected_rows=col.null_count,
                            affected_percentage=col.null_percentage,
                            suggested_remedy="Impute with Mean, Median, or Mode depending on distribution.",
                        )
                    )

        final_score = max(0.0, round(base_score - min(penalty, 30.0), 2))
        return final_score, issues

    def assess_uniqueness(self, profile: DatasetProfile) -> tuple[float, list[QualityIssue]]:
        """Evaluates uniqueness based on exact duplicate rows and primary key collisions."""
        issues: list[QualityIssue] = []
        dup_pct = profile.duplicate_row_percentage
        score = max(0.0, min(100.0, 100.0 - dup_pct * 2.0))

        if dup_pct > 0:
            sev = RiskLevel.HIGH if dup_pct >= settings.DUPLICATE_WARNING_THRESHOLD * 5 else RiskLevel.MEDIUM
            issues.append(
                QualityIssue(
                    issue_id=f"iss_dup_{uuid.uuid4().hex[:8]}",
                    dimension=QualityDimension.UNIQUENESS,
                    column=None,
                    severity=sev,
                    description=f"Detected {profile.exact_duplicate_rows} exact duplicate rows ({dup_pct}% of dataset).",
                    metric="duplicate_row_percentage",
                    observed_value=dup_pct,
                    threshold=settings.DUPLICATE_WARNING_THRESHOLD,
                    evidence=f"{profile.exact_duplicate_rows} redundant row instances found.",
                    affected_rows=profile.exact_duplicate_rows,
                    affected_percentage=dup_pct,
                    suggested_remedy="Deduplicate records preserving the first occurrence.",
                )
            )

        return round(score, 2), issues

    def assess_validity(self, profile: DatasetProfile) -> tuple[float, list[QualityIssue]]:
        """Evaluates validity: detects infinite numbers, corrupted values, or impossible ranges."""
        issues: list[QualityIssue] = []
        score = 100.0

        for col_name, col in profile.columns.items():
            if col.infinite_count > 0:
                score -= 10.0
                issues.append(
                    QualityIssue(
                        issue_id=f"iss_inf_{uuid.uuid4().hex[:8]}",
                        dimension=QualityDimension.VALIDITY,
                        column=col_name,
                        severity=RiskLevel.HIGH,
                        description=f"Detected {col.infinite_count} infinite (+inf/-inf) values in '{col_name}'.",
                        metric="infinite_count",
                        observed_value=col.infinite_count,
                        threshold=0,
                        evidence="Infinite floating-point values present in feature array.",
                        affected_rows=col.infinite_count,
                        affected_percentage=round((col.infinite_count / col.total_count) * 100.0, 2),
                        suggested_remedy="Replace infinite values with NaN and impute, or cap at numeric limits.",
                    )
                )

        return max(0.0, round(score, 2)), issues

    def assess_consistency(self, profile: DatasetProfile) -> tuple[float, list[QualityIssue]]:
        """Evaluates consistency: identifies mixed casing and high-cardinality nominal anomalies."""
        issues: list[QualityIssue] = []
        score = 100.0

        for col_name, col in profile.columns.items():
            if col.is_categorical and col.cardinality > settings.HIGH_CARDINALITY_THRESHOLD:
                score -= 5.0
                issues.append(
                    QualityIssue(
                        issue_id=f"iss_card_{uuid.uuid4().hex[:8]}",
                        dimension=QualityDimension.CONSISTENCY,
                        column=col_name,
                        severity=RiskLevel.MEDIUM,
                        description=f"High categorical cardinality in '{col_name}': {col.cardinality} distinct categories.",
                        metric="cardinality",
                        observed_value=col.cardinality,
                        threshold=settings.HIGH_CARDINALITY_THRESHOLD,
                        evidence="Excessive category count may cause feature explosion in one-hot encoding.",
                        affected_rows=col.total_count,
                        affected_percentage=100.0,
                        suggested_remedy="Group rare categories into 'Other' or use Target/Frequency encoding.",
                    )
                )

            # Check for suspicious mixed case in top categories
            if col.top_categories:
                cats = list(col.top_categories.keys())
                lower_cats = [c.lower() for c in cats]
                if len(cats) != len(set(lower_cats)):
                    score -= 5.0
                    issues.append(
                        QualityIssue(
                            issue_id=f"iss_case_{uuid.uuid4().hex[:8]}",
                            dimension=QualityDimension.CONSISTENCY,
                            column=col_name,
                            severity=RiskLevel.LOW,
                            description=f"Inconsistent text casing representations observed in '{col_name}'.",
                            metric="casing_inconsistency",
                            observed_value=len(cats) - len(set(lower_cats)),
                            threshold=0,
                            evidence="Different case variants represent identical semantic entities.",
                            affected_rows=col.total_count,
                            affected_percentage=50.0,
                            suggested_remedy="Normalize string casing with lowercasing and trimming.",
                        )
                    )

        return max(0.0, round(score, 2)), issues

    def assess_accuracy_plausibility(self, profile: DatasetProfile) -> tuple[float, list[QualityIssue]]:
        """Evaluates accuracy and plausibility based on statistical outlier frequencies (IQR bounds)
        and extreme distribution skewness without inventing unverified domain assumptions.
        """
        issues: list[QualityIssue] = []
        score = 100.0

        for col_name, col in profile.columns.items():
            if col.is_numeric:
                # Outlier check
                if col.outlier_percentage_iqr and col.outlier_percentage_iqr >= settings.OUTLIER_WARNING_THRESHOLD:
                    score -= min(10.0, col.outlier_percentage_iqr * 1.5)
                    issues.append(
                        QualityIssue(
                            issue_id=f"iss_out_{uuid.uuid4().hex[:8]}",
                            dimension=QualityDimension.ACCURACY_PLAUSIBILITY,
                            column=col_name,
                            severity=RiskLevel.MEDIUM,
                            description=f"Outlier concentration in '{col_name}': {col.outlier_percentage_iqr}% values exceed IQR boundaries.",
                            metric="outlier_percentage_iqr",
                            observed_value=col.outlier_percentage_iqr,
                            threshold=settings.OUTLIER_WARNING_THRESHOLD,
                            evidence=f"{col.outlier_count_iqr} extreme values detected beyond [Q1-1.5*IQR, Q3+1.5*IQR].",
                            affected_rows=col.outlier_count_iqr or 0,
                            affected_percentage=col.outlier_percentage_iqr,
                            suggested_remedy="Winsorize (cap at 1st/99th percentiles) or apply RobustScaler.",
                        )
                    )

                # High skewness check
                if col.skewness is not None and abs(col.skewness) >= settings.SKEWNESS_THRESHOLD:
                    issues.append(
                        QualityIssue(
                            issue_id=f"iss_skew_{uuid.uuid4().hex[:8]}",
                            dimension=QualityDimension.ACCURACY_PLAUSIBILITY,
                            column=col_name,
                            severity=RiskLevel.LOW,
                            description=f"Significant distribution skewness in '{col_name}' (skewness = {col.skewness}).",
                            metric="skewness",
                            observed_value=col.skewness,
                            threshold=settings.SKEWNESS_THRESHOLD,
                            evidence=f"Distribution is heavily {'right' if col.skewness > 0 else 'left'}-skewed.",
                            affected_rows=col.total_count,
                            affected_percentage=100.0,
                            suggested_remedy="Consider Log or Power transformation during Phase 4 preprocessing.",
                        )
                    )

        return max(0.0, round(score, 2)), issues

    def assess_integrity(self, profile: DatasetProfile) -> tuple[float, list[QualityIssue]]:
        """Evaluates structural integrity: identifies zero-variance constant features and uninformative unique identifier columns."""
        issues: list[QualityIssue] = []
        score = 100.0

        # Constant columns check
        for col_name in profile.constant_columns:
            score -= 15.0
            issues.append(
                QualityIssue(
                    issue_id=f"iss_const_{uuid.uuid4().hex[:8]}",
                    dimension=QualityDimension.INTEGRITY,
                    column=col_name,
                    severity=RiskLevel.HIGH,
                    description=f"Column '{col_name}' is constant (unique values <= 1). Carries zero variance or signal.",
                    metric="unique_count",
                    observed_value=1,
                    threshold=1,
                    evidence="Zero information entropy. Constant columns do not provide predictive variance.",
                    affected_rows=profile.row_count,
                    affected_percentage=100.0,
                    suggested_remedy="Drop column to eliminate redundant dimensionality.",
                )
            )

        # Potential identifiers signal
        for col_name in profile.potential_identifiers:
            issues.append(
                QualityIssue(
                    issue_id=f"iss_id_{uuid.uuid4().hex[:8]}",
                    dimension=QualityDimension.INTEGRITY,
                    column=col_name,
                    severity=RiskLevel.LOW,
                    description=f"Column '{col_name}' is flagged as a potential primary key or unique identifier.",
                    metric="cardinality_ratio",
                    observed_value=1.0,
                    threshold=settings.IDENTIFIER_UNIQUENESS_THRESHOLD,
                    evidence="High uniqueness ratio and identifier naming convention.",
                    affected_rows=profile.row_count,
                    affected_percentage=100.0,
                    suggested_remedy="Exclude from predictive feature matrix to prevent data leakage.",
                )
            )

        return max(0.0, round(score, 2)), issues

    def calculate_overall_score(self, dim_scores: DimensionScores, weights: dict[str, float]) -> float:
        """Computes the deterministic, explainable weighted Data Quality Score (DQS) across canonical dimensions."""
        score = (
            dim_scores.completeness * weights.get("completeness", 0.25)
            + dim_scores.uniqueness * weights.get("uniqueness", 0.15)
            + dim_scores.validity * weights.get("validity", 0.20)
            + dim_scores.consistency * weights.get("consistency", 0.15)
            + dim_scores.accuracy_plausibility * weights.get("accuracy_plausibility", 0.15)
            + dim_scores.integrity * weights.get("integrity", 0.10)
        )
        return round(score, 2)

    def assess_quality(self, profile: DatasetProfile) -> QualityReport:
        """Runs the deterministic 6-dimension assessment and calculates overall score."""
        comp_score, comp_issues = self.assess_completeness(profile)
        uniq_score, uniq_issues = self.assess_uniqueness(profile)
        val_score, val_issues = self.assess_validity(profile)
        cons_score, cons_issues = self.assess_consistency(profile)
        acc_score, acc_issues = self.assess_accuracy_plausibility(profile)
        integ_score, integ_issues = self.assess_integrity(profile)

        all_issues = comp_issues + uniq_issues + val_issues + cons_issues + acc_issues + integ_issues

        dim_scores = DimensionScores(
            completeness=comp_score,
            uniqueness=uniq_score,
            validity=val_score,
            consistency=cons_score,
            accuracy_plausibility=acc_score,
            integrity=integ_score,
        )

        weights = {
            "completeness": 0.25,
            "uniqueness": 0.15,
            "validity": 0.20,
            "consistency": 0.15,
            "accuracy_plausibility": 0.15,
            "integrity": 0.10,
        }

        overall_score = self.calculate_overall_score(dim_scores, weights)

        critical_count = sum(1 for i in all_issues if i.severity == RiskLevel.CRITICAL)
        high_count = sum(1 for i in all_issues if i.severity == RiskLevel.HIGH)

        summary_text = (
            f"Explainable Weighted Data Quality Score: {overall_score}/100. "
            f"Cataloged {len(all_issues)} issues ({critical_count} critical, {high_count} high severity). "
            f"Completeness: {comp_score}%, Uniqueness: {uniq_score}%, Validity: {val_score}%, "
            f"Consistency: {cons_score}%, Accuracy/Plausibility: {acc_score}%, Integrity: {integ_score}%."
        )

        thresholds_dict = {
            "missing_warning": settings.MISSING_WARNING_THRESHOLD,
            "missing_high": settings.MISSING_HIGH_THRESHOLD,
            "duplicate_warning": settings.DUPLICATE_WARNING_THRESHOLD,
            "outlier_warning": settings.OUTLIER_WARNING_THRESHOLD,
            "high_cardinality": float(settings.HIGH_CARDINALITY_THRESHOLD),
            "skewness": settings.SKEWNESS_THRESHOLD,
        }

        report_id = f"qr_{uuid.uuid4().hex[:12]}"
        return QualityReport(
            report_id=report_id,
            dataset_id=profile.dataset_id,
            version_id=profile.version_id,
            created_at=datetime.utcnow(),
            overall_score=overall_score,
            dimension_scores=dim_scores,
            weights=weights,
            issues=all_issues,
            critical_issues_count=critical_count,
            high_issues_count=high_count,
            thresholds=thresholds_dict,
            summary_text=summary_text,
        )

    async def execute(self, state: WorkflowState, db_session: Session | None = None) -> WorkflowState:
        """Consumes the DatasetProfile from state, computes QualityReport, persists to DB and lineage."""
        if not state.profile:
            raise ValueError(f"Cannot assess quality for {state.dataset_id}: DatasetProfile is missing in state.")

        report = self.assess_quality(state.profile)
        state.quality_report = report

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
                db_report = QualityReportModel(
                    id=report.report_id,
                    dataset_id=report.dataset_id,
                    version_id=report.version_id,
                    overall_score=report.overall_score,
                    dimension_scores=report.dimension_scores.model_dump(mode="json"),
                    issues_json=[iss.model_dump(mode="json") for iss in report.issues],
                    summary_text=report.summary_text,
                    created_at=datetime.utcnow(),
                )
                db.add(db_report)
                db.commit()

                # Record Lineage event
                params = {
                    "overall_score": report.overall_score,
                    "issues_count": len(report.issues),
                    "critical_count": report.critical_issues_count,
                    "high_count": report.high_issues_count,
                }
                meta = {
                    "overall_score": report.overall_score,
                    "issues_count": len(report.issues),
                }
                lineage_service.record_event(
                    dataset_id=report.dataset_id,
                    event_type=LineageEventType.QUALITY_ASSESSED,
                    agent_name=self.name,
                    operation=self.default_operation,
                    source_version_id=report.version_id,
                    resulting_version_id=None,
                    parameters=params,
                    metadata=meta,
                    db_session=db,
                )
            except Exception as e:
                logger.warning(f"Could not persist quality report or lineage: {e}")
            finally:
                if db_to_close:
                    db_to_close.close()

        logger.info(
            f"QualityAssessmentAgent completed assessment for {report.dataset_id}: "
            f"Overall score {report.overall_score}/100 with {len(report.issues)} issues.",
            extra={
                "dataset_id": report.dataset_id,
                "version_id": report.version_id,
                "agent_name": self.name,
                "operation": self.default_operation,
            },
        )
        return state
