export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  api_version?: string;
}

export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export type HumanGate1Status = 'PENDING' | 'APPROVED' | 'MODIFIED' | 'EDITED_AND_APPROVED' | 'REJECTED';
export type HumanGate2Status = 'PENDING' | 'APPROVE' | 'APPROVED' | 'REJECT' | 'REJECTED' | 'REQUEST_CHANGES' | 'OVERRIDDEN';
export type ReadinessStatus = 'READY' | 'READY_WITH_WARNINGS' | 'NOT_READY' | 'REVIEW_REQUIRED';
export type CriticVerdict = 'PASS' | 'WARNING' | 'FAIL';

export interface ColumnProfile {
  name: string;
  inferred_type: string;
  python_type: string;
  total_count: number;
  null_count: number;
  null_percentage: number;
  unique_count: number;
  cardinality_ratio: number;
  is_constant: boolean;
  is_primary_key_candidate: boolean;
  is_numeric?: boolean;
  is_categorical?: boolean;
  is_datetime?: boolean;
  is_boolean?: boolean;
  missing_count?: number;
  missing_percentage?: number;
  cardinality?: number;
  mean?: number;
  median?: number;
  std?: number;
  min?: number;
  max?: number;
  q1?: number;
  q3?: number;
  iqr?: number;
  skewness?: number;
  kurtosis?: number;
  outlier_count?: number;
  outlier_percentage?: number;
  infinite_count?: number;
  top_categories?: Record<string, number>;
}

export interface CorrelationPair {
  column_a: string;
  column_b: string;
  correlation: number;
  relationship: string;
}

export interface DatasetProfile {
  dataset_id: string;
  version_id?: string;
  file_name: string;
  file_size_bytes: number;
  sha256_hash: string;
  file_format: string;
  row_count: number;
  column_count: number;
  columns: Record<string, ColumnProfile>;
  exact_duplicate_rows: number;
  duplicate_row_percentage: number;
  total_missing_cells?: number;
  missing_cell_percentage?: number;
  memory_usage_mb: number;
  numeric_columns?: string[];
  categorical_columns?: string[];
  datetime_columns?: string[];
  boolean_columns?: string[];
  constant_columns?: string[];
  potential_identifiers?: string[];
  strong_correlations?: CorrelationPair[];
  potential_target_column?: string;
  generated_at?: string;
}

export interface QualityIssue {
  issue_id: string;
  dimension: string;
  column?: string;
  severity: RiskLevel;
  description: string;
  affected_rows: number;
  affected_percentage: number;
  sample_records?: any[];
  suggested_remedy?: string;
  metric?: string;
  observed_value?: any;
  threshold?: any;
  evidence?: string;
}

export interface DimensionScores {
  completeness: number;
  uniqueness: number;
  validity: number;
  consistency: number;
  accuracy_plausibility: number;
  integrity: number;
}

export interface QualityReport {
  report_id: string;
  dataset_id: string;
  version_id?: string;
  overall_score: number;
  dimension_scores: DimensionScores;
  weights?: Record<string, number>;
  issues: QualityIssue[];
  critical_issues_count?: number;
  high_issues_count?: number;
  thresholds?: Record<string, any>;
  summary_text: string;
  created_at?: string;
}

export interface DatasetUploadResponse {
  dataset_id: string;
  version_id: string;
  filename: string;
  file_type: string;
  rows: number;
  columns: number;
  sha256: string;
  status: string;
  message: string;
}

export interface DatasetSummary {
  dataset_id: string;
  original_name: string;
  filename?: string;
  file_type: string;
  size_bytes: number;
  sha256_hash: string;
  current_version: string;
  row_count: number;
  column_count: number;
  status: string;
  created_at: string;
  has_profile: boolean;
  has_quality_report: boolean;
}

export interface RepairEvidence {
  metric: string;
  observed_value: any;
  threshold?: any;
  description: string;
  affected_rows: number;
  affected_percentage: number;
}

export interface RepairRisk {
  level: RiskLevel;
  impact_summary: string;
  data_loss_risk?: boolean;
  leakage_risk?: boolean;
}

