-- DEV/TEST ONLY. Never apply to Supabase. Backs services.auth.LocalDevAuthProvider.
CREATE SCHEMA IF NOT EXISTS devauth;
CREATE TABLE IF NOT EXISTS devauth.credentials (
    uid           uuid PRIMARY KEY,
    email         text NOT NULL UNIQUE,
    password_hash text NOT NULL
);
CREATE TABLE IF NOT EXISTS devauth.sessions (
    sid        text PRIMARY KEY,
    uid        uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    revoked_at timestamptz
);
