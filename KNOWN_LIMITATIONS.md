# Known Limitations & Deferred Items

1. **SRS v1.4 vs Master Build Prompt Divergence:** `Farmer_to_Market_SRS.md` (v1.4) specifies **Supabase PostgreSQL + Supabase Auth** and explicitly excludes Firebase, whereas `Master_Build_Prompt_Farmer_to_Market.md` referenced the earlier Firebase RTDB design. Per user confirmation, this implementation follows SRS v1.4.
2. **No Live Supabase Project Configured in Repo:** Local runs and automated tests execute against embedded PostgreSQL (`pgserver`) and `LocalDevAuthProvider`. Deploying to Supabase requires provisioning a free-tier Supabase project and configuring `.env` / Vercel environment variables.
3. **No Live Vercel Deployment Verified:** `api/index.py` and `vercel.json` are configured and included, but no live Vercel deployment URL was executed or verified from this local environment.
4. **Translation Review Pending:** Draft Hindi (`hi`) and Punjabi (`pa`) translations in `locale/` are provided for MVP completeness and **must be reviewed by fluent native speakers and agricultural domain reviewers** before pilot launch.
5. **No Live Mandi / e-NAM Feed:** Market prices must be entered or imported manually by authorised staff; demo seeds are conspicuously marked `[DEMO]`.
6. **File Uploads & SMS OTP Excluded:** By MVP design (FR-007, FR-020, FR-033, FR-056), image/document uploads, phone OTP, and payment gateways are disabled.
7. **Web Push Delivery:** Optional browser Web Push requires HTTPS, browser support, explicit user permission, and configured VAPID keys. The in-app notification inbox is always authoritative.
8. **Browser Automation:** End-to-end tests exercise the full Django HTTP views and REST API via Django's test client and DRF `APIClient`; headless Playwright/Selenium browser UI tests were not run in this environment.
9. **Legal / Regulatory Sign-off Required:** Draft Privacy Notice and Terms of Use pages require Indian legal review (DPDP Act 2023, IT Act, state APMC rules, Legal Metrology, GST) prior to public launch.
