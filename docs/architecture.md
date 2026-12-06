# SYNTERA: System Architecture Specification

## 1. Project Overview

**SYNTERA: An Autonomous Multi-Agent Framework for Data Quality Assessment, Intelligent Repair, Validation, and ML/DL Readiness with Human-in-the-Loop Verification**

**Tagline:** *“From Raw Data to Trusted Intelligence.”*

SYNTERA transforms raw or poor-quality datasets into reliable, validated, ML/DL-ready datasets using a cooperative multi-agent architecture with strict human-in-the-loop governance.

---

## 2. Core Workflow & Architectural Topology

```text
RAW DATASET (v0)
      │
      ▼
DATA PROFILING AGENT
      │
      ▼
QUALITY ASSESSMENT AGENT (6 Dimensions)
      │
      ▼
REPAIR PLANNER AGENT
      │
      ▼
╔════════════════════════════════════════╗
║ HUMAN GATE 1: REPAIR PLAN APPROVAL     ║
║ (Approve / Modify / Reject)            ║
╚════════════════════════════════════════╝
      │
      ▼ (Approved Plan)
SPECIALIZED DETERMINISTIC REPAIR AGENTS
  ├── DuplicateAgent
  ├── MissingValueAgent
  ├── OutlierAgent
  ├── EncodingAgent
  ├── TransformationAgent
  └── FeatureProcessingAgent
      │
      ▼ (Candidate Snapshot)
VALIDATION AGENT (Differential Analysis)
      │
      ▼
ADVERSARIAL CRITIC AGENT (Damage / Drift Audit)
      │
      ├── [FAIL & Iteration < 3] ──> REPLAN & REPAIR LOOP
      ├── [FAIL & Iteration >= 3] ─> ESCALATE TO HUMAN GATE 1
      │
      ▼ [PASS / WARNING]
ML/DL READINESS AGENT (Tensor Suitability & Score)
      │
      ▼
╔════════════════════════════════════════╗
║ HUMAN GATE 2: FINAL DATASET AUDIT      ║
║ (Approve vFinal / Reject & Feedback)   ║
╚════════════════════════════════════════╝
      │
      ▼ (Approved)
TRUSTED DATASET (vFinal) + AUDIT TRAIL + PDF REPORT + DOWNSTREAM ML BENCHMARK
```

---

## 3. Core Architectural Rules

1. **Deterministic Compute, Cognitive Reasoning:**
   - Numerical calculations, imputation, scaling, outlier clipping, and transformations are executed deterministically by Python libraries (`pandas`, `scipy`, `scikit-learn`, `numpy`).
   - The LLM is restricted to strategy formulation, explainable reasoning, and adversarial critique.
   - **The LLM never generates or executes arbitrary Python code against user datasets.**

2. **Immutable Dataset Snapshots ($v_0 \to v_{\text{final}}$):**
   - Uploaded raw data is preserved write-once as $v_0$ in Parquet format.
   - Every transformation creates a new immutable version with SHA-256 fingerprinting.
   - Datasets are never overwritten in-place.

3. **Human Sovereignty at Two Critical Checkpoints:**
   - **Human Gate 1:** Explicit review, parameter modification, or rejection of the proposed repair plan before any agent executes transformations.
   - **Human Gate 2:** Verification of before-vs-after quality metrics, distribution drift, and critic findings before committing $v_{\text{final}}$.

4. **Adversarial Self-Audit (Critic Agent):**
   - Checks for excessive row loss ($>15\%$), feature explosion ($>5\times$), distribution distortion, variance collapse, synthetic outliers, and data leakage.
   - Controlled feedback loops are capped at a maximum of 3 iterations to prevent infinite cycles.

---

## 4. Phase 2 Architecture: Ingestion, Profiling, and Quality Assessment

