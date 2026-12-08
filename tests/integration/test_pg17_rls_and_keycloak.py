"""Integration tests: Real PostgreSQL 17 NOBYPASSRLS FORCE RLS + real Keycloak 26.8.2."""

from __future__ import annotations

import json
import os
import subprocess
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import httpx
import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from robotops.domain.errors import CrossTenantAccessError, LastOwnerProtectionError
from robotops.domain.models import (
    OrganizationRecord,
    OrgMembershipRecord,
    OrgRole,
    SiteRecord,
    WorkspaceKind,
    WorkspaceRecord,
)
from robotops.iam.auth import OIDCJWKSVerifier
from robotops.infrastructure.db import (
    assert_runtime_role_not_bypass_rls,
    create_app_engine,
    create_session_factory,
    tenant_transaction,
    unbound_transaction,
)
from robotops.infrastructure.pg_repositories import (
    PgAuditChainRepository,
    PgTenantOrgRepository,
)
from robotops_contracts import (
    PolicyActionRef,
    PolicyChecksSnapshot,
    PolicyDecisionLog,
    PrincipalContext,
    RiskClass,
)

PG_PORT = 25432
KC_PORT = 28180
CONTROL_API_DIR = Path(__file__).resolve().parents[2] / "services" / "control_api"


def _wait_pg_ready(admin_conninfo: str, timeout_s: float = 30.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_err = ""
    while time.monotonic() < deadline:
        try:
            with psycopg.connect(admin_conninfo, connect_timeout=2) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    return
        except psycopg.Error as exc:
            last_err = str(exc)
        time.sleep(0.5)
    raise RuntimeError(f"PostgreSQL 17 host port failed to become ready ({last_err})")


def _wait_http_ready(url: str, timeout_s: float = 60.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_err = ""
    while time.monotonic() < deadline:
        try:
            with httpx.Client(trust_env=False, timeout=2.0) as client:
                r = client.get(url)
                if r.status_code == 200:
                    return
                last_err = f"HTTP {r.status_code}"
        except httpx.HTTPError as exc:
            last_err = str(exc)
        time.sleep(1.0)
    raise RuntimeError(f"HTTP endpoint {url} not ready within {timeout_s}s ({last_err})")


@pytest.fixture(scope="module")
def pg17_urls() -> Iterator[tuple[str, str]]:
    cname = f"robotops-test-pg17-{uuid.uuid4().hex[:8]}"
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            cname,
            "-e",
            "POSTGRES_PASSWORD=postgres",
            "-e",
            "POSTGRES_DB=robotops",
            "-p",
            f"127.0.0.1:{PG_PORT}:5432",
            "postgres:17-alpine",
        ],
        check=True,
        capture_output=True,
    )
    try:
        _wait_pg_ready(f"postgresql://postgres:postgres@127.0.0.1:{PG_PORT}/robotops")
        admin_url = f"postgresql+psycopg://postgres:postgres@127.0.0.1:{PG_PORT}/robotops"
        app_url = f"postgresql+psycopg://robotops_app:robotops_app_dev@127.0.0.1:{PG_PORT}/robotops"
        env = dict(os.environ, ROBOTOPS_DATABASE_ADMIN_URL=admin_url)
        alembic_bin = str(Path(__file__).resolve().parents[2] / ".venv" / "bin" / "alembic")
        res = subprocess.run(
            [alembic_bin, "upgrade", "head"],
            cwd=str(CONTROL_API_DIR),
            env=env,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Alembic failed ({res.returncode}):\n{res.stderr}\n{res.stdout}")
        yield admin_url, app_url
    finally:
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)