export interface RepairAlternative {
  strategy: string;
  risk: RiskLevel;
  description: string;
  expected_impact: string;
  parameters?: Record<string, any>;
}

export interface RepairOperation {
  operation_id: string;
  quality_dimension: string;
  operation_type: string;
  target_columns: string[];
  reason: string;
  evidence: string;
  evidence_details?: RepairEvidence;
  proposed_parameters: Record<string, any>;
  risk_level: RiskLevel;
  risk_details?: RepairRisk;
  expected_effect: string;
  requires_human_approval: boolean;
  execution_agent: string;
  priority: RiskLevel;
  depends_on: string[];
  strategy: string;
  alternatives: RepairAlternative[];

  // Compatibility fields
  recommendation_id?: string;
  columns?: string[];
  operation?: string;
  parameters?: Record<string, any>;
  risk?: RiskLevel;
  expected_impact?: string;
  agent_target?: string;

  // Gate 1 decision status
  user_status: HumanGate1Status;
  user_override_strategy?: string;
  user_override_parameters?: Record<string, any>;
  user_comments?: string;
  is_enabled: boolean;
}

export type RepairRecommendation = RepairOperation;

export interface RepairPlan {
  plan_id: string;
  dataset_id: string;
  version_id: string;
  source_version?: string;
  created_at?: string;
  generated_at?: string;
  quality_score?: number;
  operations: RepairOperation[];
  recommendations?: RepairOperation[];
  overall_risk: RiskLevel;
  rationale?: string;
  status: HumanGate1Status;
  total_operations: number;
  high_risk_count: number;
  estimated_runtime_seconds?: number;
}

export interface ModificationItem {
  recommendation_id: string;
  action: HumanGate1Status;
  override_strategy?: string;
  override_parameters?: Record<string, any>;
  comments?: string;
}

export interface Gate1ApprovalPayload {
  decision: HumanGate1Status;
  reviewer_id?: string;
  comments?: string;
  modifications?: ModificationItem[];
}

export interface Gate1StatusResponse {
  dataset_id: string;
  gate_number: number;
  status: HumanGate1Status | string;
  plan_id?: string;
  reviewer_id?: string;
  decided_at?: string;
  comments?: string;
  has_decision: boolean;
  payload?: any;
}

// Phase 4: Deterministic Repair Execution & Encoding Metadata
export interface EncodingMetadata {
  column: string;
  encoding_type: string;
  original_categories?: string[];
  mapping?: Record<string, any>;
  generated_columns?: string[];
  dropped_column?: string | null;
  null_representation?: string;
  cardinality?: number;
}

export interface RepairExecutionResult {
  operation_id: string;
  agent_name: string;
  operation_type: string;
  success: boolean;
  status: 'SUCCESS' | 'FAILED' | 'BLOCKED' | 'SKIPPED' | 'REVIEW_REQUIRED';
  rows_before: number;
  rows_after: number;
  columns_before: number;
  columns_after: number;
  affected_columns: string[];
  generated_columns?: string[];
  dropped_columns?: string[];
  changes_summary: string;
  metrics?: Record<string, any>;
  encoding_metadata?: EncodingMetadata;
  error?: string | null;
  error_code?: string | null;
  execution_time_ms?: number;
  details?: Record<string, any>;
}

export interface RepairPlanExecutionSummary {
  dataset_id: string;
  plan_id: string;
  source_version: string;
  resulting_version?: string;
  resulting_version_id?: string;
  resulting_parquet_path?: string;
  resulting_sha256?: string;
  status: 'SUCCESS' | 'FAILED' | 'PARTIAL';
  total_operations: number;
  executed_operations: number;
  blocked_operations: number;
  failed_operations: number;
  rows_before: number;
  rows_after: number;
  columns_before: number;
  columns_after: number;
  duration_ms: number;
  operation_results: RepairExecutionResult[];
  warnings: string[];
  error?: string | null;
  executed_at: string;
}

export interface DatasetRepairVersionItem {
  version_id: string;
  version_tag: string;
  parent_version_id?: string | null;
  sha256_hash: string;
  row_count: number;
  column_count: number;
  created_at: string;
  metadata?: Record<string, any>;
}