### Ingestion Service (`IngestionService`)
- Validates file format (.csv, .parquet) and enforces maximum size limit (100MB).
- Computes SHA-256 fingerprint on raw upload.
- Persists raw source file in `storage/datasets/{dataset_id}/{original_name}`.
- Serializes DataFrame into immutable snapshot `v0.parquet` located at `storage/versions/{dataset_id}/{version_id}.parquet`.
- Records `DATASET_CREATED` lineage event.

### Data Profiling Agent (`DataProfilingAgent`)
- Executes completely deterministically without LLM intervention.
- Analyzes column semantic data types, distinguishing numeric (discrete vs continuous), categorical (nominal vs high-cardinality), datetime, and boolean.
- Extracts non-null count, missingness ratio, unique count, and cardinality ratio.
- For numeric features: computes mean, std, median, min, max, Q1, Q3, IQR, IQR outliers, skewness, kurtosis, and infinite values count.
- Detects constant columns (zero variance) and primary key candidates.
- Computes pairwise Pearson correlation coefficients (|r| ≥ 0.60).
- Persists `DatasetProfile` JSON to `dataset_profiles` table and records `PROFILE_GENERATED` lineage event.

### Quality Assessment Agent (`QualityAssessmentAgent`)
- Evaluates the 6 canonical data-quality dimensions with explainable heuristic weights:
  1. **Completeness (25%):** Missing cell percentage and severe column missingness; warnings at 5% and high risk at 20%.
  2. **Uniqueness (15%):** Exact duplicate rows and entity collisions; warnings at 1%.
  3. **Validity (20%):** Infinite values (+inf/-inf) and format/datatype coercion violations.
  4. **Consistency (15%):** Categorical string casing discrepancies and high cardinality anomalies (>50).
  5. **Accuracy / Plausibility (15%):** Statistical outlier concentrations beyond IQR boundaries and severe distribution skewness.
  6. **Integrity (10%):** Zero-variance constant features and uninformative unique record identifier leakage risks.
- Synthesizes an explainable weighted Data Quality Score (DQS):
  $$\text{DQS} = \sum_{i=1}^6 w_i \times D_i \quad \text{where } \sum_{i=1}^6 w_i = 1.0$$
- Catalogs structured `QualityIssue` objects with metric, observed value, threshold, and evidence.
- Persists `QualityReport` to `quality_reports` table and records `QUALITY_ASSESSED` lineage event.

### Phase 2 Boundary Guard
- Workflow terminates strictly after Quality Assessment.
- No repair plan execution or data mutations occur prior to Phase 3 (Repair Planning and Human Gate 1).

---

## 5. Phase 3 Architecture: Repair Planning and Human Gate 1

### Repair Planner Agent (`RepairPlannerAgent`)
- Consumes empirical evidence from `DatasetProfile` and `QualityReport`.
- Formulates deterministic, explainable recommendations across the 6 canonical dimensions:
  1. **Uniqueness:** Proposes `DUPLICATE_REMOVAL` (keeping first occurrence) with `CRITICAL` priority to purge sample density bias.
  2. **Validity:** Proposes `INVALID_VALUE_HANDLING` for infinite values (+inf/-inf $\to$ NaN) preventing arithmetic crashes.
  3. **Completeness:** Proposes `MISSING_VALUE_COLUMN_DROP` if missingness $\ge 50\%$ (marked HIGH risk due to permanent feature loss); otherwise `MISSING_VALUE_IMPUTATION` using median for skewed distributions ($|\text{skewness}| \ge 1.0$) and mean for symmetric features; mode for categorical features.
  4. **Consistency:** Proposes `CATEGORY_NORMALIZATION` (`lower_strip` vs `title_strip`) to unify lexical case variations.
  5. **Accuracy / Plausibility:** Proposes `OUTLIER_HANDLING` (winsorization at 1st/99th percentiles vs robust IQR scaling) and `ROBUST_TRANSFORMATION` (log1p) for extreme positive skewness.
  6. **Integrity:** Proposes `CONSTANT_COLUMN_REMOVAL` (zero variance) and `ID_COLUMN_REVIEW` (`exclude_from_features` safeguarding against spurious correlation and data leakage).
  7. **ML Feature Encoding:** Formulates non-destructive encoding proposals:
     - Binary (cardinality = 2) $\to$ `BINARY_ENCODING` (`drop_first: True`).
     - Low-cardinality nominal (3–10) $\to$ `ONE_HOT_ENCODING` (`drop_first: False`, `handle_unknown: "ignore"`).
     - Low-cardinality ordinal candidates $\to$ `ORDINAL_ENCODING` requiring explicit operator ordering review.
     - High-cardinality (> 10) $\to$ `HIGH_CARDINALITY_ENCODING_REVIEW` with leakage warning and out-of-fold cross-validation requirement.
     - Identifiers and constant columns are strictly excluded from encoding.