async def test_pg17_force_rls_last_owner_trigger_and_append_only_audit(
    pg17_urls: tuple[str, str],
) -> None:
    admin_url, app_url = pg17_urls

    admin_engine = create_app_engine(admin_url)
    with pytest.raises(RuntimeError, match="Unsafe PostgreSQL runtime role"):
        await assert_runtime_role_not_bypass_rls(admin_engine)
    await admin_engine.dispose()

    app_engine = create_app_engine(app_url)
    try:
        role_name, is_super, is_bypass = await assert_runtime_role_not_bypass_rls(app_engine)
        assert role_name == "robotops_app"
        assert is_super is False and is_bypass is False

        sf = create_session_factory(app_engine)
        repo = PgTenantOrgRepository(sf)
        audit_repo = PgAuditChainRepository(sf)

        await repo.create_organization(
            org=OrganizationRecord(org_id="org-alpha", slug="alpha", display_name="Alpha Robotics"),
            owner=OrgMembershipRecord(
                org_id="org-alpha",
                user_id="usr-alice",
                email="alice@alpha.local",
                role=OrgRole.OWNER,
            ),
        )
        await repo.create_organization(
            org=OrganizationRecord(org_id="org-beta", slug="beta", display_name="Beta Bot"),
            owner=OrgMembershipRecord(
                org_id="org-beta",
                user_id="usr-bob",
                email="bob@beta.local",
                role=OrgRole.OWNER,
            ),
        )
        assert await repo.count_total_organizations() == 2

        ws_alpha = await repo.create_workspace(
            workspace=WorkspaceRecord(
                workspace_id="ws-alpha-sim",
                org_id="org-alpha",
                slug="sim",
                kind=WorkspaceKind.SIM,
                display_name="Alpha Sim",
            )
        )
        await repo.create_site(
            site=SiteRecord(
                site_id="site-alpha-1",
                org_id="org-alpha",
                workspace_id=ws_alpha.workspace_id,
                name="Munich Lab",
            )
        )

        # Fail-closed check: unbound GUC sees 0 rows across tenant tables.
        async with unbound_transaction(sf) as sess:
            ws_rows = int(
                (await sess.execute(text("SELECT COUNT(*) FROM workspaces"))).scalar_one()
            )
            org_rows = int(
                (await sess.execute(text("SELECT COUNT(*) FROM organizations"))).scalar_one()
            )
            assert ws_rows == 0 and org_rows == 0

        # Cross-tenant check: org-beta cannot read org-alpha workspaces or inject foreign FK.
        assert await repo.list_workspaces(org_id="org-beta") == []
        with pytest.raises(CrossTenantAccessError):
            await repo.create_site(
                site=SiteRecord(
                    site_id="site-bad",
                    org_id="org-beta",
                    workspace_id=ws_alpha.workspace_id,
                    name="Smuggled Cross-Org Site",
                )
            )

        # Last-Owner 409 check (domain guard + direct SQL trigger).
        with pytest.raises(LastOwnerProtectionError):
            await repo.remove_org_member(org_id="org-alpha", user_id="usr-alice")
        with pytest.raises(LastOwnerProtectionError):
            await repo.update_org_member_role(
                org_id="org-alpha", user_id="usr-alice", new_role=OrgRole.ADMIN
            )
        async with tenant_transaction(sf, org_id="org-alpha") as sess:
            with pytest.raises(DBAPIError, match="LAST_OWNER_PROTECTED"):
                await sess.execute(text("DELETE FROM org_memberships WHERE user_id = 'usr-alice'"))

        # Adding second owner unblocks demotion cleanly.
        await repo.add_org_member(
            member=OrgMembershipRecord(
                org_id="org-alpha",
                user_id="usr-alex",
                email="alex@alpha.local",
                role=OrgRole.OWNER,
            )
        )
        demoted = await repo.update_org_member_role(
            org_id="org-alpha", user_id="usr-alice", new_role=OrgRole.ADMIN
        )
        assert demoted.role == OrgRole.ADMIN

        # Append-only audit chain verification & tamper denial.
        e1 = PolicyDecisionLog.create_chained(
            decision_id="dec-alpha-1",
            occurred_at=datetime.now(UTC),
            trace_id="tr-1",
            org_id="org-alpha",
            workspace_id="ws-alpha-sim",
            site_id="site-alpha-1",
            robot_id="rob-1",
            principal=PrincipalContext(type="human", id="usr-alice", role_scope="admin"),
            action=PolicyActionRef(
                capability="nav.navigate_to_pose@1.0.0",
                mode="mission",
                risk_class=RiskClass.LOW_MOTION,
            ),
            policy_version="v1.0.0",
            approval_digest_sha256=None,
            checks=PolicyChecksSnapshot(
                rbac="ALLOW",
                tenant_isolation="ALLOW",
                sensor_freshness_ms=10,
                envelope="ALLOW",
                approval="NOT_REQUIRED",
            ),
            decision="ALLOW",
            prev_audit_sha256="0" * 64,
        )
        await audit_repo.append_decision(entry=e1)
        ok, count = await audit_repo.verify_org_chain(org_id="org-alpha")
        assert ok is True and count == 1
        assert await audit_repo.list_decisions(org_id="org-beta") == []

        async with tenant_transaction(sf, org_id="org-alpha") as sess:
            with pytest.raises(DBAPIError):
                await sess.execute(
                    text("DELETE FROM policy_decision_logs WHERE decision_id = 'dec-alpha-1'")
                )
    finally:
        await app_engine.dispose()