export interface DatasetRepairExecutionsResponse {
  dataset_id: string;
  current_version: string;
  status: string;
  versions: DatasetRepairVersionItem[];
  telemetry_count: number;
}

// Phase 5: Empirical Differential Validation & Adversarial Critic Types
export type ValidationStatus = 'PASS' | 'PASS_WITH_WARNINGS' | 'FAIL';

export interface ShapeComparison {
  rows_before: number;
  rows_after: number;
  row_delta: number;
  row_retention_ratio: number;
  columns_before: number;
  columns_after: number;
  column_delta: number;
  memory_before_mb: number;
  memory_after_mb: number;
  memory_delta_mb: number;
  has_accidental_index: boolean;
  has_duplicate_columns: boolean;
}

export interface DimensionValidationResult {
  dimension: string;
  score_before: number;
  score_after: number;
  score_delta: number;
  improved: boolean;
  status: ValidationStatus;
  metrics_before: Record<string, any>;
  metrics_after: Record<string, any>;
  warnings: string[];
}

export interface DistributionValidationResult {
  column: string;
  data_type: string;
  wasserstein_distance?: number;
  ks_statistic?: number;
  ks_p_value?: number;
  mean_before: number;
  mean_after: number;
  mean_shift_sigma: number;
  std_before: number;
  std_after: number;
  std_shift_ratio: number;
  median_before: number;
  median_after: number;
  quantiles_before?: Record<string, number>;
  quantiles_after?: Record<string, number>;
  status: ValidationStatus;
  warnings: string[];
}

export interface EncodingValidationResult {
  column: string;
  original_type: string;
  unique_categories_before: number;
  generated_columns: string[];
  generated_columns_count: number;
  encoding_type: string;
  mapping?: Record<string, any>;
  dimension_expansion_ratio: number;
  has_accidental_index: boolean;
  all_values_valid: boolean;
  status: ValidationStatus;
  warnings: string[];
}

export interface RepairSpecificValidationResult {
  operation_type: string;
  target_columns: string[];
  status: ValidationStatus;
  before_evidence: Record<string, any>;
  after_evidence: Record<string, any>;
  delta_summary: string;
  warnings: string[];
}

export interface ValidationReport {
  validation_id: string;
  dataset_id: string;
  source_version: string;
  repaired_version: string;
  overall_status: ValidationStatus;
  pre_repair_score: number;
  post_repair_score: number;
  score_delta: number;
  shape_comparison: ShapeComparison;
  before_metrics: Record<string, any>;
  after_metrics: Record<string, any>;
  dimension_results: DimensionValidationResult[];
  distribution_results: DistributionValidationResult[];
  encoding_results: EncodingValidationResult[];
  repair_results: RepairSpecificValidationResult[];
  warnings: string[];
  failures: string[];
  generated_at: string;
}

export interface CriticFinding {
  finding_id: string;
  finding_type: string;
  severity: RiskLevel;
  title: string;
  description: string;
  evidence: string;
  observed_value?: any;
  threshold?: any;
  affected_columns?: string[];
  affected_operation?: string;
  recommended_action: string;
}

export interface CriticReport {
  critic_id: string;
  dataset_id: string;
  source_version: string;
  repaired_version: string;
  verdict: CriticVerdict;
  severity: RiskLevel;
  risk_score: number;
  findings: CriticFinding[];
  affected_columns: string[];
  recommended_action: string;
  iteration: number;
  generated_at: string;
}

export interface ValidationAndCriticResponse {
  validation_report: ValidationReport;
  critic_report: CriticReport;
}

export interface ReadinessCheck {
  check_id: string;
  check_name: string;
  status: 'PASS' | 'WARNING' | 'FAIL' | 'REVIEW_REQUIRED';
  severity: RiskLevel;
  description: string;
  observed_value?: any;
  threshold?: any;
  affected_columns: string[];
  evidence: string;
  recommendation: string;
  is_blocking: boolean;
}

