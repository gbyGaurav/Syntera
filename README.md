# SYNTERA

> **“From Raw Data to Trusted Intelligence.”**  
> *An Autonomous Multi-Agent Framework for Data Quality Assessment, Intelligent Repair, Validation, and ML/DL Readiness with Human-in-the-Loop Verification.*

---

## Academic & Engineering Vision

SYNTERA is an intelligent, autonomous multi-agent platform designed to elevate raw, dirty, or corrupted datasets into mathematically reliable, validated, and ML/DL-ready datasets. 

Unlike traditional static pipelines, SYNTERA operates like an expert team of Data Quality Engineers:
- **Ingests & Fingerprints** raw files into write-once immutable Parquet snapshot `v0` with SHA-256 integrity verification.
- **Profiles** structure, semantic types, distributions, and cardinality deterministically without LLM hallucination.
- **Assesses** defects across 6 canonical data-quality dimensions with explainable heuristic weights and empirical threshold evidence.
- **Formulates** an explainable AI repair plan with confidence scores and alternatives.
- **Enforces Human Gate 1** before executing any data modification.
- **Executes** approved operations using specialized deterministic repair agents.
- **Validates** post-repair improvements with differential before/after analysis.
- **Adversarially Audits** transformations via an independent Critic Agent (capping loops at 3 iterations).
- **Evaluates ML/DL Readiness** (tensor formatting, scaling, class balance, leakage check).
- **Enforces Human Gate 2** before finalizing the clean dataset (`vFinal`).
- **Evaluates Downstream ML Utility** (controlled 5-fold CV comparing raw $v_0$ vs trusted $vFinal$).
- **Provides** immutable Parquet data lineage and publication-grade reports (19-section audit with cryptographic proof).

---

## Monorepo Architecture

```text
syntera/
├── backend/                  # FastAPI + SQLAlchemy + LangGraph Multi-Agent Engine
│   ├── app/
│   │   ├── api/v1/           # REST endpoints (health, datasets upload, profile, quality)
│   │   ├── agents/           # BaseAgent, AgentRegistry, DataProfilingAgent, QualityAssessmentAgent
│   │   ├── core/             # Pydantic Settings, Quality Thresholds, Structured Logging
│   │   ├── db/               # SQLAlchemy 2.x session & engine
│   │   ├── graph/            # LangGraph StateGraph & phase 2 pipeline builder
│   │   ├── models/           # DB models (Dataset, Version, Profile, QualityReport, Lineage, etc.)
│   │   ├── schemas/          # Strongly typed Pydantic contracts & strict Enums
│   │   ├── services/         # IngestionService, LineageService
│   │   └── storage/          # Immutable Parquet VersioningService with SHA-256
│   ├── tests/                # 35 Pytest unit and integration tests (100% pass)
│   ├── alembic/              # Database schema migrations (01 initial, 02 dataset profiles)
│   ├── pyproject.toml        # Dependencies & Ruff linting configuration
│   └── requirements.txt
│
├── frontend/                 # React 18 + TypeScript + Vite + Tailwind CSS
│   ├── src/
│   │   ├── components/       # Layout, Navbar, Sidebar
│   │   ├── pages/            # UploadPage, ProfilePage, QualityPage (Phase 2 Active)
│   │   ├── services/         # Axios API client (Upload, Profile, Quality, Datasets)
│   │   └── types/            # TypeScript interfaces matching backend contracts
│   ├── package.json
│   └── vite.config.ts
│
├── storage/                  # Local storage lake
│   ├── datasets/             # Uploaded raw files (storage/datasets/{dataset_id}/)
│   ├── versions/             # Immutable Parquet snapshots (v0, v1, ..., vFinal)
│   └── reports/              # Generated audit manifests and reports
│
├── data/
│   └── samples/              # Test datasets (syntera_dirty_demo.csv)
│
├── docs/                     # Specifications
│   ├── architecture.md
│   └── development.md
│
├── docker-compose.yml        # PostgreSQL + Backend containerization
├── .env.example
├── .gitignore
└── README.md
```

