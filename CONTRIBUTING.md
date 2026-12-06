# Contributing to PING

Thank you for your interest in contributing to PING!

## Development Workflow

1. Fork or branch from the main repository branch.
2. Never commit `.env` files, real API keys, OAuth tokens, local `.db` files, or uploaded PDFs.
3. Follow the modular monolith layout:
   - Backend domain routers and services live under `backend/app/modules/<domain>/`.
   - External AI, email, and calendar integrations belong behind abstractions in `backend/app/modules/integrations/`.
   - Frontend routes live in `frontend/src/app/`, shared components in `frontend/src/components/`, and strict types in `frontend/src/types/`.

## Verification Before Opening a Pull Request

Run all checks locally before pushing:

```bash
# Backend
cd backend
pytest -v

# Frontend
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

## Pull Request Guidelines

- Keep changes focused and well-tested (add backend `pytest` or frontend `vitest` coverage for new features or bug fixes).
- Update relevant documentation (`API_REFERENCE.md`, `DATABASE_SCHEMA.md`, `ENV_REFERENCE.md`) if contracts or configuration change.
- Never bypass email approval gating, authorization ownership checks, or ethical directory policies.