export interface TargetInformation {
  target_column: string | null;
  target_type: string | null;
  status: 'IDENTIFIED' | 'NOT_SPECIFIED' | 'TARGET_REVIEW_REQUIRED' | 'NOT_READY';
  class_distribution?: Record<string, number> | null;
  class_imbalance_ratio?: number | null;
  is_target_separated: boolean;
  leakage_concerns: string[];
  recommendation: string;
}

export interface EncodingSummary {
  encoded_columns: string[];
  remaining_categorical_columns: string[];
  encoding_types: Record<string, string>;
  is_encoding_complete: boolean;
  excessive_cardinality_columns: string[];
}

export interface ScalingSummary {
  scaling_status: 'SCALED' | 'NOT_SCALED' | 'UNKNOWN' | 'NOT_REQUIRED';
  features_needing_scaling: string[];
  evidence: string;
}

export interface LeakageRisk {
  risk_type: string;
  severity: RiskLevel;
  affected_columns: string[];
  description: string;
  evidence: string;
}

export interface ReadinessReport {
  report_id: string;
  dataset_id: string;
  evaluated_version: string;
  parent_version?: string | null;
  overall_status: ReadinessStatus;
  readiness_score: number;
  component_scores: Record<string, number>;
  deductions: Array<{ component: string; deduction: number; reason: string }>;
  blocking_issues: string[];
  warnings: string[];
  checks: ReadinessCheck[];
  feature_count: number;
  row_count: number;
  target_information: TargetInformation;
  encoding_summary: EncodingSummary;
  scaling_summary: ScalingSummary;
  leakage_risks: LeakageRisk[];
  generated_at: string;
}

export interface Gate2ApprovalPayload {
  decision: HumanGate2Status;
  reviewer_id?: string;
  reason?: string;
  comments?: string;
  acknowledged_risks?: string[];
  target_columns_feedback?: Record<string, string>;
}

export interface Gate2StatusResponse {
  dataset_id: string;
  version: string;
  gate_status: HumanGate2Status;
  decision?: string;
  reviewer_id?: string;
  reason?: string;
  comments?: string;
  readiness_status?: ReadinessStatus;
  readiness_score?: number;
  is_finalized: boolean;
  final_version_id?: string | null;
  final_version_sha256?: string | null;
  final_parquet_path?: string | null;
  decided_at?: string | null;
  can_approve?: boolean;
  blocking_reasons?: string[];
  critic_verdict?: string | null;
  critic_severity?: string | null;
  validation_status?: string | null;
}

export interface FinalDatasetResponse {
  dataset_id: string;
  version_id: string;
  version_tag: string;
  parent_version_id: string;
  sha256_hash: string;
  row_count: number;
  column_count: number;
  parquet_path: string;
  is_final: boolean;
  finalized_at: string;
  readiness_score?: number;
  readiness_status?: ReadinessStatus;
  approved_by: string;
}

// ==========================================
// PHASE 7: AUDIT REPORT & LINEAGE INTERFACES
// ==========================================

export interface ExecutiveSummaryAudit {
  project_name: string;
  tagline: string;
  academic_title: string;
  dataset_name: string;
  dataset_id: string;
  execution_id: string;
  original_version: string;
  final_version?: string | null;
  pipeline_status: string;
  original_dqs: number;
  post_repair_dqs?: number | null;
  readiness_score?: number | null;
  final_readiness_status?: ReadinessStatus | string | null;
  human_gate_1_decision?: HumanGate1Status | string | null;
  human_gate_2_decision?: HumanGate2Status | string | null;
  finalization_status: string;
  summary_narrative: string;
}

export interface ParentChildRelationship {
  parent_version: string;
  child_version: string;
  operation: string;
}

export interface DatasetOverviewAudit {
  dataset_id: string;
  filename: string;
  file_format: string;
  initial_row_count: number;
  initial_column_count: number;
  original_sha256: string;
  ingestion_timestamp: string;
  original_version: string;
  latest_version: string;
  final_version?: string | null;
  parent_child_relationships: ParentChildRelationship[];
}