@pytest.fixture(scope="module")
def keycloak_base_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    realm_dir = tmp_path_factory.mktemp("keycloak_realm")
    realm_dir.chmod(0o755)
    realm_file = realm_dir / "robotops-realm.json"
    realm_file.write_text(
        json.dumps(
            {
                "realm": "robotops",
                "enabled": True,
                "roles": {"realm": [{"name": "operator"}]},
                "users": [
                    {
                        "username": "alice",
                        "enabled": True,
                        "firstName": "Alice",
                        "lastName": "Ops",
                        "email": "alice@robotops.local",
                        "emailVerified": True,
                        "requiredActions": [],
                        "credentials": [
                            {"type": "password", "value": "alice-secret-123", "temporary": False}
                        ],
                        "realmRoles": ["operator"],
                    }
                ],
                "clients": [
                    {
                        "clientId": "robotops-test-cli",
                        "enabled": True,
                        "publicClient": True,
                        "directAccessGrantsEnabled": True,
                        "protocol": "openid-connect",
                        "protocolMappers": [
                            {
                                "name": "org-id-claim",
                                "protocol": "openid-connect",
                                "protocolMapper": "oidc-hardcoded-claim-mapper",
                                "config": {
                                    "claim.name": "org_id",
                                    "claim.value": "org-alpha",
                                    "jsonType.label": "String",
                                    "access.token.claim": "true",
                                },
                            },
                            {
                                "name": "audience-claim",
                                "protocol": "openid-connect",
                                "protocolMapper": "oidc-audience-mapper",
                                "config": {
                                    "included.custom.audience": "robotops-api",
                                    "access.token.claim": "true",
                                },
                            },
                        ],
                    }
                ],
            }
        )
    )
    realm_file.chmod(0o644)

    cname = f"robotops-test-kc-{uuid.uuid4().hex[:8]}"
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            cname,
            "-e",
            "KC_BOOTSTRAP_ADMIN_USERNAME=admin",
            "-e",
            "KC_BOOTSTRAP_ADMIN_PASSWORD=admin",
            "-p",
            f"127.0.0.1:{KC_PORT}:8080",
            "-v",
            f"{realm_file}:/opt/keycloak/data/import/robotops-realm.json:ro",
            "quay.io/keycloak/keycloak:26.8.2",
            "start-dev",
            "--import-realm",
        ],
        check=True,
        capture_output=True,
    )
    try:
        base_url = f"http://127.0.0.1:{KC_PORT}/realms/robotops"
        _wait_http_ready(f"{base_url}/.well-known/openid-configuration", timeout_s=75.0)
        yield base_url
    finally:
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)


async def test_real_keycloak_26_oidc_jwks_end_to_end(keycloak_base_url: str) -> None:
    async with httpx.AsyncClient(trust_env=False, timeout=5.0) as client:
        tok_resp = await client.post(
            f"{keycloak_base_url}/protocol/openid-connect/token",
            data={
                "grant_type": "password",
                "client_id": "robotops-test-cli",
                "username": "alice",
                "password": "alice-secret-123",
                "scope": "openid",
            },
        )
        if tok_resp.status_code != 200:
            raise AssertionError(
                f"Keycloak token endpoint returned {tok_resp.status_code}: {tok_resp.text}"
            )
        access_token = tok_resp.json()["access_token"]

    verifier = OIDCJWKSVerifier(
        issuer=keycloak_base_url,
        audience="robotops-api",
        jwks_url=f"{keycloak_base_url}/protocol/openid-connect/certs",
    )
    principal = await verifier.verify_bearer_token(access_token)
    assert principal.org_id == "org-alpha"
    assert principal.role == OrgRole.OPERATOR
    assert principal.email == "alice@robotops.local"
    assert principal.issuer == keycloak_base_url


