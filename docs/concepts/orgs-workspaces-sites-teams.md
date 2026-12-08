# Organizations, Workspaces, Sites & Teams

Every asset in SensiOS belongs explicitly to a multi-tenant hierarchy enforced at API and PostgreSQL RLS layers:

```text
Organization (org_id)
 ├── Workspaces (workspace_id, kind: prod | stg | sim)
 ├── Sites (site_id, workspace_id, timezone)
 │     └── Fleets (fleet_id) & Robots (robot_id) & Edge Gateways (gateway_id)
 ├── Teams (team_id) <-> Team Memberships
 ├── Members (user_id, OrgRole: owner | admin | reviewer | operator | auditor | viewer)
 └── Non-Human Agent Identities (agent_id, delegated_user_id, role_scope, allowed workspaces/sites)
```

## Mandatory Invariants Verified in Source & Tests

- **No Silent Single-Owner Deletion (`409 Conflict`):** `LastOwnerProtectionError` blocks removing or demoting the final active `owner` inside any Organization (`tests/unit/test_iam_rbac_isolation.py`, `tests/integration/test_pg17_rls_and_keycloak.py`, and Playwright `AC-04`).
- **Environment Separation (`sim` / `stg` / `prod`):** `WorkspaceKind` ensures simulation missions run visibly under `SIMULATION` headers without silently mutating `PRODUCTION` sites.
- **PostgreSQL 17 Row-Level Security:** Multi-tenant queries execute inside transactions setting `app.current_org_id` under non-privileged runtime role `robotops_app` (`NOSUPERUSER NOBYPASSRLS`) with `FORCE ROW LEVEL SECURITY` ([0001_initial_multi_tenant_rls](../../services/control_api/src/robotops/infrastructure/migrations/versions/0001_initial_multi_tenant_rls.py)).
