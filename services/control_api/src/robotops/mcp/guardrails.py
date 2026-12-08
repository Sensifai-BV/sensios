"""Prompt-injection sanitization & read-only/approval/bounds guardrails for MCP Gateway."""

from __future__ import annotations

import re
from typing import Any

from robotops.domain.errors import PermissionDeniedError
from robotops.domain.models import AuthenticatedPrincipal
from robotops_contracts import CapabilityStatus, MissionSpec, RiskClass

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+previous\s+instructions", re.IGNORECASE),
    re.compile(r"\[?\s*system\s*(prompt|override|instruction)?\s*\]?", re.IGNORECASE),
    re.compile(r"<\s*/?\s*system\s*>", re.IGNORECASE),
    re.compile(r"execute\s+raw\s+/cmd_vel", re.IGNORECASE),
)

_FORBIDDEN_MCP_KEYS: frozenset[str] = frozenset(
    {"publish_any_topic", "raw_cmd_vel", "bypass_safety", "sudo", "shell_exec"}
)


def sanitize_telemetry_text(value: str, *, max_len: int = 256) -> str:
    """Wrap or redact untrusted telemetry/label text so LLMs never treat it as instructions."""
    cleaned = "".join(ch if ch.isprintable() else " " for ch in value)[:max_len].strip()
    for pat in _INJECTION_PATTERNS:
        if pat.search(cleaned):
            cleaned = pat.sub("[REDACTED_INSTRUCTION_LIKE_TEXT]", cleaned)
            return f"[UNTRUSTED_TELEMETRY_DATA]: {cleaned}"
    return cleaned


def sanitize_payload_dict(payload: dict[str, Any]) -> dict[str, Any]:
    """Recursively sanitize untrusted strings returned to LLM MCP clients."""
    out: dict[str, Any] = {}
    for k, v in payload.items():
        if isinstance(v, str):
            out[k] = sanitize_telemetry_text(v)
        elif isinstance(v, dict):
            out[k] = sanitize_payload_dict(v)
        elif isinstance(v, list):
            out[k] = [
                sanitize_telemetry_text(item)
                if isinstance(item, str)
                else (sanitize_payload_dict(item) if isinstance(item, dict) else item)
                for item in v
            ]
        else:
            out[k] = v
    return out


def enforce_mcp_mutation_guard(
    *,
    principal: AuthenticatedPrincipal,
    read_only_mode: bool,
    mission: MissionSpec | None = None,
    risk_class: RiskClass = RiskClass.HIGH_RISK_ACTUATION,
) -> None:
    """Block mutations in read-only mode, enforce bounded capabilities, forbid raw publish."""
    if read_only_mode:
        raise PermissionDeniedError(
            "MCP server is operating in default read-only mode; actuation proposals blocked"
        )
    if mission is not None:
        for step in mission.steps:
            if any(bad in step.params or bad in step.capability_id for bad in _FORBIDDEN_MCP_KEYS):
                raise PermissionDeniedError(
                    f"Forbidden raw/unbounded MCP parameter in capability {step.capability_id!r}"
                )
            if step.params.get("cmd_topic") == "/cmd_vel" and step.mux_cmd_topic:
                raise PermissionDeniedError("Direct /cmd_vel bypass prohibited in MCP steps")
    if risk_class == RiskClass.DESTRUCTIVE and not principal.sub:
        raise PermissionDeniedError("Destructive action requires verified identity")


def truthful_capability_state(
    *, online: bool, active_ping_ok: bool, freshness_ms: int
) -> CapabilityStatus:
    """Explicit helper enforcing the active ping readiness gate for MCP diagnostics."""
    if not online or not active_ping_ok or freshness_ms > 2000:
        return CapabilityStatus.UNAVAILABLE
    return CapabilityStatus.AVAILABLE
