"""PostgreSQL 17 RLS-backed operational stores for robots, missions, edge, telemetry & sim."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from robotops.domain.errors import ConflictError, NotFoundError
from robotops.infrastructure.db import raise_if_cross_tenant_db_error, tenant_transaction
from robotops.infrastructure.models_orm import (
    ApprovalORM,
    BillingEntitlementORM,
    EdgeCommandQueueORM,
    EdgeGatewayORM,
    EdgeReceivedEventORM,
    MissionORM,
    OfflineLicenseORM,
    RobotORM,
    SimRunORM,
    TelemetryArtifactORM,
)
from robotops.ports.interfaces import PersistedMission
from robotops_contracts import (
    AdapterHealthResponse,
    ApprovalRequest,
    CanonicalRobot,
    EvidenceBundle,
    MissionSpec,
    MissionState,
    RiskClass,
)
from robotops_contracts.mission import canonical_json_bytes


def _wrap_pg_error(exc: SQLAlchemyError) -> None:
    raise_if_cross_tenant_db_error(exc)
    if isinstance(exc, IntegrityError):
        raise ConflictError(f"Database uniqueness or integrity conflict: {exc.orig}") from exc


def _row_to_mission(
    m_row: MissionORM, apr_row: ApprovalORM | None
) -> PersistedMission:
    spec = MissionSpec.model_validate(m_row.spec_json)
    evidence = (
        EvidenceBundle.model_validate(m_row.evidence_json)
        if m_row.evidence_json is not None
        else None
    )
    approval: ApprovalRequest | None = None
    if apr_row is not None:
        approval = ApprovalRequest(
            approval_id=apr_row.approval_id,
            org_id=apr_row.org_id,
            mission_id=apr_row.mission_id,
            robot_id=apr_row.robot_id,
            requester_id=apr_row.created_by,
            nonce=apr_row.nonce,
            expires_at=apr_row.expires_at,
            payload_sha256=apr_row.digest_sha256,
            require_four_eyes=False,
            status=apr_row.decision,  # type: ignore[arg-type]
            approver_id=apr_row.approved_by,
            decided_at=apr_row.consumed_at,
        )
    spec_hash = hashlib.sha256(
        canonical_json_bytes(spec.model_dump(mode="json"))
    ).hexdigest()
    return PersistedMission(
        spec=spec,
        spec_hash=spec_hash,
        risk_class=RiskClass(m_row.risk_class),
        created_by=m_row.created_by,
        state=MissionState(m_row.state),
        approval=approval,
        fencing_token=m_row.fencing_token,
        step_correlation_id=m_row.step_correlation_id,
        evidence=evidence,
        audit_hash_tail=m_row.audit_hash_tail or ("0" * 64),
        reconciliation_required=m_row.reconciliation_required,
        updated_at=m_row.updated_at,
    )


class PgRobotRegistryStore:
    """PostgreSQL 17 FORCE RLS robot catalog, fencing lease & gateway registry store."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sf = session_factory

    async def upsert_robot(
        self, *, robot: CanonicalRobot, adapter_url: str | None = None
    ) -> CanonicalRobot:
        name = f"{robot.vendor_metadata.oem} {robot.vendor_metadata.model}".strip()
        payload = robot.model_dump(mode="json")
        now = datetime.now(UTC)
        try:
            async with tenant_transaction(self._sf, org_id=robot.org_id) as session:
                existing = (
                    await session.execute(
                        select(RobotORM).where(RobotORM.robot_id == robot.robot_id)
                    )
                ).scalar_one_or_none()
                if existing is None:
                    session.add(
                        RobotORM(
                            robot_id=robot.robot_id,
                            org_id=robot.org_id,
                            workspace_id=robot.workspace_id,
                            site_id=robot.site_id,
                            gateway_id=robot.gateway_id,
                            name=name[:120],
                            middleware=robot.middleware.value,
                            connection_state=robot.connection_state.value,
                            fencing_token=0,
                            active_lease_owner=None,
                            freshness_ms=robot.telemetry_freshness_ms,
                            canonical_json=payload,
                            adapter_url=adapter_url.rstrip("/") if adapter_url else None,
                            last_health_json=None,
                            updated_at=now,
                        )
                    )
                else:
                    existing.workspace_id = robot.workspace_id
                    existing.site_id = robot.site_id
                    existing.gateway_id = robot.gateway_id
                    existing.name = name[:120]
                    existing.middleware = robot.middleware.value
                    existing.connection_state = robot.connection_state.value
                    existing.freshness_ms = robot.telemetry_freshness_ms
                    existing.canonical_json = payload
                    if adapter_url is not None:
                        existing.adapter_url = adapter_url.rstrip("/")
                    existing.updated_at = now
                await session.flush()
                return robot
        except SQLAlchemyError as exc:
            _wrap_pg_error(exc)
            raise

    async def get_robot(self, *, org_id: str, robot_id: str) -> CanonicalRobot | None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(RobotORM).where(RobotORM.robot_id == robot_id)
                )
            ).scalar_one_or_none()
            return CanonicalRobot.model_validate(row.canonical_json) if row else None

    async def list_robots(
        self, *, org_id: str, workspace_id: str | None = None, site_id: str | None = None
    ) -> list[CanonicalRobot]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            stmt = select(RobotORM)
            if workspace_id is not None:
                stmt = stmt.where(RobotORM.workspace_id == workspace_id)
            if site_id is not None:
                stmt = stmt.where(RobotORM.site_id == site_id)
            stmt = stmt.order_by(RobotORM.robot_id.asc())
            rows = (await session.execute(stmt)).scalars()
            return [CanonicalRobot.model_validate(r.canonical_json) for r in rows]

    async def get_adapter_url(self, *, org_id: str, robot_id: str) -> str | None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(RobotORM.adapter_url).where(RobotORM.robot_id == robot_id)
                )
            ).scalar_one_or_none()
            return str(row) if row else None

    async def set_adapter_url(
        self, *, org_id: str, robot_id: str, adapter_url: str
    ) -> None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(RobotORM).where(RobotORM.robot_id == robot_id)
                )
            ).scalar_one_or_none()
            if row is None:
                raise NotFoundError(f"Robot {robot_id!r} not found")
            row.adapter_url = adapter_url.rstrip("/")
            row.updated_at = datetime.now(UTC)

    async def save_health(
        self,
        *,
        org_id: str,
        robot_id: str,
        health: AdapterHealthResponse,
        updated_robot: CanonicalRobot,
    ) -> CanonicalRobot:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(RobotORM).where(RobotORM.robot_id == robot_id)
                )
            ).scalar_one_or_none()
            if row is None:
                raise NotFoundError(f"Robot {robot_id!r} not found")
            row.last_health_json = health.model_dump(mode="json")
            row.connection_state = updated_robot.connection_state.value
            row.freshness_ms = updated_robot.telemetry_freshness_ms
            row.canonical_json = updated_robot.model_dump(mode="json")
            row.updated_at = datetime.now(UTC)
            await session.flush()
            return updated_robot

    async def get_health(
        self, *, org_id: str, robot_id: str
    ) -> AdapterHealthResponse | None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            raw = (
                await session.execute(
                    select(RobotORM.last_health_json).where(RobotORM.robot_id == robot_id)
                )
            ).scalar_one_or_none()
            return AdapterHealthResponse.model_validate(raw) if raw else None

    async def acquire_lease(
        self, *, org_id: str, robot_id: str, holder_mission_id: str
    ) -> int:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(RobotORM)
                    .where(RobotORM.robot_id == robot_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None:
                raise NotFoundError(f"Robot {robot_id!r} not found")
            if (
                row.active_lease_owner is not None
                and row.active_lease_owner != holder_mission_id
            ):
                raise ConflictError(
                    f"Robot {robot_id} busy with active mission {row.active_lease_owner!r}"
                )
            row.fencing_token = int(row.fencing_token) + 1
            row.active_lease_owner = holder_mission_id
            row.updated_at = datetime.now(UTC)
            await session.flush()
            return int(row.fencing_token)

    async def advance_fencing_token(self, *, org_id: str, robot_id: str) -> int:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(RobotORM)
                    .where(RobotORM.robot_id == robot_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None:
                raise NotFoundError(f"Robot {robot_id!r} not found")
            row.fencing_token = int(row.fencing_token) + 1
            row.active_lease_owner = None
            row.updated_at = datetime.now(UTC)
            await session.flush()
            return int(row.fencing_token)

    async def release_lease(
        self, *, org_id: str, robot_id: str, holder_mission_id: str
    ) -> None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(RobotORM)
                    .where(RobotORM.robot_id == robot_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None:
                raise NotFoundError(f"Robot {robot_id!r} not found")
            if row.active_lease_owner == holder_mission_id:
                row.active_lease_owner = None
                row.updated_at = datetime.now(UTC)

    async def get_fencing_token(self, *, org_id: str, robot_id: str) -> int:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            val = (
                await session.execute(
                    select(RobotORM.fencing_token).where(RobotORM.robot_id == robot_id)
                )
            ).scalar_one_or_none()
            return int(val or 0)

    async def get_active_lease_holder(
        self, *, org_id: str, robot_id: str
    ) -> str | None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            val = (
                await session.execute(
                    select(RobotORM.active_lease_owner).where(RobotORM.robot_id == robot_id)
                )
            ).scalar_one_or_none()
            return str(val) if val else None

    async def record_gateway_sync(
        self,
        *,
        org_id: str,
        site_id: str,
        gateway_id: str,
        spiffe_uri: str,
        events_count: int,
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        try:
            async with tenant_transaction(self._sf, org_id=org_id) as session:
                row = (
                    await session.execute(
                        select(EdgeGatewayORM).where(
                            EdgeGatewayORM.gateway_id == gateway_id
                        )
                    )
                ).scalar_one_or_none()
                if row is None:
                    row = EdgeGatewayORM(
                        gateway_id=gateway_id,
                        org_id=org_id,
                        site_id=site_id,
                        spiffe_uri=spiffe_uri,
                        status="online",
                        last_heartbeat_at=now,
                        pending_outbox_count=events_count,
                        created_at=now,
                    )
                    session.add(row)
                else:
                    row.site_id = site_id
                    row.spiffe_uri = spiffe_uri
                    row.status = "online"
                    row.last_heartbeat_at = now
                    row.pending_outbox_count = events_count
                await session.flush()
                return {
                    "gateway_id": row.gateway_id,
                    "org_id": row.org_id,
                    "site_id": row.site_id,
                    "spiffe_uri": row.spiffe_uri,
                    "status": row.status,
                    "last_sync_at": now.isoformat(),
                    "last_events_count": events_count,
                }
        except SQLAlchemyError as exc:
            _wrap_pg_error(exc)
            raise

    async def list_gateways(self, *, org_id: str) -> list[dict[str, Any]]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            rows = (
                await session.execute(
                    select(EdgeGatewayORM).order_by(EdgeGatewayORM.gateway_id.asc())
                )
            ).scalars()
            return [
                {
                    "gateway_id": r.gateway_id,
                    "org_id": r.org_id,
                    "site_id": r.site_id,
                    "spiffe_uri": r.spiffe_uri,
                    "status": r.status,
                    "last_sync_at": (
                        r.last_heartbeat_at.isoformat() if r.last_heartbeat_at else None
                    ),
                    "last_events_count": r.pending_outbox_count,
                }
                for r in rows
            ]


class PgMissionOpsStore:
    """PostgreSQL 17 FORCE RLS store for missions, approvals, edge queues & telemetry."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sf = session_factory

    async def _load_approval(
        self, session: AsyncSession, mission_id: str
    ) -> ApprovalORM | None:
        return (
            await session.execute(
                select(ApprovalORM)
                .where(ApprovalORM.mission_id == mission_id)
                .order_by(ApprovalORM.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    async def create_mission(
        self, *, mission: PersistedMission
    ) -> tuple[PersistedMission, bool]:
        now = datetime.now(UTC)
        org_id = mission.spec.org_id
        try:
            async with tenant_transaction(self._sf, org_id=org_id) as session:
                by_idem = (
                    await session.execute(
                        select(MissionORM).where(
                            MissionORM.idempotency_key == mission.spec.idempotency_key
                        )
                    )
                ).scalar_one_or_none()
                if by_idem is not None:
                    apr = await self._load_approval(session, by_idem.mission_id)
                    existing = _row_to_mission(by_idem, apr)
                    if existing.spec_hash != mission.spec_hash:
                        raise ConflictError(
                            "idempotency_key reused with conflicting MissionSpec payload"
                        )
                    return existing, False

                by_id = (
                    await session.execute(
                        select(MissionORM).where(
                            MissionORM.mission_id == mission.spec.mission_id
                        )
                    )
                ).scalar_one_or_none()
                if by_id is not None:
                    raise ConflictError(
                        f"Duplicate mission_id {mission.spec.mission_id!r}"
                    )

                session.add(
                    MissionORM(
                        mission_id=mission.spec.mission_id,
                        org_id=org_id,
                        workspace_id=mission.spec.workspace_id,
                        site_id=mission.spec.site_id,
                        robot_id=mission.spec.robot_id,
                        idempotency_key=mission.spec.idempotency_key,
                        state=mission.state.value,
                        risk_class=mission.risk_class.value,
                        created_by=mission.created_by,
                        fencing_token=mission.fencing_token,
                        step_correlation_id=mission.step_correlation_id,
                        audit_hash_tail=mission.audit_hash_tail,
                        reconciliation_required=mission.reconciliation_required,
                        spec_json=mission.spec.model_dump(mode="json"),
                        evidence_json=(
                            mission.evidence.model_dump(mode="json")
                            if mission.evidence
                            else None
                        ),
                        approval_digest_sha256=(
                            mission.approval.payload_sha256 if mission.approval else None
                        ),
                        created_at=now,
                        updated_at=mission.updated_at,
                    )
                )
                await session.flush()
                if mission.approval is not None:
                    apr_req = mission.approval
                    session.add(
                        ApprovalORM(
                            approval_id=apr_req.approval_id,
                            org_id=org_id,
                            mission_id=mission.spec.mission_id,
                            robot_id=mission.spec.robot_id,
                            nonce=apr_req.nonce,
                            digest_sha256=apr_req.payload_sha256,
                            created_by=apr_req.requester_id,
                            approved_by=apr_req.approver_id,
                            decision=apr_req.status,
                            expires_at=apr_req.expires_at,
                            consumed_at=None,
                            created_at=now,
                        )
                    )
                await session.flush()
                return mission, True
        except SQLAlchemyError as exc:
            _wrap_pg_error(exc)
            raise

    async def get_mission(
        self, *, org_id: str, mission_id: str
    ) -> PersistedMission | None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            m_row = (
                await session.execute(
                    select(MissionORM).where(MissionORM.mission_id == mission_id)
                )
            ).scalar_one_or_none()
            if m_row is None:
                return None
            apr = await self._load_approval(session, mission_id)
            return _row_to_mission(m_row, apr)

    async def find_mission_by_correlation(
        self, *, org_id: str, step_correlation_id: str
    ) -> PersistedMission | None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            m_row = (
                await session.execute(
                    select(MissionORM).where(
                        MissionORM.step_correlation_id == step_correlation_id
                    )
                )
            ).scalar_one_or_none()
            if m_row is None:
                return None
            apr = await self._load_approval(session, m_row.mission_id)
            return _row_to_mission(m_row, apr)

    async def list_missions(
        self,
        *,
        org_id: str,
        workspace_id: str | None = None,
        site_id: str | None = None,
    ) -> list[PersistedMission]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            stmt = select(MissionORM)
            if workspace_id is not None:
                stmt = stmt.where(MissionORM.workspace_id == workspace_id)
            if site_id is not None:
                stmt = stmt.where(MissionORM.site_id == site_id)
            stmt = stmt.order_by(MissionORM.created_at.desc())
            rows = (await session.execute(stmt)).scalars().all()
            out: list[PersistedMission] = []
            for r in rows:
                apr = await self._load_approval(session, r.mission_id)
                out.append(_row_to_mission(r, apr))
            return out

    async def save_mission(self, *, mission: PersistedMission) -> PersistedMission:
        org_id = mission.spec.org_id
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            m_row = (
                await session.execute(
                    select(MissionORM)
                    .where(MissionORM.mission_id == mission.spec.mission_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if m_row is None:
                raise NotFoundError(f"Mission {mission.spec.mission_id!r} not found")
            m_row.state = mission.state.value
            m_row.fencing_token = mission.fencing_token
            m_row.step_correlation_id = mission.step_correlation_id
            m_row.audit_hash_tail = mission.audit_hash_tail
            m_row.reconciliation_required = mission.reconciliation_required
            m_row.evidence_json = (
                mission.evidence.model_dump(mode="json") if mission.evidence else None
            )
            m_row.updated_at = mission.updated_at
            if mission.approval is not None:
                apr_row = (
                    await session.execute(
                        select(ApprovalORM)
                        .where(ApprovalORM.approval_id == mission.approval.approval_id)
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if apr_row is not None:
                    apr_row.decision = mission.approval.status
                    apr_row.approved_by = mission.approval.approver_id
                    if mission.approval.status == "consumed" and apr_row.consumed_at is None:
                        apr_row.consumed_at = datetime.now(UTC)
            await session.flush()
            return mission

    async def is_nonce_consumed(self, *, org_id: str, nonce: str) -> bool:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(ApprovalORM).where(ApprovalORM.nonce == nonce)
                )
            ).scalar_one_or_none()
            return row is not None and (
                row.consumed_at is not None or row.decision == "consumed"
            )

    async def consume_approval_nonce(
        self, *, org_id: str, approval_id: str, nonce: str
    ) -> None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(ApprovalORM)
                    .where(
                        ApprovalORM.approval_id == approval_id,
                        ApprovalORM.nonce == nonce,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None or row.consumed_at is not None or row.decision != "approved":
                raise ConflictError("Approval nonce already decided or consumed")
            row.decision = "consumed"
            row.consumed_at = datetime.now(UTC)
            await session.flush()

    async def enqueue_edge_command(
        self,
        *,
        org_id: str,
        gateway_id: str,
        robot_id: str,
        mission_id: str,
        step_correlation_id: str,
        fencing_token: int,
        command_kind: str,
        envelope: dict[str, Any],
    ) -> str:
        cmd_id = f"ecmd-{uuid.uuid4().hex[:12]}"
        now = datetime.now(UTC)
        try:
            async with tenant_transaction(self._sf, org_id=org_id) as session:
                session.add(
                    EdgeCommandQueueORM(
                        command_id=cmd_id,
                        org_id=org_id,
                        gateway_id=gateway_id,
                        robot_id=robot_id,
                        mission_id=mission_id,
                        step_correlation_id=step_correlation_id,
                        fencing_token=fencing_token,
                        command_kind=command_kind,
                        envelope_json=envelope,
                        status="queued",
                        result_json=None,
                        created_at=now,
                        updated_at=now,
                    )
                )
                await session.flush()
            return cmd_id
        except SQLAlchemyError as exc:
            _wrap_pg_error(exc)
            raise

    async def claim_pending_edge_commands(
        self, *, org_id: str, gateway_id: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        now = datetime.now(UTC)
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            rows = (
                await session.execute(
                    select(EdgeCommandQueueORM)
                    .where(
                        EdgeCommandQueueORM.gateway_id == gateway_id,
                        EdgeCommandQueueORM.status == "queued",
                    )
                    .order_by(EdgeCommandQueueORM.created_at.asc())
                    .limit(limit)
                    .with_for_update(skip_locked=True)
                )
            ).scalars().all()
            claimed: list[dict[str, Any]] = []
            for row in rows:
                row.status = "dispatched"
                row.updated_at = now
                claimed.append(
                    {
                        "command_id": row.command_id,
                        "command_kind": row.command_kind,
                        "robot_id": row.robot_id,
                        "mission_id": row.mission_id,
                        "step_correlation_id": row.step_correlation_id,
                        "envelope": row.envelope_json,
                    }
                )
            await session.flush()
            return claimed

    async def complete_edge_command(
        self,
        *,
        org_id: str,
        step_correlation_id: str,
        status: str,
        result_json: dict[str, Any],
    ) -> None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(EdgeCommandQueueORM).where(
                        EdgeCommandQueueORM.step_correlation_id == step_correlation_id
                    )
                )
            ).scalar_one_or_none()
            if row is not None:
                row.status = status
                row.result_json = result_json
                row.updated_at = datetime.now(UTC)

    async def record_edge_event_if_new(
        self,
        *,
        org_id: str,
        gateway_id: str,
        robot_id: str,
        kind: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> bool:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            stmt = (
                pg_insert(EdgeReceivedEventORM)
                .values(
                    org_id=org_id,
                    idempotency_key=idempotency_key,
                    gateway_id=gateway_id,
                    robot_id=robot_id,
                    kind=kind,
                    payload_json=payload,
                    received_at=datetime.now(UTC),
                )
                .on_conflict_do_nothing(
                    index_elements=["org_id", "idempotency_key"]
                )
                .returning(EdgeReceivedEventORM.idempotency_key)
            )
            res = await session.execute(stmt)
            return res.scalar_one_or_none() is not None

    async def record_telemetry_artifact(
        self, *, org_id: str, artifact: dict[str, Any]
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        art_id = str(artifact.get("artifact_id") or f"tel-{uuid.uuid4().hex[:12]}")
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            session.add(
                TelemetryArtifactORM(
                    artifact_id=art_id,
                    org_id=org_id,
                    workspace_id=str(artifact["workspace_id"]),
                    site_id=str(artifact["site_id"]),
                    robot_id=str(artifact["robot_id"]),
                    mission_id=artifact.get("mission_id"),
                    object_key=str(artifact["object_key"]),
                    storage_uri=str(artifact["storage_uri"]),
                    sha256=str(artifact["sha256"]),
                    size_bytes=int(artifact["size_bytes"]),
                    message_count=int(artifact["message_count"]),
                    topic=str(artifact["topic"]),
                    created_at=now,
                )
            )
            await session.flush()
            return {
                **artifact,
                "artifact_id": art_id,
                "org_id": org_id,
                "created_at": now.isoformat(),
            }

    async def list_telemetry_artifacts(
        self, *, org_id: str, robot_id: str | None = None, mission_id: str | None = None
    ) -> list[dict[str, Any]]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            stmt = select(TelemetryArtifactORM)
            if robot_id is not None:
                stmt = stmt.where(TelemetryArtifactORM.robot_id == robot_id)
            if mission_id is not None:
                stmt = stmt.where(TelemetryArtifactORM.mission_id == mission_id)
            stmt = stmt.order_by(TelemetryArtifactORM.created_at.desc())
            rows = (await session.execute(stmt)).scalars()
            return [
                {
                    "artifact_id": r.artifact_id,
                    "org_id": r.org_id,
                    "workspace_id": r.workspace_id,
                    "site_id": r.site_id,
                    "robot_id": r.robot_id,
                    "mission_id": r.mission_id,
                    "object_key": r.object_key,
                    "storage_uri": r.storage_uri,
                    "sha256": r.sha256,
                    "size_bytes": r.size_bytes,
                    "message_count": r.message_count,
                    "topic": r.topic,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]

    async def record_sim_run(
        self, *, org_id: str, run: dict[str, Any]
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        run_id = str(run.get("run_id") or f"sim-{uuid.uuid4().hex[:10]}")
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            session.add(
                SimRunORM(
                    run_id=run_id,
                    org_id=org_id,
                    robot_id=str(run["robot_id"]),
                    scenario_id=str(run["scenario_id"]),
                    passed=bool(run["passed"]),
                    steps_executed=int(run["steps_executed"]),
                    sim_time_s=float(run["sim_time_s"]),
                    final_pose=list(run["final_pose"]),
                    mcap_artifact_uri=run.get("mcap_artifact_uri"),
                    mcap_sha256=run.get("mcap_sha256"),
                    created_at=now,
                )
            )
            await session.flush()
            return {**run, "run_id": run_id, "org_id": org_id, "created_at": now.isoformat()}

    async def list_sim_runs(self, *, org_id: str) -> list[dict[str, Any]]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            rows = (
                await session.execute(
                    select(SimRunORM).order_by(SimRunORM.created_at.desc())
                )
            ).scalars()
            return [
                {
                    "run_id": r.run_id,
                    "org_id": r.org_id,
                    "robot_id": r.robot_id,
                    "scenario_id": r.scenario_id,
                    "passed": r.passed,
                    "steps_executed": r.steps_executed,
                    "sim_time_s": r.sim_time_s,
                    "final_pose": list(r.final_pose),
                    "mcap_artifact_uri": r.mcap_artifact_uri,
                    "mcap_sha256": r.mcap_sha256,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]


class PgEnterpriseOpsStore:
    """PostgreSQL 17 FORCE RLS Enterprise billing entitlement & offline license store."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sf = session_factory

    async def set_billing_state(
        self, *, org_id: str, state: Literal["active", "grace", "readonly_non_safety"]
    ) -> None:
        now = datetime.now(UTC)
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(BillingEntitlementORM).where(
                        BillingEntitlementORM.org_id == org_id
                    )
                )
            ).scalar_one_or_none()
            if row is None:
                session.add(
                    BillingEntitlementORM(
                        org_id=org_id,
                        plan_code="enterprise",
                        status=state,
                        grace_until=None,
                        updated_at=now,
                    )
                )
            else:
                row.status = state
                row.updated_at = now

    async def get_billing_state(
        self, *, org_id: str
    ) -> Literal["active", "grace", "readonly_non_safety"]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(BillingEntitlementORM.status).where(
                        BillingEntitlementORM.org_id == org_id
                    )
                )
            ).scalar_one_or_none()
            if row in {"active", "grace", "readonly_non_safety"}:
                return row  # type: ignore[return-value]
            return "active"

    async def save_offline_license(
        self,
        *,
        org_id: str,
        license_id: str,
        installation_id: str,
        expires_at: datetime,
        features: list[str],
        raw_jws: str,
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            existing = (
                await session.execute(
                    select(OfflineLicenseORM).where(
                        OfflineLicenseORM.license_id == license_id
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    OfflineLicenseORM(
                        license_id=license_id,
                        org_id=org_id,
                        installation_id=installation_id,
                        expires_at=expires_at,
                        features_json={"features": features},
                        raw_jws=raw_jws,
                        installed_at=now,
                    )
                )
            else:
                existing.installation_id = installation_id
                existing.expires_at = expires_at
                existing.features_json = {"features": features}
                existing.raw_jws = raw_jws
                existing.installed_at = now
        return {
            "license_id": license_id,
            "org_id": org_id,
            "installation_id": installation_id,
            "expires_at": expires_at.isoformat(),
            "features": features,
            "raw_jws": raw_jws,
            "installed_at": now.isoformat(),
        }

    async def get_offline_license(self, *, org_id: str) -> dict[str, Any] | None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(OfflineLicenseORM)
                    .order_by(OfflineLicenseORM.installed_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            return {
                "license_id": row.license_id,
                "org_id": row.org_id,
                "installation_id": row.installation_id,
                "expires_at": row.expires_at.isoformat(),
                "features": list((row.features_json or {}).get("features", [])),
                "raw_jws": row.raw_jws,
                "installed_at": row.installed_at.isoformat(),
            }