---

## Quickstart

### 1. Backend

```bash
cd backend
# Windows (.venv preconfigured)
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

alembic upgrade head          # Apply database schema migrations
pytest -v                     # Run all 158 tests (100% passing)
ruff check .                  # Linting check (0 errors)
uvicorn app.main:app --port 8000
```
- Health Check: `http://localhost:8000/health`
- Swagger Docs: `http://localhost:8000/docs`
- Dataset Ingestion: `POST /api/v1/datasets/upload`
- Ingested Datasets: `GET /api/v1/datasets`
- Dataset Profile: `GET /api/v1/datasets/{id}/profile`
- Quality Assessment: `GET /api/v1/datasets/{id}/quality`
- AI Repair Plan Generation: `POST /api/v1/datasets/{id}/repair-plan`
- AI Repair Plan Retrieval: `GET /api/v1/datasets/{id}/repair-plan`
- Human Gate 1 Decision Submission: `POST /api/v1/datasets/{id}/gate-1`
- Human Gate 1 Status & Audit: `GET /api/v1/datasets/{id}/gate-1`
- Deterministic Repair Execution: `POST /api/v1/datasets/{id}/repair-execute`
- Repair Execution History: `GET /api/v1/datasets/{id}/repair-executions`
- Differential Validation Execution: `POST /api/v1/datasets/{id}/validate`
- Differential Validation Report: `GET /api/v1/datasets/{id}/validation-report`
- Adversarial Critic Report: `GET /api/v1/datasets/{id}/critic-report`
- ML/DL Readiness Assessment: `POST /api/v1/datasets/{id}/readiness`
- Human Gate 2 Decision Submission: `POST /api/v1/datasets/{id}/gate-2`
- Human Gate 2 Status: `GET /api/v1/datasets/{id}/gate-2`
- Finalized Dataset Certification: `GET /api/v1/datasets/{id}/final`
- Downstream ML Evaluation Execution: `POST /api/v1/datasets/{id}/ml-evaluation`
- Downstream ML Latest Evaluation: `GET /api/v1/datasets/{id}/ml-evaluation`
- Downstream ML Evaluation by ID: `GET /api/v1/datasets/{id}/ml-evaluation/{eval_id}`
- Downstream ML Comparative Summary: `GET /api/v1/datasets/{id}/ml-evaluation/{eval_id}/comparison`
- Technical Audit Report (19 Sections): `GET /api/v1/datasets/{id}/audit-report`
- Publication-Grade PDF Audit Report: `GET /api/v1/datasets/{id}/audit-report/pdf`
- Dataset Lineage DAG & Events: `GET /api/v1/datasets/{id}/lineage`
- Raw Audit Event Logs: `GET /api/v1/datasets/{id}/audit-events`

### 2. Frontend

```bash
cd frontend
npm install
npm run build                 # Production TypeScript + Vite build
npm run dev                   # Start Vite development server
```
- Dashboard: `http://localhost:5173`
- Dataset Ingestion: `http://localhost:5173/upload`
- Data Profiling Intelligence: `http://localhost:5173/profile/:datasetId`
- Data Quality Assessment: `http://localhost:5173/quality/:datasetId`
- Repair Planning & Human Gate 1: `http://localhost:5173/repair-plan/:datasetId`
- Human Gate 1 Audit Checkpoint: `http://localhost:5173/gate1/:datasetId`
- Specialized Agent Execution Board: `http://localhost:5173/execution/:datasetId`
- Empirical Differential Validation Console: `http://localhost:5173/validation/:datasetId`
- Adversarial Critic Audit: `http://localhost:5173/critic/:datasetId`
- Stage 8 ML/DL Readiness Audit: `http://localhost:5173/readiness/:datasetId`
- Stage 9 Human Gate 2 Final Governance: `http://localhost:5173/gate2/:datasetId`
- Stage 9 Downstream ML Evaluation & Benchmarking: `http://localhost:5173/evaluation/:datasetId`
- Stage 10 Immutable Data Lineage DAG: `http://localhost:5173/lineage/:datasetId`
- Stage 11 Technical Audit & PDF Export: `http://localhost:5173/reports/:datasetId`

