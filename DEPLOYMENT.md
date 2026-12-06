# PING Deployment Guide

## Docker Compose (Full Stack: Postgres + pgvector + Redis + Celery + FastAPI + Next.js)

```bash
cp .env.example .env
# Edit .env with strong SECRET_KEY, TOKEN_ENCRYPTION_KEY, and OAuth/AI keys if desired
docker compose up --build -d
```

Services:
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- PostgreSQL + pgvector: `localhost:5432`
- Redis: `localhost:6379`

## Railway Deployment

1. Provision **PostgreSQL** (with `pgvector` extension enabled) and **Redis** in Railway.
2. Deploy `backend/Dockerfile` as the API service (`railway.json` sets `/health` healthcheck).
3. Deploy `backend/Dockerfile` as a second Worker service overriding start command:
   `celery -A app.workers.celery_app.celery_app worker --loglevel=info`
4. Deploy `frontend/Dockerfile` with `NEXT_PUBLIC_API_URL` pointing to your HTTPS backend `/api/v1` URL.
5. Ensure `APP_ENV=production`, a strong `SECRET_KEY` (>= 32 chars), and a dedicated `TOKEN_ENCRYPTION_KEY` are set.
