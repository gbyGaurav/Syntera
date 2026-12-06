# SYNTERA Developer Guide

This guide describes local setup, environment configuration, database migrations, running the backend and frontend, and executing tests.

---

## 1. Prerequisites

- **Python:** 3.11+
- **Node.js:** 20+ (Node 24 tested)
- **Package Managers:** `npm` (frontend) and `uv` or `pip` (backend)
- **Database:** SQLite (default for local development) or PostgreSQL 16+ (production/Docker)

---

## 2. Environment Configuration

Copy the template environment file:

```bash
cp .env.example .env
```

Key environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `ENVIRONMENT` | `development` | Runtime environment (`development`, `production`, `test`) |
| `DATABASE_URL` | `sqlite:///./syntera.db` | SQLAlchemy connection URL (PostgreSQL supported) |
| `LLM_PROVIDER` | `openai` | Reasoning provider (`openai`, `anthropic`, `mock`) |
| `LLM_API_KEY` | `""` | API key for LLM reasoning engine |
| `LLM_MODEL` | `gpt-4o-mini` | Reasoning model identifier |
| `STORAGE_PATH` | `./storage` | Directory where Parquet versions, uploads, and reports live |
| `MAX_REPAIR_ITERATIONS` | `3` | Guardrail threshold for autonomous repair loops |

---

## 3. Backend Setup & Commands

Navigate to `backend/`:

```bash
cd backend
```

### Activate Virtual Environment
```bash
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate
```

### Run Migrations
```bash
alembic upgrade head
```

### Start FastAPI Server
```bash
uvicorn app.main:app --reload --port 8000
```
Interactive API docs are available at: `http://localhost:8000/docs`.

### Run Test Suite
```bash
pytest -v
```

### Run Linter
```bash
ruff check .
```

### Run Tests
```bash
# Run all tests (147 passing)
pytest -v

# Run specific Phase 2 test suites
pytest -v tests/test_phase2_ingestion.py
pytest -v tests/test_phase2_profiling.py
pytest -v tests/test_phase2_quality.py
pytest -v tests/test_phase2_api.py
pytest -v tests/test_phase2_lineage_telemetry.py
pytest -v tests/test_phase2_e2e_dirty_demo.py

# Run specific Phase 3 test suites
pytest -v tests/test_phase3_repair_planner.py
pytest -v tests/test_phase3_human_gate1.py
pytest -v tests/test_phase3_api.py

# Run specific Phase 4 test suites
pytest -v tests/test_phase4_specialized_agents.py
pytest -v tests/test_phase4_execution_service.py
pytest -v tests/test_phase4_api.py
pytest -v tests/test_phase4_langgraph.py

# Run specific Phase 5 test suites
pytest -v tests/test_phase5_validation_agent.py
pytest -v tests/test_phase5_critic_agent.py
pytest -v tests/test_phase5_service_and_api.py
pytest -v tests/test_phase5_langgraph.py

# Run specific Phase 6 test suites
pytest -v tests/test_phase6_readiness_agent.py
pytest -v tests/test_phase6_gate2.py
pytest -v tests/test_phase6_service_and_api.py
pytest -v tests/test_phase6_langgraph.py

# Run specific Phase 7 test suites
pytest -v tests/test_phase7_audit_generator.py
pytest -v tests/test_phase7_pdf_generator.py
pytest -v tests/test_phase7_lineage.py
pytest -v tests/test_phase7_api.py
```

---

## 4. Frontend Setup & Commands

Navigate to `frontend/`:

```bash
cd frontend
```

### Install Dependencies
```bash
npm install
```

### Start Vite Development Server
```bash
npm run dev
```
Access the dashboard at `http://localhost:5173`.
- Upload & Ingestion: `http://localhost:5173/upload`
- Profiling View: `http://localhost:5173/profile/:datasetId`
- Quality Assessment: `http://localhost:5173/quality/:datasetId`
- Repair Planning: `http://localhost:5173/repair-plan/:datasetId`
- Gate 1 Governance: `http://localhost:5173/gate1/:datasetId`
- Agent Execution Board: `http://localhost:5173/execution/:datasetId`
- Differential Validation: `http://localhost:5173/validation/:datasetId`
- Adversarial Critic: `http://localhost:5173/critic/:datasetId`
- Stage 8 ML Readiness: `http://localhost:5173/readiness/:datasetId`
- Stage 9 Human Gate 2 Governance: `http://localhost:5173/gate2/:datasetId`
- Stage 9 Immutable Lineage DAG: `http://localhost:5173/lineage/:datasetId`
- Stage 10 Technical Audit & PDF Export: `http://localhost:5173/reports/:datasetId`

### Build for Production
```bash
npm run build
```

---

## 5. Docker Deployment

To launch the full stack with PostgreSQL:

```bash
docker compose up --build
```

