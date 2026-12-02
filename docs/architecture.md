# System Architecture

## Overview
The Farmer-to-Market Digital Platform is a **modular Django monolith** deployed as stateless WSGI request handlers (`api/index.py`) on Vercel Python Functions, backed exclusively by **Supabase PostgreSQL** and **Supabase Auth**.

```
Browser (Mobile/Desktop)
  ├── HTML Forms + Cookies (Signed Session Cookies) ──▶ Django Views ──▶ Service Layer ──▶ Supabase PostgreSQL (`app.*`)
  ├── Bearer JWT Requests (/api/v1/*) ────────────────▶ DRF API      ──┘
  └── Optional Web Push (/sw.js) ◀─── Best-effort pywebpush ◀─────────── apps/notifications/services.py
```

## Key Design Boundaries
1. **No Django ORM Application Data:** `DATABASES = {}` in `config/settings/base.py`. All domain data resides in schema `app` inside Supabase PostgreSQL and is accessed via `services/db.py`.
2. **Database Security Boundary:** Row Level Security (RLS) is enabled on every `app.*` table with zero client policies and revoked grants for `anon`/`authenticated`. Django connects over a server-only `DATABASE_URL` and enforces role and ownership permissions in Python services.
3. **Stateless Serverless Compatibility:** Sessions use Django signed cookies (`SESSION_ENGINE = signed_cookies`). Login throttling, idempotency keys, and notification state are persisted in PostgreSQL rather than in-process memory.
4. **Concurrency & Immutability:** Offer acceptance locks `app.offers` and `app.listings` (`FOR UPDATE`) in a single transaction, enforces idempotency keys, and writes an immutable `terms_snapshot` guarded by a PostgreSQL trigger.
