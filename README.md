# COVACH — Covering you, not confusing you.

**COVACH** is an AI-powered conversational insurance discovery and comparison prototype inspired by the simplicity of modern AI chat interfaces. It collects user insurance needs naturally, retrieves structured plans from a database, ranks **Best Match**, **Budget Friendly**, and **Higher Coverage** options, renders interactive comparison cards and side-by-side tables, explains terms in simple language, and analyzes uploaded policy PDFs.

> **Important Prototype Disclosure:** COVACH is an educational and discovery prototype — not an insurance provider or licensed broker. Synthetic Indian plans are prominently marked **DEMO DATA**, and US Kaggle reference datasets are never presented as Indian quotations.

---

## Architecture Overview

- **Backend (`backend/`)**: FastAPI, SQLAlchemy (SQLite locally / PostgreSQL-ready), Pydantic, Pandas, scikit-learn TF-IDF RAG, `pypdf` PDF parsing, and a provider-independent LLM layer (`Gemini`, `Groq`, `OpenAI-compatible`, plus a built-in zero-key structured insurance engine).
- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Lucide icons, Framer Motion, and `react-markdown`.
- **Data Pipeline (`backend/app/data/ingest.py`)**:
  1. **Synthetic Indian Demo Catalogue** (`synthetic_indian_demo`): 18 fictional INR plans across Health, Term, Life, Vehicle, and Travel (`is_demo=True`).
  2. **Kaggle Medical Cost Dataset** (`mirichoi0218/insurance`): 1,337 cleaned US medical expense records (`age`, `bmi`, `smoker`, `region`, `charges_usd`) for cost-driver insights.
  3. **Kaggle Health Insurance Marketplace** (`hhs/health-insurance-marketplace`, `PlanAttributes.csv`): 2,500 cleaned non-dental US ACA medical plans with deductibles, MOOP limits, and exclusions (`premium=None`, never manufactured).
  4. **Prudential Life Insurance Assessment** (`prudential-life-insurance-assessment`): Optional ingestion when Kaggle competition credentials (`~/.kaggle/kaggle.json`) or `backend/data/raw/prudential_train.csv` are provided.

---

## Quick Setup & Run

### 1. Environment Configuration (Optional LLM API Keys)

```powershell
Copy-Item .env.example .env
```

Without any external API key, COVACH automatically runs using its built-in structured insurance intelligence engine (`LLM_PROVIDER=auto` -> `local`). You can also set `GEMINI_API_KEY`, `GROQ_API_KEY`, or `OPENAI_API_KEY` in `.env` (or via the **Settings** modal in the UI — stored only on the backend).

### 2. Backend Setup & Data Ingestion

```powershell
cd backend
pip install -r requirements.txt
python -m app.data.ingest
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 4. Run Tests

```powershell
cd backend
pytest -v
```
