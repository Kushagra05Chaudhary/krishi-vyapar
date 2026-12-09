import csv
import io
import json
import sys
import tempfile
import types
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
import requests
from django.core.management import CommandError, call_command

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.listings import services as listings
from apps.notifications import services as notifications
from apps.staff import services as staff_svc
from services import auth, db
from services.csv_safe import sanitize_csv_cell


def test_api_pagination_validation_across_endpoints(make_user, auth_token, api_client):
    farmer = make_user("pag_farmer", role=roles.FARMER)
    admin = make_user("pag_admin", role=roles.ADMIN)
    tok_farmer = auth_token(farmer["username"])
    tok_admin = auth_token(admin["username"])

    # Public & farmer-accessible endpoints reject malformed/out-of-range pagination cleanly (400, never 500)
    bad_queries = [
        "limit=0",
        "limit=-5",
        "limit=abc",
        "limit=10;DROP TABLE app.users",
        "limit=1.5",
        "limit=999999",
        "offset=-1",
        "offset=xyz",
        "offset=100001",
    ]
    for q in bad_queries:
        r_prices = api_client.get(f"/api/v1/market-prices/?{q}")
        assert r_prices.status_code == 400, f"market-prices {q} -> {r_prices.status_code}"

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok_farmer}")
    for path in ("/api/v1/listings/", "/api/v1/listings/?mine=1", "/api/v1/orders/", "/api/v1/notifications/"):
        sep = "&" if "?" in path else "?"
        for q in bad_queries:
            resp = api_client.get(f"{path}{sep}{q}")
            assert resp.status_code == 400, f"{path}{sep}{q} -> {resp.status_code}"

    # Valid defaults and explicit boundaries succeed
    assert api_client.get("/api/v1/market-prices/").status_code == 200
    assert api_client.get("/api/v1/listings/?limit=1&offset=0").status_code == 200
    assert api_client.get("/api/v1/listings/?limit=50&offset=10").status_code == 200
    assert api_client.get("/api/v1/listings/?limit=51").status_code == 400
    assert api_client.get("/api/v1/orders/?limit=100&offset=0").status_code == 200
    assert api_client.get("/api/v1/orders/?limit=101").status_code == 400

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok_admin}")
    assert api_client.get("/api/v1/staff/audit/?limit=10&offset=0").status_code == 200
    assert api_client.get("/api/v1/staff/audit/?limit=-1").status_code == 400
    assert api_client.get("/api/v1/staff/audit/?limit=abc").status_code == 400


def test_backup_restore_sql_safety_validation_and_sequence_reset(make_user):
    farmer = make_user("bk_farmer", role=roles.FARMER)
    before_max_audit = int(db.fetch_val("SELECT COALESCE(MAX(id), 0) FROM app.audit_events") or 0)
    assert before_max_audit >= 1

    # Also store a revoked_session record so export includes revoked_sessions
    db.execute(
        "INSERT INTO app.revoked_sessions (session_id, expires_at) VALUES (%s, %s)",
        ("bk-sess-1", datetime.now(timezone.utc) + timedelta(minutes=30)),
    )

    with tempfile.TemporaryDirectory() as td:
        dump_path = Path(td) / "backup.json"
        call_command("backup_restore", export=str(dump_path))
        payload = json.loads(dump_path.read_text(encoding="utf-8"))
        assert "revoked_sessions" in payload["tables"]
        assert len(payload["tables"]["revoked_sessions"]) == 1

        # Reject malicious/unknown table name
        bad_table_path = Path(td) / "bad_table.json"
        bad_payload = {"tables": {**payload["tables"], "users; DROP TABLE app.users": []}}
        bad_table_path.write_text(json.dumps(bad_payload), encoding="utf-8")
        with pytest.raises(CommandError, match="Unknown table"):
            call_command("backup_restore", restore=str(bad_table_path))

        # Reject unknown / malicious column name (without touching existing rows)
        bad_col_path = Path(td) / "bad_col.json"
        bad_col_payload = {
            "tables": {
                "users": [{**payload["tables"]["users"][0], "evil\") VALUES (1); --": "x"}],
            }
        }
        bad_col_path.write_text(json.dumps(bad_col_payload), encoding="utf-8")
        with pytest.raises(CommandError, match="Disallowed column"):
            call_command("backup_restore", restore=str(bad_col_path))

        # Reject malformed structure
        malformed_path = Path(td) / "malformed.json"
        malformed_path.write_text(json.dumps({"not_tables": {}}), encoding="utf-8")
        with pytest.raises(CommandError, match="Invalid backup payload"):
            call_command("backup_restore", restore=str(malformed_path))

        # Verify rollback on DB failure mid-restore (simulate clean schema first, then inject bad FK on consents)
        db.execute("TRUNCATE TABLE app.users, app.revoked_sessions, app.audit_events RESTART IDENTITY CASCADE")
        broken_path = Path(td) / "broken_fk.json"
        broken_payload = {
            "tables": {
                "users": payload["tables"]["users"],
                "consents": [
                    {
                        "uid": "00000000-0000-0000-0000-000000009999",
                        "consent_type": "terms",
                        "notice_version": "v1",
                        "granted": True,
                        "source": "test",
                    }
                ],
            }
        }
        broken_path.write_text(json.dumps(broken_payload), encoding="utf-8")
        with pytest.raises(db.IntegrityError):
            call_command("backup_restore", restore=str(broken_path))
        assert db.fetch_val("SELECT count(*) FROM app.users") == 0

        # Valid full restore + bigserial sequence reset
        call_command("backup_restore", restore=str(dump_path))
        assert db.fetch_val("SELECT username FROM app.users WHERE uid = %s", (farmer["uid"],)) == "bk_farmer"
        assert db.fetch_val("SELECT count(*) FROM app.revoked_sessions WHERE session_id = 'bk-sess-1'") == 1

        # Next insert into bigserial audit_events gets id > max restored id (sequence was reset)
        new_id_row = db.fetch_one(
            """INSERT INTO app.audit_events (actor_uid, action, entity_type, entity_id, details)
               VALUES (%s, 'backup.verify', 'system', 'post', '{}'::jsonb) RETURNING id""",
            (farmer["uid"],),
        )
        assert int(new_id_row["id"]) > before_max_audit