async def test_pg17_sign_in_sessions_invitations_and_billing_profiles(
    pg17_urls: tuple[str, str],
) -> None:
    import time as _time
    from datetime import timedelta

    from robotops.domain.billing import BillingProfile
    from robotops.iam.browser_login import LoginAttempt
    from robotops.infrastructure.db import create_session_factory
    from robotops.infrastructure.pg_identity_store import PgIdentityStore
    from robotops.infrastructure.pg_repositories import PgTenantOrgRepository
    from robotops.ports.interfaces import BrowserSession

    _admin_url, app_url = pg17_urls
    engine = create_app_engine(app_url)
    try:
        sf = create_session_factory(engine)
        store = PgIdentityStore(sf)
        tenants = PgTenantOrgRepository(sf)

        # Sign-in attempts are single use and expire.
        attempt = LoginAttempt(
            state="st-1",
            nonce="n",
            code_verifier="v" * 64,
            redirect_uri="https://x/cb",
            return_to="/app/overview",
        )
        await store.save_login_attempt(attempt=attempt)
        got = await store.consume_login_attempt(state="st-1", max_age_s=600)
        assert got is not None and got.code_verifier == "v" * 64
        assert await store.consume_login_attempt(state="st-1", max_age_s=600) is None
        old = LoginAttempt(
            state="st-old",
            nonce="n",
            code_verifier="v",
            redirect_uri="r",
            return_to="/",
            created_at=_time.time() - 3000,
        )
        await store.save_login_attempt(attempt=old)
        assert await store.consume_login_attempt(state="st-old", max_age_s=600) is None

        # Sessions are stored by hash and expire.
        now = datetime.now(UTC)
        await store.create_session(
            session=BrowserSession(
                session_id="raw-session-id",
                issuer="https://auth",
                subject="logto-1",
                email="a@b.c",
                name="A",
                created_at=now,
                expires_at=now + timedelta(hours=1),
            )
        )
        sess = await store.get_session(session_id="raw-session-id")
        assert sess is not None and sess.subject == "logto-1"
        async with engine.connect() as conn:
            stored_ids: list[str] = list(
                (await conn.execute(text("SELECT session_id_sha256 FROM browser_sessions")))
                .scalars()
                .all()
            )
        assert "raw-session-id" not in stored_ids
        await store.delete_session(session_id="raw-session-id")
        assert await store.get_session(session_id="raw-session-id") is None

        # Invitations bind to the verified subject across tenants without BYPASSRLS.
        await tenants.create_organization(
            org=OrganizationRecord(org_id="org-inv", slug="org-inv", display_name="Inv"),
            owner=OrgMembershipRecord(
                org_id="org-inv", user_id="own-1", email="o@x.io", role=OrgRole.OWNER
            ),
        )
        await tenants.add_org_member(
            member=OrgMembershipRecord(
                org_id="org-inv",
                user_id="invite:ops@x.io",
                email="ops@x.io",
                role=OrgRole.OPERATOR,
                status="invited",
            )
        )
        assert await store.claim_invitations(subject="logto-ops", email="OPS@x.io") == ["org-inv"]
        orgs = await tenants.list_user_organizations(user_id="logto-ops")
        assert [o.org_id for o in orgs] == ["org-inv"]
        assert await store.claim_invitations(subject="logto-ops", email="ops@x.io") == []

        # Billing profiles are tenant-isolated; payer lookup goes through the definer function.
        await store.save_billing_profile(
            profile=BillingProfile(
                org_id="org-inv", payer_logto_id="own-1", status="active", checked_at=now
            )
        )
        prof = await store.get_billing_profile(org_id="org-inv")
        assert prof is not None and prof.status == "active" and prof.checked_at == now
        assert await store.orgs_for_payer(payer_logto_id="own-1") == ["org-inv"]
        async with engine.connect() as conn:
            visible: int = (
                await conn.execute(text("SELECT count(*) FROM org_billing_profiles"))
            ).scalar_one()
        assert visible == 0  # no tenant bound: RLS hides every row

        # Webhook events are processed once; failed ones may be retried.
        assert await store.record_webhook_event(
            event_id="e1", event_type="t", payload_sha256="0" * 64
        )
        assert not await store.record_webhook_event(
            event_id="e1", event_type="t", payload_sha256="0" * 64
        )
        await store.finish_webhook_event(event_id="e1", status="failed")
        assert await store.record_webhook_event(
            event_id="e1", event_type="t", payload_sha256="0" * 64
        )
    finally:
        await engine.dispose()
