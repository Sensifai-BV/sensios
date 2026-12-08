"""Hosted subscriptions: keeps each organization's marketplace subscription current.

Used only in `ROBOTOPS_DEPLOYMENT_MODE=sensifai_hosted`. The Gatekeeper wire protocol lives in the
commercial `robotops-enterprise` plugin; this module owns the safety-preserving rules
(`robotops.domain.billing.decide_access`) so they stay in the open core.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any, Protocol

from robotops.config import RobotOpsSettings
from robotops.domain.billing import (
    GATEKEEPER_STATUSES,
    AccessDecision,
    BillingProfile,
    decide_access,
    resolve_plan_code,
)
from robotops.ports.interfaces import EnterpriseOpsStorePort, IdentityStorePort

log = logging.getLogger(__name__)

# A non-safety request never waits longer than this on Gatekeeper; the stored copy is used instead.
INLINE_REFRESH_TIMEOUT_S = 3.0


class SubscriptionSource(Protocol):
    async def fetch_subscription(
        self, logto_id: str, *, use_cache: bool = True
    ) -> dict[str, Any] | None: ...

    def forget(self, logto_id: str) -> None: ...


class HostedSubscriptions:
    def __init__(
        self,
        *,
        settings: RobotOpsSettings,
        store: IdentityStorePort,
        enterprise_store: EnterpriseOpsStorePort | None,
        source: SubscriptionSource | None,
        parse: Any,
        plan_map: dict[str, str] | None = None,
    ) -> None:
        self._settings = settings
        self._store = store
        self._enterprise_store = enterprise_store
        self._source = source
        self._parse = parse
        self._plan_map = dict(plan_map or {})
        self._locks: dict[str, asyncio.Lock] = {}

    @property
    def marketplace_url(self) -> str | None:
        return self._settings.marketplace_listing_url()

    @property
    def gatekeeper_configured(self) -> bool:
        return self._source is not None

    async def ensure_profile(self, *, org_id: str, payer_logto_id: str) -> BillingProfile:
        profile = await self._store.get_billing_profile(org_id=org_id)
        if profile is None:
            profile = BillingProfile(org_id=org_id, payer_logto_id=payer_logto_id)
            await self._store.save_billing_profile(profile=profile)
        return profile

    async def set_billing_owner(self, *, org_id: str, payer_logto_id: str) -> BillingProfile:
        profile = await self._store.get_billing_profile(org_id=org_id)
        fresh = BillingProfile(org_id=org_id, payer_logto_id=payer_logto_id)
        if profile is not None and profile.payer_logto_id == payer_logto_id:
            fresh = profile
        await self._store.save_billing_profile(profile=fresh)
        return await self.refresh(org_id=org_id, force=True) or fresh

    async def refresh(self, *, org_id: str, force: bool = False) -> BillingProfile | None:
        """Re-read the billing owner's subscription unless the stored copy is recent enough."""
        lock = self._locks.setdefault(org_id, asyncio.Lock())
        async with lock:
            profile = await self._store.get_billing_profile(org_id=org_id)
            if profile is None or self._source is None:
                return profile
            now = datetime.now(UTC)
            if (
                not force
                and profile.checked_at is not None
                and (now - profile.checked_at).total_seconds()
                < self._settings.subscription_refresh_s
            ):
                return profile
            try:
                data = await self._source.fetch_subscription(
                    profile.payer_logto_id, use_cache=not force
                )
            except Exception as exc:  # Gatekeeper down / rate limited: keep the last known copy
                log.warning("subscription refresh for %s deferred: %s", org_id, exc)
                return profile
            if data is None:
                updated = profile.with_updates(
                    status="none",
                    subscription_id=None,
                    price_model_id=None,
                    price_model_name=None,
                    price_model_type=None,
                    plan_code=None,
                    current_period_start=None,
                    current_period_end=None,
                    trial_end=None,
                    cancel_at_period_end=False,
                    canceled_at=None,
                    raw={},
                    as_of=now,
                    checked_at=now,
                )
            else:
                fields = self._parse(data)
                fields["plan_code"] = resolve_plan_code(
                    price_model_id=fields.get("price_model_id"),
                    price_model_name=fields.get("price_model_name"),
                    plan_map=self._plan_map,
                )
                updated = profile.with_updates(**fields, as_of=now, checked_at=now)
            await self._store.save_billing_profile(profile=updated)
            await self._sync_state(updated)
            return updated

    async def _sync_state(self, profile: BillingProfile) -> AccessDecision:
        decision = decide_access(profile, max_stale_s=self._settings.subscription_max_stale_s)
        if self._enterprise_store is not None:
            await self._enterprise_store.set_billing_state(
                org_id=profile.org_id, state=decision.state
            )
        return decision

    async def access(self, *, org_id: str) -> AccessDecision:
        """Decision for a non-safety action; refreshes inline only when the copy is old."""
        try:
            profile = await asyncio.wait_for(
                self.refresh(org_id=org_id), timeout=INLINE_REFRESH_TIMEOUT_S
            )
        except TimeoutError:
            profile = await self._store.get_billing_profile(org_id=org_id)
        return decide_access(profile, max_stale_s=self._settings.subscription_max_stale_s)

    async def describe(self, *, org_id: str, force: bool = False) -> dict[str, Any]:
        profile = await self.refresh(org_id=org_id, force=force)
        decision = decide_access(profile, max_stale_s=self._settings.subscription_max_stale_s)
        return {
            "deployment_mode": "sensifai_hosted",
            "has_subscription": decision.has_subscription,
            "billing_state": decision.state,
            "reason": decision.reason,
            "subscription": profile.to_public() if profile is not None else None,
            "marketplace_url": self.marketplace_url,
            "gatekeeper_configured": self.gatekeeper_configured,
        }

    async def apply_webhook(self, envelope: dict[str, Any]) -> dict[str, Any]:
        """Apply one verified marketplace event to every organization its customer pays for."""
        event_type = str(envelope["event_type"])
        data: dict[str, Any] = envelope["data"]
        customer = data.get("customer_id")
        if event_type not in {
            "subscription.created",
            "subscription.status.updated",
            "customer.balance.depleted",
        }:
            return {"outcome": "ignored", "event_type": event_type}
        if not isinstance(customer, str) or not customer:
            raise ValueError("Webhook data.customer_id is missing")
        if self._source is not None:
            self._source.forget(customer)
        happened_at = datetime.fromtimestamp(int(envelope["created_at"]), tz=UTC)
        org_ids = await self._store.orgs_for_payer(payer_logto_id=customer)
        applied: list[str] = []
        for org_id in org_ids:
            profile = await self._store.get_billing_profile(org_id=org_id)
            if profile is None:
                continue
            if profile.last_event_at is not None and happened_at < profile.last_event_at:
                continue  # out-of-order delivery: a newer state is already stored
            if event_type == "customer.balance.depleted":
                updated = profile.with_updates(
                    wallet_depleted=True, as_of=happened_at, last_event_at=happened_at
                )
            else:
                status = str(data.get("status") or "active").lower()
                if status not in GATEKEEPER_STATUSES:
                    raise ValueError(f"Unknown subscription status {status!r}")
                price_id = data.get("price_model_id") or profile.price_model_id
                updated = profile.with_updates(
                    status=status,
                    subscription_id=str(data.get("id") or profile.subscription_id or "") or None,
                    price_model_id=str(price_id) if price_id else None,
                    plan_code=resolve_plan_code(
                        price_model_id=str(price_id) if price_id else None,
                        price_model_name=profile.price_model_name,
                        plan_map=self._plan_map,
                    ),
                    wallet_depleted=False
                    if status in {"active", "trialing"}
                    else profile.wallet_depleted,
                    as_of=happened_at,
                    last_event_at=happened_at,
                )
            await self._store.save_billing_profile(profile=updated)
            await self._sync_state(updated)
            applied.append(org_id)
            if event_type == "subscription.created":
                # Fill plan name, period and trial dates from Gatekeeper right away.
                await self.refresh(org_id=org_id, force=True)
        return {"outcome": "applied" if applied else "no_matching_org", "org_ids": applied}