### Explainable Repair Operation Contract
Every proposed operation contains:
- `operation_id`: Unique tracking identifier.
- `quality_dimension`: One of the 6 canonical dimensions.
- `operation_type`: Canonical repair enum.
- `target_columns`: Affected feature columns.
- `strategy`: Recommended algorithmic approach.
- `reason`: Theoretical rationale for the intervention.
- `evidence`: Empirical observed metrics and threshold context.
- `proposed_parameters`: Concrete configuration dictionary.
- `risk_level`: LOW, MEDIUM, HIGH, or CRITICAL.
- `risk_details`: Data loss and target leakage flags.
- `expected_effect`: Anticipated post-repair improvement.
- `execution_agent`: Designated Phase 4 execution agent.
- `priority`: Scheduling urgency tier.
- `depends_on`: Prerequisite operation IDs for topological sorting.
- `alternatives`: Viable fallback strategies with risk and parameter specs.

### Human Gate 1 Governance Checkpoint
- **Approved:** Authorizes the full repair plan for Phase 4 execution.
- **Modified / Edited & Approved:** Enables per-operation toggling, custom strategy overrides, parameter alterations, and audit commentary.
- **Rejected:** Halts the workflow. Dataset snapshot $v0$ remains write-once, pristine, and untouched. Audit logs record the rejection and rationale, allowing iterative replanning.
- **Audit Lineage:** Every decision persists a `HumanApprovalModel` record in SQLite/PostgreSQL and appends a `HUMAN_APPROVAL_GATE_1` event to the immutable lineage ledger.

### Strict Phase 3 Boundary Guard
- **No data mutations:** Phase 3 formulates recommendations and collects human approval. It NEVER executes data modifications. Missing-value imputation, duplicate deletion, outlier capping, and feature encoding are strictly deferred to **Phase 4 — Specialized Repair Agents**.

---

## 6. Phase 4 Architecture: Specialized Repair Agents & Deterministic Execution

Phase 4 is the first phase where actual dataset transformations are executed. It takes an approved `RepairPlan` from Human Gate 1 and applies deterministic, library-based operations to produce an immutable candidate dataset version $v_1$.

### Specialized Deterministic Repair Agents
All repair agents inherit from `BaseRepairAgent` (subclassing `BaseAgent`), enforcing:
- Independent copy isolation (`df.copy()`).
- Pre-execution column existence checks.
- Pre- and post-repair shape accounting (rows before/after, columns before/after).
- Structured telemetry (`RepairExecutionResult`).

1. **`DuplicateAgent`**:
   - Deduplicates records deterministically using `keep='first'` or `keep='last'`.
   - Optionally flags duplicate records into an `is_duplicate` boolean indicator column without row loss.
2. **`MissingValueAgent`**:
   - Numerical Imputation: `median` for skewed distributions, `mean` for symmetric features.
   - Categorical Imputation: `mode` (most frequent) or constant fill (`missing_value`).
   - Structural Drop: `MISSING_VALUE_COLUMN_DROP` (drops feature if missingness exceeds approved threshold) or `MISSING_VALUE_ROW_DROP` (drops rows where target features are null).
