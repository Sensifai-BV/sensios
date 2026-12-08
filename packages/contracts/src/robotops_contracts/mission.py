"""Canonical MissionSpec, StepEnvelope, SHA-256 Approval, EvidenceBundle, and PolicyDecisionLog."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from robotops_contracts.canonical import (
    ClockSource,
    MiddlewareKind,
    RiskClass,
    validate_finite_float,
)
from robotops_contracts.fsm import MissionState


def canonical_json_bytes(obj: Any) -> bytes:
    """Deterministic UTF-8 JSON encoding for SHA-256 digests and tamper-evident audit chains."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def compute_approval_digest(
    *,
    mission_payload: dict[str, Any],
    robot_id: str,
    nonce: str,
    expires_at: datetime,
) -> str:
    """Compute SHA-256(payload + robot_id + nonce + expires_at) binding human approval."""
    envelope = {
        "mission_payload": mission_payload,
        "robot_id": robot_id,
        "nonce": nonce,
        "expires_at": expires_at.isoformat(),
    }
    return hashlib.sha256(canonical_json_bytes(envelope)).hexdigest()


class StepSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    step_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    depends_on: list[str] = Field(default_factory=list)
    capability_id: str = Field(min_length=3, max_length=128)
    params: dict[str, Any] = Field(default_factory=dict)
    idempotent: bool
    risk_class: RiskClass = RiskClass.HIGH_RISK_ACTUATION
    timeout_s: float = Field(default=30.0, gt=0.0, le=3600.0)
    max_stale_ms: int = Field(default=1000, ge=50, le=60000)
    clock_source: ClockSource = ClockSource.WALL
    mux_cmd_topic: str | None = None
    expected_postconditions: list[str] = Field(default_factory=list)

    @field_validator("timeout_s")
    @classmethod
    def _check_timeout(cls, v: float) -> float:
        return validate_finite_float(v, field_name="timeout_s")

    @field_validator("params")
    @classmethod
    def _check_params_finite(cls, params: dict[str, Any]) -> dict[str, Any]:
        for k, v in params.items():
            if isinstance(v, float):
                validate_finite_float(v, field_name=f"params.{k}")
        return params


class MissionSpec(BaseModel):
    """Canonical structured mission DAG targeting a specific org/workspace/site/robot."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    mission_id: str = Field(min_length=3, max_length=128)
    idempotency_key: str = Field(min_length=8, max_length=150)
    org_id: str = Field(min_length=1, max_length=128)
    workspace_id: str = Field(min_length=1, max_length=128)
    site_id: str = Field(min_length=1, max_length=128)
    robot_id: str = Field(min_length=3, max_length=128)
    environment: Literal["simulation", "staging", "production"] = "simulation"
    requested_linear_mps: float | None = Field(default=None, gt=0.0)
    requested_angular_rps: float | None = Field(default=None, gt=0.0)
    steps: list[StepSpec] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def _validate_step_dag(self) -> MissionSpec:
        ids = [s.step_id for s in self.steps]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate step_id detected in MissionSpec")
        id_set = set(ids)
        deps_map = {s.step_id: set(s.depends_on) for s in self.steps}
        for sid, deps in deps_map.items():
            unknown = deps - id_set
            if unknown:
                raise ValueError(f"Step {sid!r} depends on unknown steps: {sorted(unknown)}")
            if sid in deps:
                raise ValueError(f"Self-dependency on step {sid!r}")
        # Topological cycle check
        visiting: set[str] = set()
        visited: set[str] = set()

        def dfs(node: str) -> None:
            if node in visited:
                return
            if node in visiting:
                raise ValueError(f"Cycle detected in mission steps involving {node!r}")
            visiting.add(node)
            for dep in deps_map[node]:
                dfs(dep)
            visiting.remove(node)
            visited.add(node)

        for sid in ids:
            dfs(sid)
        return self


class StepEnvelope(BaseModel):
    """Execution dispatch envelope carrying correlation ID & fencing token across boundaries."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    mission_id: str
    step_id: str
    step_correlation_id: str = Field(min_length=8, max_length=128)
    fencing_token: int = Field(ge=1)
    robot_id: str
    org_id: str
    workspace_id: str
    site_id: str
    capability_id: str
    idempotent: bool
    params: dict[str, Any] = Field(default_factory=dict)
    timeout_s: float = Field(gt=0.0)
    max_stale_ms: int = Field(ge=50)
    clock_source: ClockSource = ClockSource.WALL
    mux_cmd_topic: str | None = None
    approval_digest_sha256: str | None = None


class ApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    approval_id: str
    org_id: str
    mission_id: str
    robot_id: str
    requester_id: str
    nonce: str = Field(min_length=16, max_length=128)
    expires_at: datetime
    payload_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    require_four_eyes: bool = False
    status: Literal["pending", "approved", "rejected", "consumed", "expired"] = "pending"
    approver_id: str | None = None
    decided_at: datetime | None = None


class EvidenceBundle(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    mission_id: str
    step_id: str
    terminal_state: MissionState
    failure_reason: str | None = None
    fencing_token: int = Field(ge=1)
    reconciled_after_token: int | None = None
    postcondition_verified: bool
    mcap_artifact_uri: str | None = None
    mcap_sha256: str | None = None
    observed_pose: list[float] | None = None
    audit_hash_tail: str = Field(pattern=r"^[a-f0-9]{64}$")
    recorded_at: datetime


class PrincipalContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["human", "service_account", "ai_agent"]
    id: str
    delegated_user_id: str | None = None
    role_scope: str


class PolicyActionRef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    capability: str
    mode: str
    risk_class: RiskClass


class PolicyChecksSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rbac: Literal["ALLOW", "DENY"]
    tenant_isolation: Literal["ALLOW", "DENY"]
    sensor_freshness_ms: int
    envelope: Literal["ALLOW", "DENY"]
    approval: Literal["VERIFIED", "NOT_REQUIRED", "DENIED", "PENDING"]


class PolicyDecisionLog(BaseModel):
    """Tamper-evident hash-chained authorization & safety check record (15 §3.3)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decision_id: str
    occurred_at: datetime
    trace_id: str
    org_id: str
    workspace_id: str
    site_id: str
    robot_id: str
    principal: PrincipalContext
    action: PolicyActionRef
    policy_version: str
    approval_digest_sha256: str | None = None
    checks: PolicyChecksSnapshot
    decision: Literal["ALLOW", "DENY"]
    prev_audit_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    entry_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @classmethod
    def create_chained(
        cls,
        *,
        decision_id: str,
        occurred_at: datetime,
        trace_id: str,
        org_id: str,
        workspace_id: str,
        site_id: str,
        robot_id: str,
        principal: PrincipalContext,
        action: PolicyActionRef,
        policy_version: str,
        approval_digest_sha256: str | None,
        checks: PolicyChecksSnapshot,
        decision: Literal["ALLOW", "DENY"],
        prev_audit_sha256: str,
    ) -> PolicyDecisionLog:
        body = {
            "decision_id": decision_id,
            "occurred_at": occurred_at.isoformat(),
            "trace_id": trace_id,
            "org_id": org_id,
            "workspace_id": workspace_id,
            "site_id": site_id,
            "robot_id": robot_id,
            "principal": principal.model_dump(mode="json"),
            "action": action.model_dump(mode="json"),
            "policy_version": policy_version,
            "approval_digest_sha256": approval_digest_sha256,
            "checks": checks.model_dump(mode="json"),
            "decision": decision,
            "prev_audit_sha256": prev_audit_sha256,
        }
        entry_hash = hashlib.sha256(canonical_json_bytes(body)).hexdigest()
        return cls(
            decision_id=decision_id,
            occurred_at=occurred_at,
            trace_id=trace_id,
            org_id=org_id,
            workspace_id=workspace_id,
            site_id=site_id,
            robot_id=robot_id,
            principal=principal,
            action=action,
            policy_version=policy_version,
            approval_digest_sha256=approval_digest_sha256,
            checks=checks,
            decision=decision,
            prev_audit_sha256=prev_audit_sha256,
            entry_sha256=entry_hash,
        )

    def verify_hash(self) -> bool:
        body = self.model_dump(mode="json", exclude={"entry_sha256"})
        body["occurred_at"] = self.occurred_at.isoformat()
        expected = hashlib.sha256(canonical_json_bytes(body)).hexdigest()
        return expected == self.entry_sha256


class AdapterHealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    adapter_id: str
    adapter_version: str
    middleware: MiddlewareKind
    ros_ok: bool
    active_health_ping_ok: bool
    freshness_ms: int = Field(ge=0)
    estop_asserted: Literal["true", "false", "unknown"] = "false"
    pose: list[float] | None = None
    active_correlation_id: str | None = None
    capabilities: list[str] = Field(default_factory=list)


class AdapterExecuteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    envelope: StepEnvelope


class AdapterStepStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_correlation_id: str
    state: MissionState
    message: str = ""
    pose: list[float] | None = None
    postcondition_met: bool | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)


class AdapterCancelResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_correlation_id: str | None = None
    cancelled: bool
    terminal_state: MissionState
    message: str = ""