export interface ProfileColumnSummary {
  name: string;
  inferred_type: string;
  python_type: string;
  null_count: number;
  null_percentage: number;
  unique_count: number;
  cardinality_ratio: number;
  is_constant: boolean;
  is_primary_key_candidate: boolean;
  mean?: number | null;
  std?: number | null;
  median?: number | null;
  skewness?: number | null;
  kurtosis?: number | null;
  iqr?: number | null;
  infinite_count: number;
}

export interface InitialDataProfileAudit {
  total_rows: number;
  total_columns: number;
  columns: ProfileColumnSummary[];
  constant_columns: string[];
  primary_key_candidates: string[];
  potential_target_column?: string | null;
  strong_correlations_count: number;
}

export interface QualityIssueSummaryAudit {
  issue_id: string;
  dimension: string;
  column?: string | null;
  severity: RiskLevel;
  description: string;
  affected_rows: number;
  affected_percentage: number;
  metric?: string | null;
  observed_value?: any;
  threshold?: any;
  suggested_remedy?: string | null;
}

export interface InitialQualityAssessmentAudit {
  overall_score: number;
  weights: Record<string, number>;
  dimension_scores: Record<string, number>;
  issues: QualityIssueSummaryAudit[];
  critical_issues_count: number;
  high_issues_count: number;
  summary_text: string;
}

export interface RepairOperationAuditItem {
  operation_id: string;
  operation_type: string;
  target_columns: string[];
  reason: string;
  evidence: string;
  parameters: Record<string, any>;
  expected_effect: string;
  risk: RiskLevel;
  dependencies: string[];
  status: string;
}

export interface RepairPlanAudit {
  plan_id: string;
  version_id: string;
  total_operations: number;
  high_risk_count: number;
  overall_risk: RiskLevel;
  operations: RepairOperationAuditItem[];
}

export interface Gate1Audit {
  decision: HumanGate1Status | string;
  decided_at?: string | null;
  reviewer_id: string;
  comments?: string | null;
  approved_operations_count: number;
  customized_operations_count: number;
  rejected_operations_count: number;
  modifications: Array<Record<string, any>>;
}

export interface VersionLineageNode {
  version_id: string;
  version_tag: string;
  parent_version_id?: string | null;
  sha256_hash: string;
  row_count: number;
  column_count: number;
  created_at: string;
  is_final: boolean;
  agent: string;
  operation: string;
  status: string;
}

export interface RepairExecutionAndLineageAudit {
  versions: VersionLineageNode[];
  lineage_path: string;
  total_versions_count: number;
}

export interface ValidationDimensionResultAudit {
  dimension: string;
  score_before: number;
  score_after: number;
  score_delta: number;
  status: string;
}

export interface DistributionShiftAudit {
  column: string;
  wasserstein_distance?: number | null;
  ks_statistic?: number | null;
  ks_p_value?: number | null;
  mean_shift_sigma?: number | null;
  status: string;
}

export interface EncodingValidationAudit {
  column: string;
  encoding_type: string;
  generated_columns_count: number;
  dimension_expansion_ratio: number;
  all_values_valid: boolean;
  status: string;
}

export interface ValidationAudit {
  has_validation: boolean;
  validation_id?: string | null;
  source_version?: string | null;
  repaired_version?: string | null;
  overall_status: string;
  pre_repair_score: number;
  post_repair_score: number;
  score_delta: number;
  row_delta: number;
  column_delta: number;
  row_retention_ratio: number;
  dimension_results: ValidationDimensionResultAudit[];
  distribution_shifts: DistributionShiftAudit[];
  encoding_results: EncodingValidationAudit[];
}

export interface CriticFindingAudit {
  finding_id: string;
  finding_type: string;
  severity: RiskLevel;
  title: string;
  description: string;
  evidence: string;
  recommended_action: string;
}

export interface CriticIterationAudit {
  iteration: number;
  verdict: CriticVerdict | string;
  risk_score: number;
  findings_count: number;
}

export interface CriticAudit {
  has_critic: boolean;
  critic_id?: string | null;
  verdict: CriticVerdict | string;
  severity: RiskLevel;
  risk_score: number;
  iteration: number;
  iteration_history: CriticIterationAudit[];
  findings: CriticFindingAudit[];
  is_escalated: boolean;
}

