# CandidateAI — Resume Intelligence & Recruiter Screening Platform

AI-powered resume screening and candidate intelligence for recruiters. The platform extracts structured skills and experience from PDF/DOCX resumes, matches candidates against **2,000+ company roles** stored in PostgreSQL (from a hiring dataset), and produces **explainable match scores** with domain-first routing so aerospace and mechanical profiles are not falsely ranked against web development roles.

**Live stack:** React 18 + Vite frontend · FastAPI backend · Neon PostgreSQL · MIND ontology · optional OpenAI (grounded only).

---

## Table of contents

1. [What the app does](#what-the-app-does)
2. [Recruiter workflows (UI)](#recruiter-workflows-ui)
3. [Tech stack](#tech-stack)
4. [Project structure](#project-structure)
5. [System architecture](#system-architecture)
6. [Data model](#data-model)
7. [AI & matching pipelines](#ai--matching-pipelines)
8. [Hiring dataset (ETL)](#hiring-dataset-etl)
9. [API reference](#api-reference)
10. [Environment variables](#environment-variables)
11. [Quick start](#quick-start)
12. [Database setup & migrations](#database-setup--migrations)
13. [Testing](#testing)
14. [Deployment notes](#deployment-notes)
15. [License](#license)

---

## What the app does

| Capability | Description |
|------------|-------------|
| **Resume intelligence** | Parse PDF/DOCX → clean text → section detection → skills, experience, education, projects, domains, certifications |
| **MIND ontology** | Normalize skills to canonical names; infer related skills (e.g. FastAPI → Python) with domain-aware suppression |
| **Auto-screening** | After upload, automatically rank top ~8 dataset roles (company + title + skills) without picking a job manually |
| **Domain-first routing** | Primary domain (aerospace, software, mechanical, …) gates incompatible roles before skill overlap |
| **Semantic matching** | Weighted score: required/preferred skills, experience, education, projects, role-title fit, domain alignment |
| **Screening roles** | Browse/activate company+role templates from Excel dataset; sync to `jobs` for deep screening |
| **AI Screening** | One role, full pool leaderboard, per-candidate deep report with score breakdown |
| **JD intelligence** | Parse pasted job descriptions into structured skills and requirements |
| **Grounded OpenAI** | Optional paraphrase of recruiter summaries and extraction assist — **no invented skills or scores** |
| **Analytics** | Dashboard stats: resumes, jobs, companies, dataset coverage |

---

## Recruiter workflows (UI)

The SPA runs at `http://localhost:5173` (proxies `/api` → backend).

```mermaid
flowchart LR
  subgraph pages [Frontend pages]
    D[Dashboard]
    C[Candidates]
    R[Screening Roles]
    S[AI Screening]
  end
  D --> C
  C -->|Full screening report| S
  R -->|Activate template| S
```

### Dashboard (`/`)

- KPIs from `/api/v1/analytics/stats` and intelligence summary
- Overview of dataset size, resumes indexed, screening activity

### Candidates (`/resumes`)

1. Upload PDF/DOCX (max 10 MB)
2. **Resume Intelligence Engine v3.1** extracts and shows recruiter audit panels (personal, skills, experience, ontology, document preview)
3. **Auto-screen** runs immediately against dataset `job_roles` → top matches with scores, tier, breakdown
4. **Domain routing audit** explains which role families were gated out (e.g. aerospace vs web dev)
5. Link **Full screening report** opens AI Screening with `?job=&resume=` query params

### Screening Roles (`/jobs`)

- Browse **2,000+** `job_roles` from the hiring Excel sheet (company, title, skills, sheet type)
- **Activate** a template → creates/updates an active `Job` row for semantic matching
- Create/edit custom jobs with JD paste and **JD intelligence** parser
- Filter by company, employment type, search

### AI Screening (`/screening`)

- Select an **activated job** (dataset-backed or custom)
- **Leaderboard** of all screened candidates for that role (`/screening/job/{id}/ranking`)
- **Focus report** for one candidate: match breakdown, charts, grounded AI summary
- Deep link: `/screening?job=12&resume=33` from Candidates page

---

## Tech stack

| Layer | Technology | Role |
|-------|------------|------|
| **Frontend** | React 18, Vite 6, TypeScript, Tailwind CSS 4, Radix UI, Framer Motion, Recharts | Recruiter dashboard |
| **Backend** | FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2 | REST API |
| **Database** | Neon PostgreSQL (serverless, pooled, `sslmode=require`) | All hiring + resume data |
| **Migrations** | Alembic | Production schema changes |
| **Parsing** | pdfplumber, PyMuPDF, python-docx | Resume & document text |
| **NLP / AI** | Custom `ai_engine`, spaCy (optional), scikit-learn | Extraction & matching |
| **Ontology** | MIND aggregated skills/concepts JSON (~3,300 skills) | Canonical skill resolution |
| **OpenAI** | `gpt-4o-mini`, `text-embedding-3-small` (optional) | Grounded narratives & extraction assist |
| **ETL** | pandas, openpyxl | Excel → `companies`, `job_roles`, `skill_trends` |
| **Auth (prep)** | python-jose, passlib | JWT helpers present; routes not yet protected |

---

## Project structure

```
resume-ai/
├── frontend/
│   ├── src/
│   │   ├── api/              # Axios clients (resumes, jobs, screening, analytics, …)
│   │   ├── components/
│   │   │   ├── candidate/    # Auto-screen matches, domain audit, score breakdown
│   │   │   ├── screening/    # Focus panel, compare, match dialog
│   │   │   ├── resume/       # Upload zone, extraction display
│   │   │   ├── layout/       # AppShell, Sidebar, TopBar
│   │   │   └── ui/           # shadcn-style primitives
│   │   ├── pages/            # Dashboard, Candidates, Jobs, Screening
│   │   └── types/            # Shared TS interfaces
│   └── .env.example          # VITE_API_BASE_URL
│
├── backend/
│   ├── app/
│   │   ├── routes/           # HTTP API (thin controllers)
│   │   ├── services/         # Business orchestration
│   │   ├── models/           # SQLAlchemy ORM
│   │   ├── schemas/          # Pydantic DTOs
│   │   ├── database/         # Neon session, init, ready_db
│   │   ├── ai_engine/
│   │   │   ├── resume_intelligence/  # v3.1 extraction pipeline
│   │   │   ├── matching/             # Semantic matcher, domain routing, scoring
│   │   │   ├── extraction_llm.py     # Grounded OpenAI extraction assist
│   │   │   ├── grounded_context.py   # DB/dataset facts for LLM
│   │   │   └── llm_client.py
│   │   ├── ontology/         # MIND loader, normalizer, cache
│   │   ├── etl/               # Excel hiring sheet ingestion
│   │   ├── document_intelligence/
│   │   ├── quality/           # Skill dedup, thresholds
│   │   └── datasets/
│   │       ├── mind_ontology/
│   │       └── IT Companies Hiring Sheet.xlsx
│   ├── alembic/versions/     # Schema migrations
│   └── tests/                # pytest (120+ tests)
│
├── docker-compose.yml        # Local Postgres only (optional; prod uses Neon)
└── README.md
```

---

## System architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         React SPA (Vite, port 5173)                     │
│  Dashboard │ Candidates │ Screening Roles │ AI Screening                  │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ /api → proxy → :8000
┌───────────────────────────────▼──────────────────────────────────────────┐
│                         FastAPI (app.main)                                │
│  /health  │  /api/v1/resumes  │  /jobs  │  /screening  │  /analytics   │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
 ┌─────────────┐        ┌─────────────┐        ┌─────────────┐
 │  Services   │        │  ai_engine  │        │  Ontology   │
 │  upload     │        │  extract    │        │  MIND 3.3k  │
 │  screen     │        │  match      │        │  skills     │
 │  auto_screen│        │  domain_route│       └─────────────┘
 └──────┬──────┘        └─────────────┘
        │
        ▼
 ┌─────────────────────────────────────────┐
 │  Neon PostgreSQL                         │
 │  resumes · jobs · job_roles · companies  │
 │  screening_results · skill_trends      │
 └─────────────────────────────────────────┘
```

### Layer responsibilities

| Layer | Responsibility |
|-------|----------------|
| **Routes** | HTTP validation, status codes, delegate to services |
| **Services** | `ResumeService`, `ScreeningService`, `AutoScreeningService`, `JobService`, `ScreeningTemplateService`, `MatchingService` |
| **Models** | ORM entities + JSONB for `extracted_details`, `jd_parsed`, `skill_breakdown` |
| **ai_engine** | All ML/NLP logic; no DB access inside matchers |
| **Ontology** | Loaded at startup; shared across extraction and matching |

---

## Data model

### Core entities

| Table | Purpose |
|-------|---------|
| `resumes` | Candidate file, raw text, `extracted_skills[]`, `extracted_details` JSONB, `domains[]`, confidence |
| `resume_*` child tables | Normalized education, experience, projects, skills, certifications, domains |
| `jobs` | Active screening postings (custom or activated from dataset) |
| `job_roles` | **Dataset** company roles from Excel (~2,160 rows) |
| `companies` | Employer names linked to `job_roles` |
| `screening_results` | Persisted match: score, matched/missing skills, AI summary, breakdown JSONB |
| `master_skills` | Optional ontology seed table |
| `skill_trends` | Aggregated skill frequency from ETL |

### Two job concepts

1. **`job_roles`** — read-only hiring dataset (source of truth for auto-screen prefilter)
2. **`jobs`** — runtime screening targets; created when you activate a template or add a custom JD

Activation copies normalized skills + `role_intelligence` (domain, role family) into `jobs.jd_parsed`.

---

## AI & matching pipelines

### 1. Resume upload → intelligence (Engine v3.1)

```
PDF/DOCX → validate → save file → parse text → preprocess/clean
    → section segment (experience, skills, education, …)
    → extract entities per section
    → MIND ontology normalize + infer
    → optional OpenAI extraction assist (verbatim text only)
    → persist Resume + child tables + JSONB snapshot
    → auto_screen_resume()
```

**Key modules:** `app/utils/resume_parser.py`, `app/ai_engine/resume_intelligence/`, `app/services/resume_persistence.py`

**Experience splitting:** Multiple jobs without blank lines between entries are split via `split_experience_blocks()` (date ranges + role headers).

### 2. MIND ontology

- **~3,333 skills**, **~974 concepts**, alias index at startup
- Direct matches vs inferred matches (with confidence thresholds)
- Domain-aware suppression (e.g. do not infer full frontend stack on aerospace resume)
- Config: `MIND_ONTOLOGY_*`, `ONTOLOGY_INFER_DEPTH`, quality thresholds in `app/quality/thresholds.py`

### 3. Domain-first routing (recruiter-grade)

**Problem solved:** Aerospace resume with C++, Python, Git was ranking highly for JavaScript / Web Dev roles.

**Flow:**

```
Candidate domains + text signals → CandidateDomainContext (primary family, confidence %)
    → classify each job_role (primary_domain, role_family, tech cluster)
    → compatibility matrix + hard gates (aerospace ✗ web_development, mern, javascript_developer)
    → prefilter top 40 roles (domain score >> generic skill overlap)
    → full semantic match on top 8
    → domain penalty / score cap on mismatch
```

**Module:** `app/ai_engine/matching/domain_routing.py`

**Families:** software, aerospace, mechanical, electrical, finance, healthcare

**Generic skills down-weighted:** Git, Python, C++, SQL alone do not route across families.

### 4. Semantic matching

**Module:** `app/ai_engine/matching/semantic_matcher.py`

| Dimension | Weight (varies by domain profile) |
|-----------|-------------------------------------|
| Required skills | Highest (direct + partial credit for inferred) |
| Preferred skills | Medium |
| Experience / role title / projects | Software & engineering profiles |
| Domain alignment | **Elevated** for aerospace/mechanical |
| Education & certifications | Role-dependent |

**Outputs:** `MatchReport` — overall score 0–100, matched/missing skills, gap analysis, recommendations, `domain_routing` audit blob.

### 5. Auto-screening

**Service:** `app/services/auto_screening_service.py`

1. Build `CandidateProfile` from resume + ontology snapshot
2. Domain-first prefilter on all active `job_roles`
3. Activate template → `Job` (reuse if exists)
4. `MatchingService.match_profiles()` per candidate
5. Persist `screening_results` with grounded summary
6. Return ranked matches + `domain_routing_audit` to frontend

### 6. OpenAI (optional, grounded)

| Flag | Behavior |
|------|----------|
| `LLM_GROUNDED_ONLY=true` | Summaries only paraphrase PostgreSQL + matcher + dataset facts |
| `LLM_EXTRACTION_ENABLED=true` | Fill missing experience/education rows from resume text only |
| No API key | Rule-based summaries still work |

**Modules:** `grounded_context.py`, `llm_client.py`, `summarizer.py`, `extraction_llm.py`

---

## Hiring dataset (ETL)

**Source file:** `backend/app/datasets/IT Companies Hiring Sheet.xlsx`  
**Typical scale:** ~2,000+ roles across companies, sheets (Interns, Full Time Freshers, etc.)

```bash
cd backend
python -m app.database.ready_db              # create tables + full seed
python -m app.etl.seed_jobs                    # seed only
python -m app.etl.seed_jobs --dry-run          # validate Excel only
python -m app.etl.seed_jobs --reset-trends     # rebuild skill_trends
```

**Pipeline:** `excel_loader` → `transformers` → `validators` → `seed_jobs`  
**Stored in:** `companies`, `job_roles` (required_skills JSONB), `skill_trends`

Auto-screening reads **`job_roles`**, not the Excel file at runtime.

---

## API reference

Base URL: `http://localhost:8000` · Prefix: `/api/v1` · OpenAPI: `/docs`

### Health

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | DB status, OpenAI flags, `build_rev`, semantic matching |

### Resumes

| Method | Path | Description |
|--------|------|-------------|
| GET | `/resumes` | List resumes with extraction summary |
| GET | `/resumes/{id}` | Full resume + normalized children |
| POST | `/resumes/upload` | Upload PDF/DOCX → extract → **auto-screen** → return matches + audit |
| DELETE | `/resumes/{id}` | Delete resume |

### Jobs

| Method | Path | Description |
|--------|------|-------------|
| GET | `/jobs` | List jobs (`?active_only=`) |
| GET | `/jobs/{id}` | Job detail |
| POST | `/jobs` | Create custom job |
| PATCH | `/jobs/{id}` | Update job |
| DELETE | `/jobs/{id}` | Delete job |
| POST | `/jobs/parse-jd` | JD intelligence from raw text (no save) |
| POST | `/jobs/{id}/parse-jd` | Parse JD and update job |

### Screening

| Method | Path | Description |
|--------|------|-------------|
| GET | `/screening/role-options` | Dropdown: activated jobs + activatable templates |
| POST | `/screening/role-options/{job_role_id}/activate` | Activate dataset role → `Job` |
| POST | `/screening/auto-screen/{resume_id}` | Re-run auto-screen (`?limit=8`) |
| POST | `/screening/run` | Screen one resume vs one job |
| POST | `/screening/bulk` | Bulk screen many resumes for one job |
| GET | `/screening/job/{job_id}` | All screening rows for a job |
| GET | `/screening/job/{job_id}/candidate/{resume_id}` | Deep report; creates screening if missing |
| GET | `/screening/job/{job_id}/ranking` | Ranked leaderboard (`?min_score=&domain=&limit=`) |

### Screening templates (dataset browser)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/screening-templates/stats` | Dataset counts |
| GET | `/screening-templates/roles` | Paginated `job_roles` with filters |
| GET | `/screening-templates/roles/{id}` | Preview one template |
| POST | `/screening-templates/roles/{id}/activate` | Activate → `Job` |

### Matching (direct)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/matching/semantic` | Match candidate profile vs job requirements (no persist) |
| POST | `/matching/gap-analysis` | Gap analysis only |

### Analytics & companies

| Method | Path | Description |
|--------|------|-------------|
| GET | `/analytics/stats` | Dashboard KPIs |
| GET | `/analytics/intelligence` | Intelligence aggregates |
| GET | `/companies` | List companies |
| GET | `/job-roles` | List dataset roles |

### Evaluation (benchmark)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/evaluation/benchmark/run` | Run extraction benchmark vs structured dataset |

---

## Environment variables

Copy `backend/.env.example` → `backend/.env` and `frontend/.env.example` → `frontend/.env`.

### Backend (required)

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Neon **pooler** URL, `postgresql+psycopg2://...?sslmode=require` |
| `DB_AUTO_CREATE_TABLES` | `true` dev only; **`false` in production** (use Alembic) |
| `SECRET_KEY` | Long random string (future JWT) |
| `OPENAI_API_KEY` | Optional; grounded summaries & extraction assist |
| `CORS_ORIGINS` | Frontend origin(s), comma-separated |

### Backend (AI / matching)

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_MODEL` | `gpt-4o-mini` | OpenAI chat model |
| `LLM_GROUNDED_ONLY` | `true` | No free-form hiring advice |
| `LLM_EXTRACTION_ENABLED` | `true` | LLM assists missing experience rows |
| `USE_SEMANTIC_MATCHING` | `true` | Ontology semantic matcher vs legacy |
| `SKILL_MATCH_THRESHOLD` | `0.75` | Matcher threshold |
| `ETL_DATASET_PATH` | path to xlsx | Hiring sheet location |

### Frontend

| Variable | Description |
|----------|-------------|
| `VITE_API_BASE_URL` | Backend root, e.g. `http://localhost:8000` (no trailing slash) |

---

## Quick start

### 1. Neon PostgreSQL

1. Create a project at [Neon](https://neon.tech).
2. Use the **pooled** connection string (`*-pooler` host).
3. Set `DATABASE_URL` in `backend/.env`.

### 2. Backend

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\activate          # Windows
# source .venv/bin/activate       # macOS/Linux

pip install -r requirements.txt
copy .env.example .env            # Windows — edit DATABASE_URL, OPENAI_API_KEY

# First-time DB (tables + hiring data)
python -m app.database.ready_db

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API docs: http://localhost:8000/docs  
- Health: http://localhost:8000/health (check `build_rev`, `database: connected`)

### 3. Frontend

```bash
cd frontend
npm install
copy .env.example .env            # VITE_API_BASE_URL=http://localhost:8000

npm run dev
```

App: http://localhost:5173

### 4. Verify end-to-end

1. Upload a resume on **Candidates** → see extraction + **AI screening (N)** matches  
2. **Screening Roles** → activate a company role  
3. **AI Screening** → select job → view leaderboard and candidate focus report  

---

## Database setup & migrations

### Development (quick)

```bash
cd backend
python -m app.database.ready_db
```

Creates tables from ORM metadata and seeds the Excel dataset.

### Production (recommended)

```bash
cd backend
# Set DB_AUTO_CREATE_TABLES=false in production .env
alembic upgrade head
python -m app.etl.seed_jobs   # if job_roles empty
```

Use Neon **pooler** URL for both app and Alembic. Never rely on `create_all` in production.

**Existing migrations:** resume intelligence schema, master skills, job intelligence fields, matching indexes.

---

## Testing

```bash
cd backend
pytest
```

Includes tests for: resume parsing, ontology, semantic matching, domain routing, ETL transformers, grounded LLM context, experience block splitting, API schemas.

---

## Deployment notes

| Item | Guidance |
|------|----------|
| **Database** | Neon pooler + `sslmode=require`; `DB_AUTO_CREATE_TABLES=false` |
| **Migrations** | `alembic upgrade head` before deploy |
| **Dataset** | Run ETL or `ready_db` once per environment |
| **OpenAI** | Valid `OPENAI_API_KEY`; invalid key → rule-based summaries still work |
| **Uploads** | `RESUME_UPLOAD_DIR` needs persistent volume (files not in git) |
| **Frontend** | `npm run build` → serve `dist/`; set `VITE_API_BASE_URL` to production API |
| **CORS** | Set `CORS_ORIGINS` to production frontend URL |
| **Auth** | JWT helpers exist; API routes are currently **unauthenticated** — add auth before public internet |
| **Health** | Monitor `/health` for `build_rev` and `database` |

`docker-compose.yml` only provides local Postgres; production typically uses Neon only.

---

## License

MIT
