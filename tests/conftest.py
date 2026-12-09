import os
import shutil
import tempfile

import pgserver
import psycopg
import pytest
from django.conf import settings
from django.core.management import call_command
from django.test import Client
from rest_framework.test import APIClient

from apps.accounts import roles
from apps.accounts import services as accounts
from services import auth, db


@pytest.fixture(scope="session")
def pg_uri():
    tmpdir = tempfile.mkdtemp(prefix="ftm_pg_")
    pg = pgserver.get_server(tmpdir, cleanup_mode="stop")
    uri = pg.get_uri()
    os.environ["DATABASE_URL"] = uri
    settings.APP_DATABASE_URL = uri
    settings.AUTH_DISABLE_DELAY = True

    # Create Supabase-like client roles so RLS/REVOKE statements in 0001_init.sql are exercised.
    with psycopg.connect(uri, autocommit=True) as conn:
        for role_name in ("anon", "authenticated"):
            conn.execute(
                f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role_name}') "
                f"THEN CREATE ROLE {role_name} NOLOGIN; END IF; END $$;"
            )

    call_command("db_migrate", dev_auth=True)
    call_command("seed_reference_data")
    call_command("compile_translations")
    yield uri
    db.close_conn()
    pg.cleanup()
    shutil.rmtree(tmpdir, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_db(pg_uri):
    auth.reset_provider()
    yield
    db.close_conn()
    with psycopg.connect(pg_uri, autocommit=True) as conn:
        conn.execute(
            """TRUNCATE TABLE
                   app.users, app.login_attempts, app.revoked_sessions, app.price_sources,
                   app.price_import_logs, app.notification_failures, app.audit_events,
                   devauth.credentials, devauth.sessions
               RESTART IDENTITY CASCADE"""
        )


@pytest.fixture
def make_user():
    def _make(username, role=roles.FARMER, password="StrongPassword123", verified=True, lang="en"):
        u = accounts.register(
            email=f"{username}@example.test",
            username=username,
            password=password,
            display_name=username.replace("_", " ").title(),
            role=role,
            language=lang,
            consent_terms=True,
            consent_privacy=True,
            allow_staff=True,
        )
        if verified and u["verification_status"] != "approved":
            db.execute("UPDATE app.users SET verification_status = 'approved' WHERE uid = %s", (u["uid"],))
            u = accounts.get_user(u["uid"])
        return u

    return _make


@pytest.fixture
def auth_token():
    def _tok(username, password="StrongPassword123"):
        _u, sess = accounts.login(username, password, ip="127.0.0.1")
        return sess.access_token

    return _tok


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def web_client():
    return Client()
