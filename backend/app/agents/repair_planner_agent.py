import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.agents.base import BaseAgent
from app.core.logging import get_logger
from app.models.db_models import RepairPlanModel
from app.schemas.enums import (
    HumanGate1Status,
    LineageEventType,
    QualityDimension,
    RepairOperationType,
    RiskLevel,
    WorkflowStatus,
)
from app.schemas.profiling import DatasetProfile
from app.schemas.quality import QualityReport
from app.schemas.repair import (
    RepairAlternative,
    RepairEvidence,
    RepairOperation,
    RepairPlan,
    RepairRisk,
)
from app.schemas.state import WorkflowState
from app.services.lineage_service import lineage_service

logger = get_logger("syntera.agents.repair_planner")


class RepairPlannerAgent(BaseAgent):
    """Deterministic intelligence agent that evaluates the Phase 2 DatasetProfile and QualityReport,
    synthesizes an explainable, structured RepairPlan with alternatives, risk assessments,
    and execution dependencies across the canonical 6 quality dimensions and ML encoding needs.

    Strict Phase Boundary:
    Phase 3 decides what should be repaired and presents options for Human Gate 1 approval.
    Phase 3 NEVER mutates datasets or executes actual transformations (deferred to Phase 4).
    """

    def __init__(self) -> None:
        super().__init__(
            name="RepairPlannerAgent",
            description="Formulates deterministic, explainable AI repair recommendations and encoding plans for Human Gate 1.",
        )
        self.default_operation = "PLAN_REPAIRS"

    def plan_repairs(self, profile: DatasetProfile, quality_report: QualityReport) -> RepairPlan:
        """Translates empirical profiling and quality defect evidence into structured repair operations."""
        operations: list[RepairOperation] = []
        op_lookup: dict[str, str] = {}  # key -> operation_id for dependency linking

        # =========================================================================
        # 1. UNIQUENESS DIMENSION (Priority: CRITICAL, executes first)
        # =========================================================================
        if profile.exact_duplicate_rows > 0:
            op_id = f"op_dup_{uuid.uuid4().hex[:8]}"
            op_lookup["duplicate_removal"] = op_id
            dup_ev = RepairEvidence(
                metric="duplicate_row_percentage",
                observed_value=profile.duplicate_row_percentage,
                threshold=1.0,
                description=f"{profile.exact_duplicate_rows} exact duplicate rows ({profile.duplicate_row_percentage}%).",
                affected_rows=profile.exact_duplicate_rows,
                affected_percentage=profile.duplicate_row_percentage,
            )
            op = RepairOperation(
                operation_id=op_id,
                quality_dimension=QualityDimension.UNIQUENESS,
                operation_type=RepairOperationType.DUPLICATE_REMOVAL,
                target_columns=[],
                strategy="drop_exact_duplicates",
                reason=f"Detected {profile.exact_duplicate_rows} exact duplicate rows ({profile.duplicate_row_percentage}%). "
                       f"Redundant identical records artificially inflate sample density and cause training bias.",
                evidence=f"{profile.exact_duplicate_rows} redundant rows ({profile.duplicate_row_percentage}% of dataset).",
                evidence_details=dup_ev,
                proposed_parameters={"keep": "first"},
                risk_level=RiskLevel.LOW,
                risk_details=RepairRisk(
                    level=RiskLevel.LOW,
                    impact_summary="Deletes redundant identical rows; preserves original first occurrence.",
                    data_loss_risk=False,
                ),
                expected_effect=f"Reduces dataset size by {profile.exact_duplicate_rows} rows, restoring uniqueness to 100%.",
                requires_human_approval=True,
                execution_agent="DuplicateAgent",
                priority=RiskLevel.CRITICAL,
                depends_on=[],
                alternatives=[
                    RepairAlternative(
                        strategy="flag_duplicates_only",
                        risk=RiskLevel.LOW,
                        description="Add a boolean indicator feature '_is_duplicate' without dropping rows.",
                        expected_impact="Retains all rows but requires downstream model adaptation.",
                        parameters={"add_indicator_column": True},
                    )
                ],
            )
            operations.append(op)

        # =========================================================================
        # 2. VALIDITY DIMENSION (Priority: HIGH)
        # =========================================================================
        for col_name, col in profile.columns.items():
            if col.infinite_count > 0:
                op_id = f"op_inf_{uuid.uuid4().hex[:8]}"
                op_lookup[f"validity_{col_name}"] = op_id
                deps = [op_lookup["duplicate_removal"]] if "duplicate_removal" in op_lookup else []
                ev = RepairEvidence(
                    metric="infinite_count",
                    observed_value=col.infinite_count,
                    threshold=0,
                    description=f"{col.infinite_count} infinite values detected in '{col_name}'.",
                    affected_rows=col.infinite_count,
                    affected_percentage=round((col.infinite_count / col.total_count) * 100.0, 2),
                )
                op = RepairOperation(
                    operation_id=op_id,
                    quality_dimension=QualityDimension.VALIDITY,
                    operation_type=RepairOperationType.INVALID_VALUE_HANDLING,
                    target_columns=[col_name],
                    strategy="replace_with_nan_and_impute",
                    reason=f"Infinite floating-point values (+inf/-inf) in '{col_name}' violate mathematical validity "
                           f"and cause gradient instability or crashes in estimators.",
                    evidence=f"{col.infinite_count} infinite values observed in numerical array.",
                    evidence_details=ev,
                    proposed_parameters={"replace_values": ["+inf", "-inf"], "replacement": "NaN"},
                    risk_level=RiskLevel.MEDIUM,
                    risk_details=RepairRisk(
                        level=RiskLevel.MEDIUM,
                        impact_summary="Coerces infinite values to missing markers for subsequent controlled imputation.",
                        data_loss_risk=False,
                    ),
                    expected_effect=f"Replaces {col.infinite_count} invalid values with NaN for safe imputation.",
                    requires_human_approval=True,
                    execution_agent="MissingValueAgent",
                    priority=RiskLevel.HIGH,
                    depends_on=deps,
                    alternatives=[
                        RepairAlternative(
                            strategy="clip_to_finite_extremes",
                            risk=RiskLevel.MEDIUM,
                            description="Cap infinite values at float64 minimum and maximum finite boundaries.",
                            expected_impact="Eliminates infinities without introducing NaN markers.",
                            parameters={"method": "clip_finite"},
                        )
                    ],
                )
                operations.append(op)

        # =========================================================================
        # 3. COMPLETENESS DIMENSION (Priority: HIGH / MEDIUM)
        # =========================================================================
        for col_name, col in profile.columns.items():
            if col.null_count > 0:
                op_id = f"op_miss_{uuid.uuid4().hex[:8]}"
                op_lookup[f"missing_{col_name}"] = op_id
                deps = [op_lookup["duplicate_removal"]] if "duplicate_removal" in op_lookup else []
                if f"validity_{col_name}" in op_lookup:
                    deps.append(op_lookup[f"validity_{col_name}"])

                ev = RepairEvidence(
                    metric="null_percentage",
                    observed_value=col.null_percentage,
                    threshold=5.0,
                    description=f"{col.null_count} missing values ({col.null_percentage}%) in '{col_name}'.",
                    affected_rows=col.null_count,
                    affected_percentage=col.null_percentage,
                )

                # Rule: High missingness >= 50% recommends column drop consideration
                if col.null_percentage >= 50.0:
                    op = RepairOperation(
                        operation_id=op_id,
                        quality_dimension=QualityDimension.COMPLETENESS,
                        operation_type=RepairOperationType.MISSING_VALUE_COLUMN_DROP,
                        target_columns=[col_name],
                        strategy="drop_column",
                        reason=f"Column '{col_name}' exhibits severe missingness ({col.null_percentage}%). "
                               f"Imputing more than 50% synthetic values risks severe distribution distortion.",
                        evidence=f"{col.null_count} of {col.total_count} records are missing ({col.null_percentage}%).",
                        evidence_details=ev,
                        proposed_parameters={"drop_threshold": 50.0},
                        risk_level=RiskLevel.HIGH,
                        risk_details=RepairRisk(
                            level=RiskLevel.HIGH,
                            impact_summary="Permanently drops column from feature matrix; potential feature loss.",
                            data_loss_risk=True,
                        ),
                        expected_effect=f"Drops '{col_name}', avoiding ungrounded synthetic imputation.",
                        requires_human_approval=True,
                        execution_agent="MissingValueAgent",
                        priority=RiskLevel.HIGH,
                        depends_on=deps,
                        alternatives=[
                            RepairAlternative(
                                strategy="knn_imputation",
                                risk=RiskLevel.HIGH,
                                description="Impute missing entries using k-Nearest Neighbors from complete features.",
                                expected_impact="Preserves feature but introduces synthetic estimations.",
                                parameters={"k": 5},
                            ),
                            RepairAlternative(
                                strategy="indicator_and_median",
                                risk=RiskLevel.MEDIUM,
                                description="Add binary '_is_missing' indicator column and fill with median.",
                                expected_impact="Preserves missingness signal explicitly for tree models.",
                                parameters={"add_indicator": True},
                            ),
                        ],
                    )
                # Moderate missingness < 50%
                elif col.is_numeric:
                    is_skewed = col.skewness is not None and abs(col.skewness) >= 1.0
                    strat = "median" if is_skewed else "mean"
                    rationale_skew = "Distribution is skewed; median imputation is robust against outliers." if is_skewed else "Distribution is approximately symmetric; mean imputation preserves expected value."
                    op = RepairOperation(
                        operation_id=op_id,
                        quality_dimension=QualityDimension.COMPLETENESS,
                        operation_type=RepairOperationType.MISSING_VALUE_IMPUTATION,
                        target_columns=[col_name],
                        strategy=strat,
                        reason=f"Numerical missingness in '{col_name}' ({col.null_percentage}%). {rationale_skew}",
                        evidence=f"{col.null_count} missing entries ({col.null_percentage}%). Skewness: {col.skewness}.",
                        evidence_details=ev,
                        proposed_parameters={"strategy": strat},
                        risk_level=RiskLevel.LOW,
                        risk_details=RepairRisk(
                            level=RiskLevel.LOW,
                            impact_summary=f"Imputes {col.null_count} entries using statistical {strat}.",
                            data_loss_risk=False,
                        ),
                        expected_effect=f"Restores '{col_name}' completeness to 100% without altering sample size.",
                        requires_human_approval=True,
                        execution_agent="MissingValueAgent",
                        priority=RiskLevel.HIGH if col.null_percentage >= 20.0 else RiskLevel.MEDIUM,
                        depends_on=deps,
                        alternatives=[
                            RepairAlternative(
                                strategy="knn",
                                risk=RiskLevel.MEDIUM,
                                description="KNN multivariate imputation using 5 nearest neighbors.",
                                expected_impact="Considers inter-feature correlations at cost of higher compute.",
                                parameters={"k": 5},
                            ),
                            RepairAlternative(
                                strategy="mean" if strat == "median" else "median",
                                risk=RiskLevel.LOW,
                                description=f"Use {'mean' if strat == 'median' else 'median'} instead of {strat}.",
                                expected_impact="Standard univariate statistical fill.",
                                parameters={"strategy": "mean" if strat == "median" else "median"},
                            ),
                        ],
                    )
                else:
                    # Categorical / string missingness
                    op = RepairOperation(
                        operation_id=op_id,
                        quality_dimension=QualityDimension.COMPLETENESS,
                        operation_type=RepairOperationType.MISSING_VALUE_IMPUTATION,
                        target_columns=[col_name],
                        strategy="mode",
                        reason=f"Categorical missingness in '{col_name}' ({col.null_percentage}%). Most frequent category fill preserves dominant category structure.",
                        evidence=f"{col.null_count} missing entries observed.",
                        evidence_details=ev,
                        proposed_parameters={"strategy": "mode"},
                        risk_level=RiskLevel.LOW,
                        risk_details=RepairRisk(
                            level=RiskLevel.LOW,
                            impact_summary="Imputes missing categorical values using highest-frequency category.",
                            data_loss_risk=False,
                        ),
                        expected_effect=f"Eliminates missing entries in '{col_name}'.",
                        requires_human_approval=True,
                        execution_agent="MissingValueAgent",
                        priority=RiskLevel.MEDIUM,
                        depends_on=deps,
                        alternatives=[
                            RepairAlternative(
                                strategy="constant_unknown",
                                risk=RiskLevel.LOW,
                                description="Impute with dedicated constant label 'Missing' or 'Unknown'.",
                                expected_impact="Explicitly separates missing status into distinct category level.",
                                parameters={"fill_value": "Unknown"},
                            )
                        ],
                    )
                operations.append(op)

        # =========================================================================
        # 4. CONSISTENCY DIMENSION (Priority: MEDIUM)
        # =========================================================================
        for col_name, col in profile.columns.items():
            if col.is_categorical and col.top_categories:
                cats = list(col.top_categories.keys())
                lower_cats = [c.lower() for c in cats]
                if len(cats) != len(set(lower_cats)):
                    op_id = f"op_case_{uuid.uuid4().hex[:8]}"
                    op_lookup[f"casing_{col_name}"] = op_id
                    deps = []
                    if f"missing_{col_name}" in op_lookup:
                        deps.append(op_lookup[f"missing_{col_name}"])

                    op = RepairOperation(
                        operation_id=op_id,
                        quality_dimension=QualityDimension.CONSISTENCY,
                        operation_type=RepairOperationType.CATEGORY_NORMALIZATION,
                        target_columns=[col_name],
                        strategy="lower_and_strip",
                        reason=f"Categorical feature '{col_name}' contains redundant case variations "
                               f"representing identical semantic entities (e.g., lowercase vs uppercase).",
                        evidence="Case sensitivity discrepancy across top observed categories.",
                        evidence_details=RepairEvidence(
                            metric="casing_inconsistency",
                            observed_value=len(cats) - len(set(lower_cats)),
                            description="Mixed casing variants of same lexical token.",
                            affected_rows=col.total_count,
                            affected_percentage=50.0,
                        ),
                        proposed_parameters={"operation": "lower_strip"},
                        risk_level=RiskLevel.LOW,
                        risk_details=RepairRisk(
                            level=RiskLevel.LOW,
                            impact_summary="Normalizes string representations with lowercase and whitespace trimming.",
                            data_loss_risk=False,
                        ),
                        expected_effect="Unifies categorical levels, reducing artificial cardinality inflation.",
                        requires_human_approval=True,
                        execution_agent="EncodingAgent",
                        priority=RiskLevel.MEDIUM,
                        depends_on=deps,
                        alternatives=[
                            RepairAlternative(
                                strategy="title_case",
                                risk=RiskLevel.LOW,
                                description="Convert string values to Title Case (e.g. 'United States').",
                                expected_impact="Capitalizes first letter of each word consistently.",
                                parameters={"operation": "title_strip"},
                            )
                        ],
                    )
                    operations.append(op)

        # =========================================================================
        # 5. ACCURACY / PLAUSIBILITY DIMENSION (Priority: MEDIUM / LOW)
        # =========================================================================
        for col_name, col in profile.columns.items():
            if col.is_numeric and col.outlier_percentage_iqr and col.outlier_percentage_iqr >= 3.0:
                op_id = f"op_out_{uuid.uuid4().hex[:8]}"
                op_lookup[f"outlier_{col_name}"] = op_id
                deps = []
                if f"missing_{col_name}" in op_lookup:
                    deps.append(op_lookup[f"missing_{col_name}"])

                ev = RepairEvidence(
                    metric="outlier_percentage_iqr",
                    observed_value=col.outlier_percentage_iqr,
                    threshold=3.0,
                    description=f"{col.outlier_count_iqr} values ({col.outlier_percentage_iqr}%) exceed [Q1-1.5*IQR, Q3+1.5*IQR].",
                    affected_rows=col.outlier_count_iqr or 0,
                    affected_percentage=col.outlier_percentage_iqr,
                )

                op = RepairOperation(
                    operation_id=op_id,
                    quality_dimension=QualityDimension.ACCURACY_PLAUSIBILITY,
                    operation_type=RepairOperationType.OUTLIER_HANDLING,
                    target_columns=[col_name],
                    strategy="winsorize_percentiles",
                    reason=f"Statistical plausibility review for '{col_name}': {col.outlier_percentage_iqr}% of values lie beyond IQR boundaries. "
                           f"While statistical outliers are not inherently erroneous real-world data, extreme magnitudes disproportionately distort "
                           f"linear model coefficients, variance estimations, and gradient descent stability.",
                    evidence=f"{col.outlier_count_iqr} values exceed [Q1 - 1.5*IQR, Q3 + 1.5*IQR] bounds.",
                    evidence_details=ev,
                    proposed_parameters={"lower_quantile": 0.01, "upper_quantile": 0.99},
                    risk_level=RiskLevel.MEDIUM,
                    risk_details=RepairRisk(
                        level=RiskLevel.MEDIUM,
                        impact_summary="Caps values at 1st and 99th percentiles without dropping records.",
                        data_loss_risk=False,
                    ),
                    expected_effect="Compresses extreme tails to percentile boundaries while retaining all observations.",
                    requires_human_approval=True,
                    execution_agent="OutlierAgent",
                    priority=RiskLevel.MEDIUM,
                    depends_on=deps,
                    alternatives=[
                        RepairAlternative(
                            strategy="retain_and_robust_scale",
                            risk=RiskLevel.LOW,
                            description="Leave outlier values unmodified and apply RobustScaler (IQR normalization) in Phase 4.",
                            expected_impact="Protects raw measurement integrity while neutralizing scale effects.",
                            parameters={"scaler": "RobustScaler"},
                        ),
                        RepairAlternative(
                            strategy="iqr_clipping",
                            risk=RiskLevel.MEDIUM,
                            description="Strictly clip values at Q1 - 1.5*IQR and Q3 + 1.5*IQR boundaries.",
                            expected_impact="Guarantees zero values outside Tukey fences.",
                            parameters={"multiplier": 1.5},
                        ),
                    ],
                )
                operations.append(op)

        # High skewness transformation
        for col_name, col in profile.columns.items():
            if col.is_numeric and col.skewness is not None and abs(col.skewness) >= 2.0:
                # Only if min >= 0 for log transform
                if col.min is not None and col.min >= 0:
                    op_id = f"op_skew_{uuid.uuid4().hex[:8]}"
                    deps = []
                    if f"outlier_{col_name}" in op_lookup:
                        deps.append(op_lookup[f"outlier_{col_name}"])

                    op = RepairOperation(
                        operation_id=op_id,
                        quality_dimension=QualityDimension.ACCURACY_PLAUSIBILITY,
                        operation_type=RepairOperationType.ROBUST_TRANSFORMATION,
                        target_columns=[col_name],
                        strategy="log1p",
                        reason=f"Significant distribution skewness in '{col_name}' (skewness = {col.skewness}). "
                               f"Logarithmic transformation stabilizes variance and normalizes residual distributions.",
                        evidence=f"Distribution skewness is {col.skewness} (threshold 2.0).",
                        evidence_details=RepairEvidence(
                            metric="skewness",
                            observed_value=col.skewness,
                            threshold=2.0,
                            description=f"Severe {'right' if col.skewness > 0 else 'left'} skewness.",
                            affected_rows=col.total_count,
                            affected_percentage=100.0,
                        ),
                        proposed_parameters={"transformation": "log1p"},
                        risk_level=RiskLevel.LOW,
                        risk_details=RepairRisk(
                            level=RiskLevel.LOW,
                            impact_summary="Applies log(1 + x) transformation; requires non-negative values.",
                            data_loss_risk=False,
                        ),
                        expected_effect="Reduces distribution skewness toward gaussian symmetry.",
                        requires_human_approval=True,
                        execution_agent="TransformationAgent",
                        priority=RiskLevel.LOW,
                        depends_on=deps,
                        alternatives=[
                            RepairAlternative(
                                strategy="no_transformation",
                                risk=RiskLevel.LOW,
                                description="Leave feature scale as raw values.",
                                expected_impact="Useful if targeting tree-based models invariant to monotonic scaling.",
                                parameters={},
                            )
                        ],
                    )
                    operations.append(op)

        # =========================================================================
        # 6. INTEGRITY DIMENSION (Priority: HIGH)
        # =========================================================================
        # Constant columns (zero entropy)
        for col_name in profile.constant_columns:
            op_id = f"op_const_{uuid.uuid4().hex[:8]}"
            op_lookup[f"const_{col_name}"] = op_id
            op = RepairOperation(
                operation_id=op_id,
                quality_dimension=QualityDimension.INTEGRITY,
                operation_type=RepairOperationType.CONSTANT_COLUMN_REMOVAL,
                target_columns=[col_name],
                strategy="drop_constant_column",
                reason=f"Column '{col_name}' carries zero variance (all values are identical). "
                       f"It provides zero mutual information or discriminative power for machine learning.",
                evidence="Unique value count <= 1.",
                evidence_details=RepairEvidence(
                    metric="unique_count",
                    observed_value=1,
                    threshold=1,
                    description=f"Zero-variance constant feature across all {profile.row_count} rows.",
                    affected_rows=profile.row_count,
                    affected_percentage=100.0,
                ),
                proposed_parameters={},
                risk_level=RiskLevel.LOW,
                risk_details=RepairRisk(
                    level=RiskLevel.LOW,
                    impact_summary="Safely drops redundant uninformative column to reduce dimensionality.",
                    data_loss_risk=False,
                ),
                expected_effect=f"Removes column '{col_name}', optimizing feature space.",
                requires_human_approval=True,
                execution_agent="MissingValueAgent",
                priority=RiskLevel.HIGH,
                depends_on=[],
                alternatives=[],
            )
            operations.append(op)

        # Identifier / Primary key protection
        for col_name in profile.potential_identifiers:
            op_id = f"op_id_{uuid.uuid4().hex[:8]}"
            op_lookup[f"id_{col_name}"] = op_id
            op = RepairOperation(
                operation_id=op_id,
                quality_dimension=QualityDimension.INTEGRITY,
                operation_type=RepairOperationType.ID_COLUMN_REVIEW,
                target_columns=[col_name],
                strategy="exclude_from_features",
                reason=f"Column '{col_name}' has been flagged as a unique record identifier or primary key candidate. "
                       f"Including unique identifiers in training data causes target leakage, arbitrary overfitting, "
                       f"and disastrous out-of-sample generalization. It MUST NOT be one-hot encoded.",
                evidence="High uniqueness ratio and identifier naming convention.",
                evidence_details=RepairEvidence(
                    metric="cardinality_ratio",
                    observed_value=1.0,
                    threshold=0.95,
                    description="Uniqueness ratio matches primary key criteria.",
                    affected_rows=profile.row_count,
                    affected_percentage=100.0,
                ),
                proposed_parameters={"exclude_from_features": True, "retain_as_metadata": True},
                risk_level=RiskLevel.LOW,
                risk_details=RepairRisk(
                    level=RiskLevel.LOW,
                    impact_summary="Excludes ID from feature matrix while preserving it in metadata.",
                    leakage_risk=False,
                ),
                expected_effect="Prevents catastrophic target leakage and protects ML model from spurious ID correlations.",
                requires_human_approval=True,
                execution_agent="EncodingAgent",
                priority=RiskLevel.HIGH,
                depends_on=[],
                alternatives=[
                    RepairAlternative(
                        strategy="drop_completely",
                        risk=RiskLevel.LOW,
                        description="Drop identifier column entirely from dataset versions.",
                        expected_impact="Removes ID tracking capability.",
                        parameters={"drop_column": True},
                    )
                ],
            )
            operations.append(op)

        # =========================================================================
        # 7. ENCODING PLANNING (NEW REQUIREMENT — Phase 3 Plans, Phase 4 Executes)
        # =========================================================================
        # Identify categorical columns that require encoding for ML/DL readiness
        ordinal_keywords = {"rating", "grade", "level", "tier", "education", "priority", "status", "stage"}

        for col_name, col in profile.columns.items():
            # Skip if constant or identifier (already handled by Integrity safeguards)
            if col_name in profile.constant_columns or col_name in profile.potential_identifiers:
                continue

            if col.is_categorical or col.inferred_type in ("categorical_nominal", "categorical_ordinal"):
                op_id = f"op_enc_{uuid.uuid4().hex[:8]}"
                deps = []
                if f"missing_{col_name}" in op_lookup:
                    deps.append(op_lookup[f"missing_{col_name}"])
                if f"casing_{col_name}" in op_lookup:
                    deps.append(op_lookup[f"casing_{col_name}"])

                # Sub-case A: Binary categorical (cardinality == 2)
                if col.cardinality == 2:
                    op = RepairOperation(
                        operation_id=op_id,
                        quality_dimension=QualityDimension.CONSISTENCY,
                        operation_type=RepairOperationType.BINARY_ENCODING,
                        target_columns=[col_name],
                        strategy="binary_mapping",
                        reason=f"Binary categorical feature '{col_name}' has exactly 2 unique levels. "
                               f"Binary encoding (0/1 mapping) converts feature to numerical tensor without increasing dimensionality.",
                        evidence=f"Cardinality is 2. Categories: {list((col.top_categories or {}).keys())}.",
                        evidence_details=RepairEvidence(
                            metric="cardinality",
                            observed_value=2,
                            description="Binary categorical level count.",
                            affected_rows=col.total_count,
                            affected_percentage=100.0,
                        ),
                        proposed_parameters={"drop_first": True, "encoding_type": "binary"},
                        risk_level=RiskLevel.LOW,
                        risk_details=RepairRisk(
                            level=RiskLevel.LOW,
                            impact_summary="Transforms binary categories to 0 and 1 integer values.",
                            data_loss_risk=False,
                        ),
                        expected_effect="Creates single numerical binary feature suitable for linear, tree, and neural models.",
                        requires_human_approval=True,
                        execution_agent="EncodingAgent",
                        priority=RiskLevel.MEDIUM,
                        depends_on=deps,
                        alternatives=[
                            RepairAlternative(
                                strategy="one_hot_2col",
                                risk=RiskLevel.LOW,
                                description="Encode as 2 separate one-hot indicator columns.",
                                expected_impact="Adds 1 redundant dimension (collinear).",
                                parameters={"drop_first": False},
                            )
                        ],
                    )
                    operations.append(op)

                # Sub-case B: Low-cardinality nominal (3 <= cardinality <= 10)
                elif 3 <= col.cardinality <= 10:
                    is_ordinal_name = any(k in col_name.lower() for k in ordinal_keywords)

                    if is_ordinal_name:
                        # Ordinal Candidate with Human Review requirement
                        op = RepairOperation(
                            operation_id=op_id,
                            quality_dimension=QualityDimension.CONSISTENCY,
                            operation_type=RepairOperationType.ORDINAL_ENCODING,
                            target_columns=[col_name],
                            strategy="ordinal_human_review_required",
                            reason=f"Feature '{col_name}' exhibits potential natural ordering ({col.cardinality} levels). "
                                   f"Ordinal encoding requires human confirmation of explicit category ranking to prevent arbitrary numerical bias.",
                            evidence=f"Cardinality: {col.cardinality}. Keyword hint matching ordinal semantics.",
                            evidence_details=RepairEvidence(
                                metric="cardinality",
                                observed_value=col.cardinality,
                                description="Potential ordered categories.",
                                affected_rows=col.total_count,
                                affected_percentage=100.0,
                            ),
                            proposed_parameters={"requires_ordering_definition": True, "levels": list((col.top_categories or {}).keys())},
                            risk_level=RiskLevel.MEDIUM,
                            risk_details=RepairRisk(
                                level=RiskLevel.MEDIUM,
                                impact_summary="Requires human operator to verify or specify integer hierarchy.",
                                data_loss_risk=False,
                            ),
                            expected_effect="Encodes ordered levels monotonically into single integer column.",
                            requires_human_approval=True,
                            execution_agent="EncodingAgent",
                            priority=RiskLevel.MEDIUM,
                            depends_on=deps,
                            alternatives=[
                                RepairAlternative(
                                    strategy="one_hot_nominal",
                                    risk=RiskLevel.LOW,
                                    description="Treat as unordered nominal and apply One-Hot Encoding.",
                                    expected_impact=f"Expands feature into {col.cardinality} binary indicators without ranking assumptions.",
                                    parameters={"handle_unknown": "ignore"},
                                )
                            ],
                        )
                    else:
                        # Standard Low-Cardinality Nominal
                        op = RepairOperation(
                            operation_id=op_id,
                            quality_dimension=QualityDimension.CONSISTENCY,
                            operation_type=RepairOperationType.ONE_HOT_ENCODING,
                            target_columns=[col_name],
                            strategy="one_hot_encoding",
                            reason=f"Nominal categorical feature '{col_name}' with {col.cardinality} distinct levels. "
                                   f"One-Hot Encoding produces orthogonal binary indicators with zero implicit ordinal bias.",
                            evidence=f"Cardinality: {col.cardinality} distinct categories.",
                            evidence_details=RepairEvidence(
                                metric="cardinality",
                                observed_value=col.cardinality,
                                description="Nominal category cardinality.",
                                affected_rows=col.total_count,
                                affected_percentage=100.0,
                            ),
                            proposed_parameters={"handle_unknown": "ignore", "drop_first": False},
                            risk_level=RiskLevel.LOW,
                            risk_details=RepairRisk(
                                level=RiskLevel.LOW,
                                impact_summary=f"Expands '{col_name}' into {col.cardinality} binary columns.",
                                data_loss_risk=False,
                            ),
                            expected_effect=f"Transforms categorical feature into {col.cardinality} binary tensors.",
                            requires_human_approval=True,
                            execution_agent="EncodingAgent",
                            priority=RiskLevel.MEDIUM,
                            depends_on=deps,
                            alternatives=[
                                RepairAlternative(
                                    strategy="frequency_encoding",
                                    risk=RiskLevel.LOW,
                                    description="Encode categories by their occurrence frequency ratio.",
                                    expected_impact="Maintains single column dimension at expense of non-uniqueness.",
                                    parameters={},
                                )
                            ],
                        )
                    operations.append(op)

                # Sub-case C: High-Cardinality Categorical (> 10)
                elif col.cardinality > 10:
                    op = RepairOperation(
                        operation_id=op_id,
                        quality_dimension=QualityDimension.CONSISTENCY,
                        operation_type=RepairOperationType.HIGH_CARDINALITY_ENCODING_REVIEW,
                        target_columns=[col_name],
                        strategy="frequency_or_target_encoding",
                        reason=f"High cardinality detected in '{col_name}' ({col.cardinality} unique categories). "
                               f"Blindly applying One-Hot Encoding would trigger severe feature explosion (adding {col.cardinality} sparse columns), "
                               f"degrading model training latency and memory footprint. Target Encoding is an alternative, but requires "
                               f"leakage-safe out-of-fold cross-validation during Phase 4 execution.",
                        evidence=f"{col.cardinality} unique categories in feature.",
                        evidence_details=RepairEvidence(
                            metric="cardinality",
                            observed_value=col.cardinality,
                            threshold=10,
                            description=f"High category count ({col.cardinality}).",
                            affected_rows=col.total_count,
                            affected_percentage=100.0,
                        ),
                        proposed_parameters={"strategy": "frequency", "target_encoding_cv_folds": 5, "require_leakage_safety": True},
                        risk_level=RiskLevel.HIGH,
                        risk_details=RepairRisk(
                            level=RiskLevel.HIGH,
                            impact_summary="High-cardinality transformation requires careful selection to avoid curse of dimensionality or target leakage.",
                            leakage_risk=True,
                        ),
                        expected_effect="Preserves compact dimensionality while preventing target leakage.",
                        requires_human_approval=True,
                        execution_agent="EncodingAgent",
                        priority=RiskLevel.HIGH,
                        depends_on=deps,
                        alternatives=[
                            RepairAlternative(
                                strategy="group_rare_and_one_hot",
                                risk=RiskLevel.MEDIUM,
                                description="Group categories with <1% frequency into 'Other', then one-hot encode top levels.",
                                expected_impact="Caps dimensionality expansion while retaining major category signal.",
                                parameters={"frequency_threshold": 0.01},
                            ),
                            RepairAlternative(
                                strategy="target_encoding_oof",
                                risk=RiskLevel.HIGH,
                                description="Out-of-fold target encoding with additive smoothing.",
                                expected_impact="Encodes categorical directly against target label without leakage.",
                                parameters={"cv_folds": 5, "smoothing": 10.0},
                            ),
                        ],
                    )
                    operations.append(op)

        # =========================================================================
        # 8. PLAN ASSEMBLY & RISK ASSESSMENT
        # =========================================================================
        high_risk_count = sum(1 for op in operations if op.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL))
        overall_risk = (
            RiskLevel.CRITICAL if any(op.risk_level == RiskLevel.CRITICAL for op in operations)
            else RiskLevel.HIGH if high_risk_count > 0
            else RiskLevel.MEDIUM if any(op.risk_level == RiskLevel.MEDIUM for op in operations)
            else RiskLevel.LOW
        )

        plan_id = f"plan_{uuid.uuid4().hex[:12]}"
        rationale = (
            f"Synthesized {len(operations)} explainable repair operations across canonical quality dimensions "
            f"and ML encoding readiness based on empirical Phase 2 profiling (DQS: {quality_report.overall_score}/100). "
            f"Identified {high_risk_count} high-risk operations requiring explicit human approval."
        )

        plan = RepairPlan(
            plan_id=plan_id,
            dataset_id=profile.dataset_id,
            version_id=profile.version_id or "v0",
            source_version=profile.version_id or "v0",
            created_at=datetime.utcnow(),
            generated_at=datetime.utcnow(),
            quality_score=quality_report.overall_score,
            operations=operations,
            recommendations=operations,
            overall_risk=overall_risk,
            rationale=rationale,
            status=HumanGate1Status.PENDING,
            total_operations=len(operations),
            high_risk_count=high_risk_count,
            estimated_runtime_seconds=round(len(operations) * 0.15, 2),
        )
        return plan

    async def execute(self, state: WorkflowState, db_session: Session | None = None) -> WorkflowState:
        """Consumes profile and quality report from state, generates RepairPlan, persists to DB and lineage."""
        if not state.profile:
            raise ValueError(f"Cannot generate repair plan for {state.dataset_id}: DatasetProfile is missing in state.")
        if not state.quality_report:
            raise ValueError(f"Cannot generate repair plan for {state.dataset_id}: QualityReport is missing in state.")

        plan = self.plan_repairs(state.profile, state.quality_report)
        state.repair_plan = plan
        state.status = WorkflowStatus.REPAIR_PLANNING

        # Persist to DB and Lineage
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
                # Check for existing repair plan and delete or update
                existing = db.query(RepairPlanModel).filter(RepairPlanModel.dataset_id == plan.dataset_id).first()
                if existing:
                    existing.version_id = plan.version_id
                    existing.status = plan.status
                    existing.recommendations_json = [op.model_dump(mode="json") for op in plan.operations]
                    existing.total_operations = plan.total_operations
                    existing.high_risk_count = plan.high_risk_count
                    existing.created_at = datetime.utcnow()
                else:
                    db_plan = RepairPlanModel(
                        id=plan.plan_id,
                        dataset_id=plan.dataset_id,
                        version_id=plan.version_id,
                        status=plan.status,
                        recommendations_json=[op.model_dump(mode="json") for op in plan.operations],
                        total_operations=plan.total_operations,
                        high_risk_count=plan.high_risk_count,
                        created_at=datetime.utcnow(),
                    )
                    db.add(db_plan)
                db.commit()

                # Record Lineage event
                params = {
                    "total_operations": plan.total_operations,
                    "high_risk_count": plan.high_risk_count,
                    "overall_risk": plan.overall_risk,
                }
                meta = {
                    "plan_id": plan.plan_id,
                    "quality_score": plan.quality_score,
                }
                lineage_service.record_event(
                    dataset_id=plan.dataset_id,
                    event_type=LineageEventType.REPAIR_PLANNED,
                    agent_name=self.name,
                    operation=self.default_operation,
                    source_version_id=plan.version_id,
                    resulting_version_id=None,  # No dataset mutation in Phase 3
                    parameters=params,
                    metadata=meta,
                    db_session=db,
                )
            except Exception as e:
                logger.warning(f"Could not persist repair plan to DB or lineage: {e}")
            finally:
                if db_to_close:
                    db_to_close.close()

        logger.info(
            f"RepairPlannerAgent completed repair planning for {plan.dataset_id}: "
            f"{plan.total_operations} operations planned ({plan.high_risk_count} high risk).",
            extra={
                "dataset_id": plan.dataset_id,
                "plan_id": plan.plan_id,
                "total_operations": plan.total_operations,
            },
        )
        return state
