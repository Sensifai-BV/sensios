"""Initial multi-tenant RobotOps schema with NOBYPASSRLS runtime role & FORCE RLS."""

from __future__ import annotations

from alembic import op

revision: str = "0001_initial_multi_tenant_rls"
down_revision: str | None = None
branch_labels: tuple[str, ...] | None = None
depends_on: str | None = None

TENANT_TABLES: tuple[str, ...] = (
    "organizations",
    "workspaces",
    "sites",
    "teams",
    "org_memberships",
    "team_memberships",
    "agent_principals",
    "robots",
    "missions",
    "approvals",
    "policy_decision_logs",
    "edge_gateways",
    "usage_outbox",
    "billing_entitlements",
    "offline_licenses",
)


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'robotops_app') THEN
                CREATE ROLE robotops_app
                    LOGIN PASSWORD 'robotops_app_dev'
                    NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
            ELSE
                ALTER ROLE robotops_app
                    NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
            END IF;
        END $$;
        """
    )

    op.execute(
        """
        CREATE TABLE organizations (
            org_id VARCHAR(64) PRIMARY KEY,
            slug VARCHAR(64) NOT NULL UNIQUE,
            display_name VARCHAR(120) NOT NULL,
            edition VARCHAR(24) NOT NULL DEFAULT 'community',
            status VARCHAR(24) NOT NULL DEFAULT 'active',
            created_at TIMESTAMPTZ NOT NULL
        );

        CREATE TABLE workspaces (
            workspace_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
            slug VARCHAR(64) NOT NULL,
            kind VARCHAR(16) NOT NULL,
            display_name VARCHAR(120) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT uq_workspaces_org_slug UNIQUE (org_id, slug),
            CONSTRAINT uq_workspaces_org_ws UNIQUE (org_id, workspace_id)
        );

        CREATE TABLE sites (
            site_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL,
            workspace_id VARCHAR(64) NOT NULL,
            name VARCHAR(120) NOT NULL,
            timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
            created_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT uq_sites_org_site UNIQUE (org_id, site_id),
            CONSTRAINT fk_sites_same_org_workspace
                FOREIGN KEY (org_id, workspace_id)
                REFERENCES workspaces(org_id, workspace_id) ON DELETE CASCADE
        );

        CREATE TABLE teams (
            team_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
            name VARCHAR(120) NOT NULL,
            description VARCHAR(512) NOT NULL DEFAULT '',
            created_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT uq_teams_org_name UNIQUE (org_id, name),
            CONSTRAINT uq_teams_org_team UNIQUE (org_id, team_id)
        );

        CREATE TABLE org_memberships (
            org_id VARCHAR(64) NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
            user_id VARCHAR(128) NOT NULL,
            email VARCHAR(256) NOT NULL,
            role VARCHAR(24) NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'active',
            created_at TIMESTAMPTZ NOT NULL,
            PRIMARY KEY (org_id, user_id)
        );

        CREATE TABLE team_memberships (
            team_id VARCHAR(64) NOT NULL,
            org_id VARCHAR(64) NOT NULL,
            user_id VARCHAR(128) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL,
            PRIMARY KEY (team_id, user_id),
            CONSTRAINT fk_team_members_same_org_team
                FOREIGN KEY (org_id, team_id)
                REFERENCES teams(org_id, team_id) ON DELETE CASCADE,
            CONSTRAINT fk_team_members_same_org_user
                FOREIGN KEY (org_id, user_id)
                REFERENCES org_memberships(org_id, user_id) ON DELETE CASCADE
        );

        CREATE TABLE agent_principals (
            agent_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
            delegated_user_id VARCHAR(128) NOT NULL,
            display_name VARCHAR(120) NOT NULL,
            role_scope VARCHAR(24) NOT NULL,
            allowed_workspace_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
            allowed_site_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
            allowed_capabilities JSONB NOT NULL DEFAULT '[]'::jsonb,
            max_risk_class VARCHAR(32) NOT NULL,
            revoked BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL
        );

        CREATE TABLE edge_gateways (
            gateway_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL,
            site_id VARCHAR(64) NOT NULL,
            spiffe_uri VARCHAR(256) NOT NULL UNIQUE,
            status VARCHAR(24) NOT NULL DEFAULT 'offline',
            last_heartbeat_at TIMESTAMPTZ,
            pending_outbox_count INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT fk_edge_gw_same_org_site
                FOREIGN KEY (org_id, site_id)
                REFERENCES sites(org_id, site_id) ON DELETE CASCADE
        );

        CREATE TABLE robots (
            robot_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL,
            workspace_id VARCHAR(64) NOT NULL,
            site_id VARCHAR(64) NOT NULL,
            gateway_id VARCHAR(64),
            name VARCHAR(120) NOT NULL,
            middleware VARCHAR(32) NOT NULL,
            connection_state VARCHAR(32) NOT NULL,
            fencing_token BIGINT NOT NULL DEFAULT 0,
            active_lease_owner VARCHAR(128),
            freshness_ms INTEGER NOT NULL DEFAULT 0,
            canonical_json JSONB NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT uq_robots_org_robot UNIQUE (org_id, robot_id),
            CONSTRAINT fk_robots_same_org_site
                FOREIGN KEY (org_id, site_id)
                REFERENCES sites(org_id, site_id) ON DELETE CASCADE
        );

        CREATE TABLE missions (
            mission_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL,
            workspace_id VARCHAR(64) NOT NULL,
            site_id VARCHAR(64) NOT NULL,
            robot_id VARCHAR(64) NOT NULL,
            idempotency_key VARCHAR(128) NOT NULL,
            state VARCHAR(32) NOT NULL,
            risk_class VARCHAR(32) NOT NULL,
            created_by VARCHAR(128) NOT NULL,
            fencing_token BIGINT,
            spec_json JSONB NOT NULL,
            evidence_json JSONB,
            approval_digest_sha256 VARCHAR(64),
            created_at TIMESTAMPTZ NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT uq_missions_org_idem UNIQUE (org_id, idempotency_key),
            CONSTRAINT uq_missions_org_mission UNIQUE (org_id, mission_id),
            CONSTRAINT fk_missions_same_org_robot
                FOREIGN KEY (org_id, robot_id)
                REFERENCES robots(org_id, robot_id) ON DELETE CASCADE
        );

        CREATE TABLE approvals (
            approval_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL,
            mission_id VARCHAR(64) NOT NULL,
            robot_id VARCHAR(64) NOT NULL,
            nonce VARCHAR(64) NOT NULL,
            digest_sha256 VARCHAR(64) NOT NULL,
            created_by VARCHAR(128) NOT NULL,
            approved_by VARCHAR(128),
            decision VARCHAR(24) NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL,
            consumed_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT uq_approvals_org_nonce UNIQUE (org_id, nonce),
            CONSTRAINT fk_approvals_same_org_mission
                FOREIGN KEY (org_id, mission_id)
                REFERENCES missions(org_id, mission_id) ON DELETE CASCADE
        );

        CREATE TABLE policy_decision_logs (
            decision_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL,
            workspace_id VARCHAR(64) NOT NULL,
            site_id VARCHAR(64) NOT NULL,
            robot_id VARCHAR(64) NOT NULL,
            occurred_at TIMESTAMPTZ NOT NULL,
            trace_id VARCHAR(128) NOT NULL,
            entry_sha256 VARCHAR(64) NOT NULL,
            prev_audit_sha256 VARCHAR(64) NOT NULL,
            payload_json JSONB NOT NULL
        );

        CREATE INDEX ix_policy_decision_logs_org_time
            ON policy_decision_logs (org_id, occurred_at, decision_id);

        CREATE TABLE usage_outbox (
            event_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL,
            meter VARCHAR(64) NOT NULL,
            quantity DOUBLE PRECISION NOT NULL,
            idempotency_key VARCHAR(128) NOT NULL,
            occurred_at TIMESTAMPTZ NOT NULL,
            metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            status VARCHAR(24) NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0,
            next_retry_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT uq_usage_outbox_org_idem UNIQUE (org_id, idempotency_key)
        );

        CREATE TABLE billing_entitlements (
            org_id VARCHAR(64) PRIMARY KEY REFERENCES organizations(org_id) ON DELETE CASCADE,
            plan_code VARCHAR(64) NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'active',
            grace_until TIMESTAMPTZ,
            updated_at TIMESTAMPTZ NOT NULL
        );

        CREATE TABLE offline_licenses (
            license_id VARCHAR(64) PRIMARY KEY,
            org_id VARCHAR(64) NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
            installation_id VARCHAR(128) NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL,
            features_json JSONB NOT NULL,
            raw_jws TEXT NOT NULL,
            installed_at TIMESTAMPTZ NOT NULL
        );
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_last_owner_removal() RETURNS trigger AS $$
        DECLARE
            remaining_owners INTEGER;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.role = 'owner' AND OLD.status = 'active' THEN
                    SELECT COUNT(*) INTO remaining_owners
                    FROM org_memberships
                    WHERE org_id = OLD.org_id
                      AND user_id <> OLD.user_id
                      AND role = 'owner'
                      AND status = 'active';
                    IF remaining_owners = 0 THEN
                        RAISE EXCEPTION
                            'LAST_OWNER_PROTECTED: cannot delete final owner of org %',
                            OLD.org_id
                            USING ERRCODE = 'P0001';
                    END IF;
                END IF;
                RETURN OLD;
            ELSIF TG_OP = 'UPDATE' THEN
                IF OLD.role = 'owner' AND OLD.status = 'active'
                   AND (NEW.role <> 'owner' OR NEW.status <> 'active'
                        OR NEW.org_id <> OLD.org_id) THEN
                    SELECT COUNT(*) INTO remaining_owners
                    FROM org_memberships
                    WHERE org_id = OLD.org_id
                      AND user_id <> OLD.user_id
                      AND role = 'owner'
                      AND status = 'active';
                    IF remaining_owners = 0 THEN
                        RAISE EXCEPTION
                            'LAST_OWNER_PROTECTED: cannot demote final owner of org %',
                            OLD.org_id
                            USING ERRCODE = 'P0001';
                    END IF;
                END IF;
                RETURN NEW;
            END IF;
            RETURN COALESCE(NEW, OLD);
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_prevent_last_owner
            BEFORE UPDATE OR DELETE ON org_memberships
            FOR EACH ROW EXECUTE FUNCTION prevent_last_owner_removal();

        CREATE OR REPLACE FUNCTION prevent_audit_log_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'AUDIT_APPEND_ONLY: policy_decision_logs cannot be modified'
                USING ERRCODE = 'P0002';
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_audit_append_only
            BEFORE UPDATE OR DELETE ON policy_decision_logs
            FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();

        CREATE OR REPLACE FUNCTION robotops_count_orgs() RETURNS INTEGER
        LANGUAGE sql SECURITY DEFINER STABLE AS $$
            SELECT COUNT(*)::INTEGER FROM organizations;
        $$;
        """
    )

    op.execute("GRANT USAGE ON SCHEMA public TO robotops_app;")
    op.execute("REVOKE ALL ON FUNCTION robotops_count_orgs() FROM PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION robotops_count_orgs() TO robotops_app;")

    for table in TENANT_TABLES:
        if table == "policy_decision_logs":
            op.execute(f"GRANT SELECT, INSERT ON {table} TO robotops_app;")
        else:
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


def downgrade() -> None:
    for table in reversed(TENANT_TABLES):
        op.execute(f"DROP POLICY IF EXISTS p_tenant_iso_{table} ON {table};")
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE;")
    op.execute("DROP FUNCTION IF EXISTS robotops_count_orgs();")
    op.execute("DROP FUNCTION IF EXISTS prevent_audit_log_mutation();")
    op.execute("DROP FUNCTION IF EXISTS prevent_last_owner_removal();")
