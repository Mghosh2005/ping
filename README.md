# PING

**Discover people. Find common ground. Make your first move.**

PING is a full-stack, AI-powered professional networking and outreach SaaS platform. It combines swipe-based professional discovery, resume intelligence, explainable compatibility matching, approval-gated personalized cold email drafting, Gmail and Outlook delivery, an 11-stage relationship CRM, Reachly-style follow-up sequences, coffee chat scheduling, and honest outreach analytics.

---

## Problem Statement

Cold professional networking fails when outreach is generic, relationships are scattered across spreadsheets and inboxes, and automated tools fire unreviewed emails that hallucinate shared background. PING solves this by grounding every compatibility score and email draft strictly in verified profile facts, requiring explicit user approval before any email is sent, and organizing the entire workflow from discovery to booked coffee chats in one workspace.

---

## Core Features

### 1. Swipe-Based Professional Discovery & Matches
- Bumble-inspired card stack in `/discover` supporting mouse/touch drag, keyboard navigation (`←` pass, `→` like, `Space` expand profile, `Z` undo), Save drawer, and direct **First Move** outreach.
- **Mutual matching is never required for cold outreach**: users can initiate outreach from Discover, Explore, or Matches.
- Swiping never triggers automatic emails.

### 2. Founder & Professional Discovery + Evidence Scoring
- `/explore` directory search across name, company, role, university, industry, location, skills, interests, experience years, compatibility score, and career relevance.
- Natural-language search converts user queries into validated Pydantic filter schemas (`StructuredSearchFilters`)—never raw SQL.
- Dual scoring engine: **Professional Relevance** (0–100) and **Connection Compatibility** (0–100) powered by configurable weights and 384-dimensional embeddings (`BAAI/bge-small-en-v1.5` / `pgvector` cosine distance on PostgreSQL, cosine projection fallback in local mode).
- Directory records track provenance (`professional_sources`), verification status (`verified`, `pending`, `unverified`, `removed`), and `is_synthetic` labeling. See [FOUNDER_RESEARCH.md](./FOUNDER_RESEARCH.md).

### 3. Resume Intelligence & Onboarding
- Multi-step onboarding wizard collecting background, university, hometown, extracurriculars, skills, interests, target companies, and career goals.
- Private PDF resume upload (<= 5 MB, `%PDF` signature check) parsed via **PyMuPDF** and structured into editable sections before saving to the user's profile.

### 4. AI-Powered Personalized Outreach (Approval-Gated)
- Generates cold emails in 10 styles (`friendly`, `professional`, `concise`, `formal`, `mentorship`, `referral`, `internship`, `career_advice`, `coffee_chat`, `technical_discussion`).
- Displays **Personalization Grounding**, **Supporting Data**, and **Missing Information Warnings**—never inventing shared schools, employers, or connections.
- Full editor with Regenerate, Shorten, Expand, More Formal, More Conversational, Change CTA, selected-text rewrite, Preview, Top-10 Recommendation batching, and explicit **Approve** gate (any edit invalidates stale approval).

### 5. Gmail, Outlook & Email Scheduling
- Minimal-scope Gmail OAuth (`gmail.send` + `userinfo.email`; inbox reading is never requested by default) and optional Microsoft Graph `Mail.Send`.
- Fernet-encrypted access/refresh tokens, HMAC-signed OAuth `state`, automatic refresh handling, idempotency keys, duplicate-send prevention, and Celery + Redis scheduled delivery with timezone support.

### 6. Relationship CRM & Reachly Follow-ups
- 11-stage CRM Pipeline (`Discovered` → `Saved` → `Drafted` → `Scheduled` → `Contacted` → `Replied` → `Interested` → `Meeting Booked` → `Meeting Completed` → `Follow-up Needed` → `Archived`) with drag-and-drop Kanban and Table views, notes, tags, next actions, and manual reply tracking.
- **Reachly Day 0 / Day 7 / Day 14 / Day 21 Follow-up Sequence**: generates approval-required follow-up drafts and automatically pauses when a reply is recorded, contact is archived, or a meeting is booked.

### 7. Calendar & Honest Analytics
- Coffee chat scheduling (`Proposed`, `Confirmed`, `Completed`, `Cancelled`), meeting outcomes, action items/notes, and optional Google Calendar sync.
- Analytics dashboard backed by real database records, explicitly separating `provider_confirmed_sends` from `manual_user_recorded_replies`.

---

## Technology Stack

- **Frontend**: Next.js 15 App Router, React 19, TypeScript (strict), Tailwind CSS, Lucide React, Framer Motion, Recharts, React Hook Form + Zod, Vitest + React Testing Library.
- **Backend**: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PyMuPDF, SlowAPI, Cryptography (Fernet), Pytest.
- **Database & Queue**: PostgreSQL + `pgvector` (SQLite fallback for local dev/tests), Redis + Celery (eager in-process fallback when `REDIS_URL` is unset).
- **Auth & Providers**: Supabase Auth JWT / local bcrypt+HS256 auth, Qwen2.5 Instruct / OpenAI-compatible LLM & embeddings, Gmail API, Google Calendar API, Microsoft Graph, Sentry.

---

## Architecture Overview

```mermaid
flowchart LR
  User["Browser (Next.js App Router)"] -->|REST + Bearer/Cookie| API["FastAPI Modular Monolith (/api/v1)"]
  API --> Auth["Auth & RBAC (JWT / Supabase)"]
  API --> Match["Matching & Explore Engine"]
  API --> AI["AI & Embedding Providers (Qwen2.5 / OpenAI / Local Fallback)"]
  API --> OAuth["Gmail / Outlook / Calendar Providers (Fernet-Encrypted Tokens)"]
  API --> DB[("PostgreSQL + pgvector / SQLite Dev")]
  API --> Redis[("Redis Broker")]
  Redis --> Worker["Celery Workers (Scheduled Sends, Resumes, Embeddings, Follow-ups)"]
  Worker --> DB
  Worker --> OAuth
```

