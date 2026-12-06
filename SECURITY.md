# PING Security & Privacy Controls

1. **Authentication & Sessions**: Password hashing via `bcrypt`; HS256 JWTs supporting both local sessions and Supabase JWT verification; `HttpOnly` SameSite cookies plus Bearer tokens; rate limiting via `slowapi`.
2. **Authorization & Ownership**: Every private endpoint extracts `user` from the verified token and filters/checks `record.user_id == user.id`. Admin endpoints enforce server-side role checks (`SUPER_ADMIN`, `DATA_ADMIN`, `SUPPORT_ADMIN`).
3. **OAuth & Token Encryption**: OAuth `state` parameters are HMAC-SHA256 signed with timestamp expiry (`verify_signed_state`). All OAuth access and refresh tokens are encrypted at rest with Fernet (`TOKEN_ENCRYPTION_KEY`) and never exposed to the frontend.
4. **Minimal Scopes**: Gmail integration requests `gmail.send` and `userinfo.email` only — inbox reading (`gmail.readonly`) is never requested by default.
5. **Approval & Duplicate-Send Prevention**: `execute_draft_send` rejects unapproved drafts (`is_approved == False`), already-sent drafts (`status == 'sent'` or `provider_message_id` set), and unconfigured accounts.
6. **Private File Storage & Signed Access**: Uploaded PDFs are validated for `.pdf` extension, `%PDF` magic header, and `<= 5 MB` limit, stored outside the public web root, and served via HMAC-signed short-lived download tokens.
7. **SQL Injection & XSS Protection**: All queries use SQLAlchemy parameterized expressions. Natural-language search maps queries strictly into a validated Pydantic `StructuredSearchFilters` model — never raw SQL.
8. **Data Export & Deletion**: `GET /users/me/export` returns complete JSON data; `DELETE /users/me` deletes stored resume PDFs and cascades deletion across all user-owned tables while writing an audit event.