---

## Implemented Phases

### Phase 1: Foundational Architecture & Infrastructure (Completed)
- Pydantic v2 schemas and strict enums for all repair actions.
- Agent ecosystem base interfaces, telemetry execution logging, and registry.
- LangGraph DAG with conditional Human Gate routing and Critic Loop.
- Storage layer with immutable Parquet snapshots and SHA-256 fingerprinting.
- Append-only Lineage service.
- Initial DB schema with Alembic migration.

### Phase 2: Ingestion + Profiling + Quality Assessment (Completed)
- **Data Ingestion Engine (`IngestionService`):** Supports CSV and Parquet up to 100MB, UTF-8/Latin-1 fallback decoding, non-empty validation, SHA-256 checksum calculation, raw file persistence in `storage/datasets/{id}/`, and atomic creation of immutable `v0.parquet` in `storage/versions/{id}/`.
- **Deterministic Data Profiling Agent (`DataProfilingAgent`):** Zero LLM hallucination. Computes column types, distributions, quantiles, IQR outliers, skewness, kurtosis, infinite values, top categories, mode, constant column detection, primary key candidacy, and pairwise Pearson correlations (|r| ≥ 0.60).
- **Deterministic Quality Assessment Agent (`QualityAssessmentAgent`):** Evaluates the 6 canonical data-quality dimensions:
  1. *Completeness* (Weight: 25%) — missingness ratios and column loss
  2. *Uniqueness* (Weight: 15%) — exact row duplication and key collisions
  3. *Validity* (Weight: 20%) — infinite values and format corruption
  4. *Consistency* (Weight: 15%) — casing discrepancies and high categorical cardinality
  5. *Accuracy / Plausibility* (Weight: 15%) — IQR statistical outliers and extreme skewness
  6. *Integrity* (Weight: 10%) — zero-variance constant features and uninformative identifiers
- **Defect Cataloging:** Emits structured `QualityIssue` objects with metric, observed value, configurable threshold, and evidence.

### Phase 3: Repair Planning + Human Gate 1 (Completed)
- **Deterministic Repair Planning Agent (`RepairPlannerAgent`):** Consumes empirical profiling metrics and quality assessment defects to synthesize an explainable, structured `RepairPlan` with alternatives, risk ratings, and dependencies.
- **Human Gate 1 Governance Checkpoint:** Three distinct operator outcomes: `APPROVED`, `MODIFIED` (with per-operation strategy and parameter overrides or disabling), and `REJECTED`. Enforces strict immutability of $v0$.
- **Frontend Stage 4 (`RepairPlanPage` & `Gate1Page`):** Interactive plan overview, operation cards with risk/evidence, customization modal, and audit checkpoint.

