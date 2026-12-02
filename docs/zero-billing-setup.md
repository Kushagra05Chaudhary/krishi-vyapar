# Zero-Billing Setup Guide (Supabase Free Plan + Local Dev)

This project is engineered to run without attaching a payment card or enabling paid billing:

1. **No Paid Services Required:**
   - **Database & Auth:** Supabase Free plan provides PostgreSQL + Auth email/password without requiring paid add-ons.
   - **No Storage / Edge Functions / SMS OTP / Payment Gateways:** Disabled by design.
   - **Local Development:** Uses embedded `pgserver` + `LocalDevAuthProvider` (`python manage.py dev_server`) with zero cloud dependencies.
2. **Checking Current Plan Limits Before Launch:**
   - Do not assume Free plan quotas or inactivity-pause policies remain static. Always verify current limits at:
     - `https://supabase.com/pricing`
     - `https://supabase.com/docs/guides/platform/manage-your-usage`
3. **Failure Behaviour on Quota Exhaustion (`NFR-AVL-002`):**
   - If Supabase becomes unreachable or hits a plan limit, `ServiceUnavailableMiddleware` returns a clean HTTP 503 page/JSON error and never auto-enables billing.
4. **Supabase Setup Steps:**
   - Create a project on the Free tier (no card required).
   - In **Authentication -> Providers -> Email**, keep Email/Password enabled; disable Phone/SMS provider.
   - Copy the direct/pooler PostgreSQL URI to `DATABASE_URL` (server-side only), and set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET`, and `AUTH_PROVIDER=supabase`.
   - Run `python manage.py db_migrate` and `python manage.py seed_reference_data`.
