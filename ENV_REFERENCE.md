# PING Environment Variables Reference

Copy `.env.example` (root), `backend/.env.example`, or `frontend/.env.example` and fill values for your environment. **Never commit real credentials.**

| Variable | Mandatory | Purpose | Example Placeholder | Where to Obtain |
|---|---|---|---|---|
| `APP_ENV` | Yes | Runtime mode (`development`, `test`, `production`) | `development` | Set per deployment environment |
| `FRONTEND_URL` | Yes | Public frontend origin for OAuth redirects | `http://localhost:3000` | Your Next.js app URL |
| `NEXT_PUBLIC_API_URL` | Yes | Backend API base URL ending in `/api/v1` | `http://localhost:8000/api/v1` | Your FastAPI app URL |
| `CORS_ORIGINS` | Yes | Comma-separated allowed browser origins | `http://localhost:3000` | Your frontend origin(s) |
| `DATABASE_URL` | Yes (Postgres in prod) | SQLAlchemy database connection URI | `postgresql+psycopg2://ping:pass@host:5432/ping` | Railway Postgres, Supabase, Neon, or local Postgres (`pgvector`) |
| `REDIS_URL` / `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | Yes for async queue | Redis URI for Celery scheduled tasks | `redis://localhost:6379/0` | Railway Redis, Upstash, or local Redis |
| `SECRET_KEY` | Yes | >= 32-char secret for JWTs & HMAC signatures | `python -c "import secrets; print(secrets.token_urlsafe(48))"` | Generated locally / secret manager |
| `TOKEN_ENCRYPTION_KEY` | Yes in prod | Fernet symmetric key for OAuth tokens at rest | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` | Generated locally / secret manager |
| `SUPABASE_URL` / `SUPABASE_ANON_KEY` / `SUPABASE_SERVICE_ROLE_KEY` / `SUPABASE_JWT_SECRET` | Optional | Enables Supabase Auth JWT validation | `https://<ref>.supabase.co` | Supabase Dashboard → Project Settings → API |
| `NEXT_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Optional | Frontend Supabase client settings | `https://<ref>.supabase.co` | Supabase Dashboard → Project Settings → API |
| `LLM_PROVIDER` / `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` | Optional | Qwen2.5 Instruct or OpenAI-compatible chat API | `Qwen/Qwen2.5-7B-Instruct` | Model inference provider (Together, Fireworks, vLLM, etc.) |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | Optional | OpenAI fallback LLM provider | `gpt-4o-mini` | OpenAI Platform API Keys |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` / `EMBEDDING_DIMENSION` | Optional (`384` dim) | Semantic vector embeddings (`BAAI/bge-small-en-v1.5`) | `BAAI/bge-small-en-v1.5` | OpenAI / HuggingFace Inference / local projection fallback |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` | Optional | Google OAuth login, Gmail send, and Calendar sync | `...apps.googleusercontent.com` | Google Cloud Console → APIs & Services → Credentials |
| `MICROSOFT_CLIENT_ID` / `MICROSOFT_CLIENT_SECRET` / `MICROSOFT_REDIRECT_URI` | Optional | Microsoft Graph Outlook `Mail.Send` | Azure App Client ID | Microsoft Entra ID → App Registrations |
| `HUNTER_API_KEY` / `APOLLO_API_KEY` / `DROPCONTACT_API_KEY` / `SNOV_CLIENT_ID` / `SNOV_CLIENT_SECRET` | Optional (Reserved) | Future authorized email enrichment connectors | Vendor API key | Vendor developer dashboards |
| `UPLOAD_DIR` / `MAX_RESUME_SIZE_BYTES` | Yes | Private resume directory outside web root | `./storage/resumes` / `5242880` | Local volume / persistent disk |
| `SENTRY_DSN` | Optional | Error tracking & tracing | `https://...@sentry.io/...` | Sentry Project Settings → Client Keys |