export interface ReadinessCheckAudit {
  check_id: string;
  check_name: string;
  status: string;
  severity: RiskLevel;
  is_blocking: boolean;
  evidence: string;
  recommendation: string;
}

export interface ReadinessAudit {
  has_readiness: boolean;
  report_id?: string | null;
  readiness_score: number;
  overall_status: ReadinessStatus | string;
  component_scores: Record<string, number>;
  deductions: Array<Record<string, any>>;
  blocking_issues: string[];
  warnings: string[];
  checks: ReadinessCheckAudit[];
  target_column?: string | null;
  target_type?: string | null;
  class_imbalance_ratio?: number | null;
  features_needing_scaling_count: number;
  leakage_risks_count: number;
}

export interface Gate2Audit {
  evaluated_version?: string | null;
  decision: HumanGate2Status | string;
  decided_at?: string | null;
  reviewer_id: string;
  reason?: string | null;
  comments?: string | null;
  acknowledged_risks: string[];
  outcome_summary: string;
}

export interface FinalArtifactCertificationAudit {
  is_finalized: boolean;
  status_message: string;
  vfinal_id?: string | null;
  parent_candidate_version?: string | null;
  final_row_count?: number | null;
  final_column_count?: number | null;
  sha256_hash?: string | null;
  parquet_path?: string | null;
  finalized_at?: string | null;
  approved_by?: string | null;
}

export interface LineageTimelineItem {
  event_id: string;
  timestamp: string;
  event_type: string;
  agent_name: string;
  operation: string;
  source_version_id?: string | null;
  resulting_version_id?: string | null;
  summary: string;
}

export interface AgentExecutionAuditItem {
  agent_name: string;
  operation: string;
  phase: string;
  start_time: string;
  end_time?: string | null;
  duration_ms: number;
  status: string;
  input_version_id?: string | null;
  output_version_id?: string | null;
  error_message?: string | null;
}

export interface QualityComparisonRow {
  dimension: string;
  before_score: number;
  after_score: number;
  delta: number;
  status: 'IMPROVED' | 'UNCHANGED' | 'REGRESSED' | string;
}

export interface RepairImpactSummaryAudit {
  rows_before: number;
  rows_after: number;
  rows_delta: number;
  columns_before: number;
  columns_after: number;
  columns_delta: number;
  missing_cells_reduced: number;
  duplicates_purged: number;
  outliers_treated: number;
  encodings_performed: number;
  transformations_performed: number;
  overall_impact_verdict: string;
}

export interface RiskItemAudit {
  category: string;
  source: string;
  description: string;
}

export interface RiskAndExceptionSummaryAudit {
  blocking_items: RiskItemAudit[];
  warning_items: RiskItemAudit[];
  informational_items: RiskItemAudit[];
  known_limitations: string[];
}

export interface CryptographicAuditItem {
  version_tag: string;
  version_id: string;
  parent_version_id?: string | null;
  sha256_hash: string;
  file_path: string;
  file_exists: boolean;
  is_immutable: boolean;
}

export interface ImmutabilityCryptographicAudit {
  v0_sha256: string;
  candidate_sha256?: string | null;
  vfinal_sha256?: string | null;
  snapshots: CryptographicAuditItem[];
  all_snapshots_immutable: boolean;
}

export interface AuditReport {
  report_id: string;
  dataset_id: string;
  generated_at: string;
  execution_id: string;
  report_version: string;
  report_sha256?: string | null;
  pdf_path?: string | null;

  // 18 Sections
  executive_summary: ExecutiveSummaryAudit;
  dataset_overview: DatasetOverviewAudit;
  initial_profile: InitialDataProfileAudit;
  initial_quality: InitialQualityAssessmentAudit;
  repair_plan: RepairPlanAudit;
  gate_1: Gate1Audit;
  repair_execution_and_lineage: RepairExecutionAndLineageAudit;
  validation: ValidationAudit;
  critic: CriticAudit;
  readiness: ReadinessAudit;
  gate_2: Gate2Audit;
  final_certification: FinalArtifactCertificationAudit;
  lineage_timeline: LineageTimelineItem[];
  agent_executions: AgentExecutionAuditItem[];
  quality_comparison: QualityComparisonRow[];
  repair_impact: RepairImpactSummaryAudit;
  risk_and_exceptions: RiskAndExceptionSummaryAudit;
  cryptographic_audit: ImmutabilityCryptographicAudit;
  downstream_ml_evaluation?: ComparativeEvaluationResult | null;
}