---

## Repository Structure

```text
ping/
├── .github/                  # CI workflow, issue templates, PR template
├── backend/
│   ├── alembic/              # Database schema migrations
│   ├── app/
│   │   ├── core/             # Config, security, JWT/RBAC deps, rate limit, audit
│   │   ├── db/               # Engine, sessions, GUID/JSON/pgvector types
│   │   ├── models/           # SQLAlchemy ORM models (25+ tables)
│   │   ├── modules/          # auth, users, profiles, resumes, professionals,
│   │   │                     # discovery, matching, swipes, matches, outreach,
│   │   │                     # email, pipeline, followups, calendar, analytics, admin, integrations
│   │   ├── workers/          # Celery app and background tasks
│   │   └── main.py           # FastAPI application entrypoint
│   ├── tests/                # Pytest end-to-end, security, and failure-case suites
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/              # Marketing, Auth, Onboarding, 11 Core Routes, /admin, /p/[slug]
│   │   ├── components/       # AppShell, AuthProvider, UI primitives
│   │   ├── lib/              # Typed API client & utilities
│   │   ├── test/             # Vitest component tests
│   │   └── types/            # Strict TypeScript domain models
│   ├── .env.example
│   ├── Dockerfile
│   └── package.json
├── .env.example
├── .gitignore
├── .gitattributes
├── docker-compose.yml
├── railway.json
├── API_REFERENCE.md
├── ARCHITECTURE.md
├── CONTRIBUTING.md
├── DATABASE_SCHEMA.md
├── DEPLOYMENT.md
├── ENV_REFERENCE.md
├── FOUNDER_RESEARCH.md
└── SECURITY.md
```

---

## Prerequisites

- **Python** 3.11+
- **Node.js** 20+ (tested with Node 24) and **npm**
- **Optional for production stack**: PostgreSQL 16 with `pgvector`, Redis 7, Docker & Docker Compose

---

## Installation & Environment Setup

### 1. Configure Environment Variables
Copy the appropriate template(s) and update secrets:

```bash
cp .env.example .env
# Optional service-specific copies:
# cp backend/.env.example backend/.env
# cp frontend/.env.example frontend/.env.local
```

See [ENV_REFERENCE.md](./ENV_REFERENCE.md) for every variable, whether it is mandatory, and where to obtain credentials.

### 2. Backend Setup & Database Migrations

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
```

On first startup, PING applies/creates schema tables and seeds 120 clearly labeled synthetic demonstration professionals (`is_synthetic=true`). Admins can scale the synthetic directory or import authorized CSVs from `/admin`.

### 3. Running Backend & Background Workers

```bash
# Terminal 1 — FastAPI API (:8000)
cd backend
uvicorn app.main:app --reload --port 8000

# Terminal 2 — Celery Worker (optional; required for async Redis queue in production)
cd backend
celery -A app.workers.celery_app.celery_app worker --loglevel=info
```

### 4. Frontend Setup & Running

```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:3000` (API Swagger docs at `http://localhost:8000/docs`).

---

## Running Tests & Quality Checks

### Backend
```bash
cd backend
pytest -v
```

### Frontend
```bash
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

---

## API Documentation & Deployment

- **API Endpoints**: [API_REFERENCE.md](./API_REFERENCE.md) and live `/docs` OpenAPI UI.
- **Database Schema**: [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md)
- **Architecture**: [ARCHITECTURE.md](./ARCHITECTURE.md)
- **Deployment (Docker Compose & Railway)**: [DEPLOYMENT.md](./DEPLOYMENT.md)

---

## Security & Privacy Considerations

- **No automatic or unapproved sends**: Every email requires explicit approval (`is_approved=True`) and duplicate-send checks.
- **No LinkedIn scraping or fabricated real profiles**: Demonstration records are synthetic and clearly labeled.
- **Encrypted credentials & private storage**: OAuth tokens use Fernet encryption; resume PDFs are stored privately and served via short-lived HMAC-signed URLs.
- **Full privacy controls**: JSON data export (`GET /api/v1/users/me/export`), resume deletion, OAuth disconnect, and cascading account deletion (`DELETE /api/v1/users/me`).

See [SECURITY.md](./SECURITY.md) for details.

---

## Current Limitations

- **External OAuth & AI credentials**: Live Gmail sending, Microsoft Graph sending, Google Calendar sync, Supabase OAuth, and remote Qwen2.5/OpenAI LLM calls require supplying valid API credentials. Without them, PING operates cleanly with local JWT auth, grounded deterministic templates, 384-dim local embeddings, and clear unconfigured provider status badges.
- **Enrichment connectors**: `HUNTER_API_KEY`, `APOLLO_API_KEY`, `DROPCONTACT_API_KEY`, and `SNOV_CLIENT_*` environment placeholders are reserved in `.env.example`; active third-party email enrichment adapters are not implemented in this release.
- **Local container execution**: On hosts without Docker, PostgreSQL, or Redis installed, local runs default to SQLite and synchronous Celery eager execution; Docker Compose and PostgreSQL+`pgvector` migrations should be validated on a Docker/Postgres host before production cutover.

---

## Roadmap

- Live webhook/reply ingestion adapters for Gmail & Microsoft Graph opt-in threads.
- Active enrichment provider adapters behind the existing provider abstraction layer.
- Automated Playwright CI stage against ephemeral Docker Postgres + Redis containers.

---

## License

No license file is included yet. The repository owner should choose and add an appropriate `LICENSE` file (e.g., MIT or Apache-2.0) prior to public distribution.
