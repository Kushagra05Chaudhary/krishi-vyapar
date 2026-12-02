# ADR-0002: Supabase Auth Email/Password + Django JWT Verification

- **Status:** Accepted
- **Context:** Paid SMS OTP and phone auth are prohibited (`FR-007`). Passwords must not be duplicated in application tables (`FR-006`).
- **Decision:** Use Supabase Auth email/password sign-in (`services/auth.py::SupabaseAuthProvider`), verify JWTs on every protected API endpoint (`apps/api/authentication.py`), and store session tokens in Django's signed `HttpOnly` session cookies for server-rendered HTML routes.
- **Consequences:** Supports stateless serverless execution on Vercel without storing password hashes in `app.users`.