def test_csv_formula_injection_sanitization_and_exports(make_user):
    assert sanitize_csv_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert sanitize_csv_cell("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert sanitize_csv_cell("-2+3") == "'-2+3"
    assert sanitize_csv_cell("@SUM(1+1)") == "'@SUM(1+1)"
    assert sanitize_csv_cell("  =cmd()") == "'  =cmd()"
    assert sanitize_csv_cell("\t=1+1") == "'\t=1+1"
    assert sanitize_csv_cell("\nhello") == "'\nhello"
    assert sanitize_csv_cell("नमस्ते शेतकरी") == "नमस्ते शेतकरी"
    assert sanitize_csv_cell(Decimal("125.500")) == "125.500"
    assert sanitize_csv_cell(42) == "42"
    assert sanitize_csv_cell(None) == ""

    farmer = make_user("csv_farmer", role=roles.FARMER)
    admin = make_user("csv_admin", role=roles.ADMIN)
    listings.create(
        farmer,
        {
            "crop_id": "wheat",
            "quantity": "15",
            "unit_id": "quintal",
            "village": "Village",
            "district": "=cmd|' /C calc'!A0",
            "state": "Maharashtra",
            "available_from": date.today() + timedelta(days=1),
            "pickup_terms": "buyer_picks_up",
            "notes": "कांदा / मराठी वर्णन",
        },
        publish=True,
    )
    listings.create(
        farmer,
        {
            "crop_id": "wheat",
            "quantity": "10",
            "unit_id": "quintal",
            "village": "Nasik",
            "district": '  +1+1, "quoted"',
            "state": "Maharashtra",
            "available_from": date.today() + timedelta(days=1),
            "pickup_terms": "buyer_picks_up",
        },
        publish=True,
    )

    assert sanitize_csv_cell("  +1+1, \"quoted\"") == '\'  +1+1, "quoted"'
    filename, content = staff_svc.export_csv(admin, "listings")
    assert filename == "ftm-listings.csv"
    parsed_rows = list(csv.reader(io.StringIO(content)))
    districts = [row[5] for row in parsed_rows[1:]]
    assert "'=cmd|' /C calc'!A0" in districts
    assert '\'+1+1, "quoted"' in districts


def test_db_connection_pgbouncer_prepare_threshold_and_errors(monkeypatch, settings):
    captured = {}

    class _DummyConn:
        closed = False
        broken = False

        def close(self):
            self.closed = True

    def _fake_connect(dsn, **kwargs):
        captured["dsn"] = dsn
        captured["kwargs"] = kwargs
        return _DummyConn()

    db.close_conn()
    monkeypatch.setattr(db.psycopg, "connect", _fake_connect)
    try:
        conn = db.get_conn()
        assert conn is not None
        assert captured["kwargs"]["prepare_threshold"] is None
        assert captured["kwargs"]["autocommit"] is True
        assert captured["kwargs"]["connect_timeout"] == settings.DB_CONNECT_TIMEOUT
    finally:
        db.close_conn()
        monkeypatch.undo()


def test_security_headers_cookie_flags_and_confirm_templates(make_user, web_client, settings):
    settings.LANGUAGE_COOKIE_SECURE = True
    farmer = make_user("csp_farmer", role=roles.FARMER)
    lst = listings.create(
        farmer,
        {
            "crop_id": "wheat",
            "quantity": "20",
            "unit_id": "quintal",
            "village": "Jagraon",
            "district": "Ludhiana",
            "state": "Punjab",
            "available_from": date.today() + timedelta(days=1),
            "pickup_terms": "buyer_picks_up",
        },
        publish=True,
    )

    resp = web_client.get("/")
    assert resp.status_code == 200
    csp = resp["Content-Security-Policy"]
    assert "script-src 'self'" in csp
    assert "script-src 'self' 'unsafe-inline'" not in csp
    assert "frame-ancestors 'none'" in csp
    assert resp["Permissions-Policy"] == settings.PERMISSIONS_POLICY
    assert resp["X-Frame-Options"] == "DENY"
    assert resp["Referrer-Policy"] == "same-origin"

    r_lang = web_client.post("/language/", {"language": "hi", "next": "/"})
    assert r_lang.status_code == 302
    lang_cookie = r_lang.cookies["ftm_lang"]
    assert lang_cookie["httponly"] is True
    assert lang_cookie["samesite"] == "Lax"
    assert lang_cookie["secure"] is True

    web_client.post("/auth/login/", {"identifier": farmer["username"], "password": "StrongPassword123"})
    r_detail = web_client.get(f"/farmer/listings/{lst['id']}/")
    assert r_detail.status_code == 200
    assert b"onclick=" not in r_detail.content
    assert b"data-confirm=" in r_detail.content

    # Production settings enforce explicit ALLOWED_HOSTS (no wildcard)
    import importlib

    from django.core.exceptions import ImproperlyConfigured

    base_mod = importlib.import_module("config.settings.base")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DJANGO_SECRET_KEY", "test-production-secret-key-at-least-32-chars!")
        mp.setenv("AUTH_PROVIDER", "supabase")
        mp.setenv("DATABASE_URL", "postgresql://u:p@localhost:5432/db")
        mp.setenv("SUPABASE_URL", "https://example.supabase.co")
        mp.setenv("SUPABASE_ANON_KEY", "anon")
        mp.setenv("DJANGO_ALLOWED_HOSTS", "*")
        mp.setenv("DJANGO_CSRF_TRUSTED_ORIGINS", "https://krishi-vyapar.vercel.app")
        try:
            importlib.reload(base_mod)
            if "config.settings.production" in sys.modules:
                del sys.modules["config.settings.production"]
            with pytest.raises(ImproperlyConfigured, match="explicit hostnames"):
                importlib.import_module("config.settings.production")
        finally:
            if "config.settings.production" in sys.modules:
                del sys.modules["config.settings.production"]
            mp.undo()
            importlib.reload(base_mod)


def test_login_throttling_dual_row_fix_pruning_and_concurrency(make_user, settings):
    user = make_user("throttle_exact", role=roles.FARMER)
    ip_a = "198.51.100.10"
    ip_b = "198.51.100.11"

    # Exactly 4 failures must equal 4 (not 8 from dual rows!) and NOT trigger lockout
    for _ in range(4):
        with pytest.raises(auth.AuthError):
            accounts.login(user["username"], "wrong-pass", ip=ip_a)
    assert auth.recent_failures(user["username"], ip_a) == 4
    assert auth.is_locked(user["username"], ip_a) is False

    # 5th failure from another IP triggers account lockout; same IP locks other users too
    with pytest.raises(auth.AuthError):
        accounts.login(user["username"], "wrong-pass", ip=ip_b)
    assert auth.recent_failures(user["username"], ip_b) == 5
    assert auth.is_locked(user["username"], ip_b) is True
    with pytest.raises(auth.AuthError, match="15"):
        accounts.login(user["username"], "StrongPassword123", ip="198.51.100.99")

    # Old expired failures beyond retention are pruned while recent evidence remains
    old_ts = datetime.now(timezone.utc) - timedelta(hours=settings.LOGIN_ATTEMPT_RETENTION_HOURS + 2)
    old_hash = auth._key("id", "stale_account")
    db.execute(
        "INSERT INTO app.login_attempts (key_hash, success, attempted_at) VALUES (%s, false, %s)",
        (old_hash, old_ts),
    )
    deleted = auth.prune_login_attempts()
    assert deleted >= 1
    assert db.fetch_val("SELECT count(*) FROM app.login_attempts WHERE key_hash = %s", (old_hash,)) == 0
    assert auth.recent_failures("unrelated_user", ip_a) == 4
    assert auth.recent_failures(user["username"], "198.51.100.99") == 5

    # Concurrent failed burst triggers IP lockout cleanly
    burst_ip = "203.0.113.55"
    burst_user = make_user("burst_user", role=roles.FARMER)

    def _fail_once(idx):
        try:
            accounts.login(f"unknown_{idx}", "wrong", ip=burst_ip)
        except auth.AuthError:
            pass
        finally:
            db.close_conn()

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(_fail_once, range(6)))

    assert auth.is_locked(burst_user["username"], burst_ip) is True

    # Valid user on clean IP logs in normally and clears identifier failures
    clean_ip = "203.0.113.77"
    with pytest.raises(auth.AuthError):
        accounts.login(burst_user["username"], "wrong", ip=clean_ip)
    assert auth.recent_failures(burst_user["username"], clean_ip) == 1
    logged_user, _sess = accounts.login(burst_user["username"], "StrongPassword123", ip=clean_ip)
    assert logged_user["uid"] == burst_user["uid"]
    assert auth.recent_failures(burst_user["username"], "203.0.113.78") == 0
    assert auth.recent_failures("other_user", clean_ip) == 1


