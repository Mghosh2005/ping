# Running PING Locally

**PING** — *Discover people. Find common ground. Make your first move.*

PING is a full-stack, AI-powered professional networking and outreach SaaS platform. It brings together Bumble-inspired swipe discovery (`/discover`), founder and professional directory search with natural-language AI filtering (`/explore`), PDF resume parsing, explainable compatibility matching, approval-gated personalized outreach (`/outreach`), Gmail and Outlook delivery, an 11-stage relationship CRM (`/pipeline`), Reachly-style Day 7/14/21 follow-up sequences (`/followups`), coffee chat scheduling (`/calendar`), and database-backed outreach analytics (`/analytics`).

---

## PING — Product Demo Video

[Watch the PING Product Demo](https://drive.google.com/file/d/1O1jN_ju2cae7f2tC3r-Regn1nzC2sLw5/view?usp=drivesdk)

This walkthrough demonstrates the complete PING experience end to end: navigating the landing page, discovering professionals via swipe-based matching, filtering India's startup ecosystem with natural-language AI search and provenance transparency, drafting and approving grounded cold outreach, tracking conversations across the CRM pipeline, managing follow-ups and coffee chats, and reviewing outreach analytics.

---

## Prerequisites

Before running PING on Windows, ensure you have:

- **Windows PowerShell** (two separate terminal windows or tabs)
- **Python 3.11+** and the project's preconfigured backend virtual environment at `d:\ping\backend\.venv\`
- **Node.js 20+** and **npm** (with frontend dependencies in `d:\ping\frontend\node_modules\`)

> **First-time local database note:** You do **not** need PostgreSQL, Redis, OpenAI, or OAuth credentials to run PING locally. Out of the box, the backend runs in local development mode using SQLite (`ping_dev.db`), deterministic grounded templates, and 384-dimensional local embeddings.

---

## Quick Start (Two Terminals Required)

PING runs as a modular FastAPI backend (`:8000`) and a Next.js frontend (`:3000`). **Keep both PowerShell terminals open and running** the entire time you use the application.

### Step 1 — Terminal 1: Start the Backend (`:8000`)

Open your first **Windows PowerShell** terminal and run:

```powershell
cd d:\ping\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

**What this does:**
- Starts the FastAPI API server on **port `8000`** with hot reload enabled.
- On the first startup in local mode, PING creates **`d:\ping\backend\ping_dev.db`** and automatically seeds **120 clearly labeled synthetic demo professionals** (`is_synthetic=true`).
- Exposes interactive **Swagger / OpenAPI documentation** at `http://localhost:8000/docs`.
- Exposes a **health check** endpoint at `http://localhost:8000/health` (returning `{"status": "ok", ...}`).

---

### Step 2 — Terminal 2: Start the Frontend (`:3000`)

Leave Terminal 1 running, open a **second Windows PowerShell** terminal, and run:

```powershell
cd d:\ping\frontend
npm run dev
```

**What this does:**
- Starts the Next.js 15 development server (`next dev -p 3000`) on **port `3000`**.
- Connects automatically to the backend at `http://localhost:8000/api/v1` (unless overridden in `frontend/.env.local`).

---

### Step 3 — Open PING in Your Browser

Once both terminals indicate their servers are ready:

| Service | URL | Purpose |
| :--- | :--- | :--- |
| **PING Web App** | http://localhost:3000 | Main Next.js application UI |
| **Backend Health Check** | http://localhost:8000/health | Confirms API & database status |
| **API Docs (Swagger)** | http://localhost:8000/docs | Interactive REST API explorer |

---

## Stopping the Servers

To stop PING safely:

1. Click inside **Terminal 2 (Frontend)** and press `Ctrl + C`. If PowerShell prompts `Terminate batch job (Y/N)?`, press `Y` and `Enter`.
2. Click inside **Terminal 1 (Backend)** and press `Ctrl + C` to shut down `uvicorn`.
3. Optional: run `deactivate` in Terminal 1 to exit the Python virtual environment.

---

## Fresh Setup (Only If `.venv` or `node_modules` Are Missing)

If you are setting up the repository from a clean clone where dependencies are not yet installed:

1. **Backend virtual environment & packages** (inside `d:\ping\backend`):
   ```powershell
   cd d:\ping\backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   alembic upgrade head
   ```

2. **Frontend packages** (inside `d:\ping\frontend`):
   ```powershell
   cd d:\ping\frontend
   npm install
   ```

3. **Optional environment configuration:**
   - Backend template: `d:\ping\backend\.env.example` (copy to `backend\.env` if configuring Gmail/Microsoft OAuth, OpenAI/LLM keys, PostgreSQL, or Redis).
   - Frontend template: `d:\ping\frontend\.env.example` (copy to `frontend\.env.local` if setting `NEXT_PUBLIC_API_URL` or Supabase client variables).
   - See [ENV_REFERENCE.md](./ENV_REFERENCE.md) for details on every supported environment variable.

---

## Troubleshooting

### 1. Port `8000` or `3000` Is Already in Use
If `uvicorn` or `next dev` fails with an address-in-use error (`WinError 10048` or `EADDRINUSE`), identify the process holding the port and stop it:

```powershell
# Inspect which PID is using port 8000 (or replace 8000 with 3000)
Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object LocalAddress, LocalPort, State, OwningProcess
```

Then stop that PID (replace `<PID>` with the `OwningProcess` number):

```powershell
Stop-Process -Id <PID> -Force
```

---

### 2. PowerShell Blocks Virtual Environment Activation (`Activate.ps1`)
If running `.\.venv\Scripts\Activate.ps1` produces a *"running scripts is disabled on this system"* (`UnauthorizedAccess`) error:

- **Option A (Recommended once per user):** Allow local PowerShell scripts:
  ```powershell
  Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
  ```
- **Option B (Run without script activation):** Invoke the venv Python executable directly:
  ```powershell
  cd d:\ping\backend
  .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
  ```

---

### 3. Missing Python Dependencies (`ModuleNotFoundError` / `uvicorn` Not Found)
- Confirm your prompt shows `(.venv)` after running `.\.venv\Scripts\Activate.ps1` inside `d:\ping\backend`.
- If `.venv` is missing or incomplete, create and install dependencies:
  ```powershell
  cd d:\ping\backend
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  ```

---

### 4. Missing Frontend Dependencies (`'next' is not recognized`)
If `npm run dev` reports that `next` is not recognized or modules are missing:

```powershell
cd d:\ping\frontend
npm install
npm run dev
```

---

### 5. Frontend Shows Connection or API Errors
- **Confirm both terminals are running:** The Next.js UI on `:3000` requires the FastAPI server on `:8000` to be active.
- **Verify backend health:** Open `http://localhost:8000/health` in your browser; it should return HTTP 200 with `"status": "ok"`.
- **Check URL & CORS origin:** Visit `http://localhost:3000` (or `http://127.0.0.1:3000`), which match the default `CORS_ORIGINS` settings.
- **Verify `frontend/.env.local` (if created):** Ensure `NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1` includes the `/api/v1` suffix, then restart `npm run dev`.

---

## Verification Tests (Optional)

Run the repository test suites at any time:

```powershell
# Backend tests (inside d:\ping\backend with .venv active)
pytest -v

# Frontend checks & unit tests (inside d:\ping\frontend)
npm run typecheck
npm run lint
npm test
```

---

## Related Documentation

- [README.md](./README.md) — Product overview, tech stack, and repository structure
- [ARCHITECTURE.md](./ARCHITECTURE.md) — System design and module boundaries
- [API_REFERENCE.md](./API_REFERENCE.md) — Endpoint catalog
- [ENV_REFERENCE.md](./ENV_REFERENCE.md) — Full environment variable guide
- [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md) — ORM models and migrations
- [DEPLOYMENT.md](./DEPLOYMENT.md) — Docker Compose and Railway deployment guide
- [FOUNDER_RESEARCH.md](./FOUNDER_RESEARCH.md) — Provenance and synthetic directory policy
- [SECURITY.md](./SECURITY.md) — Privacy and security model
