# PostgreSQL Migrations & Upgrades

Database schema management uses **Alembic** under [services/control_api/alembic.ini](../../services/control_api/alembic.ini) and [services/control_api/src/robotops/infrastructure/migrations/](../../services/control_api/src/robotops/infrastructure/migrations/).

## Included Migrations (`1.0.0-rc.1`)

1. `0001_initial_multi_tenant_rls.py`: Creates core tenant tables (`orgs`, `workspaces`, `sites`, `teams`, `memberships`, `audit_events`, etc.), non-privileged runtime role `robotops_app` (`NOSUPERUSER NOBYPASSRLS`), and PostgreSQL 17 `FORCE ROW LEVEL SECURITY` policies keyed by `app.current_org_id`.
2. `0002_operational_persistence_tables.py`: Adds durable operational tables (`telemetry_artifacts`, `sim_runs`, `edge_command_queue`, `edge_received_events`, `policy_decision_logs.seq`, `robotops_list_user_orgs()`, and Enterprise storage tables used only when the Enterprise plugin is active).

## Upgrading Safely

1. Take a verified backup first using [Backup & Restore](backup-and-restore.md).
2. Point `ROBOTOPS_DATABASE_ADMIN_URL` to the privileged PostgreSQL migration role and execute:
   ```bash
   cd services/control_api
   ROBOTOPS_DATABASE_ADMIN_URL=postgresql+psycopg://postgres:<PASS>@127.0.0.1:5432/robotops \
     ../../.venv/bin/alembic upgrade head
   ```
3. Keep `ROBOTOPS_DATABASE_URL` connected exclusively as `robotops_app` so fail-closed RLS guards never bypass tenant isolation.
