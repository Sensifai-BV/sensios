"""Unit tests: OIDC/JWKS security, RBAC+ABAC+Agent intersection, quotas & 11 surfaces."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from robotops.config import RobotOpsSettings
from robotops.domain.errors import (
    AuthenticationError,
    CrossTenantAccessError,
    LastOwnerProtectionError,
    PermissionDeniedError,
    QuotaExceededError,
)
from robotops.domain.models import AuthenticatedPrincipal, OrgRole, Permission, PrincipalKind
from robotops.iam.auth import OIDCJWKSVerifier
from robotops.iam.isolation import (
    assert_agent_org_and_scope,
    assert_api_org_match,
    assert_rls_context_bound,
    assert_same_org_lineage,
    namespaced_cache_key,
    namespaced_object_key,
    namespaced_sse_channel,
    verify_approval_binding,
    verify_audit_entry_org,
    verify_billing_outbox_org,
    verify_spiffe_mtls_org,
)
from robotops.iam.quotas import CommunityQuotaEvaluator
from robotops.iam.rbac import (
    ensure_last_owner_preserved,
    evaluate_effective_permissions,
    require_permission,
)
from robotops_contracts import RiskClass


def _make_rsa_jwks() -> tuple[Any, dict[str, Any]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_jwk = jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
    public_jwk["kid"] = "k-1"
    public_jwk["use"] = "sig"
    public_jwk["alg"] = "RS256"
    return private_key, {"keys": [public_jwk]}


async def test_oidc_jwks_verification_and_alg_confusion_guard() -> None:
    priv, jwks = _make_rsa_jwks()
    verifier = OIDCJWKSVerifier(
        issuer="https://idp.example.local/realms/robotops",
        audience="robotops-api",
        required_resource="https://api.robotops.local",
        static_jwks=jwks,
    )
    now = datetime.now(UTC)
    valid_token = jwt.encode(
        {
            "sub": "usr-alice",
            "org_id": "org-alpha",
            "robotops_role": "operator",
            "resource": "https://api.robotops.local",
            "iss": "https://idp.example.local/realms/robotops",
            "aud": "robotops-api",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
            "jti": "jti-1",
        },
        priv,
        algorithm="RS256",
        headers={"kid": "k-1"},
    )
    principal = await verifier.verify_bearer_token(f"Bearer {valid_token}")
    assert principal.org_id == "org-alpha"
    assert principal.role == OrgRole.OPERATOR

    # Algorithm confusion (HS256 / none) MUST fail immediately before key resolution.
    bad_hs = jwt.encode(
        {
            "sub": "attacker",
            "org_id": "org-alpha",
            "iss": "https://idp.example.local/realms/robotops",
            "aud": "robotops-api",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        "attacker-hmac-secret-at-least-32-bytes",
        algorithm="HS256",
    )
    with pytest.raises(AuthenticationError, match="Disallowed JWT signing algorithm"):
        await verifier.verify_bearer_token(bad_hs)

    # Missing RFC 8707 resource claim fails when required.
    no_res = jwt.encode(
        {
            "sub": "usr-alice",
            "org_id": "org-alpha",
            "iss": "https://idp.example.local/realms/robotops",
            "aud": "robotops-api",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        priv,
        algorithm="RS256",
        headers={"kid": "k-1"},
    )
    with pytest.raises(AuthenticationError, match="RFC 8707"):
        await verifier.verify_bearer_token(no_res)


def test_rbac_abac_agent_intersection_prevents_escalation() -> None:
    agent = AuthenticatedPrincipal(
        sub="agent-planner-1",
        org_id="org-alpha",
        kind=PrincipalKind.AI_AGENT,
        role=OrgRole.OWNER,  # Even if caller attempts high role, agent ceiling restricts it.
        delegated_user_id="usr-alice",
        agent_id="agt-1",
        delegated_role=OrgRole.OPERATOR,
        allowed_workspace_ids=frozenset({"ws-sim"}),
        allowed_site_ids=frozenset({"site-lab"}),
        allowed_capabilities=frozenset({"nav.navigate_to_pose@1.0.0"}),
        max_risk_class=RiskClass.LOW_MOTION,
    )
    perms = evaluate_effective_permissions(
        agent,
        target_org_id="org-alpha",
        target_workspace_id="ws-sim",
        target_site_id="site-lab",
        capability_id="nav.navigate_to_pose@1.0.0",
        risk_class=RiskClass.LOW_MOTION,
    )
    assert Permission.MISSION_CREATE in perms
    assert Permission.MISSION_APPROVE not in perms
    assert Permission.ORG_MANAGE not in perms

    with pytest.raises(PermissionDeniedError):
        require_permission(
            agent,
            permission=Permission.MISSION_CREATE,
            target_org_id="org-alpha",
            target_workspace_id="ws-prod",
        )
    with pytest.raises(PermissionDeniedError):
        require_permission(
            agent,
            permission=Permission.ROBOT_DISPATCH,
            target_org_id="org-alpha",
            target_workspace_id="ws-sim",
            capability_id="arm.grasp@1.0.0",
        )
    with pytest.raises(PermissionDeniedError):
        require_permission(
            agent,
            permission=Permission.MISSION_CREATE,
            target_org_id="org-alpha",
            target_workspace_id="ws-sim",
            capability_id="nav.navigate_to_pose@1.0.0",
            risk_class=RiskClass.HIGH_RISK_ACTUATION,
        )
    with pytest.raises(CrossTenantAccessError):
        require_permission(
            agent,
            permission=Permission.ROBOT_READ,
            target_org_id="org-beta",
        )


async def test_community_quotas_never_block_safety_actions() -> None:
    quotas = CommunityQuotaEvaluator(RobotOpsSettings(community_max_robots_per_org=2))
    with pytest.raises(QuotaExceededError):
        await quotas.assert_quota_allows(
            org_id="org-a", resource="robots", current_count=2, action="admin.create"
        )
    # Safety & emergency operations stay 100% unblocked regardless of quota count.
    for safe_action in ("robot.estop", "mission.cancel", "mission.reconcile", "audit.read"):
        await quotas.assert_quota_allows(
            org_id="org-a", resource="robots", current_count=999, action=safe_action
        )


def test_last_owner_domain_guard_and_all_11_isolation_surfaces() -> None:
    with pytest.raises(LastOwnerProtectionError):
        ensure_last_owner_preserved(
            active_owner_ids=["u1"], target_user_id="u1", new_role=OrgRole.ADMIN
        )
    ensure_last_owner_preserved(
        active_owner_ids=["u1", "u2"], target_user_id="u1", new_role=OrgRole.ADMIN
    )

    assert assert_rls_context_bound("org-a") == "org-a"
    with pytest.raises(CrossTenantAccessError):
        assert_rls_context_bound("")
    assert_api_org_match("org-a", "org-a")
    with pytest.raises(CrossTenantAccessError):
        assert_api_org_match("org-a", "org-b")
    with pytest.raises(CrossTenantAccessError):
        assert_same_org_lineage(
            expected_org_id="org-a", entity_org_ids={"workspace": "org-a", "site": "org-b"}
        )
    assert namespaced_cache_key("org-a", "robots", "r1") == "robotops:v1:org:org-a:robots:r1"
    assert namespaced_sse_channel("org-a", "missions") == "org/org-a/events/missions"
    assert (
        namespaced_object_key("org-a", "site-1", "rob-1", "run.mcap")
        == "orgs/org-a/sites/site-1/robots/rob-1/run.mcap"
    )
    with pytest.raises(CrossTenantAccessError):
        namespaced_object_key("org-a", "site-1", "..", "secret.mcap")
    verify_audit_entry_org("org-a", "org-a")
    with pytest.raises(CrossTenantAccessError):
        verify_audit_entry_org("org-a", "org-b")
    verify_approval_binding(
        expected_org_id="org-a",
        expected_robot_id="rob-1",
        approval_org_id="org-a",
        approval_robot_id="rob-1",
    )
    with pytest.raises(CrossTenantAccessError):
        verify_approval_binding(
            expected_org_id="org-a",
            expected_robot_id="rob-1",
            approval_org_id="org-b",
            approval_robot_id="rob-1",
        )
    agent = AuthenticatedPrincipal(
        sub="a1",
        org_id="org-a",
        kind=PrincipalKind.AI_AGENT,
        role=OrgRole.OPERATOR,
        delegated_user_id="u1",
        agent_id="a1",
        allowed_workspace_ids=frozenset({"ws-sim"}),
    )
    assert_agent_org_and_scope(agent, target_org_id="org-a", target_workspace_id="ws-sim")
    org, site, gw = verify_spiffe_mtls_org(
        san_uri="spiffe://robotops.sensifai/org/org-a/site/site-1/gw/gw-01",
        expected_org_id="org-a",
        expected_site_id="site-1",
    )
    assert (org, site, gw) == ("org-a", "site-1", "gw-01")
    with pytest.raises(CrossTenantAccessError):
        verify_spiffe_mtls_org(
            san_uri="spiffe://robotops.sensifai/org/org-b/site/site-1/gw/gw-01",
            expected_org_id="org-a",
        )
    with pytest.raises(CrossTenantAccessError):
        verify_billing_outbox_org("org-a", "org-b")