### Phase 4: Specialized Repair Agents + Deterministic Execution (Completed)
- **The 6 Specialized Deterministic Repair Agents:**
  1. `DuplicateAgent`: Deduplicates records deterministically with `keep='first'` or `keep='last'`, or generates boolean `is_duplicate` flag columns.
  2. `MissingValueAgent`: Imputes numerical features via median or mean, imputes categorical features via mode or constant fill, and drops features or rows exceeding approved thresholds.
  3. `EncodingAgent`: First-class ML categorical encoding agent. Converts approved nominal/ordinal categories into numerical tensors:
     - Binary encoding ($cardinality = 2$) into 0/1 integers with mapping metadata.
     - One-hot encoding ($3 \le cardinality \le 10$) with collision-free naming and `handle_unknown="ignore"`.
     - Ordinal encoding with strict ordering hierarchy guard (`ORDINAL_ORDER_MISSING` blocks unapproved blind sorting).
     - High-cardinality guard against dimensionality explosion (`HIGH_CARDINALITY_REQUIRES_REVIEW` blocks blind one-hot).
     - Target encoding safety guard (`TARGET_ENCODING_NOT_SUPPORTED` blocks unsupervised execution to prevent leakage).
     - Identifier protection (`ID_COLUMN_REVIEW` excludes ID columns from feature tensors).
  4. `OutlierAgent`: Applies mathematical winsorization at approved percentiles (`[p_low, p_high]`), IQR clamping, robust scaling, or log1p variance stabilization (with negative value guards).
  5. `TransformationAgent`: Remediates infinite float values (+inf/-inf $\to$ NaN), canonicalizes strings (`lower_strip`, `title_strip`), and enforces strict schema dtypes.
  6. `FeatureProcessingAgent`: Purges zero-variance constant features and strips column headers.
