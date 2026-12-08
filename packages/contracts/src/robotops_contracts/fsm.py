"""Authoritative 16-state Mission State Machine and non-idempotent safety guards."""

from __future__ import annotations

from collections import deque
from enum import StrEnum


class MissionState(StrEnum):
    """Exact 16-state Mission FSM per 13-architecture-alternatives-contracts-and-stack.md §4.2."""

    DRAFT = "DRAFT"
    VALIDATING = "VALIDATING"
    REJECTED = "REJECTED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PAUSE_REQUESTED = "PAUSE_REQUESTED"
    PAUSED = "PAUSED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"


TERMINAL_STATES: frozenset[MissionState] = frozenset(
    {
        MissionState.REJECTED,
        MissionState.CANCELLED,
        MissionState.SUCCEEDED,
        MissionState.FAILED,
    }
)

RECONCILIATION_LOCKED_STATES: frozenset[MissionState] = frozenset(
    {
        MissionState.TIMED_OUT,
        MissionState.OUTCOME_UNKNOWN,
        MissionState.RECONCILIATION_REQUIRED,
    }
)

ALLOWED_TRANSITIONS: dict[MissionState, frozenset[MissionState]] = {
    MissionState.DRAFT: frozenset({MissionState.VALIDATING}),
    MissionState.VALIDATING: frozenset(
        {MissionState.REJECTED, MissionState.PENDING_APPROVAL, MissionState.APPROVED}
    ),
    MissionState.REJECTED: frozenset(),
    MissionState.PENDING_APPROVAL: frozenset({MissionState.APPROVED, MissionState.REJECTED}),
    MissionState.APPROVED: frozenset({MissionState.QUEUED, MissionState.CANCELLED}),
    MissionState.QUEUED: frozenset(
        {
            MissionState.RUNNING,
            MissionState.CANCELLED,
            MissionState.FAILED,
            MissionState.OUTCOME_UNKNOWN,
        }
    ),
    MissionState.RUNNING: frozenset(
        {
            MissionState.PAUSE_REQUESTED,
            MissionState.CANCEL_REQUESTED,
            MissionState.SUCCEEDED,
            MissionState.FAILED,
            MissionState.TIMED_OUT,
            MissionState.OUTCOME_UNKNOWN,
        }
    ),
    MissionState.PAUSE_REQUESTED: frozenset(
        {MissionState.PAUSED, MissionState.CANCEL_REQUESTED, MissionState.OUTCOME_UNKNOWN}
    ),
    MissionState.PAUSED: frozenset({MissionState.RUNNING, MissionState.CANCEL_REQUESTED}),
    MissionState.CANCEL_REQUESTED: frozenset(
        {
            MissionState.CANCELLED,
            MissionState.SUCCEEDED,
            MissionState.FAILED,
            MissionState.OUTCOME_UNKNOWN,
        }
    ),
    MissionState.CANCELLED: frozenset(),
    MissionState.SUCCEEDED: frozenset(),
    MissionState.FAILED: frozenset(),
    # Physical execution timeout NEVER jumps back to QUEUED/RUNNING automatically:
    MissionState.TIMED_OUT: frozenset({MissionState.RECONCILIATION_REQUIRED, MissionState.FAILED}),
    MissionState.OUTCOME_UNKNOWN: frozenset({MissionState.RECONCILIATION_REQUIRED}),
    MissionState.RECONCILIATION_REQUIRED: frozenset(
        {MissionState.SUCCEEDED, MissionState.FAILED, MissionState.CANCELLED}
    ),
}


class IllegalMissionTransitionError(ValueError):
    """Raised whenever an invalid FSM transition or blind non-idempotent retry is attempted."""


def can_transition(current: MissionState, target: MissionState) -> bool:
    """Return True if current -> target is an explicitly valid edge in the 16-state FSM."""
    return target in ALLOWED_TRANSITIONS[current]


def assert_transition(current: MissionState, target: MissionState) -> MissionState:
    """Validate and return target state or raise IllegalMissionTransitionError."""
    if not can_transition(current, target):
        raise IllegalMissionTransitionError(
            f"Illegal mission transition: {current.value} -> {target.value}"
        )
    return target


def can_auto_retry(*, state: MissionState, idempotent: bool) -> bool:
    """Block auto-retry on reconciliation-locked states or non-idempotent actions."""
    if state in RECONCILIATION_LOCKED_STATES:
        return False
    return bool(idempotent)


def validate_fsm_completeness() -> None:
    """Assert 16 states, total reachability from DRAFT, and zero non-terminal dead ends."""
    assert len(MissionState) == 16, f"Expected exactly 16 states, got {len(MissionState)}"
    assert set(ALLOWED_TRANSITIONS.keys()) == set(MissionState)

    visited: set[MissionState] = {MissionState.DRAFT}
    queue: deque[MissionState] = deque([MissionState.DRAFT])
    while queue:
        cur = queue.popleft()
        for nxt in ALLOWED_TRANSITIONS[cur]:
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    assert visited == set(MissionState), f"Unreachable states: {set(MissionState) - visited}"

    # Verify every non-terminal state has at least one path to a terminal state
    for state in MissionState:
        if state in TERMINAL_STATES:
            assert len(ALLOWED_TRANSITIONS[state]) == 0
            continue
        assert len(ALLOWED_TRANSITIONS[state]) > 0, f"Dead-end non-terminal state: {state}"
        seen = {state}
        q = deque([state])
        reaches_terminal = False
        while q:
            cur = q.popleft()
            if cur in TERMINAL_STATES:
                reaches_terminal = True
                break
            for nxt in ALLOWED_TRANSITIONS[cur]:
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        assert reaches_terminal, f"State {state} has no path to a terminal state"