def test_narrowed_exceptions_surface_db_outages_and_isolate_push(make_user, auth_token, web_client, api_client, monkeypatch):
    farmer = make_user("exc_farmer", role=roles.FARMER)
    tok = auth_token(farmer["username"])

    lst = listings.create(
        farmer,
        {
            "crop_id": "wheat",
            "quantity": "15",
            "unit_id": "quintal",
            "village": "Jagraon",
            "district": "Ludhiana",
            "state": "Punjab",
            "available_from": date.today() + timedelta(days=1),
            "pickup_terms": "buyer_picks_up",
        },
        publish=True,
    )

    # listings.search ignores invalid min_quantity cleanly
    rows = listings.search({"min_quantity": "not-a-number"})
    assert any(str(r["id"]) == str(lst["id"]) for r in rows)

    # notifications.notify isolates webpush RequestException and records failure without raising
    fake_pywebpush = types.SimpleNamespace(
        WebPushException=type("WebPushException", (Exception,), {}),
        webpush=lambda *a, **kw: (_ for _ in ()).throw(requests.Timeout("push timeout")),
    )
    from services import webpush_safe

    monkeypatch.setattr(webpush_safe, "resolve_host_ips", lambda host: ["93.184.216.34"])
    monkeypatch.setitem(sys.modules, "pywebpush", fake_pywebpush)
    monkeypatch.setattr(notifications, "push_enabled", lambda: True)
    notifications.register_subscription(farmer["uid"], "https://push.example.test/sub1", "p256dh-key", "auth-key")
    nid = notifications.notify(farmer["uid"], "order.created", {"ref": "FTM-TEST"}, "/orders/")
    assert nid is not None
    assert db.fetch_val("SELECT error FROM app.notification_failures WHERE uid = %s", (farmer["uid"],)) == "Timeout"

    # ListingDetailAPIView no longer swallows DatabaseUnavailable as 404
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok}")
    monkeypatch.setattr(
        listings,
        "get_for_manage",
        lambda *a, **kw: (_ for _ in ()).throw(db.DatabaseUnavailable("db down")),
    )
    r_api_503 = api_client.get(f"/api/v1/listings/{lst['id']}/")
    assert r_api_503.status_code == 503

    # Web middleware returns 503 when DatabaseUnavailable occurs inside SupabaseSessionMiddleware
    web_client.post("/auth/login/", {"identifier": farmer["username"], "password": "StrongPassword123"})
    monkeypatch.setattr(
        auth.LocalDevAuthProvider,
        "verify",
        lambda *a, **kw: (_ for _ in ()).throw(db.DatabaseUnavailable("db down")),
    )
    r_web_503 = web_client.get("/dashboard/")
    assert r_web_503.status_code == 503