3. **`EncodingAgent` (First-Class ML Component)**:
   - Transforms approved categorical variables into ML-compatible numerical tensors without information leakage:
     - **Binary Encoding:** Deterministic 0/1 integer conversion for binary features ($cardinality = 2$).
     - **One-Hot Encoding:** Low-cardinality nominals ($3 \le cardinality \le 10$) using deterministic dummy indicator columns with collision-free naming and `handle_unknown="ignore"`.
     - **Ordinal Encoding:** Encodes ranked categories using explicit integer mapping. Requires operator ordering review; blocks blind alphabetical sorting (`ORDINAL_ORDER_MISSING`).
     - **High-Cardinality Guard:** High-cardinality nominals ($cardinality > 10$) are blocked from blind one-hot explosion with `HIGH_CARDINALITY_REQUIRES_REVIEW` (frequency encoding supported).
     - **Target Encoding Guard:** Supervised target encoding is blocked with `TARGET_ENCODING_NOT_SUPPORTED` to prevent severe training-set data leakage.
     - **Identifier Guard:** Primary keys and IDs are protected from feature encoding via `ID_COLUMN_REVIEW`.
4. **`OutlierAgent`**:
   - Statistical remediation: Winsorization at approved percentiles (`[p_low, p_high]`), IQR clipping (`[Q_1 - k \cdot IQR, Q_3 + k \cdot IQR]`), robust scaling, and variance-stabilizing transformation (`log1p` with non-negative validation).
5. **`TransformationAgent`**:
   - Infinity handling (+inf/-inf coerced to NaN for downstream imputation).
   - Category and string normalization (`lower_strip`, `title_strip`).
   - Strict datatype casting (e.g. string to float/integer).
6. **`FeatureProcessingAgent`**:
   - Purges zero-variance constant features (`CONSTANT_COLUMN_REMOVAL`).
   - Strips whitespace from column headers (`STRUCTURAL_CLEANUP`).

### Deterministic Repair Execution Service (`RepairExecutionService`)
- **Gate 1 Authorization Enforcement:** Validates that the plan has been explicitly `APPROVED` or `MODIFIED`/`EDITED_AND_APPROVED`. Blocks unapproved plans with HTTP 409 Conflict.
- **Topological & Dependency Sequencing:** Operations are sorted dependency-first and by topological priority (e.g. duplicates removed first, then missing value imputation, transformations, outlier handling, and finally categorical encoding).
- **Pre-Commit Sanity Validation:**
  - Asserts row count $> 0$.
  - Asserts all column names are unique strings.
  - Detects and drops spurious index columns (e.g. `Unnamed: 0`).
