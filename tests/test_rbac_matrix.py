from apps.accounts import roles
from services import db


def test_twelve_role_permission_matrix_and_navigation(make_user, web_client, api_client, auth_token):
    all_roles = [
        roles.FARMER,
        roles.BUYER,
        roles.TRANSPORTER,
        roles.FPO,
        roles.FACILITATOR,
        roles.VERIFIER,
        roles.MODERATOR,
        roles.PRICE_MANAGER,
        roles.SUPPORT,
        roles.DISPUTE_OFFICER,
        roles.FINANCE,
        roles.ADMIN,
    ]
    route_perms = (
        ("/staff/verifications/", "verification.review"),
        ("/staff/listings/", "listing.moderate"),
        ("/staff/prices/", "price.manage"),
        ("/staff/reference/", "reference.manage"),
        ("/staff/orders/", "orders.view_all"),
        ("/staff/offers/", "offers.view_all"),
        ("/staff/transport/", "transport.view"),
        ("/staff/profiles/", "profiles.view"),
        ("/staff/consents/", "consents.view"),
        ("/staff/support/", "support.manage"),
        ("/staff/disputes/", "dispute.manage"),
        ("/staff/payments/", "payment.verify"),
        ("/staff/users/", "users.view"),
        ("/staff/audit/", "audit.view"),
        ("/staff/system/", "system.health"),
    )
    api_perms = (
        ("/api/v1/staff/verifications/", "verification.review"),
        ("/api/v1/staff/audit/", "audit.view"),
        ("/api/v1/staff/reports/orders/", "reports.export"),
    )

    for role in all_roles:
        user = make_user(f"rbac_{role}", role=role)
        tok = auth_token(user["username"])
        web_client.post("/auth/login/", {"identifier": user["username"], "password": "StrongPassword123"})

        r_home = web_client.get("/staff/")
        if roles.is_staff(user):
            assert r_home.status_code == 200, f"{role} expected 200 on /staff/"
            for route, perm in route_perms:
                if roles.has_perm(user, perm):
                    assert route.encode() in r_home.content, f"{role} missing nav link {route}"
                else:
                    assert route.encode() not in r_home.content, f"{role} exposed nav link {route}"
        else:
            assert r_home.status_code == 403, f"{role} expected 403 on /staff/"

        for route, perm in route_perms:
            expected = 200 if roles.has_perm(user, perm) else 403
            actual = web_client.get(route).status_code
            assert actual == expected, f"{role} on {route}: expected {expected}, got {actual}"

        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok}")
        for endpoint, perm in api_perms:
            expected = 200 if roles.has_perm(user, perm) else 403
            actual = api_client.get(endpoint).status_code
            assert actual == expected, f"{role} on {endpoint}: expected {expected}, got {actual}"

        web_client.post("/auth/logout/")


def test_database_rls_grants_and_append_only_invariants():
    tables = db.fetch_all(
        """SELECT c.relname AS table_name, c.relrowsecurity AS rls_enabled
           FROM pg_class c
           JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'app' AND c.relkind = 'r'
           ORDER BY c.relname"""
    )
    assert len(tables) >= 39
    assert [t["table_name"] for t in tables if not t["rls_enabled"]] == []

    grants = db.fetch_all(
        """SELECT table_name, grantee, privilege_type
           FROM information_schema.role_table_grants
           WHERE table_schema = 'app' AND grantee IN ('anon', 'authenticated')"""
    )
    assert grants == []

    migrations = {r["version"] for r in db.fetch_all("SELECT version FROM app.schema_migrations")}
    assert {"0001_init.sql", "0002_revoked_sessions.sql"} <= migrations

    triggers = {
        r["tgname"]
        for r in db.fetch_all(
            """SELECT t.tgname
               FROM pg_trigger t
               JOIN pg_class c ON c.oid = t.tgrelid
               JOIN pg_namespace n ON n.oid = c.relnamespace
               WHERE n.nspname = 'app' AND NOT t.tgisinternal"""
        )
    }
    assert {"audit_events_append_only", "order_events_append_only"} <= triggers
