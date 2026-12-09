-- Krishi Vyapar — schema migration 0002: Supabase JWT session revocation
-- Stores only stable session_id (from JWT `session_id` claim), token expiry, and revocation time.
-- Never stores raw JWTs, passwords, or refresh tokens.

CREATE TABLE IF NOT EXISTS app.revoked_sessions (
    session_id text PRIMARY KEY CHECK (char_length(session_id) BETWEEN 1 AND 128),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS revoked_sessions_expires_idx
    ON app.revoked_sessions (expires_at);

ALTER TABLE app.revoked_sessions ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    EXECUTE 'REVOKE ALL ON TABLE app.revoked_sessions FROM anon';
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    EXECUTE 'REVOKE ALL ON TABLE app.revoked_sessions FROM authenticated';
  END IF;
END $$;