- **Immutable Parquet Snapshot Generation ($v_0 \to v_1$):**
  - Source snapshot $v_0$ is read-only and never modified ($H_0 == H_0'$ byte-for-byte verified).
  - Repaired DataFrame is serialized to a new immutable Parquet snapshot `v1` at `storage/versions/{dataset_id}/{v1_id}.parquet`.
  - Computes SHA-256 fingerprint $H_1$ on the newly created Parquet file.
  - Creates `DatasetVersionModel` record with parent pointer `parent_version_id = v0_id`.
- **Lineage & Audit Telemetry:**
  - Records granular per-operation execution telemetry (`AgentExecutionModel`).
  - Appends `REPAIR_EXECUTED` (or `REPAIR_FAILED`) event to the immutable lineage ledger.

### LangGraph Workflow Integration
- `repair_execution_node` dispatches `repair_execution_service.execute_repair_plan()`.
- State updates `SynteraGraphState` with `workflow_status = "REPAIRS_EXECUTED"`, `current_version = "v1"`, and `repair_execution_summary`.
- `build_phase4_graph()` compiles the verified Phase 1-4 pipeline.

### Strict Phase 4 Boundary Guard
- **No validation comparison:** Phase 4 executes the approved repairs. Differential pre/post quality comparison, regression detection, and Adversarial Critic loops are strictly deferred to **Phase 5 — Validation & Adversarial Critic**.
- **No downstream ML model training:** Machine learning readiness evaluation and downstream benchmarking are strictly deferred to **Phase 6 & Phase 7**.

---

## 7. Phase 5 Architecture: Empirical Differential Validation & Adversarial Critic Agent

Phase 5 evaluates the candidate dataset version produced by Phase 4 repair execution:
> *Did the approved repairs actually improve the dataset without introducing unacceptable damage or statistical distortion?*

### Validation Agent (`ValidationAgent`)
- **Deterministic Differential Quality Analysis:**
  - Compares the unmutated parent version $v_{\text{parent}}$ against the candidate repaired version $v_{\text{repaired}}$.
  - Assesses deltas across all 6 canonical data-quality dimensions: `COMPLETENESS`, `UNIQUENESS`, `VALIDITY`, `CONSISTENCY`, `ACCURACY_PLAUSIBILITY`, and `INTEGRITY`.
  - Zero LLM compute in numerical validation metrics; computed deterministically with `scipy.stats`, `pandas`, and `numpy`.
- **Statistical Distribution Shift Detection:**
  - Computes the Wasserstein distance (Earth Mover's Distance) and 2-sample Kolmogorov-Smirnov test statistic ($p$-value and test statistic) for numeric features.
  - Measures mean shifts in units of standard deviation ($\sigma$-shift) and variance ratios ($\sigma_{\text{post}} / \sigma_{\text{pre}}$).
- **Categorical Encoding Verification:**
  - Verifies generated binary and one-hot dummy matrices: confirms 0/1 integer bounds, cardinality preservation, and presence of mapping metadata.
- **Repair Operation Impact Accounting:**
  - Evaluates each executed repair operation, tracking row and column count changes, missing cell reduction, duplicate reduction, and outlier treatment counts.
- **Strict Immutability Verification:**
  - Source snapshot $v_{\text{parent}}$ and repaired snapshot $v_{\text{repaired}}$ are confirmed byte-for-byte immutable ($H_0 == H_0'$ and $H_1 == H_1'$).

### Adversarial Critic Agent (`AdversarialCriticAgent`)
- **Autonomous Adversarial Auditor:**
  - An independent adversary dedicated to identifying flaws, over-corrections, or corruption caused by the repair agents:
    - **Row Loss Checks:** Flags warning if row loss $> 15\%$; fails if $> 30\%$.
    - **Dimensionality Explosion:** Flags warning if column count $> 5\times$; fails if $> 10\times$.
    - **Distribution Distortion:** Flags warning if feature distribution shifts $> 0.5\sigma$; fails if $> 2.0\sigma$.
    - **Synthetic Anomalies & Artifacts:** Asserts zero unintended NaNs or infinities introduced into repaired features.
    - **Structural Integrity Audit:** Checks for duplicate headers, spurious index columns, and unapproved feature drops (while recognizing approved categorical encodings).
    - **Target & Identifier Protection:** Flags unintended leakage or manipulation of identifiers or target variables.
- **Critic Report & Decision Contract:**
  - Emits a structured `CriticReport` containing:
    - `verdict`: `PASS`, `WARNING`, or `FAIL`.
    - `severity`: `LOW`, `MEDIUM`, `HIGH`, or `CRITICAL`.
    - `risk_score`: Normalized composite risk index ($0.0 \le \text{risk\_score} \le 100.0$).
    - `iteration`: Current iteration index ($1 \le \text{iteration} \le 3$).
    - `findings`: Prioritized list of `CriticFinding` entries with type, title, description, and concrete empirical evidence.

### Bounded Feedback Loop & LangGraph Routing
- **Loop Bound ($N_{\max} = 3$):**
  - To prevent unbounded recursive loops, critique iterations are strictly capped at 3.
- **Routing Rules:**
  - **Verdict `PASS` / `WARNING`:** Workflow advances to `VALIDATED` / `CRITIQUED` and terminates at Phase 5 boundary.
  - **Verdict `FAIL` & $\text{iteration} < 3$:** Increments iteration counter, sets workflow status to `REPLANNING`, and routes back to `repair_planning` for autonomous plan reformulation.
  - **Verdict `FAIL` & $\text{iteration} \ge 3$:** Sets workflow status to `CRITIC_ESCALATED` and routes directly to `END`.
  - **Human Gate 1 Protection:** Does NOT automatically route back to `human_gate_1`, and does NOT reset `human_gate_1_status` to `PENDING`. Human Gate 1 remains the immutable approval checkpoint of the original plan.

### REST Endpoints
- `POST /api/v1/datasets/{dataset_id}/validate`: Runs differential validation and adversarial critique on the latest repaired version.
- `GET /api/v1/datasets/{dataset_id}/validation-report`: Retrieves the latest differential validation report.
- `GET /api/v1/datasets/{dataset_id}/critic-report`: Retrieves the latest adversarial critic report.

### Strict Phase 5 Boundary Guard
- Workflow terminates strictly after Validation and Adversarial Critic.
- Human Gate 2, ML/DL readiness scoring, and downstream machine learning model training are strictly deferred to **Phase 6 & Phase 7**.

---

## 8. Phase 6 Architecture: ML/DL Readiness Assessment & Human Gate 2

Phase 6 consumes the successfully validated/reviewed dataset from Phase 5 and determines whether the candidate dataset is mathematically and architecturally suitable for downstream ML/DL workflows, concluding with sovereign human governance at Human Gate 2.

```text
Phase 5
Validated Repaired Candidate
        ↓
ML/DL Readiness Assessment (Deterministic, Zero LLM)
        ↓
Readiness Report & Explainable Readiness Score (0–100)
        ↓
Human Gate 2 Governance Checkpoint
        ↓
[APPROVE] ───────────────→ [REQUEST CHANGES / REJECT]
   ↓                                 ↓
Commit vFinal.parquet        Preserve candidate snapshot byte-for-byte
Record Lineage               Record Lineage with mandatory reason
Mark FINALIZED               Terminate at END without creating vFinal
   ↓
STOP (Phase 6 Boundary)
```

### Deterministic ML Readiness Agent (`MLReadinessAgent`)
- **Zero LLM Compute:** Evaluates tensor suitability, mathematical validity, and information leakage deterministically using `pandas`, `numpy`, and `scipy`.
- **The 11 Deterministic Readiness Checks:**
  1. `chk_missing_values`: Verifies zero remaining unhandled nulls, NaNs, or None values in the feature matrix.
  2. `chk_infinite_values`: Detects remaining +inf or -inf values that trigger gradient explosions.
  3. `chk_types_and_encodings`: Detects unencoded object/string columns that cannot be cast into numeric tensors.
  4. `chk_high_cardinality`: Identifies categorical features with excessive unique levels ($cardinality > 50$).
  5. `chk_constant_features`: Verifies zero remaining zero-variance features ($std = 0$).
  6. `chk_quasi_constant_features`: Flags features where a single value dominates $> 99\%$ of rows.
  7. `chk_target_readiness`: Evaluates target column presence, distribution, and encoding.
  8. `chk_target_class_balance`: Assesses target class imbalance ratio (flags severe imbalance if ratio $> 10:1$).
  9. `chk_feature_scaling`: Evaluates variance and scale parity across numerical features.
  10. `chk_data_leakage`: Audits for high correlation ($|r| > 0.98$) between features and the target variable, or ID feature leakage.
  11. `chk_matrix_invertibility`: Evaluates feature matrix rank and multicollinearity risks.
- **Explainable ML/DL Readiness Score (0–100):**
  - Weighted composite index:
    - *Completeness & Validity* (25%)
    - *Tensor Encodability* (25%)
    - *Feature Variance & Information* (20%)
    - *Target Integrity & Balance* (15%)
    - *Leakage Safety* (15%)
  - Itemized point deductions with granular empirical evidence.
  - **Absolute Blocking Rule:** A high numerical score never overrides fatal deficiencies. If any blocking check fails (unhandled NaNs, unencoded strings, infinities, or severe leakage), overall status is capped at `NOT_READY`.

### Human Gate 2 Governance Checkpoint
- **Sovereignty Principle:** The system will NEVER commit `vFinal` without explicit Gate 2 `APPROVE`.
- **Three Supported Human Outcomes:**
  1. `APPROVE`:
     - Creates immutable `vFinal.parquet` at `storage/versions/{dataset_id}/{vfinal_id}.parquet`.
     - Calculates SHA-256 fingerprint $H_{\text{final}}$.
     - Links parent candidate version ($v_1$).
     - Appends `GATE_2_APPROVED` and `DATASET_FINALIZED` to lineage.
     - Sets dataset status to `FINALIZED`.
  2. `REQUEST_CHANGES`:
     - Mandatory justification reason required.
     - Preserves candidate snapshot byte-for-byte ($H_{\text{cand}} == H_{\text{cand}}'$).
     - Does NOT create `vFinal`.
     - Appends `GATE_2_CHANGES_REQUESTED` to lineage with reviewer feedback.
     - Advances workflow status to `GATE_2_CHANGES_REQUESTED` and terminates at `END`.
  3. `REJECT`:
     - Mandatory justification reason required.
     - Preserves candidate snapshot byte-for-byte ($H_{\text{cand}} == H_{\text{cand}}'$).
     - Does NOT create `vFinal`.
     - Appends `GATE_2_REJECTED` to lineage.
     - Advances workflow status to `GATE_2_REJECTED` and terminates at `END`.

### Database Persistence & Alembic Migration
- `ReadinessReportModel` stores report JSON, status, readiness score, and foreign key to `DatasetModel`.
- Alembic migration `04_add_readiness_reports.py` maintains forward and backward schema integrity.

### REST Endpoints
- `POST /api/v1/datasets/{dataset_id}/readiness`: Evaluates candidate version and persists `ReadinessReport`.
- `GET /api/v1/datasets/{dataset_id}/readiness-report`: Retrieves latest readiness report.
- `POST /api/v1/datasets/{dataset_id}/gate-2`: Submits Human Gate 2 decision (`Gate2ApprovalPayload`).
- `GET /api/v1/datasets/{dataset_id}/gate-2`: Retrieves current Gate 2 status.
- `GET /api/v1/datasets/{dataset_id}/final`: Retrieves finalized dataset certification and Parquet path.

### Strict Phase 6 Boundary Guard
- **No downstream model training:** No training of Scikit-Learn, PyTorch, or XGBoost models.
- **No hyperparameter tuning or model benchmarking:** Downstream model training and publication-grade reporting are strictly deferred to **Phase 7**.

---

## 9. Phase 7 Architecture: Lineage, Audit & PDF Reporting

### Operational Workflow Topology

```text
Persisted Pipeline History (v0, Profiling, Quality, Plan, Gate 1, Repairs, Validation, Critic, Readiness, Gate 2, vFinal)
        ↓
AuditReportGenerator (18-Section Technical Synthesis, Zero Dataset Mutation)
        ↓
Cryptographic Immutability Audit (SHA-256 Snapshot Checksum Verification)
        ↓
AuditReport Pydantic Schema + AuditReportModel Persistence
        ↓
PDFReportGenerator (ReportLab + NumberedCanvas Two-Pass Running Header/Footer)
        ↓
Append-Only Lineage Event Ledger (AUDIT_REPORT_GENERATED, PDF_REPORT_GENERATED)
        ↓
REST API Endpoints & Frontend Stages 9 & 10
        ↓
STOP (Phase 7 Boundary)
```

### Deterministic Technical Audit Report Generator (`AuditReportGenerator`)
- Consumes accumulated database records without modifying or recomputing any dataset files on disk.
- Synthesizes the complete 18-section technical audit report:
  1. *Executive Summary & Narrative*: Project identity, pipeline status, finalization state, initial/repaired DQS, readiness score, and executive narrative.
  2. *Dataset Overview*: Filename, format, ingestion timestamp, initial rows/columns, original SHA-256, version parentage.
  3. *Initial Data Profile*: Dimension counts, column data types, constant columns, primary key candidates.
  4. *Initial Data Quality Assessment*: Overall score, heuristic dimension weights, canonical six dimension scores, cataloged quality defects.
  5. *Repair Plan Audit*: Recommended operations, risk categories, dependencies, expected impacts.
  6. *Human Gate 1 Governance Audit*: Decision (APPROVED/MODIFIED/REJECTED), reviewer ID, decision timestamp, per-operation overrides.
  7. *Repair Execution & Version Lineage*: Execution status, applied operations, generated version snapshots ($v_1$), telemetry duration.
  8. *Empirical Differential Validation*: Pre/post DQS, row retention ratio, Kolmogorov-Smirnov test statistics, Wasserstein distances, mean $\sigma$-shifts, encoding tensor validation.
  9. *Adversarial Critic Defect Audit*: Critic verdict (PASS/WARNING/FAIL), composite risk score (0–100), iteration history, itemized defect findings.
  10. *ML/DL Readiness Audit*: Readiness score, blocking issues, warnings, itemized 11-check breakdown, target column, leakage risks.
  11. *Human Gate 2 Governance Audit*: Sovereign decision (APPROVED/REQUEST_CHANGES/REJECTED), reviewer ID, mandatory justification, acknowledged risks.
  12. *Final Artifact Certification*: Certified $vFinal$ version ID, final row/column counts, certified SHA-256 fingerprint, Parquet snapshot path, finalization timestamp.
  13. *Complete Lineage Timeline*: Chronological event stream covering all pipeline milestones.
  14. *Agent Execution Audit & Telemetry*: Per-agent execution durations, status, and input/output versions.
  15. *Data Quality Pre vs Post Comparison*: Dimension-by-dimension comparison table across canonical six quality dimensions.
  16. *Empirical Repair Impact Summary*: Missing cells reduced, duplicates purged, outliers clamped, encodings performed.
  17. *Risk & Exception Summary*: Blocking risks, warnings, informational items, and explicit system limitations.
  18. *Cryptographic Immutability Audit*: Parquet snapshot validation on disk confirming byte-for-byte immutability ($H_0 == H_0'$).

### Publication-Grade PDF Generator (`PDFReportGenerator`)
- Built with ReportLab using a custom `NumberedCanvas` class.
- Two-pass execution enables dynamic "Page X of Y" pagination in running footers and running headers on subsequent pages.
- Clean typography: Helvetica fonts, semantic color hierarchy (navy headers, slate callouts, emerald approval banners).
- Computes SHA-256 hash of the generated PDF file and links it to `AuditReportModel`.

### Database Persistence & Schema Migration
- `AuditReportModel` records report ID, dataset ID, execution ID, report version, SHA-256 hash, PDF path, JSON payload, and creation timestamp.
- Alembic migration `05_add_audit_reports.py` applied cleanly.

### REST Endpoints
- `GET /api/v1/datasets/{dataset_id}/audit-report`: Returns full 18-section JSON audit report.
- `GET /api/v1/datasets/{dataset_id}/audit-report/pdf`: Generates/downloads publication-grade PDF report (`FileResponse`).
- `GET /api/v1/datasets/{dataset_id}/lineage`: Returns version DAG and chronological lineage event stream.
- `GET /api/v1/datasets/{dataset_id}/audit-events`: Returns raw audit event logs for compliance inspection.

### Strict Phase 7 Boundary Guard
- **No downstream model training:** No model training or hyperparameter tuning.
- **Zero snapshot mutation:** All snapshots remain read-only and immutable.
- **Phase boundary:** Development stops at Stage 10 reporting and certification.





