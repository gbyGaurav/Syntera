# SYNTERA Backend

This directory contains the Python FastAPI backend and LangGraph multi-agent intelligence runtime for SYNTERA.

## Requirements

- Python 3.11+
- SQLite (for local dev) or PostgreSQL 16+

## Setup & Running Locally

1. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run database migrations:
   ```bash
   alembic upgrade head
   ```

4. Run the FastAPI development server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

5. Run test suite:
   ```bash
   pytest
   ```

6. Lint with Ruff:
   ```bash
   ruff check .
   ```
