# Founder & Professional Discovery Architecture

PING separates **authorized directory discovery**, **explainable compatibility scoring**, and **data ethics** from outreach execution.

## Ethical Directory Principles

1. **No Scraping / No Fabricated Real People**: PING does not scrape LinkedIn or fabricate real professionals. Built-in demo data (`app/modules/professionals/seed.py`) uses clearly labeled synthetic records (`is_synthetic = True`, `@synthetic.ping.example`).
2. **Source Provenance**: Every directory batch references a `professional_sources` record storing `name`, `source_type` (`synthetic_demo`, `authorized_csv`, `partner_api`), `collection_date`, `permitted_use`, and notes.
3. **Verification Status & Evidence**:
   - Professionals carry `verification_status` (`verified`, `pending`, `unverified`, `removed`) managed via `/admin`.
   - AI outreach drafts surface `supporting_data` (exact verified common-ground fields used) and `missing_info_warnings` (for example, when `authorized_email` is absent or user profile details are incomplete).
4. **Removal & Correction Workflows**:
   - `POST /api/v1/ethics/removal-requests` allows profile removal requests.
   - `POST /api/v1/ethics/abuse-reports` allows users to report inaccurate data or abuse.
   - Admins review both queues under `/admin` -> Moderation Queue; approving a removal request sets `verification_status = "removed"` and `is_active = False`.

## Dual Scoring Engine (`backend/app/modules/matching/service.py`)

- **Professional Relevance (`relevance_score`, 0–100)**: Evaluates alignment with user target companies, target roles, target industries, shared technical skills, and 384-dim semantic career-goal similarity.
- **Connection Compatibility (`compatibility_score`, 0–100)**: Weighted composite across 6 user-configurable factors (defaults: career goals 30%, skills & interests 20%, education 15%, experience & industry 15%, location & hometown 10%, extracurriculars 10%).
- **PostgreSQL `pgvector` Integration**: On PostgreSQL, candidate retrieval pre-orders records using `ProfessionalEmbedding.embedding.cosine_distance(user.profile.embedding)` before detailed factor scoring.

## Reserved Enrichment Connectors

Environment placeholders for external enrichment vendors (`HUNTER_API_KEY`, `APOLLO_API_KEY`, `DROPCONTACT_API_KEY`, `SNOV_CLIENT_ID`, `SNOV_CLIENT_SECRET`) are documented in `.env.example` and `ENV_REFERENCE.md` for future authorized integrations. They are not active in the current build.
