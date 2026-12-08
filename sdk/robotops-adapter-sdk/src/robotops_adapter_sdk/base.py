"""Base RobotOpsAdapter ABC, safety envelope guard, and trust_env=False HTTP RPC client."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import httpx

from robotops_contracts import (
    AdapterCancelResponse,
    AdapterExecuteRequest,
    AdapterHealthResponse,
    AdapterStepStatusResponse,
    CapabilityStatus,
    MissionState,
    OperationalEnvelope,
    compute_truthful_capability_status,
    validate_finite_float,
)


class EnvelopeSafetyError(ValueError):
    """Raised before dispatch if motion/zone bounds or active health freshness fail."""


class EnvelopeSafetyGuard:
    """Deterministic physical envelope & mandatory pre-dispatch safety envelope guard."""

    @staticmethod
    def validate_dispatch(
        *,
        request: AdapterExecuteRequest,
        envelope: OperationalEnvelope,
        health: AdapterHealthResponse,
    ) -> None:
        status = compute_truthful_capability_status(
            topic_or_endpoint_present=health.ros_ok,
            active_health_ping_ok=health.active_health_ping_ok,
            freshness_ms=health.freshness_ms,
            max_stale_ms=request.envelope.max_stale_ms,
        )
        if status == CapabilityStatus.UNAVAILABLE or not health.active_health_ping_ok:
            raise EnvelopeSafetyError(
                "Active adapter health probe failed or telemetry stale; refusing dispatch"
            )
        if health.estop_asserted != "false":
            raise EnvelopeSafetyError(
                f"Emergency stop state {health.estop_asserted!r} blocks motion dispatch"
            )

        params = request.envelope.params
        if "linear_mps" in params:
            val = validate_finite_float(float(params["linear_mps"]), field_name="linear_mps")
            if abs(val) > envelope.max_linear_mps:
                raise EnvelopeSafetyError(
                    f"linear_mps={val} exceeds max_linear_mps={envelope.max_linear_mps}"
                )
        if "angular_rps" in params:
            val = validate_finite_float(float(params["angular_rps"]), field_name="angular_rps")
            if abs(val) > envelope.max_angular_rps:
                raise EnvelopeSafetyError(
                    f"angular_rps={val} exceeds max_angular_rps={envelope.max_angular_rps}"
                )
        for coord in ("x_m", "y_m", "z_m", "yaw_rad", "duration_s"):
            if coord in params:
                validate_finite_float(float(params[coord]), field_name=coord)

        if "zone_id" in params and envelope.allowed_zones:
            zone = str(params["zone_id"])
            if zone not in envelope.allowed_zones:
                raise EnvelopeSafetyError(f"Zone {zone!r} outside allowed operational zones")

        effective_mux = request.envelope.mux_cmd_topic or envelope.mux_cmd_topic
        if effective_mux and params.get("cmd_topic") == "/cmd_vel":
            raise EnvelopeSafetyError(
                f"Direct /cmd_vel bypass forbidden when mux_cmd_topic={effective_mux!r}"
            )


class RobotOpsAdapter(ABC):
    """Abstract adapter interface implemented by ROS 2, ROS 1, Fleet, and Sim workers."""

    @abstractmethod
    async def health_probe(self) -> AdapterHealthResponse: ...

    @abstractmethod
    async def execute_step(
        self, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse: ...

    @abstractmethod
    async def get_step_status(
        self, step_correlation_id: str
    ) -> AdapterStepStatusResponse: ...

    @abstractmethod
    async def cancel_step(
        self, step_correlation_id: str, reason: str
    ) -> AdapterCancelResponse: ...

    @abstractmethod
    async def verify_postcondition(self, step_correlation_id: str) -> dict[str, Any]: ...


class HttpAdapterClient(RobotOpsAdapter):
    """Local HTTP/JSON adapter client with trust_env=False (proxy env ignored)."""

    def __init__(
        self,
        *,
        base_url: str,
        robot_id: str,
        health_timeout_s: float = 2.0,
        exec_timeout_s: float = 10.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._robot_id = robot_id
        self._health_timeout_s = health_timeout_s
        self._exec_timeout_s = exec_timeout_s

    async def health_probe(self) -> AdapterHealthResponse:
        async with httpx.AsyncClient(
            trust_env=False, timeout=self._health_timeout_s
        ) as client:
            resp = await client.get(f"{self._base_url}/v1/health")
            resp.raise_for_status()
            return AdapterHealthResponse.model_validate(resp.json())

    async def execute_step(
        self, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse:
        try:
            async with httpx.AsyncClient(
                trust_env=False, timeout=self._exec_timeout_s
            ) as client:
                resp = await client.post(
                    f"{self._base_url}/v1/steps/execute",
                    json=request.model_dump(mode="json"),
                )
                resp.raise_for_status()
                return AdapterStepStatusResponse.model_validate(resp.json())
        except httpx.TimeoutException as exc:
            # Physical network drop after dispatch MUST yield OUTCOME_UNKNOWN, never FAILED!
            return AdapterStepStatusResponse(
                step_correlation_id=request.envelope.step_correlation_id,
                state=MissionState.OUTCOME_UNKNOWN,
                message=f"Adapter transport ambiguity ({exc}); reconciliation required",
                postcondition_met=None,
                evidence={"transport_error": str(exc)},
            )

    async def get_step_status(
        self, step_correlation_id: str
    ) -> AdapterStepStatusResponse:
        async with httpx.AsyncClient(
            trust_env=False, timeout=self._health_timeout_s
        ) as client:
            resp = await client.get(f"{self._base_url}/v1/steps/{step_correlation_id}")
            resp.raise_for_status()
            return AdapterStepStatusResponse.model_validate(resp.json())

    async def cancel_step(
        self, step_correlation_id: str, reason: str
    ) -> AdapterCancelResponse:
        async with httpx.AsyncClient(
            trust_env=False, timeout=self._exec_timeout_s
        ) as client:
            resp = await client.post(
                f"{self._base_url}/v1/steps/{step_correlation_id}/cancel",
                json={"reason": reason},
            )
            resp.raise_for_status()
            return AdapterCancelResponse.model_validate(resp.json())

    async def verify_postcondition(self, step_correlation_id: str) -> dict[str, Any]:
        status = await self.get_step_status(step_correlation_id)
        return {
            "step_correlation_id": step_correlation_id,
            "state": status.state.value,
            "postcondition_met": status.postcondition_met,
            "pose": status.pose,
            "evidence": status.evidence,
        }
