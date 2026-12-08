"""Complete 16-state Mission FSM Engine, Single-Use Approval, Edge Queue & MCAP Evidence."""

from __future__ import annotations

import asyncio
import hashlib
import tempfile
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from robotops.domain.errors import (
    ApprovalRequiredError,
    ConflictError,
    IllegalStateTransitionError,
    NotFoundError,
)
from robotops.domain.models import AuthenticatedPrincipal, Permission
from robotops.iam.isolation import assert_api_org_match, verify_approval_binding
from robotops.iam.rbac import require_permission
from robotops.infrastructure.memory_operational_repos import InMemoryMissionOpsStore
from robotops.policy.engine import PolicyDecisionEngine
from robotops.ports.interfaces import (
    AdapterTransportPort,
    AuditChainPort,
    MissionOpsStorePort,
    PersistedMission,
)
from robotops.registry.service import RobotRegistryService
from robotops_adapter_sdk import HttpAdapterClient
from robotops_contracts import (
    AdapterCancelResponse,
    AdapterExecuteRequest,
    AdapterHealthResponse,
    AdapterStepStatusResponse,
    ApprovalRequest,
    CanonicalRobot,
    EvidenceBundle,
    IllegalMissionTransitionError,
    MissionSpec,
    MissionState,
    PolicyDecisionLog,
    RiskClass,
    StepEnvelope,
    assert_transition,
    can_auto_retry,
    compute_approval_digest,
)
from robotops_contracts.mission import canonical_json_bytes
from robotops_telemetry import OrgIsolatedObjectArchive, record_telemetry_mcap


class MissionRecord:
    """Authoritative mission view returned by MissionEngine methods."""

    def __init__(
        self,
        *,
        spec: MissionSpec,
        spec_hash: str,
        risk_class: RiskClass,
        created_by: str,
        state: MissionState,
        approval: ApprovalRequest | None = None,
        fencing_token: int | None = None,
        step_correlation_id: str | None = None,
        evidence: EvidenceBundle | None = None,
        audit_hash_tail: str = "0" * 64,
        reconciliation_required: bool = False,
        updated_at: datetime | None = None,
    ) -> None:
        self.mission_id = spec.mission_id
        self.org_id = spec.org_id
        self.workspace_id = spec.workspace_id
        self.site_id = spec.site_id
        self.robot_id = spec.robot_id
        self.idempotency_key = spec.idempotency_key
        self.spec = spec
        self.spec_hash = spec_hash
        self.risk_class = risk_class
        self.created_by = created_by
        self.state = state
        self.approval = approval
        self.fencing_token = fencing_token
        self.step_correlation_id = step_correlation_id
        self.evidence = evidence
        self.audit_hash_tail = audit_hash_tail
        self.reconciliation_required = reconciliation_required
        self.updated_at: datetime = updated_at or datetime.now(UTC)

    @classmethod
    def from_persisted(cls, p: PersistedMission) -> MissionRecord:
        return cls(
            spec=p.spec,
            spec_hash=p.spec_hash,
            risk_class=p.risk_class,
            created_by=p.created_by,
            state=p.state,
            approval=p.approval,
            fencing_token=p.fencing_token,
            step_correlation_id=p.step_correlation_id,
            evidence=p.evidence,
            audit_hash_tail=p.audit_hash_tail,
            reconciliation_required=p.reconciliation_required,
            updated_at=p.updated_at,
        )

    def to_persisted(self) -> PersistedMission:
        return PersistedMission(
            spec=self.spec,
            spec_hash=self.spec_hash,
            risk_class=self.risk_class,
            created_by=self.created_by,
            state=self.state,
            approval=self.approval,
            fencing_token=self.fencing_token,
            step_correlation_id=self.step_correlation_id,
            evidence=self.evidence,
            audit_hash_tail=self.audit_hash_tail,
            reconciliation_required=self.reconciliation_required,
            updated_at=self.updated_at,
        )

    def to_summary(self) -> dict[str, Any]:
        return {
            "mission_id": self.mission_id,
            "org_id": self.org_id,
            "workspace_id": self.workspace_id,
            "site_id": self.site_id,
            "robot_id": self.robot_id,
            "idempotency_key": self.idempotency_key,
            "spec": self.spec.model_dump(mode="json"),
            "state": self.state.value,
            "risk_class": self.risk_class.value,
            "created_by": self.created_by,
            "fencing_token": self.fencing_token,
            "step_correlation_id": self.step_correlation_id,
            "reconciliation_required": self.reconciliation_required,
            "approval": self.approval.model_dump(mode="json") if self.approval else None,
            "evidence": self.evidence.model_dump(mode="json") if self.evidence else None,
            "audit_hash_tail": self.audit_hash_tail,
            "updated_at": self.updated_at.isoformat(),
        }


