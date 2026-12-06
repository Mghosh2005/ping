# PING Architecture

PING uses a **modular monolith** architecture with strict provider abstractions for AI, embeddings, email delivery, and calendar sync.

## System Topology

- **Frontend (`frontend/`)**: Next.js 15 App Router, TypeScript strict mode, Tailwind CSS, Framer Motion (swipe cards), Recharts (analytics), React Hook Form + Zod (validated forms).
- **Backend (`backend/`)**: FastAPI REST API under `/api/v1`, Pydantic v2 schemas, SQLAlchemy 2.0 ORM, Alembic migrations, SlowAPI rate limiting.
- **Database**: PostgreSQL + `pgvector` (384-dim `BAAI/bge-small-en-v1.5` vector embeddings) in production; dialect-safe SQLite fallback for zero-dependency local dev & automated tests.
- **Background Workers**: Celery + Redis (`app/workers/tasks.py`) for scheduled email delivery, resume parsing, user embedding refresh, and follow-up scanning, with eager in-process fallback when `REDIS_URL` is unset.

## Provider Abstractions (`backend/app/modules/integrations/`)

- `LLMProvider` (`ai_provider.py`): Supports Qwen2.5 Instruct / OpenAI-compatible endpoints, OpenAI API, and a grounded deterministic template fallback when API keys are absent.
- `EmbeddingProvider` (`ai_provider.py`): Supports remote 384-dim embeddings and deterministic L2-normalized 384-dim local projection fallback.
- `GmailProvider` (`gmail_provider.py`): Google OAuth2 with signed HMAC state, minimal `gmail.send` + `userinfo.email` scopes, Fernet-encrypted access/refresh tokens, automatic token refresh, and RFC 2822 MIME delivery.
- `OutlookProvider` (`outlook_provider.py`): Optional Microsoft Graph `Mail.Send` provider.
- `GoogleCalendarProvider` (`calendar_provider.py`): Optional Google Calendar event creation & listing.
