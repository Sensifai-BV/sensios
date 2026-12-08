"""11-surface tenant isolation helpers enforced across Control Plane, Edge & Storage."""

from __future__ import annotations

import re

from robotops.domain.errors import CrossTenantAccessError, PermissionDeniedError
from robotops.domain.models import AuthenticatedPrincipal

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SPIFFE_URI_RE = re.compile(
    r"^spiffe://(?P<trust_domain>[a-z0-9.-]+)/org/(?P<org_id>[A-Za-z0-9._-]+)"
    r"/site/(?P<site_id>[A-Za-z0-9._-]+)/gw/(?P<gw_id>[A-Za-z0-9._-]+)$"
)


def _assert_safe_segment(segment: str, *, field_name: str) -> str:
    if not _SAFE_SEGMENT_RE.match(segment) or ".." in segment:
        raise CrossTenantAccessError(f"Unsafe tenant path segment in {field_name}: {segment!r}")
    return segment


def assert_rls_context_bound(bound_org_id: str | None) -> str:
    """Surface 1: Verify PostgreSQL session transaction has bound `app.current_org_id`."""
    if not bound_org_id or not bound_org_id.strip():
        raise CrossTenantAccessError("Missing active database tenant context app.current_org_id")
    return bound_org_id.strip()


def assert_api_org_match(principal_org_id: str, request_org_id: str) -> None:
    """Surface 2: Reject API route/body org mismatches against verified token org_id."""
    if principal_org_id != request_org_id:
        raise CrossTenantAccessError(
            f"API org mismatch: token={principal_org_id!r} request={request_org_id!r}"
        )


def assert_same_org_lineage(*, expected_org_id: str, entity_org_ids: dict[str, str]) -> None:
    """Surface 3: Reject cross-org FK references across workspace/site/robot/mission."""
    for entity_name, entity_org in entity_org_ids.items():
        if entity_org != expected_org_id:
            raise CrossTenantAccessError(
                f"Cross-tenant lineage mismatch on {entity_name}: "
                f"expected {expected_org_id!r}, got {entity_org!r}"
            )


def namespaced_cache_key(org_id: str, *parts: str) -> str:
    """Surface 4: Prefix cache keys deterministically by org_id."""
    safe_org = _assert_safe_segment(org_id, field_name="org_id")
    safe_parts = [_assert_safe_segment(p, field_name="cache_part") for p in parts]
    return ":".join(["robotops", "v1", "org", safe_org, *safe_parts])


def namespaced_sse_channel(org_id: str, channel: str) -> str:
    """Surface 5: Scope SSE / WebSocket channels strictly under `org/{org_id}/`."""
    safe_org = _assert_safe_segment(org_id, field_name="org_id")
    safe_chan = _assert_safe_segment(channel, field_name="channel")
    return f"org/{safe_org}/events/{safe_chan}"


def namespaced_object_key(org_id: str, site_id: str, robot_id: str, filename: str) -> str:
    """Surface 6: Prefix MCAP/evidence S3/POSIX storage keys cleanly without traversal."""
    safe_org = _assert_safe_segment(org_id, field_name="org_id")
    safe_site = _assert_safe_segment(site_id, field_name="site_id")
    safe_robot = _assert_safe_segment(robot_id, field_name="robot_id")
    safe_file = _assert_safe_segment(filename, field_name="filename")
    return f"orgs/{safe_org}/sites/{safe_site}/robots/{safe_robot}/{safe_file}"


def verify_audit_entry_org(principal_org_id: str, audit_org_id: str) -> None:
    """Surface 7: Prevent cross-org audit log chain reads or writes."""
    if principal_org_id != audit_org_id:
        raise CrossTenantAccessError("Cross-tenant audit chain access forbidden")


def verify_approval_binding(
    *,
    expected_org_id: str,
    expected_robot_id: str,
    approval_org_id: str,
    approval_robot_id: str,
) -> None:
    """Surface 8: Bind SHA-256 single-use approvals strictly to org_id and robot_id."""
    if approval_org_id != expected_org_id or approval_robot_id != expected_robot_id:
        raise CrossTenantAccessError("Approval artifact does not match target org/robot")


def assert_agent_org_and_scope(
    principal: AuthenticatedPrincipal,
    *,
    target_org_id: str,
    target_workspace_id: str | None = None,
    target_site_id: str | None = None,
) -> None:
    """Surface 9: Enforce AI agent token containment across org, workspace, and site."""
    assert_api_org_match(principal.org_id, target_org_id)
    if (
        target_workspace_id is not None
        and principal.allowed_workspace_ids
        and target_workspace_id not in principal.allowed_workspace_ids
    ):
        raise PermissionDeniedError("AI agent blocked from target workspace")
    if (
        target_site_id is not None
        and principal.allowed_site_ids
        and target_site_id not in principal.allowed_site_ids
    ):
        raise PermissionDeniedError("AI agent blocked from target site")


def verify_spiffe_mtls_org(
    *,
    san_uri: str,
    expected_org_id: str,
    expected_site_id: str | None = None,
) -> tuple[str, str, str]:
    """Surface 10: Verify Edge Gateway X.509 SAN SPIFFE URI matches expected tenant."""
    match = _SPIFFE_URI_RE.match(san_uri.strip())
    if match is None:
        raise CrossTenantAccessError(f"Invalid Edge SPIFFE SAN URI: {san_uri!r}")
    org_id = match.group("org_id")
    site_id = match.group("site_id")
    gw_id = match.group("gw_id")
    if org_id != expected_org_id:
        raise CrossTenantAccessError(
            f"Edge Gateway mTLS cert org {org_id!r} != {expected_org_id!r}"
        )
    if expected_site_id is not None and site_id != expected_site_id:
        raise CrossTenantAccessError(
            f"Edge Gateway mTLS cert site {site_id!r} != {expected_site_id!r}"
        )
    return org_id, site_id, gw_id


def verify_billing_outbox_org(principal_org_id: str, outbox_org_id: str) -> None:
    """Surface 11: Isolate billing usage outbox & MCP billing queries per organization."""
    if principal_org_id != outbox_org_id:
        raise CrossTenantAccessError("Cross-tenant billing outbox access forbidden")
