# PING API Reference (`/api/v1`)

Interactive OpenAPI documentation is served at `/docs` when running the backend.

## Endpoints Overview

- **Auth**: `GET /auth/providers`, `POST /auth/register`, `POST /auth/login`, `POST /auth/callback`, `POST /auth/verify-email`, `POST /auth/forgot-password`, `POST /auth/reset-password`, `POST /auth/refresh`, `POST /auth/logout`
- **Users & Privacy**: `GET /users/me`, `PATCH /users/me`, `GET /users/me/export`, `GET /users/me/notifications`, `POST /users/me/notifications/{id}/read`, `DELETE /users/me`
- **Profiles & Onboarding**: `GET /profile`, `PATCH /profile`, `PATCH /profile/preferences`, `POST /profile/onboarding`, `GET /profile/public/{slug_or_id}`
- **Resumes**: `GET /resumes`, `POST /resumes/upload`, `GET /resumes/{id}`, `GET /resumes/{id}/download`, `POST /resumes/{id}/reprocess`, `POST /resumes/{id}/confirm`, `DELETE /resumes/{id}`
- **Directory & Explore**: `GET /professionals/search`, `POST /professionals/natural-search`, `GET /professionals/saved-searches`, `POST /professionals/saved-searches`, `DELETE /professionals/saved-searches/{id}`, `GET /professionals/{id}`
- **Matching & Discovery**: `GET /matching/{professional_id}`, `GET /discovery/feed`, `POST /swipes`, `DELETE /swipes/{professional_id}`, `GET /matches`, `POST /matches/{id}/archive`, `GET /saved-professionals`, `POST /saved-professionals`, `DELETE /saved-professionals/{id}`
- **Outreach**: `POST /outreach/generate`, `POST /outreach/top-10`, `GET /outreach/drafts`, `PATCH /outreach/drafts/{id}`, `POST /outreach/drafts/{id}/transform`, `POST /outreach/drafts/{id}/approve`, `POST /outreach/drafts/{id}/send`, `POST /outreach/drafts/{id}/schedule`, `DELETE /outreach/scheduled/{id}`
- **Integrations**: `GET /integrations/status`, `GET /integrations/google/authorize`, `GET /integrations/google/callback`, `GET /integrations/microsoft/authorize`, `GET /integrations/microsoft/callback`, `DELETE /integrations/accounts/{id}`
- **CRM Pipeline & Follow-ups**: `GET /pipeline`, `POST /pipeline`, `GET /pipeline/{id}`, `PATCH /pipeline/{id}`, `POST /pipeline/{id}/notes`, `GET /followups`, `POST /followups/{id}/generate`, `PATCH /followups/{id}`, `POST /followups/{id}/dismiss`
- **Calendar & Analytics**: `GET /calendar/events`, `POST /calendar/events`, `PATCH /calendar/events/{id}`, `POST /calendar/events/{id}/notes`, `GET /analytics/overview`, `GET /analytics/trends`
- **Admin & Ethics**: `POST /ethics/removal-requests`, `POST /ethics/abuse-reports`, `GET /admin/overview`, `POST /admin/professionals/import`, `GET /admin/professionals`, `PATCH /admin/professionals/{id}`, `DELETE /admin/professionals/{id}`, `GET /admin/moderation`, `PATCH /admin/removal-requests/{id}`, `PATCH /admin/abuse-reports/{id}`
