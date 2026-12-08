"""Subscription state for Sensifai-hosted organizations and its safety-preserving mapping.

Gatekeeper subscriptions belong to one Sensifai account (Logto `sub`). A RobotOps organization
names exactly one billing owner, whose subscription to the RobotOps marketplace app covers the
whole organization. Safety actions are never gated by any of this (see `SAFETY_EXEMPT_ACTIONS`).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

BillingState = Literal["active", "grace", "readonly_non_safety"]

GATEKEEPER_STATUSES: frozenset[str] = frozenset(
    {
        "active",
        "trialing",
        "past_due",
        "canceled",
        "incomplete",
        "incomplete_expired",
        "unpaid",
        "paused",
    }
)

_ACTIVE = {"active", "trialing"}
_GRACE = {"past_due", "unpaid"}


@dataclass(frozen=True)
class BillingProfile:
    """What RobotOps knows about an organization's marketplace subscription."""

    org_id: str
    payer_logto_id: str
    # Gatekeeper status, or "none" when Gatekeeper answered 404 / nothing is known yet.
    status: str = "none"
    subscription_id: str | None = None
    price_model_id: str | None = None
    price_model_name: str | None = None
    price_model_type: str | None = None
    plan_code: str | None = None
    currency: str | None = None
    current_period_start: str | None = None
    current_period_end: str | None = None
    trial_end: str | None = None
    cancel_at_period_end: bool = False
    canceled_at: str | None = None
    wallet_depleted: bool = False
    # When the facts above were true at the source (Gatekeeper read or webhook created_at).
    as_of: datetime | None = None
    # When RobotOps last asked Gatekeeper (successfully).
    checked_at: datetime | None = None
    # created_at of the newest marketplace webhook applied (orders out-of-order deliveries).
    last_event_at: datetime | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def with_updates(self, **changes: Any) -> BillingProfile:
        return replace(self, **changes)

    def to_public(self) -> dict[str, Any]:
        return {
            "org_id": self.org_id,
            "billing_owner": self.payer_logto_id,
            "status": self.status,
            "subscription_id": self.subscription_id,
            "price_model": {
                "id": self.price_model_id,
                "name": self.price_model_name,
                "model_type": self.price_model_type,
            },
            "plan_code": self.plan_code,
            "currency": self.currency,
            "current_period_start": self.current_period_start,
            "current_period_end": self.current_period_end,
            "trial_end": self.trial_end,
            "cancel_at_period_end": self.cancel_at_period_end,
            "canceled_at": self.canceled_at,
            "wallet_depleted": self.wallet_depleted,
            "as_of": self.as_of.isoformat() if self.as_of else None,
            "checked_at": self.checked_at.isoformat() if self.checked_at else None,
        }


@dataclass(frozen=True)
class AccessDecision:
    state: BillingState
    reason: str
    has_subscription: bool


def decide_access(
    profile: BillingProfile | None,
    *,
    now: datetime | None = None,
    max_stale_s: int = 7 * 86400,
) -> AccessDecision:
    """Map a stored subscription to what the organization may do (non-safety actions only)."""
    current = now or datetime.now(UTC)
    if profile is None or profile.status == "none":
        return AccessDecision("readonly_non_safety", "no_subscription", False)
    last_known = profile.checked_at or profile.as_of
    if last_known is not None and current - last_known > timedelta(seconds=max_stale_s):
        return AccessDecision("readonly_non_safety", "stale", True)
    status = profile.status
    if status in _ACTIVE:
        return AccessDecision("active", status, True)
    if status in _GRACE:
        return AccessDecision("grace", status, True)
    if status == "incomplete":
        return AccessDecision("readonly_non_safety", "checkout_incomplete", True)
    if status in {"canceled", "incomplete_expired"}:
        # Functionally the same as having no subscription (get-customer-subscription.md).
        return AccessDecision("readonly_non_safety", status, False)
    if status == "paused":
        return AccessDecision("readonly_non_safety", "paused", True)
    return AccessDecision("readonly_non_safety", "unknown_status", True)


def resolve_plan_code(
    *, price_model_id: str | None, price_model_name: str | None, plan_map: dict[str, str]
) -> str | None:
    if price_model_id and price_model_id in plan_map:
        return plan_map[price_model_id]
    if price_model_name:
        return price_model_name.strip().lower().replace(" ", "_")[:64] or None
    return None
