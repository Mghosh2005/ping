# PING Database Schema

All primary keys use UUIDs (`app.db.types.GUID`). Private user tables enforce ownership via `user_id` foreign keys and server-side checks.

## Core Tables

| Table | Purpose |
|---|---|
| `users` | Auth identity, role (`USER`, `SUPER_ADMIN`, `DATA_ADMIN`, `SUPPORT_ADMIN`), verification, reset tokens, preferences |
| `user_profiles` | Confirmed profile, education, experience, internships, projects, visibility, 384-dim embedding |
| `resumes` | Uploaded PDF metadata, storage path, PyMuPDF extracted text, parsed JSON, confirmation flag |
| `user_skills` / `user_interests` | Deduplicated user skills and interests |
| `career_preferences` | Target companies/roles/industries, goals, configurable matching weights |
| `professional_sources` | Data provenance, source type, collection date, permitted use |
| `professionals` | Directory records (indexed on company, role, industry, location, university) |
| `professional_skills` / `professional_interests` | Indexed skills and interests per professional |
| `professional_embeddings` | 384-dim `pgvector` embeddings for semantic matching |
| `swipes` | Unique `(user_id, professional_id)` like/pass records |
| `matches` | Mutual matches with compatibility/relevance scores and archive state |
| `saved_professionals` | Bookmarked professionals with notes |
| `match_scores` | Cached explainable compatibility & relevance breakdowns |
| `email_accounts` | Connected Gmail/Outlook accounts with Fernet-encrypted tokens |
| `outreach_drafts` | Generated/edited drafts, approval state, schedule time, idempotency key, `provider_message_id` |
| `email_events` | Immutable audit trail distinguishing `provider_confirmed` vs `manual_user_record` |
| `outreach_contacts` | 11-stage CRM pipeline records, tags, next actions, reply tracking |
| `contact_notes` | Notes attached to CRM contacts |
| `followup_tasks` | Reachly Day 7, 14, 21 follow-up steps with stop reasons |
| `calendar_events` | Coffee chats (`Proposed`, `Confirmed`, `Completed`, `Cancelled`) and external IDs |
| `meeting_notes` | Notes and action items per calendar event |
| `notifications` | User notifications |
| `audit_logs` | Security and admin action audit trail |
| `saved_searches` | Saved Explore filters and queries |
| `removal_requests` / `abuse_reports` | Ethics & moderation queues |
| `ai_usage_logs` / `background_jobs` | AI token/latency telemetry and Celery task tracking |
