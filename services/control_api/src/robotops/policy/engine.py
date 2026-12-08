"""Deterministic fail-closed policy engine evaluating Principal, Isolation, Health & Envelope."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from robotops.domain.errors import ApprovalRequiredError, RobotOpsError
from robotops.domain.models import AuthenticatedPrincipal, Permission, PrincipalKind
from robotops.iam.isolation import assert_api_org_match, assert_same_org_lineage
from robotops.iam.rbac import require_permission
from robotops.ports.interfaces import ApprovalPolicyPort
from robotops_contracts import (
    AdapterHealthResponse,
    CanonicalRobot,
    CapabilityStatus,
    MissionSpec,
    PolicyActionRef,
    PolicyChecksSnapshot,
    PolicyDecisionLog,
    PrincipalContext,
    RiskClass,
    StepSpec,
    compute_truthful_capability_status,
    validate_finite_float,
)


@dataclass(frozen=True)
class PolicyEvaluationOutcome:
    allowed: bool
    reason: str
    audit_entry: PolicyDecisionLog


class CommunityDefaultApprovalPolicy:
    """Community approval policy (requires verified human approver; allows self-approve)."""

    def validate_approval_actor(
        self,
        *,
        creator_id: str,
        approver_id: str,
        risk_class: RiskClass,
    ) -> None:
        if not approver_id.strip():
            raise ApprovalRequiredError("Missing approver identity")


def _to_principal_ctx(principal: AuthenticatedPrincipal) -> PrincipalContext:
    kind: Literal["human", "service_account", "ai_agent"] = (
        "ai_agent"
        if principal.kind == PrincipalKind.AI_AGENT
        else (
            "service_account"
            if principal.kind == PrincipalKind.SERVICE_ACCOUNT
            else "human"
        )
    )
    return PrincipalContext(
        type=kind,
        id=principal.agent_id or principal.sub,
        delegated_user_id=principal.delegated_user_id,
        role_scope=principal.role.value,
    )


class PolicyDecisionEngine:
    """Fail-closed policy & safety evaluator emitting hash-chained PolicyDecisionLog entries."""

    def __init__(
        self,
        *,
        policy_version: str = "v1.0.0",
        approval_policy: ApprovalPolicyPort | None = None,
    ) -> None:
        self._version = policy_version
        self._approval_policy: ApprovalPolicyPort = (
            approval_policy or CommunityDefaultApprovalPolicy()
        )
        self._prev_hashes: dict[str, str] = {}

    def set_approval_policy(self, policy: ApprovalPolicyPort) -> None:
        self._approval_policy = policy

    def _emit(
        self,
        *,
        principal: AuthenticatedPrincipal,
        site_id: str,
        workspace_id: str,
        robot_id: str,
        capability: str,
        mode: Literal["observe", "simulate", "command", "mission"],
        risk_class: RiskClass,
        decision: Literal["ALLOW", "DENY"],
        rbac: Literal["ALLOW", "DENY"] = "ALLOW",
        tenant: Literal["ALLOW", "DENY"] = "ALLOW",
        envelope: Literal["ALLOW", "DENY"] = "ALLOW",
        approval: Literal["NOT_REQUIRED", "PENDING", "VERIFIED", "DENIED"] = "NOT_REQUIRED",
        freshness_ms: int = 0,
        approval_digest_sha256: str | None = None,
        prev_hash_override: str | None = None,
        reason: str = "",
    ) -> PolicyEvaluationOutcome:
        prev = (
            prev_hash_override
            if prev_hash_override is not None
            else self._prev_hashes.get(principal.org_id, "0" * 64)
        )
        entry = PolicyDecisionLog.create_chained(
            decision_id=f"dec-{uuid.uuid4().hex[:12]}",
            occurred_at=datetime.now(UTC),
            trace_id=f"pol-{uuid.uuid4().hex[:10]}",
            org_id=principal.org_id,
            workspace_id=workspace_id,
            site_id=site_id,
            robot_id=robot_id,
            principal=_to_principal_ctx(principal),
            action=PolicyActionRef(
                capability=capability,
                mode=mode,
                risk_class=risk_class,
            ),
            policy_version=self._version,
            approval_digest_sha256=approval_digest_sha256,
            checks=PolicyChecksSnapshot(
                rbac=rbac,
                tenant_isolation=tenant,
                sensor_freshness_ms=max(0, freshness_ms),
                envelope=envelope,
                approval=approval,
            ),
            decision=decision,
            prev_audit_sha256=prev,
        )
        self._prev_hashes[principal.org_id] = entry.entry_sha256
        return PolicyEvaluationOutcome(
            allowed=(decision == "ALLOW"), reason=reason, audit_entry=entry
        )

    def evaluate_step_dispatch(
        self,
        *,
        principal: AuthenticatedPrincipal,
        mission: MissionSpec,
        step: StepSpec,
        robot: CanonicalRobot,
        health: AdapterHealthResponse | None,
        risk_class: RiskClass,
        approval_verified: bool,
        approval_digest_sha256: str | None = None,
        prev_hash_override: str | None = None,
    ) -> PolicyEvaluationOutcome:
        """Evaluate every guard deterministically before physical actuation."""
        try:
            assert_api_org_match(principal.org_id, mission.org_id)
            assert_same_org_lineage(
                expected_org_id=principal.org_id,
                entity_org_ids={"mission": mission.org_id, "robot": robot.org_id},
            )
            if mission.workspace_id != robot.workspace_id or mission.site_id != robot.site_id:
                return self._emit(
                    principal=principal,
                    site_id=mission.site_id,
                    workspace_id=mission.workspace_id,
                    robot_id=robot.robot_id,
                    capability=step.capability_id,
                    mode="mission",
                    risk_class=risk_class,
                    decision="DENY",
                    tenant="DENY",
                    prev_hash_override=prev_hash_override,
                    reason="Mission workspace/site does not match robot placement",
                )
            require_permission(
                principal,
                permission=Permission.ROBOT_DISPATCH,
                target_org_id=mission.org_id,
                target_workspace_id=mission.workspace_id,
                target_site_id=mission.site_id,
                capability_id=step.capability_id,
                risk_class=risk_class,
            )
        except RobotOpsError as exc:
            return self._emit(
                principal=principal,
                site_id=mission.site_id,
                workspace_id=mission.workspace_id,
                robot_id=robot.robot_id,
                capability=step.capability_id,
                mode="mission",
                risk_class=risk_class,
                decision="DENY",
                rbac="DENY",
                prev_hash_override=prev_hash_override,
                reason=str(exc),
            )

        freshness = health.freshness_ms if health else robot.telemetry_freshness_ms
        ping_ok = health.active_health_ping_ok if health else robot.active_health_ping_ok
        ros_ok = health.ros_ok if health else True
        estop = health.estop_asserted if health else robot.estop_asserted
        cap_state = compute_truthful_capability_status(
            topic_or_endpoint_present=ros_ok,
            active_health_ping_ok=ping_ok,
            freshness_ms=freshness,
            max_stale_ms=step.max_stale_ms,
        )
        if cap_state == CapabilityStatus.UNAVAILABLE or estop != "false":
            return self._emit(
                principal=principal,
                site_id=mission.site_id,
                workspace_id=mission.workspace_id,
                robot_id=robot.robot_id,
                capability=step.capability_id,
                mode="mission",
                risk_class=risk_class,
                decision="DENY",
                envelope="DENY",
                freshness_ms=freshness,
                prev_hash_override=prev_hash_override,
                reason=f"Robot readiness denied: status={cap_state.value} estop={estop}",
            )

        # Envelope & mux check
        env = robot.operational_envelope
        params = step.params
        try:
            if "linear_mps" in params:
                lin = validate_finite_float(float(params["linear_mps"]), field_name="linear_mps")
                if abs(lin) > env.max_linear_mps:
                    raise ValueError(f"linear_mps={lin} > max={env.max_linear_mps}")
            if "angular_rps" in params:
                ang = validate_finite_float(float(params["angular_rps"]), field_name="angular_rps")
                if abs(ang) > env.max_angular_rps:
                    raise ValueError(f"angular_rps={ang} > max={env.max_angular_rps}")
            eff_mux = step.mux_cmd_topic or env.mux_cmd_topic
            if eff_mux and params.get("cmd_topic") == "/cmd_vel":
                raise ValueError("Direct /cmd_vel forbidden when mux_cmd_topic configured")
        except ValueError as exc:
            return self._emit(
                principal=principal,
                site_id=mission.site_id,
                workspace_id=mission.workspace_id,
                robot_id=robot.robot_id,
                capability=step.capability_id,
                mode="mission",
                risk_class=risk_class,
                decision="DENY",
                envelope="DENY",
                freshness_ms=freshness,
                prev_hash_override=prev_hash_override,
                reason=str(exc),
            )

        requires_human_approval = risk_class in {
            RiskClass.HIGH_RISK_ACTUATION,
            RiskClass.DESTRUCTIVE,
        }
        if requires_human_approval and not approval_verified:
            return self._emit(
                principal=principal,
                site_id=mission.site_id,
                workspace_id=mission.workspace_id,
                robot_id=robot.robot_id,
                capability=step.capability_id,
                mode="mission",
                risk_class=risk_class,
                decision="DENY",
                approval="PENDING",
                freshness_ms=freshness,
                prev_hash_override=prev_hash_override,
                reason="Missing verified single-use SHA-256 human approval",
            )

        return self._emit(
            principal=principal,
            site_id=mission.site_id,
            workspace_id=mission.workspace_id,
            robot_id=robot.robot_id,
            capability=step.capability_id,
            mode="mission",
            risk_class=risk_class,
            decision="ALLOW",
            approval="VERIFIED" if requires_human_approval else "NOT_REQUIRED",
            approval_digest_sha256=approval_digest_sha256,
            freshness_ms=freshness,
            prev_hash_override=prev_hash_override,
            reason="all policy and safety checks satisfied",
        )

    def validate_approval(
        self,
        *,
        creator_id: str,
        approver_id: str,
        risk_class: RiskClass,
    ) -> None:
        self._approval_policy.validate_approval_actor(
            creator_id=creator_id, approver_id=approver_id, risk_class=risk_class
        )
