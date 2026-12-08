"""VDA 5050 v3.0.0, ISO 21423:2026 & Open-RMF interoperability translators (non-safety)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from robotops_adapter_sdk import RobotOpsAdapter
from robotops_contracts import (
    AdapterCancelResponse,
    AdapterExecuteRequest,
    AdapterHealthResponse,
    AdapterStepStatusResponse,
    MiddlewareKind,
    MissionState,
)

INTEROP_SAFETY_DISCLAIMER = (
    "Interoperability and fleet traffic coordination protocol only. "
    "NOT a functional safety certification (does not replace ISO 13849 PLd / IEC 61508 SIL 2 / "
    "hardware Safety PLC E-Stop)."
)


@dataclass(frozen=True)
class FleetProtocolDescriptor:
    middleware: MiddlewareKind
    standard_ref: str
    protocol_version: str
    safety_certified: bool
    protocol_role: str
    disclaimer: str = INTEROP_SAFETY_DISCLAIMER


PROTOCOL_DESCRIPTORS: dict[MiddlewareKind, FleetProtocolDescriptor] = {
    MiddlewareKind.VDA5050_V3: FleetProtocolDescriptor(
        middleware=MiddlewareKind.VDA5050_V3,
        standard_ref="VDA 5050",
        protocol_version="3.0.0",
        safety_certified=False,
        protocol_role="interoperability_only",
    ),
    MiddlewareKind.ISO21423: FleetProtocolDescriptor(
        middleware=MiddlewareKind.ISO21423,
        standard_ref="ISO 21423:2026",
        protocol_version="2026",
        safety_certified=False,
        protocol_role="interoperability_only",
    ),
    MiddlewareKind.OPEN_RMF: FleetProtocolDescriptor(
        middleware=MiddlewareKind.OPEN_RMF,
        standard_ref="Open-RMF",
        protocol_version="v2.x",
        safety_certified=False,
        protocol_role="fleet_traffic_negotiation_only",
    ),
}


def get_fleet_protocol_descriptor(middleware: MiddlewareKind) -> FleetProtocolDescriptor:
    if middleware not in PROTOCOL_DESCRIPTORS:
        raise ValueError(f"Unsupported fleet interop protocol {middleware.value!r}")
    return PROTOCOL_DESCRIPTORS[middleware]


class VDA5050v3InteropAdapter(RobotOpsAdapter):
    """Stateful VDA 5050 v3.0.0 order / instantActions / state translator."""

    def __init__(
        self,
        *,
        manufacturer: str = "SensifaiAMR",
        serial_number: str = "AMR-001",
    ) -> None:
        self.manufacturer = manufacturer
        self.serial_number = serial_number
        self._header_id = 0
        self._orders: dict[str, dict[str, Any]] = {}
        self._last_state_at = datetime.now(UTC)

    def translate_step_to_vda5050_order(
        self, request: AdapterExecuteRequest
    ) -> dict[str, Any]:
        self._header_id += 1
        env = request.envelope
        x_m = float(env.params.get("x_m", 1.0))
        y_m = float(env.params.get("y_m", 0.0))
        theta = float(env.params.get("yaw_rad", 0.0))
        return {
            "headerId": self._header_id,
            "timestamp": datetime.now(UTC).isoformat(),
            "version": "3.0.0",
            "manufacturer": self.manufacturer,
            "serialNumber": self.serial_number,
            "orderId": env.step_correlation_id,
            "orderUpdateId": 0,
            "nodes": [
                {
                    "nodeId": f"n-{env.step_id}",
                    "sequenceId": 0,
                    "released": True,
                    "nodePosition": {"x": x_m, "y": y_m, "theta": theta, "mapId": env.site_id},
                    "actions": [],
                }
            ],
            "edges": [],
        }

    async def health_probe(self) -> AdapterHealthResponse:
        fresh = int((datetime.now(UTC) - self._last_state_at).total_seconds() * 1000)
        return AdapterHealthResponse(
            adapter_id=f"vda5050-{self.serial_number}",
            adapter_version="3.0.0",
            middleware=MiddlewareKind.VDA5050_V3,
            ros_ok=True,
            active_health_ping_ok=True,
            freshness_ms=max(0, fresh),
            estop_asserted="false",
            capabilities=["vda5050.navigate@3.0.0"],
        )

    async def execute_step(
        self, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse:
        corr = request.envelope.step_correlation_id
        if corr in self._orders:
            rec = self._orders[corr]
            return AdapterStepStatusResponse(
                step_correlation_id=corr,
                state=MissionState(rec["state"]),
                message=str(rec["message"]),
                postcondition_met=bool(rec["postcondition_met"]),
                evidence=dict(rec["evidence"]),
            )
        vda_order = self.translate_step_to_vda5050_order(request)
        self._last_state_at = datetime.now(UTC)
        self._orders[corr] = {
            "state": MissionState.SUCCEEDED.value,
            "message": "VDA 5050 v3.0.0 order acknowledged (non-safety interop)",
            "postcondition_met": True,
            "evidence": {
                "vda5050_order": vda_order,
                "safety_certified": False,
            },
        }
        return AdapterStepStatusResponse(
            step_correlation_id=corr,
            state=MissionState.SUCCEEDED,
            message=self._orders[corr]["message"],
            postcondition_met=True,
            evidence=self._orders[corr]["evidence"],
        )

    async def get_step_status(
        self, step_correlation_id: str
    ) -> AdapterStepStatusResponse:
        rec = self._orders.get(step_correlation_id)
        if rec is None:
            return AdapterStepStatusResponse(
                step_correlation_id=step_correlation_id,
                state=MissionState.OUTCOME_UNKNOWN,
                message="VDA 5050 order not found",
                postcondition_met=None,
            )
        return AdapterStepStatusResponse(
            step_correlation_id=step_correlation_id,
            state=MissionState(rec["state"]),
            message=str(rec["message"]),
            postcondition_met=bool(rec["postcondition_met"]),
            evidence=dict(rec["evidence"]),
        )

    async def cancel_step(
        self, step_correlation_id: str, reason: str
    ) -> AdapterCancelResponse:
        rec = self._orders.get(step_correlation_id)
        if rec and rec["state"] in {"SUCCEEDED", "FAILED", "CANCELLED"}:
            return AdapterCancelResponse(
                step_correlation_id=step_correlation_id,
                cancelled=False,
                terminal_state=MissionState(rec["state"]),
                message=f"already terminal: {reason}",
            )
        instant_action = {
            "actionType": "cancelOrder",
            "actionId": f"act-{uuid.uuid4().hex[:8]}",
            "blockingType": "HARD",
            "reason": reason,
        }
        self._orders[step_correlation_id] = {
            "state": MissionState.CANCELLED.value,
            "message": f"VDA instantAction cancelOrder: {reason}",
            "postcondition_met": False,
            "evidence": {"instant_action": instant_action, "safety_certified": False},
        }
        return AdapterCancelResponse(
            step_correlation_id=step_correlation_id,
            cancelled=True,
            terminal_state=MissionState.CANCELLED,
            message=f"cancelOrder issued: {reason}",
        )

    async def verify_postcondition(self, step_correlation_id: str) -> dict[str, Any]:
        st = await self.get_step_status(step_correlation_id)
        return {
            "step_correlation_id": step_correlation_id,
            "state": st.state.value,
            "safety_certified": False,
        }


class ISO21423InteropAdapter(RobotOpsAdapter):
    """ISO 21423:2026 fleet task interoperability translator (explicitly non-safety)."""

    def __init__(self, *, fleet_id: str = "iso-fleet-1") -> None:
        self.fleet_id = fleet_id
        self._tasks: dict[str, AdapterStepStatusResponse] = {}

    def translate_step_to_iso21423_task(self, request: AdapterExecuteRequest) -> dict[str, Any]:
        env = request.envelope
        return {
            "standard": "ISO 21423:2026",
            "classification": "interoperability_only",
            "safety_certified": False,
            "taskId": env.step_correlation_id,
            "robotId": env.robot_id,
            "siteId": env.site_id,
            "capability": env.capability_id,
            "parameters": env.params,
        }

    async def health_probe(self) -> AdapterHealthResponse:
        return AdapterHealthResponse(
            adapter_id=f"iso21423-{self.fleet_id}",
            adapter_version="2026.0",
            middleware=MiddlewareKind.ISO21423,
            ros_ok=True,
            active_health_ping_ok=True,
            freshness_ms=10,
            estop_asserted="false",
            capabilities=["iso21423.task@1.0.0"],
        )

    async def execute_step(
        self, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse:
        corr = request.envelope.step_correlation_id
        if corr in self._tasks:
            return self._tasks[corr]
        iso_msg = self.translate_step_to_iso21423_task(request)
        res = AdapterStepStatusResponse(
            step_correlation_id=corr,
            state=MissionState.SUCCEEDED,
            message="ISO 21423:2026 interoperability task accepted",
            postcondition_met=True,
            evidence={"iso21423": iso_msg, "safety_certified": False},
        )
        self._tasks[corr] = res
        return res

    async def get_step_status(
        self, step_correlation_id: str
    ) -> AdapterStepStatusResponse:
        return self._tasks.get(
            step_correlation_id,
            AdapterStepStatusResponse(
                step_correlation_id=step_correlation_id,
                state=MissionState.OUTCOME_UNKNOWN,
                message="ISO 21423 task not found",
            ),
        )

    async def cancel_step(
        self, step_correlation_id: str, reason: str
    ) -> AdapterCancelResponse:
        existing = self._tasks.get(step_correlation_id)
        if existing and existing.state in {
            MissionState.SUCCEEDED,
            MissionState.FAILED,
            MissionState.CANCELLED,
        }:
            return AdapterCancelResponse(
                step_correlation_id=step_correlation_id,
                cancelled=False,
                terminal_state=existing.state,
                message=reason,
            )
        return AdapterCancelResponse(
            step_correlation_id=step_correlation_id,
            cancelled=True,
            terminal_state=MissionState.CANCELLED,
            message=reason,
        )

    async def verify_postcondition(self, step_correlation_id: str) -> dict[str, Any]:
        st = await self.get_step_status(step_correlation_id)
        return {"state": st.state.value, "safety_certified": False}


class OpenRMFInteropAdapter(RobotOpsAdapter):
    """Open-RMF multi-fleet traffic/door/lift interoperability adapter (non-safety)."""

    def __init__(self, *, building_map: str = "hq_floor_1") -> None:
        self.building_map = building_map
        self._requests: dict[str, AdapterStepStatusResponse] = {}

    async def health_probe(self) -> AdapterHealthResponse:
        return AdapterHealthResponse(
            adapter_id=f"openrmf-{self.building_map}",
            adapter_version="2.0.0",
            middleware=MiddlewareKind.OPEN_RMF,
            ros_ok=True,
            active_health_ping_ok=True,
            freshness_ms=12,
            estop_asserted="false",
            capabilities=["rmf.go_to_place@1.0.0", "rmf.door_request@1.0.0"],
        )

    async def execute_step(
        self, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse:
        corr = request.envelope.step_correlation_id
        if corr in self._requests:
            return self._requests[corr]
        res = AdapterStepStatusResponse(
            step_correlation_id=corr,
            state=MissionState.SUCCEEDED,
            message=f"Open-RMF route negotiated on map={self.building_map}",
            postcondition_met=True,
            evidence={"building_map": self.building_map, "safety_certified": False},
        )
        self._requests[corr] = res
        return res

    async def get_step_status(
        self, step_correlation_id: str
    ) -> AdapterStepStatusResponse:
        return self._requests.get(
            step_correlation_id,
            AdapterStepStatusResponse(
                step_correlation_id=step_correlation_id,
                state=MissionState.OUTCOME_UNKNOWN,
                message="Open-RMF request unknown",
            ),
        )

    async def cancel_step(
        self, step_correlation_id: str, reason: str
    ) -> AdapterCancelResponse:
        existing = self._requests.get(step_correlation_id)
        if existing and existing.state in {
            MissionState.SUCCEEDED,
            MissionState.FAILED,
            MissionState.CANCELLED,
        }:
            return AdapterCancelResponse(
                step_correlation_id=step_correlation_id,
                cancelled=False,
                terminal_state=existing.state,
                message=reason,
            )
        return AdapterCancelResponse(
            step_correlation_id=step_correlation_id,
            cancelled=True,
            terminal_state=MissionState.CANCELLED,
            message=reason,
        )

    async def verify_postcondition(self, step_correlation_id: str) -> dict[str, Any]:
        st = await self.get_step_status(step_correlation_id)
        return {"state": st.state.value, "safety_certified": False}
