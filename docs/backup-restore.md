# Backup & Restore Runbook (`NFR-REL-005`)

Because Supabase Free-plan automated backup retention may be limited or unavailable without paid add-ons, maintain regular logical exports:

## Exporting a Logical Snapshot
```powershell
python manage.py backup_restore --export backup_20261201.json
```
This exports all tables in `app.*` (including `schema_migrations`, users, profiles, listings, prices, offers, orders, order_events, payments, notifications, disputes, consents, and audit_events) in foreign-key dependency order.

## Restoring into a Clean Database
1. Apply schema structure first: `python manage.py db_migrate`
2. Restore the snapshot into the empty `app` schema:
   ```powershell
   python manage.py backup_restore --restore backup_20261201.json
   ```
   The command refuses to run if `app.users` is non-empty, preventing accidental overwrite.
3. Automated roundtrip verification is covered by `tests/test_marketplace_e2e.py::test_push_failure_does_not_rollback_notification_and_backup_roundtrip`.
