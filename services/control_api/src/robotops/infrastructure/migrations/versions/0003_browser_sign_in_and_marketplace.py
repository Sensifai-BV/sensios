"""Browser sign-in sessions, email invitations and Sensifai Marketplace subscriptions."""

from __future__ import annotations

from alembic import op

revision: str = "0003_signin_marketplace"
down_revision: str | None = "0002_ops_persistence"
branch_labels: tuple[str, ...] | None = None
depends_on: str | None = None

# Installation-wide tables (no tenant data: opaque ids, hashes, provider subjects).
GLOBAL_TABLES: tuple[str, ...] = (
    "browser_login_attempts",
    "browser_sessions",
    "marketplace_webhook_events",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE browser_login_attempts (
            state VARCHAR(128) PRIMARY KEY,
            nonce VARCHAR(128) NOT NULL,
            code_verifier VARCHAR(128) NOT NULL,
            redirect_uri VARCHAR(512) NOT NULL,
            return_to VARCHAR(512) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL
        );

        -- session_id_sha256: the raw id only ever exists in the user's signed cookie.
        CREATE TABLE browser_sessions (
            session_id_sha256 CHAR(64) PRIMARY KEY,
            issuer VARCHAR(512) NOT NULL,
            subject VARCHAR(256) NOT NULL,
            email VARCHAR(256),
            name VARCHAR(256),
            created_at TIMESTAMPTZ NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL
        );
        CREATE INDEX ix_browser_sessions_expires ON browser_sessions (expires_at);

        CREATE TABLE marketplace_webhook_events (
            event_id VARCHAR(256) PRIMARY KEY,
            event_type VARCHAR(128) NOT NULL,
            payload_sha256 CHAR(64) NOT NULL,
            status VARCHAR(24) NOT NULL,
            received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            finished_at TIMESTAMPTZ
        );

        CREATE TABLE org_billing_profiles (
            org_id VARCHAR(64) PRIMARY KEY
                REFERENCES organizations(org_id) ON DELETE CASCADE,
            payer_logto_id VARCHAR(256) NOT NULL,
            profile_json JSONB NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL
        );
        CREATE INDEX ix_org_billing_profiles_payer ON org_billing_profiles (payer_logto_id);
        """
    )
    for table in GLOBAL_TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO robotops_app;")

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON org_billing_profiles TO robotops_app;")
    op.execute("ALTER TABLE org_billing_profiles ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE org_billing_profiles FORCE ROW LEVEL SECURITY;")
    op.execute(
        """
        CREATE POLICY p_tenant_iso_org_billing_profiles ON org_billing_profiles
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

    # Narrow SECURITY DEFINER helpers so the app role stays NOBYPASSRLS.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION robotops_orgs_for_payer(p_payer TEXT)
        RETURNS SETOF VARCHAR(64)
        LANGUAGE sql SECURITY DEFINER STABLE SET search_path = public AS $$
            SELECT org_id FROM org_billing_profiles
            WHERE payer_logto_id = p_payer ORDER BY org_id;
        $$;
        REVOKE ALL ON FUNCTION robotops_orgs_for_payer(TEXT) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION robotops_orgs_for_payer(TEXT) TO robotops_app;

        -- Bind email invitations (user_id = 'invite:<email>') to a provider-verified subject.
        CREATE OR REPLACE FUNCTION robotops_claim_invitations(p_subject TEXT, p_email TEXT)
        RETURNS SETOF VARCHAR(64)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
        DECLARE
            placeholder TEXT := 'invite:' || lower(trim(p_email));
            inv RECORD;
        BEGIN
            FOR inv IN
                SELECT org_id FROM org_memberships
                WHERE user_id = placeholder AND status = 'invited'
                FOR UPDATE
            LOOP
                IF EXISTS (
                    SELECT 1 FROM org_memberships
                    WHERE org_id = inv.org_id AND user_id = p_subject
                ) THEN
                    DELETE FROM org_memberships
                    WHERE org_id = inv.org_id AND user_id = placeholder;
                ELSE
                    UPDATE org_memberships
                    SET user_id = p_subject, status = 'active'
                    WHERE org_id = inv.org_id AND user_id = placeholder;
                    RETURN NEXT inv.org_id;
                END IF;
            END LOOP;
            RETURN;
        END;
        $$;
        REVOKE ALL ON FUNCTION robotops_claim_invitations(TEXT, TEXT) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION robotops_claim_invitations(TEXT, TEXT) TO robotops_app;
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS robotops_claim_invitations(TEXT, TEXT);")
    op.execute("DROP FUNCTION IF EXISTS robotops_orgs_for_payer(TEXT);")
    op.execute("DROP POLICY IF EXISTS p_tenant_iso_org_billing_profiles ON org_billing_profiles;")
    op.execute("DROP TABLE IF EXISTS org_billing_profiles CASCADE;")
    for table in reversed(GLOBAL_TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE;")
