"""Operational persistence tables (policy seq, telemetry artifacts, sim runs, edge queues)."""

from __future__ import annotations

from alembic import op

revision: str = "0002_ops_persistence"
down_revision: str | None = "0001_initial_multi_tenant_rls"
branch_labels: tuple[str, ...] | None = None
depends_on: str | None = None

NEW_TENANT_TABLES: tuple[str, ...] = (
    "telemetry_artifacts",
    "sim_runs",
    "edge_command_queue",
    "edge_received_events",
)


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE policy_decision_logs
            ADD COLUMN IF NOT EXISTS seq BIGSERIAL;

        GRANT USAGE, SELECT ON SEQUENCE policy_decision_logs_seq_seq TO robotops_app;

        CREATE INDEX IF NOT EXISTS ix_policy_decision_logs_org_seq
            ON policy_decision_logs (org_id, seq);

        ALTER TABLE robots
            ADD COLUMN IF NOT EXISTS adapter_url VARCHAR(256),
            ADD COLUMN IF NOT EXISTS last_health_json JSONB;

        ALTER TABLE missions
            ADD COLUMN IF NOT EXISTS step_correlation_id VARCHAR(128),
            ADD COLUMN IF NOT EXISTS audit_hash_tail VARCHAR(64) NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS reconciliation_required BOOLEAN NOT NULL DEFAULT FALSE;

        CREATE TABLE telemetry_artifacts (
            artifact_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
            workspace_id VARCHAR(64) NOT NULL,
            site_id VARCHAR(64) NOT NULL,
            robot_id VARCHAR(64) NOT NULL,
            mission_id VARCHAR(64),
            object_key VARCHAR(512) NOT NULL,
            storage_uri VARCHAR(512) NOT NULL,
            sha256 VARCHAR(64) NOT NULL,
            size_bytes BIGINT NOT NULL,
            message_count INTEGER NOT NULL,
            topic VARCHAR(128) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL
        );

        CREATE TABLE sim_runs (
            run_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
            robot_id VARCHAR(64) NOT NULL,
            scenario_id VARCHAR(64) NOT NULL,
            passed BOOLEAN NOT NULL,
            steps_executed INTEGER NOT NULL,
            sim_time_s DOUBLE PRECISION NOT NULL,
            final_pose JSONB NOT NULL,
            mcap_artifact_uri VARCHAR(512),
            mcap_sha256 VARCHAR(64),
            created_at TIMESTAMPTZ NOT NULL
        );

        CREATE TABLE edge_command_queue (
            command_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
            gateway_id VARCHAR(64) NOT NULL,
            robot_id VARCHAR(64) NOT NULL,
            mission_id VARCHAR(64) NOT NULL,
            step_correlation_id VARCHAR(128) NOT NULL UNIQUE,
            fencing_token BIGINT NOT NULL,
            command_kind VARCHAR(24) NOT NULL DEFAULT 'execute',
            envelope_json JSONB NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'queued',
            result_json JSONB,
            created_at TIMESTAMPTZ NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL
        );

        CREATE TABLE edge_received_events (
            org_id VARCHAR(64) NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
            idempotency_key VARCHAR(256) NOT NULL,
            gateway_id VARCHAR(64) NOT NULL,
            robot_id VARCHAR(64) NOT NULL,
            kind VARCHAR(64) NOT NULL,
            payload_json JSONB NOT NULL,
            received_at TIMESTAMPTZ NOT NULL,
            PRIMARY KEY (org_id, idempotency_key)
        );
        """
    )

    for table in NEW_TENANT_TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO robotops_app;")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"""
            CREATE POLICY p_tenant_iso_{table} ON {table}
                USING (
                    current_setting('app.current_org_id', true) IS NOT NULL
                    AND current_setting('app.current_org_id', true) <> ''
                    AND org_id = current_setting('app.current_org_id', true)
                )
                WITH CHECK (
                    current_setting('app.current_org_id', true) IS NOT NULL
                    AND current_setting('app.current_org_id', true) <> ''
                    AND org_id = current_setting('app.current_org_id', true)
                );
            """
        )

    # Read-only safe user org lookup (SECURITY DEFINER so app role stays NOBYPASSRLS).
    op.execute(
        """
        CREATE OR REPLACE FUNCTION robotops_list_user_orgs(p_user_id TEXT)
        RETURNS TABLE (
            org_id VARCHAR(64),
            slug VARCHAR(64),
            display_name VARCHAR(120),
            edition VARCHAR(24),
            status VARCHAR(24),
            created_at TIMESTAMPTZ
        )
        LANGUAGE sql SECURITY DEFINER STABLE AS $$
            SELECT o.org_id, o.slug, o.display_name, o.edition, o.status, o.created_at
            FROM organizations o
            JOIN org_memberships m ON m.org_id = o.org_id
            WHERE m.user_id = p_user_id AND m.status = 'active'
            ORDER BY o.created_at ASC;
        $$;

        REVOKE ALL ON FUNCTION robotops_list_user_orgs(TEXT) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION robotops_list_user_orgs(TEXT) TO robotops_app;
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS robotops_list_user_orgs(TEXT);")
    for table in reversed(NEW_TENANT_TABLES):
        op.execute(f"DROP POLICY IF EXISTS p_tenant_iso_{table} ON {table};")
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE;")
    op.execute("ALTER TABLE missions DROP COLUMN IF EXISTS reconciliation_required;")
    op.execute("ALTER TABLE missions DROP COLUMN IF EXISTS audit_hash_tail;")
    op.execute("ALTER TABLE missions DROP COLUMN IF EXISTS step_correlation_id;")
    op.execute("ALTER TABLE robots DROP COLUMN IF EXISTS last_health_json;")
    op.execute("ALTER TABLE robots DROP COLUMN IF EXISTS adapter_url;")
    op.execute("ALTER TABLE policy_decision_logs DROP COLUMN IF EXISTS seq;")