class HttpRobotAdapterTransport:
    """AdapterTransportPort forwarding RPCs directly to registered HTTP adapter URLs."""

    def __init__(self, registry: RobotRegistryService | None = None) -> None:
        self._urls: dict[str, str] = {}
        self._registry = registry

    def register_url(self, robot_id: str, adapter_base_url: str) -> None:
        self._urls[robot_id] = adapter_base_url.rstrip("/")

    async def _resolve_client(self, robot: CanonicalRobot) -> HttpAdapterClient:
        url = self._urls.get(robot.robot_id)
        if not url and self._registry is not None:
            url = await self._registry.get_adapter_url(
                org_id=robot.org_id, robot_id=robot.robot_id
            )
        if not url:
            raise ConflictError(
                f"No live adapter URL configured for robot {robot.robot_id!r}"
            )
        return HttpAdapterClient(base_url=url, robot_id=robot.robot_id)

    async def probe_health(self, *, robot: CanonicalRobot) -> AdapterHealthResponse:
        return await (await self._resolve_client(robot)).health_probe()

    async def execute_step(
        self, *, robot: CanonicalRobot, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse:
        return await (await self._resolve_client(robot)).execute_step(request)

    async def get_step_status(
        self, *, robot: CanonicalRobot, correlation_id: str
    ) -> AdapterStepStatusResponse:
        return await (await self._resolve_client(robot)).get_step_status(correlation_id)

    async def cancel_step(
        self, *, robot: CanonicalRobot, correlation_id: str, reason: str
    ) -> AdapterCancelResponse:
        return await (await self._resolve_client(robot)).cancel_step(
            correlation_id, reason
        )


class RoutingAdapterTransport:
    """Routes commands directly via HTTP adapter_url or asynchronously via Edge Gateway."""

    def __init__(
        self,
        *,
        registry: RobotRegistryService,
        mission_store: MissionOpsStorePort,
    ) -> None:
        self._registry = registry
        self._store = mission_store
        self._http = HttpRobotAdapterTransport(registry=registry)

    def register_url(self, robot_id: str, adapter_base_url: str) -> None:
        self._http.register_url(robot_id, adapter_base_url)

    async def _direct_url(self, robot: CanonicalRobot) -> str | None:
        url = self._http._urls.get(robot.robot_id)
        if url:
            return url
        return await self._registry.get_adapter_url(
            org_id=robot.org_id, robot_id=robot.robot_id
        )

    async def probe_health(self, *, robot: CanonicalRobot) -> AdapterHealthResponse:
        if await self._direct_url(robot):
            return await self._http.probe_health(robot=robot)
        if robot.gateway_id:
            cached = await self._registry.get_live_health(
                org_id=robot.org_id, robot_id=robot.robot_id
            )
            if cached is None:
                return AdapterHealthResponse(
                    adapter_id=robot.adapter_id,
                    adapter_version=robot.adapter_version,
                    middleware=robot.middleware,
                    ros_ok=False,
                    active_health_ping_ok=False,
                    freshness_ms=999_999,
                    estop_asserted=robot.estop_asserted,
                )
            elapsed_ms = max(
                0,
                int((datetime.now(UTC) - robot.provenance_timestamp).total_seconds() * 1000),
            )
            return cached.model_copy(
                update={"freshness_ms": max(cached.freshness_ms, elapsed_ms)}
            )
        raise ConflictError(
            f"No adapter URL or Edge Gateway configured for robot {robot.robot_id!r}"
        )

    async def execute_step(
        self, *, robot: CanonicalRobot, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse:
        if await self._direct_url(robot):
            return await self._http.execute_step(robot=robot, request=request)
        if robot.gateway_id:
            env = request.envelope
            await self._store.enqueue_edge_command(
                org_id=env.org_id,
                gateway_id=robot.gateway_id,
                robot_id=robot.robot_id,
                mission_id=env.mission_id,
                step_correlation_id=env.step_correlation_id,
                fencing_token=env.fencing_token,
                command_kind="execute",
                envelope=env.model_dump(mode="json"),
            )
            return AdapterStepStatusResponse(
                step_correlation_id=env.step_correlation_id,
                state=MissionState.RUNNING,
                message=f"Dispatched to Edge Gateway {robot.gateway_id} pull queue",
                postcondition_met=None,
            )
        raise ConflictError(
            f"No adapter URL or Edge Gateway configured for robot {robot.robot_id!r}"
        )

    async def get_step_status(
        self, *, robot: CanonicalRobot, correlation_id: str
    ) -> AdapterStepStatusResponse:
        if await self._direct_url(robot):
            return await self._http.get_step_status(
                robot=robot, correlation_id=correlation_id
            )
        return AdapterStepStatusResponse(
            step_correlation_id=correlation_id,
            state=MissionState.OUTCOME_UNKNOWN,
            message="Edge-connected robot status unavailable locally; verify on site",
            postcondition_met=None,
        )

    async def cancel_step(
        self, *, robot: CanonicalRobot, correlation_id: str, reason: str
    ) -> AdapterCancelResponse:
        if await self._direct_url(robot):
            return await self._http.cancel_step(
                robot=robot, correlation_id=correlation_id, reason=reason
            )
        if robot.gateway_id:
            await self._store.enqueue_edge_command(
                org_id=robot.org_id,
                gateway_id=robot.gateway_id,
                robot_id=robot.robot_id,
                mission_id="cancel",
                step_correlation_id=f"cxl-{correlation_id}",
                fencing_token=await self._registry.current_fencing_token(
                    robot.robot_id, org_id=robot.org_id
                ),
                command_kind="cancel",
                envelope={"step_correlation_id": correlation_id, "reason": reason},
            )
            return AdapterCancelResponse(
                step_correlation_id=correlation_id,
                cancelled=True,
                terminal_state=MissionState.CANCELLED,
                message=f"Cancel queued for Edge Gateway {robot.gateway_id}: {reason}",
            )
        return AdapterCancelResponse(
            step_correlation_id=correlation_id,
            cancelled=False,
            terminal_state=MissionState.OUTCOME_UNKNOWN,
            message="No transport available for remote cancel",
        )


EventSink = Callable[[str, str, dict[str, Any]], Awaitable[None]]


class MissionEngine:
    """Deterministic 16-state Mission Lifecycle Engine backed by MissionOpsStorePort."""

    def __init__(
        self,
        *,
        registry: RobotRegistryService,
        policy: PolicyDecisionEngine,
        audit_repo: AuditChainPort,
        store: MissionOpsStorePort | None = None,
        default_transport: AdapterTransportPort | None = None,
        telemetry_archive: OrgIsolatedObjectArchive | None = None,
        telemetry_spool_dir: Path | None = None,
        event_sink: EventSink | None = None,
    ) -> None:
        self._registry = registry
        self._policy = policy
        self._audit = audit_repo
        self._store: MissionOpsStorePort = store or InMemoryMissionOpsStore()
        self._transport = default_transport
        self._archive = telemetry_archive
        self._spool_dir = telemetry_spool_dir
        self._event_sink = event_sink
        self._lock = asyncio.Lock()

    async def _publish(self, org_id: str, kind: str, payload: dict[str, Any]) -> None:
        if self._event_sink is not None:
            await self._event_sink(org_id, kind, payload)

    async def _record_audit(self, entry: PolicyDecisionLog) -> None:
        await self._audit.append_decision(entry=entry)

    async def _record_mcap_evidence(
        self,
        *,
        rec: MissionRecord,
        pose: list[float] | None,
        now: datetime,
    ) -> tuple[str | None, str | None]:
        spool_root = self._spool_dir
        archive = self._archive
        if spool_root is None and archive is None:
            return None, None
        effective_spool = spool_root or Path(tempfile.gettempdir()) / "robotops-mcap"
        effective_archive = archive or OrgIsolatedObjectArchive(posix_root=effective_spool)

        frames = [
            {
                "mission_id": rec.mission_id,
                "step_id": rec.spec.steps[0].step_id,
                "robot_id": rec.robot_id,
                "org_id": rec.org_id,
                "state": rec.state.value,
                "fencing_token": rec.fencing_token or 0,
                "pose": pose if pose is not None else [0.0, 0.0, 0.0],
                "audit_hash_tail": rec.audit_hash_tail,
                "recorded_at": now.isoformat(),
            }
        ]
        filename = f"{rec.mission_id}-{uuid.uuid4().hex[:6]}.mcap"
        tmp_path = effective_spool / "staging" / rec.org_id / filename

        def _write_local() -> tuple[bytes, str, int]:
            tmp_path.parent.mkdir(parents=True, exist_ok=True)
            res = record_telemetry_mcap(
                output_path=tmp_path,
                topic="/robotops/mission_evidence",
                records=frames,
            )
            data = tmp_path.read_bytes()
            return data, res.sha256, res.message_count

        data, sha256, msg_count = await asyncio.to_thread(_write_local)
        uri = await effective_archive.put_object(
            caller_org_id=rec.org_id,
            site_id=rec.site_id,
            robot_id=rec.robot_id,
            filename=filename,
            data=data,
        )
        obj_key = f"orgs/{rec.org_id}/sites/{rec.site_id}/robots/{rec.robot_id}/{filename}"
        await self._store.record_telemetry_artifact(
            org_id=rec.org_id,
            artifact={
                "workspace_id": rec.workspace_id,
                "site_id": rec.site_id,
                "robot_id": rec.robot_id,
                "mission_id": rec.mission_id,
                "object_key": obj_key,
                "storage_uri": uri,
                "sha256": sha256,
                "size_bytes": len(data),
                "message_count": msg_count,
                "topic": "/robotops/mission_evidence",
            },
        )
        return uri, sha256

    async def get_mission(self, *, org_id: str, mission_id: str) -> MissionRecord:
        stored = await self._store.get_mission(org_id=org_id, mission_id=mission_id)
        if stored is None:
            raise NotFoundError(f"Mission {mission_id!r} not found")
        assert_api_org_match(org_id, stored.spec.org_id)
        return MissionRecord.from_persisted(stored)

    async def list_missions(
        self,
        *,
        org_id: str,
        workspace_id: str | None = None,
        site_id: str | None = None,
    ) -> list[MissionRecord]:
        items = await self._store.list_missions(
            org_id=org_id, workspace_id=workspace_id, site_id=site_id
        )
        return [MissionRecord.from_persisted(i) for i in items]

    async def create_mission(
        self,
        *,
        principal: AuthenticatedPrincipal,
        spec: MissionSpec,
        risk_class: RiskClass = RiskClass.HIGH_RISK_ACTUATION,
        require_four_eyes: bool = False,
        approval_ttl_minutes: int = 15,
    ) -> MissionRecord:
        require_permission(
            principal,
            permission=Permission.MISSION_CREATE,
            target_org_id=spec.org_id,
            target_workspace_id=spec.workspace_id,
            target_site_id=spec.site_id,
            capability_id=spec.steps[0].capability_id,
            risk_class=risk_class,
        )
        robot = await self._registry.get_robot(org_id=spec.org_id, robot_id=spec.robot_id)
        if robot.workspace_id != spec.workspace_id or robot.site_id != spec.site_id:
            raise ConflictError(
                "Mission workspace/site does not match target robot placement"
            )

        spec_hash = hashlib.sha256(
            canonical_json_bytes(spec.model_dump(mode="json"))
        ).hexdigest()

        state = assert_transition(MissionState.DRAFT, MissionState.VALIDATING)
        needs_approval = risk_class in {
            RiskClass.HIGH_RISK_ACTUATION,
            RiskClass.DESTRUCTIVE,
        }
        approval: ApprovalRequest | None = None
        if needs_approval:
            state = assert_transition(state, MissionState.PENDING_APPROVAL)
            nonce = f"nonce-{uuid.uuid4().hex}"
            exp = datetime.now(UTC) + timedelta(minutes=approval_ttl_minutes)
            digest = compute_approval_digest(
                mission_payload=spec.model_dump(mode="json"),
                robot_id=spec.robot_id,
                nonce=nonce,
                expires_at=exp,
            )
            approval = ApprovalRequest(
                approval_id=f"apr-{uuid.uuid4().hex[:10]}",
                org_id=spec.org_id,
                mission_id=spec.mission_id,
                robot_id=spec.robot_id,
                requester_id=principal.sub,
                nonce=nonce,
                expires_at=exp,
                payload_sha256=digest,
                require_four_eyes=require_four_eyes,
                status="pending",
            )
        else:
            state = assert_transition(state, MissionState.APPROVED)

        candidate = MissionRecord(
            spec=spec,
            spec_hash=spec_hash,
            risk_class=risk_class,
            created_by=principal.sub,
            state=state,
            approval=approval,
        )
        saved, created = await self._store.create_mission(
            mission=candidate.to_persisted()
        )
        rec = MissionRecord.from_persisted(saved)
        if created:
            await self._publish(spec.org_id, "mission.created", rec.to_summary())
        return rec

    async def decide_approval(
        self,
        *,
        principal: AuthenticatedPrincipal,
        org_id: str,
        mission_id: str,
        decision: Literal["approve", "reject"],
        expected_digest_sha256: str | None = None,
    ) -> MissionRecord:
        require_permission(
            principal, permission=Permission.MISSION_APPROVE, target_org_id=org_id
        )
        async with self._lock:
            rec = await self.get_mission(org_id=org_id, mission_id=mission_id)
            if rec.state != MissionState.PENDING_APPROVAL or rec.approval is None:
                raise IllegalStateTransitionError(
                    f"Mission {mission_id} is in {rec.state.value}, not PENDING_APPROVAL"
                )
            apr = rec.approval
            verify_approval_binding(
                expected_org_id=org_id,
                expected_robot_id=rec.robot_id,
                approval_org_id=apr.org_id,
                approval_robot_id=apr.robot_id,
            )
            now = datetime.now(UTC)
            if now > apr.expires_at:
                rec.approval = apr.model_copy(update={"status": "expired"})
                await self._store.save_mission(mission=rec.to_persisted())
                raise ApprovalRequiredError("Single-use human approval has expired")
            consumed = await self._store.is_nonce_consumed(org_id=org_id, nonce=apr.nonce)
            if apr.status != "pending" or consumed:
                raise ConflictError("Approval nonce already decided or consumed")
            if (
                expected_digest_sha256 is not None
                and expected_digest_sha256 != apr.payload_sha256
            ):
                raise ApprovalRequiredError("Approval payload_sha256 digest mismatch")

            self._policy.validate_approval(
                creator_id=rec.created_by,
                approver_id=principal.sub,
                risk_class=rec.risk_class,
            )
            if decision == "reject":
                rec.approval = apr.model_copy(
                    update={
                        "status": "rejected",
                        "approver_id": principal.sub,
                        "decided_at": now,
                    }
                )
                rec.state = assert_transition(rec.state, MissionState.REJECTED)
            else:
                rec.approval = apr.model_copy(
                    update={
                        "status": "approved",
                        "approver_id": principal.sub,
                        "decided_at": now,
                    }
                )
                rec.state = assert_transition(rec.state, MissionState.APPROVED)
            rec.updated_at = now
            await self._store.save_mission(mission=rec.to_persisted())

        await self._publish(org_id, "mission.approval_decided", rec.to_summary())
        return rec

    async def dispatch_mission(
        self,
        *,
        principal: AuthenticatedPrincipal,
        org_id: str,
        mission_id: str,
        transport: AdapterTransportPort | None = None,
    ) -> MissionRecord:
        rec = await self.get_mission(org_id=org_id, mission_id=mission_id)
        if rec.state in {
            MissionState.TIMED_OUT,
            MissionState.OUTCOME_UNKNOWN,
            MissionState.RECONCILIATION_REQUIRED,
        } or not can_auto_retry(
            state=rec.state, idempotent=rec.spec.steps[0].idempotent
        ):
            if rec.state in {
                MissionState.TIMED_OUT,
                MissionState.OUTCOME_UNKNOWN,
                MissionState.RECONCILIATION_REQUIRED,
            }:
                raise IllegalStateTransitionError(
                    f"Mission {mission_id} is locked in {rec.state.value}; reconcile explicitly"
                )

        if rec.state != MissionState.APPROVED:
            raise IllegalStateTransitionError(
                f"Mission {mission_id} cannot dispatch from {rec.state.value}"
            )

        eff_transport = transport or self._transport
        if eff_transport is None:
            raise ConflictError("No adapter transport available for mission dispatch")

        robot = await self._registry.get_robot(org_id=org_id, robot_id=rec.robot_id)
        health: AdapterHealthResponse
        try:
            health = await eff_transport.probe_health(robot=robot)
            robot = await self._registry.update_live_health(
                org_id=org_id, robot_id=robot.robot_id, health=health
            )
        except Exception:
            health = AdapterHealthResponse(
                adapter_id=robot.adapter_id,
                adapter_version=robot.adapter_version,
                middleware=robot.middleware,
                ros_ok=False,
                active_health_ping_ok=False,
                freshness_ms=999_999,
                estop_asserted="unknown",
            )
            robot = await self._registry.update_live_health(
                org_id=org_id, robot_id=robot.robot_id, health=health
            )

        step = rec.spec.steps[0]
        apr = rec.approval
        approval_verified = False
        digest: str | None = None
        if apr is not None:
            digest = apr.payload_sha256
            if apr.status == "approved" and datetime.now(UTC) <= apr.expires_at:
                consumed = await self._store.is_nonce_consumed(
                    org_id=org_id, nonce=apr.nonce
                )
                if not consumed:
                    approval_verified = True

        prev_hash = await self._audit.get_latest_hash(org_id=org_id)
        outcome = self._policy.evaluate_step_dispatch(
            principal=principal,
            mission=rec.spec,
            step=step,
            robot=robot,
            health=health,
            risk_class=rec.risk_class,
            approval_verified=approval_verified,
            approval_digest_sha256=digest,
            prev_hash_override=prev_hash,
        )
        await self._record_audit(outcome.audit_entry)
        rec.audit_hash_tail = outcome.audit_entry.entry_sha256
        rec.updated_at = datetime.now(UTC)
        await self._store.save_mission(mission=rec.to_persisted())

        if not outcome.allowed:
            raise ApprovalRequiredError(f"Dispatch blocked by policy: {outcome.reason}")

        token = await self._registry.acquire_robot_lease(
            org_id=org_id, robot_id=robot.robot_id, holder_mission_id=rec.mission_id
        )
        keep_lease = False
        try:
            async with self._lock:
                if apr is not None:
                    await self._store.consume_approval_nonce(
                        org_id=org_id, approval_id=apr.approval_id, nonce=apr.nonce
                    )
                    rec.approval = apr.model_copy(update={"status": "consumed"})
                rec.fencing_token = token
                rec.step_correlation_id = (
                    f"corr-{rec.mission_id[:12]}-{uuid.uuid4().hex[:8]}"
                )
                rec.state = assert_transition(rec.state, MissionState.QUEUED)
                rec.state = assert_transition(rec.state, MissionState.RUNNING)
                rec.updated_at = datetime.now(UTC)
                await self._store.save_mission(mission=rec.to_persisted())

            envelope = StepEnvelope(
                mission_id=rec.mission_id,
                step_id=step.step_id,
                step_correlation_id=rec.step_correlation_id,
                fencing_token=token,
                robot_id=robot.robot_id,
                org_id=org_id,
                workspace_id=rec.workspace_id,
                site_id=rec.site_id,
                capability_id=step.capability_id,
                idempotent=step.idempotent,
                params=step.params,
                timeout_s=step.timeout_s,
                max_stale_ms=step.max_stale_ms,
                clock_source=step.clock_source,
                mux_cmd_topic=step.mux_cmd_topic or robot.operational_envelope.mux_cmd_topic,
                approval_digest_sha256=digest,
            )
            try:
                step_res = await eff_transport.execute_step(
                    robot=robot, request=AdapterExecuteRequest(envelope=envelope)
                )
            except Exception as exc:
                step_res = AdapterStepStatusResponse(
                    step_correlation_id=rec.step_correlation_id,
                    state=MissionState.OUTCOME_UNKNOWN,
                    message=f"Transport failure during execution: {exc}",
                    postcondition_met=None,
                )

            if step_res.state in {MissionState.QUEUED, MissionState.RUNNING}:
                keep_lease = True
                rec.updated_at = datetime.now(UTC)
                await self._store.save_mission(mission=rec.to_persisted())
                await self._publish(org_id, "mission.updated", rec.to_summary())
                return rec

            async with self._lock:
                rec = await self.get_mission(org_id=org_id, mission_id=rec.mission_id)
                now = datetime.now(UTC)
                if rec.state == MissionState.CANCEL_REQUESTED:
                    if step_res.state in {MissionState.SUCCEEDED, MissionState.FAILED}:
                        rec.state = assert_transition(rec.state, step_res.state)
                    else:
                        rec.state = assert_transition(rec.state, MissionState.CANCELLED)
                elif step_res.state == MissionState.SUCCEEDED:
                    rec.state = assert_transition(rec.state, MissionState.SUCCEEDED)
                elif step_res.state == MissionState.FAILED:
                    rec.state = assert_transition(rec.state, MissionState.FAILED)
                elif step_res.state == MissionState.TIMED_OUT:
                    rec.state = assert_transition(rec.state, MissionState.TIMED_OUT)
                    rec.state = assert_transition(
                        rec.state, MissionState.RECONCILIATION_REQUIRED
                    )
                    rec.reconciliation_required = True
                else:
                    rec.state = assert_transition(rec.state, MissionState.OUTCOME_UNKNOWN)
                    rec.state = assert_transition(
                        rec.state, MissionState.RECONCILIATION_REQUIRED
                    )
                    rec.reconciliation_required = True

                rec.updated_at = now
                if not rec.reconciliation_required:
                    mcap_uri, mcap_sha = await self._record_mcap_evidence(
                        rec=rec, pose=step_res.pose, now=now
                    )
                    rec.evidence = EvidenceBundle(
                        mission_id=rec.mission_id,
                        step_id=step.step_id,
                        terminal_state=rec.state,
                        failure_reason=step_res.message
                        if rec.state != MissionState.SUCCEEDED
                        else None,
                        fencing_token=token,
                        postcondition_verified=bool(step_res.postcondition_met),
                        observed_pose=step_res.pose,
                        mcap_artifact_uri=mcap_uri,
                        mcap_sha256=mcap_sha,
                        audit_hash_tail=rec.audit_hash_tail,
                        recorded_at=now,
                    )
                await self._store.save_mission(mission=rec.to_persisted())
        finally:
            if not keep_lease:
                await self._registry.release_robot_lease(
                    org_id=org_id,
                    robot_id=robot.robot_id,
                    holder_mission_id=rec.mission_id,
                )

        await self._publish(org_id, "mission.updated", rec.to_summary())
        return rec

    async def apply_edge_step_result(
        self, *, org_id: str, step_res: AdapterStepStatusResponse
    ) -> MissionRecord | None:
        """Apply asynchronous Edge Gateway completion/failure report onto RUNNING mission."""
        stored = await self._store.find_mission_by_correlation(
            org_id=org_id, step_correlation_id=step_res.step_correlation_id
        )
        if stored is None:
            return None
        rec = MissionRecord.from_persisted(stored)
        if rec.state in {
            MissionState.SUCCEEDED,
            MissionState.FAILED,
            MissionState.CANCELLED,
            MissionState.REJECTED,
        }:
            return rec

        now = datetime.now(UTC)
        if rec.state == MissionState.CANCEL_REQUESTED:
            target = (
                step_res.state
                if step_res.state in {MissionState.SUCCEEDED, MissionState.FAILED}
                else MissionState.CANCELLED
            )
            rec.state = assert_transition(rec.state, target)
        elif step_res.state == MissionState.SUCCEEDED:
            rec.state = assert_transition(rec.state, MissionState.SUCCEEDED)
        elif step_res.state == MissionState.FAILED:
            rec.state = assert_transition(rec.state, MissionState.FAILED)
        elif step_res.state == MissionState.CANCELLED:
            rec.state = assert_transition(rec.state, MissionState.CANCEL_REQUESTED)
            rec.state = assert_transition(rec.state, MissionState.CANCELLED)
        else:
            rec.state = assert_transition(rec.state, MissionState.OUTCOME_UNKNOWN)
            rec.state = assert_transition(rec.state, MissionState.RECONCILIATION_REQUIRED)
            rec.reconciliation_required = True

        rec.updated_at = now
        if not rec.reconciliation_required:
            mcap_uri, mcap_sha = await self._record_mcap_evidence(
                rec=rec, pose=step_res.pose, now=now
            )
            rec.evidence = EvidenceBundle(
                mission_id=rec.mission_id,
                step_id=rec.spec.steps[0].step_id,
                terminal_state=rec.state,
                failure_reason=step_res.message
                if rec.state != MissionState.SUCCEEDED
                else None,
                fencing_token=rec.fencing_token or 0,
                postcondition_verified=bool(step_res.postcondition_met),
                observed_pose=step_res.pose,
                mcap_artifact_uri=mcap_uri,
                mcap_sha256=mcap_sha,
                audit_hash_tail=rec.audit_hash_tail,
                recorded_at=now,
            )
        await self._store.save_mission(mission=rec.to_persisted())
        await self._store.complete_edge_command(
            org_id=org_id,
            step_correlation_id=step_res.step_correlation_id,
            status=rec.state.value.lower(),
            result_json=step_res.model_dump(mode="json"),
        )
        await self._registry.release_robot_lease(
            org_id=org_id, robot_id=rec.robot_id, holder_mission_id=rec.mission_id
        )
        await self._publish(org_id, "mission.updated", rec.to_summary())
        return rec

    async def handle_robot_estop(
        self,
        *,
        org_id: str,
        robot_id: str,
        reason: str = "Emergency stop asserted by operator",
    ) -> dict[str, Any]:
        """Assert E-Stop and actively cancel any running leased mission on that robot."""
        updated = await self._registry.trigger_estop(org_id=org_id, robot_id=robot_id)
        holder = await self._registry.get_active_lease_holder(
            org_id=org_id, robot_id=robot_id
        )
        cancelled_mission_id: str | None = None
        if holder is not None and self._transport is not None:
            stored = await self._store.get_mission(org_id=org_id, mission_id=holder)
            if stored is not None and stored.state in {
                MissionState.QUEUED,
                MissionState.RUNNING,
            }:
                rec = MissionRecord.from_persisted(stored)
                rec.state = assert_transition(rec.state, MissionState.CANCEL_REQUESTED)
                if rec.step_correlation_id is not None:
                    cxl = await self._transport.cancel_step(
                        robot=updated,
                        correlation_id=rec.step_correlation_id,
                        reason=reason,
                    )
                    if cxl.terminal_state in {
                        MissionState.SUCCEEDED,
                        MissionState.FAILED,
                        MissionState.CANCELLED,
                    }:
                        rec.state = assert_transition(rec.state, cxl.terminal_state)
                    else:
                        rec.state = assert_transition(
                            rec.state, MissionState.OUTCOME_UNKNOWN
                        )
                        rec.state = assert_transition(
                            rec.state, MissionState.RECONCILIATION_REQUIRED
                        )
                        rec.reconciliation_required = True
                else:
                    rec.state = assert_transition(rec.state, MissionState.CANCELLED)
                rec.updated_at = datetime.now(UTC)
                await self._store.save_mission(mission=rec.to_persisted())
                await self._registry.release_robot_lease(
                    org_id=org_id, robot_id=robot_id, holder_mission_id=rec.mission_id
                )
                await self._publish(org_id, "mission.cancelled", rec.to_summary())
                cancelled_mission_id = rec.mission_id
        return {
            "robot": updated.model_dump(mode="json"),
            "cancelled_mission_id": cancelled_mission_id,
        }

    async def retry_mission(self, *, org_id: str, mission_id: str) -> None:
        """Explicitly forbid blind retries when non-idempotent or reconciliation-locked."""
        rec = await self.get_mission(org_id=org_id, mission_id=mission_id)
        idemp = rec.spec.steps[0].idempotent
        if not can_auto_retry(state=rec.state, idempotent=idemp):
            raise IllegalStateTransitionError(
                f"Auto-retry forbidden: state={rec.state.value} idempotent={idemp}"
            )

    async def cancel_mission(
        self,
        *,
        principal: AuthenticatedPrincipal,
        org_id: str,
        mission_id: str,
        reason: str,
        transport: AdapterTransportPort | None = None,
    ) -> MissionRecord:
        require_permission(
            principal, permission=Permission.MISSION_CANCEL, target_org_id=org_id
        )
        rec = await self.get_mission(org_id=org_id, mission_id=mission_id)
        if rec.state in {
            MissionState.SUCCEEDED,
            MissionState.FAILED,
            MissionState.CANCELLED,
        }:
            return rec
        if rec.state in {MissionState.APPROVED, MissionState.PENDING_APPROVAL}:
            rec.state = assert_transition(rec.state, MissionState.CANCELLED)
            rec.updated_at = datetime.now(UTC)
            await self._store.save_mission(mission=rec.to_persisted())
            await self._publish(org_id, "mission.cancelled", rec.to_summary())
            return rec

        try:
            rec.state = assert_transition(rec.state, MissionState.CANCEL_REQUESTED)
        except IllegalMissionTransitionError as exc:
            raise IllegalStateTransitionError(str(exc)) from exc

        eff_transport = transport or self._transport
        if eff_transport is not None and rec.step_correlation_id is not None:
            robot = await self._registry.get_robot(org_id=org_id, robot_id=rec.robot_id)
            cxl = await eff_transport.cancel_step(
                robot=robot, correlation_id=rec.step_correlation_id, reason=reason
            )
            if cxl.terminal_state in {
                MissionState.SUCCEEDED,
                MissionState.FAILED,
                MissionState.CANCELLED,
            }:
                rec.state = assert_transition(rec.state, cxl.terminal_state)
            else:
                rec.state = assert_transition(rec.state, MissionState.OUTCOME_UNKNOWN)
                rec.state = assert_transition(
                    rec.state, MissionState.RECONCILIATION_REQUIRED
                )
                rec.reconciliation_required = True
        else:
            rec.state = assert_transition(rec.state, MissionState.CANCELLED)

        rec.updated_at = datetime.now(UTC)
        await self._store.save_mission(mission=rec.to_persisted())
        await self._registry.release_robot_lease(
            org_id=org_id, robot_id=rec.robot_id, holder_mission_id=rec.mission_id
        )
        await self._publish(org_id, "mission.cancelled", rec.to_summary())
        return rec

    async def reconcile_mission(
        self,
        *,
        principal: AuthenticatedPrincipal,
        org_id: str,
        mission_id: str,
        resolution: Literal["succeeded", "failed", "cancelled"],
        note: str,
        transport: AdapterTransportPort | None = None,
    ) -> MissionRecord:
        require_permission(
            principal, permission=Permission.MISSION_RECONCILE, target_org_id=org_id
        )
        rec = await self.get_mission(org_id=org_id, mission_id=mission_id)
        if rec.state in {MissionState.TIMED_OUT, MissionState.OUTCOME_UNKNOWN}:
            rec.state = assert_transition(rec.state, MissionState.RECONCILIATION_REQUIRED)
        if rec.state != MissionState.RECONCILIATION_REQUIRED:
            raise IllegalStateTransitionError(
                f"Mission {mission_id} does not require reconciliation "
                f"(state={rec.state.value})"
            )

        robot = await self._registry.get_robot(org_id=org_id, robot_id=rec.robot_id)
        eff_transport = transport or self._transport
        observed_pose: list[float] | None = None
        if eff_transport is not None and rec.step_correlation_id is not None:
            try:
                probe = await eff_transport.get_step_status(
                    robot=robot, correlation_id=rec.step_correlation_id
                )
                observed_pose = probe.pose
            except Exception:
                observed_pose = None

        new_token = await self._registry.advance_fencing_token(
            org_id=org_id, robot_id=robot.robot_id
        )
        target_map = {
            "succeeded": MissionState.SUCCEEDED,
            "failed": MissionState.FAILED,
            "cancelled": MissionState.CANCELLED,
        }
        target_state = target_map[resolution]
        rec.state = assert_transition(rec.state, target_state)
        rec.reconciliation_required = False
        now = datetime.now(UTC)
        mcap_uri, mcap_sha = await self._record_mcap_evidence(
            rec=rec, pose=observed_pose, now=now
        )
        rec.evidence = EvidenceBundle(
            mission_id=rec.mission_id,
            step_id=rec.spec.steps[0].step_id,
            terminal_state=rec.state,
            failure_reason=None if target_state == MissionState.SUCCEEDED else note,
            fencing_token=rec.fencing_token or new_token,
            reconciled_after_token=new_token,
            postcondition_verified=(target_state == MissionState.SUCCEEDED),
            observed_pose=observed_pose,
            mcap_artifact_uri=mcap_uri,
            mcap_sha256=mcap_sha,
            audit_hash_tail=rec.audit_hash_tail,
            recorded_at=now,
        )
        rec.updated_at = now
        await self._store.save_mission(mission=rec.to_persisted())
        await self._publish(org_id, "mission.reconciled", rec.to_summary())
        return rec