- **Deterministic Repair Execution Service (`RepairExecutionService`):**
  - **Gate 1 Authorization Guard:** Enforces HTTP 409 Conflict if Gate 1 is `PENDING` or `REJECTED`. Only executes operations authorized in the approved `RepairPlan`.
  - **Topological & Dependency Sequencing:** Dispatches operations in safe dependency order (e.g. duplicate removal $\to$ missing value imputation $\to$ transformations $\to$ outlier treatment $\to$ categorical encoding).
  - **Pre-Commit Sanity Validation:** Asserts non-empty dataset ($rows > 0$), unique column headers, and purges spurious index columns.
  - **Immutable Parquet Snapshotting:** Source $v0$ snapshot remains byte-for-byte immutable ($H_0 == H_0'$ verified). Produces new version snapshot $v1$ with fresh SHA-256 fingerprint.
  - **Audit Telemetry & Lineage:** Records granular per-operation execution telemetry (`AgentExecutionModel`) and appends immutable lineage events (`REPAIR_EXECUTED` or `REPAIR_FAILED`).
- **LangGraph Integration:** Hooks `repair_execution_service` into `repair_execution_node` and compiles `build_phase4_graph()`.
- **Critical Phase Boundary Guard:** Strictly excludes Phase 5 (Validation comparison, Adversarial Critic) and Phase 6 (ML readiness evaluation, downstream ML model training).
- **Test Suite:** 87/87 passing pytest tests (100% pass rate), 0 ruff errors, and clean TypeScript production build.

### Phase 5: Empirical Differential Validation + Adversarial Critic Agent (Completed)
- **Differential Validation Agent (`ValidationAgent`):**
  - Evaluates candidate repaired snapshots against their parent baseline across all 6 canonical data-quality dimensions.
  - Zero LLM compute: runs deterministic statistical evaluations with `scipy.stats` (Wasserstein distance, 2-sample Kolmogorov-Smirnov test statistic and $p$-value, mean $\sigma$-shifts, standard deviation ratios).
  - Categorical encoding verification: validates generated binary and one-hot matrices, 0/1 bounds, and mapping dictionaries.
  - Granular operation impact accounting: checks delta rows/columns, missing values resolved, duplicate records purged, and outlier treatments.
  - Verified snapshot immutability ($H_0 == H_0'$ and $H_1 == H_1'$).
- **Adversarial Critic Agent (`AdversarialCriticAgent`):**
  - Independent auditor detecting over-corrections, distortions, and collateral damage:
    - Row loss checks (>15% warning, >30% fail).
    - Dimensionality explosion checks (>5x warning, >10x fail).
    - Distribution distortion checks (>0.5$\sigma$ warning, >2.0$\sigma$ fail).
    - Synthetic anomalies (unintended NaNs, infinities).
    - Structural damage (spurious indices, duplicate headers, unapproved column drops while recognizing approved encoding replacements).
    - Data leakage risks (identifiers or target feature anomalies).
  - Emits structured `CriticReport` with verdict (`PASS`, `WARNING`, `FAIL`), severity, composite risk score (0-100), and prioritized findings.
- **Bounded Critic Feedback Loop & LangGraph Routing:**
  - Loop bounded at $N_{\max} = 3$ iterations.
  - `FAIL` with iteration $< 3$ routes to `repair_planning` for autonomous replanning.
  - `FAIL` with iteration $\ge 3$ sets workflow status to `CRITIC_ESCALATED` and routes directly to `END` without unbounded cycling.
  - Preserves Human Gate 1 immutability: does NOT automatically route back to `human_gate_1` or reset `human_gate_1_status` to `PENDING`.
- **Differential Validation Service & REST Endpoints:**
  - `POST /api/v1/datasets/{id}/validate`
  - `GET /api/v1/datasets/{id}/validation-report`
  - `GET /api/v1/datasets/{id}/critic-report`
  - Appends `VALIDATION_STARTED`, `VALIDATION_COMPLETED`, `CRITIC_STARTED`, and `CRITIC_COMPLETED`/`CRITIC_FAILED`/`CRITIC_ESCALATED` to the immutable lineage ledger.
- **Frontend Stages 6 & 7 (`ValidationPage` & `CriticPage`):**
  - Empirical differential validation console with 4 interactive tabs (Quality Dimensions Delta, Shape & Distribution Shifts, Encodings & Repair Impact, Adversarial Critic Defect Audit).
  - Dedicated Stage 7 Adversarial Critic view with composite risk gauge, verdict pill, and prioritized empirical findings.
- **Test Suite:** 111/111 passing pytest tests (100% pass rate), 0 ruff errors, and clean TypeScript production build.

### Phase 6: ML/DL Readiness Assessment + Human Gate 2 (Completed)
- **Deterministic ML Readiness Agent (`MLReadinessAgent`):**
  - Zero LLM compute: runs 11 rigorous mathematical checks using pandas, numpy, and scipy.
  - Checks missing values, infinite float values, raw strings/unencoded categories, high cardinality, constant features, quasi-constant features, target readiness, class balance, feature scaling status, target leakage risk, and matrix invertibility.
  - Generates an Explainable ML/DL Readiness Score (0–100) with weighted component breakdown:
    - Completeness & Validity (25%)
    - Tensor Encodability (25%)
    - Feature Variance & Information (20%)
    - Target Integrity & Balance (15%)
    - Leakage Safety (15%)
  - Itemized point deductions with granular mathematical rationales.
  - Absolute Blocking Rule: Fatal defects (e.g. unhandled missing values, unencoded strings, infinite values) cap the status at `NOT_READY`, regardless of numeric score.
- **Human Gate 2 Governance Checkpoint:**
  - Sovereign human oversight: the system will NEVER commit `vFinal` without explicit Gate 2 `APPROVE`.
  - Supports 3 distinct operator outcomes:
    1. `APPROVE`: Locks dataset as immutable `vFinal.parquet`, computes SHA-256 fingerprint, appends `GATE_2_APPROVED` and `DATASET_FINALIZED` to lineage, marks dataset status as `FINALIZED`.
    2. `REQUEST_CHANGES`: Mandatory justification required. Preserves candidate snapshot byte-for-byte ($H_{\text{cand}} == H_{\text{cand}}'$), records lineage, and terminates at `END`.
    3. `REJECT`: Mandatory justification required. Preserves candidate snapshot byte-for-byte ($H_{\text{cand}} == H_{\text{cand}}'$), records `GATE_2_REJECTED` in lineage, and terminates at `END`.
- **Database Persistence & Migration:**
  - `ReadinessReportModel` linked to `DatasetModel`.
  - Alembic migration `04_add_readiness_reports.py` applied cleanly.
- **LangGraph Integration:**
  - `ml_readiness_node`, `human_gate_2_node`, `finalize_node`, and `route_gate_2` integrated into `build_phase6_graph()`.
- **REST Endpoints:**
  - `POST /api/v1/datasets/{id}/readiness`
  - `GET /api/v1/datasets/{id}/readiness-report`
  - `POST /api/v1/datasets/{id}/gate-2`
  - `GET /api/v1/datasets/{id}/gate-2`
  - `GET /api/v1/datasets/{id}/final`
- **Frontend Stages 8 & 9 (`ReadinessPage` & `Gate2Page`):**
  - Stage 8 ML Readiness Audit: Explainable Score gauge, component breakdowns, itemized deductions, blocking banners, and 11 granular check audit table.
  - Stage 9 Human Gate 2 Governance: End-to-end pipeline trace ($v_0 \to$ Repairs $\to$ Validation $\to$ Critic $\to$ Readiness), 3-way decision controls, mandatory reason validation, acknowledged risks checklist, and certified `vFinal` artifact card with copyable SHA-256 fingerprint.
- **Test Suite:** 134/134 passing pytest tests (100% pass rate), 0 ruff errors, and clean TypeScript production build.

### Phase 7: Lineage, Audit & PDF Reporting (Completed)
- **Deterministic Technical Audit Report Generator (`AuditReportGenerator`):**
  - Synthesizes all persisted records across the complete pipeline into a 18-section technical audit report without recomputing or mutating datasets:
    1. *Executive Summary & Narrative*
    2. *Ingested Dataset Overview*
    3. *Initial Data Profile*
    4. *Initial Data Quality Assessment (Canonical 6 Dimensions)*
    5. *Repair Planning Audit*
    6. *Human Gate 1 Governance Audit*
    7. *Repair Execution & Version Lineage*
    8. *Empirical Differential Validation Report*
    9. *Adversarial Critic Defect Audit*
    10. *ML/DL Readiness Audit*
    11. *Human Gate 2 Governance Audit*
    12. *Final Artifact Certification ($vFinal$)*
    13. *Complete Lineage Timeline*
    14. *Agent Execution Audit & Telemetry*
    15. *Data Quality Pre vs Post Repair Comparison*
    16. *Empirical Repair Impact Summary*
    17. *Risk & Exception Summary (Known Limitations & Warnings)*
    18. *Cryptographic Immutability Audit*
  - Automatically computes SHA-256 fingerprint for generated reports and persists `AuditReportModel`.
- **Publication-Grade PDF Generator (`PDFReportGenerator`):**
  - Implemented using ReportLab with custom `NumberedCanvas` for two-pass "Page X of Y" dynamic page counts and running headers/footers.
  - Cover banner, metadata callout box, and formatted tables for all 18 sections.
  - Computes PDF SHA-256 fingerprint and logs `PDF_REPORT_GENERATED` lineage event.
- **Cryptographic Immutability Verification:**
  - Verifies that all Parquet snapshot files on disk match their recorded SHA-256 hashes ($H_0 == H_0'$).
  - Guarantee: Zero in-place file mutation.
- **REST Endpoints:**
  - `GET /api/v1/datasets/{id}/audit-report`
  - `GET /api/v1/datasets/{id}/audit-report/pdf`
  - `GET /api/v1/datasets/{id}/lineage`
  - `GET /api/v1/datasets/{id}/audit-events`
- **Frontend Stages 9 & 10 (`LineagePage` & `ReportsPage`):**
  - Stage 9 Lineage: Interactive version DAG ($v_0 \to v_1 \to vFinal$), 1-click SHA copy, and chronological filterable audit event trail.
  - Stage 10 Reports: Executive KPI summary, 6 canonical dimensions comparison table, tabbed 18-section audit viewer, 1-click PDF download, and JSON export.
- **Test Suite:** 147/147 passing pytest tests (100% pass rate), 0 ruff errors, and clean TypeScript production build.

### Phase 8: Downstream ML Evaluation & Comparative Benchmarking (Completed)
- **Downstream Evaluator Agent (`DownstreamEvaluator`):**
  - Empirically quantifies downstream machine-learning utility gains between the original raw baseline ($v0$) and trusted artifact ($vFinal$).
  - **Zero-Mutation Cryptographic Guarantee:** Operates strictly in read-only mode on disk Parquet snapshots. Computes and asserts identical SHA-256 fingerprints before and after evaluation ($H_0 == H_0'$ and $H_{\text{final}} == H_{\text{final}}'$).
  - **Controlled Experimental Setup:**
    - Identical target column, identical task type (`CLASSIFICATION` or `REGRESSION`), identical baseline models (`LogisticRegression` for classification, `Ridge` for regression).
    - Identical random seed (42) and identical cross-validation splits (Stratified 5-Fold for classification, 5-Fold for regression).
    - **Fold-Safe Preprocessing Isolation:** Imputation (median for numerical, mode for categorical), standard scaling, and one-hot encoding are fitted **strictly inside each cross-validation fold** to guarantee zero validation data leakage.
  - **Directional Comparative Benchmarking:**
    - Higher-is-better metrics (Accuracy, Precision, Recall, F1-Score, ROC-AUC, R²): $\Delta = final - raw$.
    - Lower-is-better metrics (MAE, RMSE): $\Delta = raw - final$ (positive $\Delta$ uniformly represents error reduction).
    - Relative improvement percentages and statistical significance thresholds ($|\Delta| > 0.005$).
  - **Objective Empirical Categorization:**
    - `IMPROVED`: Trusted artifact demonstrates superior performance without regressions.
    - `NO_SIGNIFICANT_CHANGE`: Parity maintained ($|\Delta| \le 0.005$ across metrics).
    - `DEGRADED`: Downstream performance regressed compared to raw baseline.
    - `MIXED_RESULT`: Trade-offs observed across different evaluation metrics.
    - `INCONCLUSIVE`: Insufficient variation or uninterpretable baseline.
  - Distinguishes Data Quality Score (DQS) improvements from downstream ML performance without false causality claims.
- **Service Layer & Report Integration:**
  - `DownstreamEvaluationService` with prerequisite enforcement (blocks evaluation if no Human Gate 2 approved $vFinal$ artifact exists).
  - Integrates Section 19 (*Downstream Machine Learning Evaluation & Benchmarking*) into the JSON `AuditReport` and publication-grade PDF report.
  - Persists `MLEvaluationModel` in relational database and records `ML_EVALUATION_STARTED`, `ML_EVALUATION_COMPLETED`, or `ML_EVALUATION_FAILED` in lineage DAG.
- **REST Endpoints:**
  - `POST /api/v1/datasets/{dataset_id}/ml-evaluation`
  - `GET /api/v1/datasets/{dataset_id}/ml-evaluation`
  - `GET /api/v1/datasets/{dataset_id}/ml-evaluation/{evaluation_id}`
  - `GET /api/v1/datasets/{dataset_id}/ml-evaluation/{evaluation_id}/comparison`
- **Frontend Stage 9 (`MLEvaluationPage`):**
  - Interactive benchmark configuration form (target selection, task type, CV folds, run button).
  - Prerequisite warning banner with direct navigation to Human Gate 2.
  - Zero-mutation cryptographic proof card with SHA-256 fingerprints.
  - Dataset alignment card (row retention %, feature space, synthesized encodings).
  - Side-by-side comparative benchmarking table with delta indicators and winner badges.
  - 5-fold cross-validation breakdown drawer.
  - Academic integrity callout cards.
- **Test Suite:** 158/158 passing pytest tests (100% pass rate), 0 ruff errors, and clean TypeScript production build.