export interface DatasetLineageVersion {
  version_id: string;
  version_tag: string;
  parent_version_id?: string | null;
  sha256_hash: string;
  row_count: number;
  column_count: number;
  is_final: boolean;
  created_at: string;
}

export interface DatasetLineageEvent {
  event_id: string;
  event_type: string;
  agent_name: string;
  operation: string;
  source_version_id?: string | null;
  resulting_version_id?: string | null;
  timestamp: string;
  metadata?: Record<string, any>;
}

export interface DatasetLineageResponse {
  dataset_id: string;
  total_events: number;
  versions: DatasetLineageVersion[];
  events: DatasetLineageEvent[];
}

export interface AuditEventItem {
  id: string;
  dataset_id: string;
  event_type: string;
  agent_name: string;
  operation: string;
  source_version_id?: string | null;
  resulting_version_id?: string | null;
  execution_id?: string | null;
  parameters?: Record<string, any>;
  metadata?: Record<string, any>;
  timestamp: string;
}

// ============================================================================
// PHASE 8: DOWNSTREAM ML EVALUATION & COMPARATIVE BENCHMARKING
// ============================================================================

export type TaskType = 'CLASSIFICATION' | 'REGRESSION' | 'REVIEW_REQUIRED';

export type EvaluationOutcome =
  | 'IMPROVED'
  | 'NO_SIGNIFICANT_CHANGE'
  | 'DEGRADED'
  | 'MIXED_RESULT'
  | 'INCONCLUSIVE';

export interface EvaluationConfig {
  target_column: string;
  task_type?: TaskType;
  model_name?: string;
  cv_folds?: number;
  random_state?: number;
  scoring_strategy?: string;
  preprocessing_policy?: string;
}

export interface DatasetAlignmentReport {
  raw_row_count: number;
  final_row_count: number;
  row_difference: number;
  row_retention_percentage: number;
  raw_feature_count: number;
  final_feature_count: number;
  added_columns: string[];
  removed_columns: string[];
  common_features: string[];
  encoded_features: string[];
  target_column: string;
  target_compatible: boolean;
  target_type_raw: string;
  target_type_final: string;
  alignment_notes: string[];
}

export interface FoldMetric {
  fold: number;
  metrics: Record<string, number | null>;
  train_size: number;
  val_size: number;
}

export interface DatasetEvaluationResult {
  dataset_version: string;
  version_id: string;
  sha256_hash: string;
  task_type: string;
  model_name: string;
  cv_folds: number;
  random_state: number;
  fold_results: FoldMetric[];
  mean_metrics: Record<string, number>;
  std_metrics: Record<string, number>;
  feature_count_used: number;
  row_count_used: number;
}

export interface ComparativeEvaluationResult {
  raw_result: DatasetEvaluationResult;
  final_result: DatasetEvaluationResult;
  metric_differences: Record<string, number>;
  improvement_percentages: Record<string, number>;
  winner_by_metric: Record<string, string>;
  overall_conclusion: EvaluationOutcome;
  conclusion_narrative: string;
  academic_notes: string[];
}

export interface MLEvaluationResponse {
  id: string;
  evaluation_id?: string;
  dataset_id: string;
  raw_version: string;
  final_version: string;
  target_column: string;
  task_type: string;
  model_name: string;
  cv_folds: number;
  random_state: number;
  preprocessing_policy: string;
  zero_mutation_verified?: boolean;
  raw_sha256_pre?: string;
  raw_sha256_post?: string;
  final_sha256_pre?: string;
  final_sha256_post?: string;
  config: EvaluationConfig;
  alignment: DatasetAlignmentReport;
  raw_result: DatasetEvaluationResult;
  final_result: DatasetEvaluationResult;
  comparison: ComparativeEvaluationResult;
  overall_conclusion: string;
  created_at: string;
}
