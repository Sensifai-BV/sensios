# 16-State Mission FSM & `OUTCOME_UNKNOWN` Reconciliation

SensiOS enforces an explicit 16-state Mission State Machine (`MissionState` in [packages/contracts/src/robotops_contracts/fsm.py](../../packages/contracts/src/robotops_contracts/fsm.py)) across Zone 1, Zone 2 Edge, Adapters, and Studio UI.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> PENDING_APPROVAL
    VALIDATING --> APPROVED
    PENDING_APPROVAL --> APPROVED
    PENDING_APPROVAL --> REJECTED
    APPROVED --> CANCELLED
    APPROVED --> QUEUED
    QUEUED --> CANCELLED
    QUEUED --> FAILED
    QUEUED --> OUTCOME_UNKNOWN
    QUEUED --> RUNNING
    RUNNING --> PAUSE_REQUESTED
    PAUSE_REQUESTED --> PAUSED
    PAUSE_REQUESTED --> CANCEL_REQUESTED
    PAUSE_REQUESTED --> OUTCOME_UNKNOWN
    PAUSED --> RUNNING
    PAUSED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    CANCEL_REQUESTED --> FAILED
    CANCEL_REQUESTED --> OUTCOME_UNKNOWN
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> TIMED_OUT
    RUNNING --> OUTCOME_UNKNOWN
    OUTCOME_UNKNOWN --> RECONCILIATION_REQUIRED
    RECONCILIATION_REQUIRED --> SUCCEEDED
    RECONCILIATION_REQUIRED --> FAILED
    RECONCILIATION_REQUIRED --> CANCELLED
```

## Non-Negotiable Physical Execution Invariants

1. **Zero Auto-Retry on Uncertainty:** `RECONCILIATION_LOCKED_STATES` (`OUTCOME_UNKNOWN`, `RECONCILIATION_REQUIRED`) cannot transition back to `QUEUED` or `RUNNING`. `can_auto_retry(state, idempotent)` always returns `False` when `idempotent=False` or in reconciliation-locked states.
2. **Single-Use SHA-256 Human Approvals:** High-risk/destructive missions compute `compute_approval_digest(mission_payload, robot_id, nonce, expires_at)`. Mutating mission parameters or replaying an expired approval rejects with conflict (`409`).
3. **Cancel-Race Honesty:** If cancel arrives as a hardware action completes (`CANCEL_REQUESTED`), the FSM cleanly captures `SUCCEEDED`, `FAILED`, `CANCELLED`, or `OUTCOME_UNKNOWN` rather than masking the race.
4. **Reconciliation Unlock:** Operators/inspectors resolve `RECONCILIATION_REQUIRED` explicitly via `POST /api/v1/orgs/{org_id}/missions/{mission_id}/reconcile` (`succeeded` / `failed` / `cancelled` + explanatory note), verified in `test_policy_mission_control_api.py` and Playwright `AC-09`.
