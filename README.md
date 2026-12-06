# SYNTERA

> **"From Raw Data to Trusted Intelligence."**  
> Built by **Team Soul**

![SYNTERA System Architecture](docs/syntera_architecture_simple.png)

---

## The Story Behind SYNTERA

Imagine you have a messy real-world CSV file—full of **missing values, duplicate rows, extreme outliers, and unformatted text**.

- If you feed it straight into a Machine Learning model, the model breaks or learns garbage.
- If you ask a generic AI to "clean the file," it might silently drop important rows or distort your data without telling you.

**SYNTERA solves this by acting like a careful, transparent team of data engineers—where *you* always stay in control.**

### How a Dataset Travels Through SYNTERA

1. **Lock & Diagnose (`v0`):**  
   You upload a raw CSV or Parquet file. SYNTERA immediately saves an untouched copy (`v0.parquet`) with a SHA-256 fingerprint, scans every column with exact math (zero AI guessing), and gives your data a **6-Dimension Quality Score**.

2. **Propose & Ask Permission (Human Gate 1):**  
   A Repair Planner shows you every problem it found and the exact fix it recommends. **Nothing is modified until you approve or customize the plan.**

3. **Clean Safely (`v1`):**  
   Six specialized Python cleaning agents run in a strict, safe order—removing duplicates, filling missing values, taming outliers, standardizing text, and encoding categories into ML-ready numbers.

4. **Audit, Certify & Prove (`vFinal`):**  
   An independent **Validation & Adversarial Critic** double-checks that the cleaning didn't break your data distributions (up to 3 self-correction loops). Once **ML Readiness** passes and you give final sign-off (**Human Gate 2**), SYNTERA certifies `vFinal.parquet`, generates a **19-section PDF Audit Report**, and proves the improvement with a **5-Fold Cross-Validation ML Benchmark** (`v0` vs. `vFinal`).

---

## Project Roadmap

| Stage | Scope | What Happens |
| :--- | :--- | :--- |
| **Semester 1 (Half Review)** | **Phases 1–4** | Architecture, Raw Ingestion (`v0`), Deterministic Profiling, 6D Quality Score, Repair Planner, Human Gate 1, and 6 Repair Agents (`v1`) |
| **Semester 2 (Final Review)** | **Phases 5–8** | Differential Validation, Adversarial Critic Loop, ML Readiness Checks, Human Gate 2 (`vFinal`), Lineage & PDF Report, Downstream ML Evaluation |

---

## Tech Stack

- **Backend & Orchestration:** FastAPI, LangGraph, SQLAlchemy, Alembic, Pydantic v2
- **Deterministic Data & ML:** `pandas`, `numpy`, `scipy`, `scikit-learn`, Apache Parquet (SHA-256)
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS
- **Reporting & Testing:** ReportLab (PDF), Pytest, Ruff

---

## Quickstart (Run Locally)

### 1. Start Backend
```powershell
cd backend
.\.venv\Scripts\activate
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 2. Start Frontend
```powershell
cd frontend
npm install
npm run dev
```

- **App UI:** http://localhost:5173
- **API Docs (Swagger):** http://localhost:8000/docs

---

## Team Soul

| Member | Role |
| :--- | :--- |
| **Gaurav Deore** | Team Lead & AI Workflow |
| **Mayuresh Shirsath** | Backend & Data Analysis |
| **Bhuvanesh Deore** | Data Cleaning & Repair |
| **Akshat Bari** | Frontend & UI/UX |
| **Sujal Patil** | Database & Testing |
