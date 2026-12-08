"""Browser sign-in for self-hosted Community (any OIDC) and core hosted-mode safety rules.

Sensifai-hosted subscription flows are tested in the sensios-enterprise repository.

Uses the local stand-ins in tests/helpers/sensifai_stubs.py for Logto and Gatekeeper.
"""

from __future__ import annotations

import sys
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from helpers.sensifai_stubs import (
    STUB_API_KEY,
    STUB_CLIENT_ID,
    STUB_CLIENT_SECRET,
    STUB_WEBHOOK_SECRET,
    build_stub_gatekeeper,
    build_stub_logto,
    sign_webhook,
)

from robotops.api.app import create_control_app
from robotops.config import RobotOpsSettings
from robotops.domain.billing import BillingProfile, decide_access

APP = "http://testserver"
LOGTO = "http://logto.test"
GATEKEEPER = "http://gatekeeper.test"
ORIGIN = {"Origin": APP}


class Rig:
    def __init__(self, app: Any, logto: Any, gatekeeper: Any) -> None:
        self.app = app
        self.ctr = app.state.container
        self.logto_app = logto
        self.gk_app = gatekeeper
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=APP)
        self.logto = httpx.AsyncClient(transport=httpx.ASGITransport(app=logto), base_url=LOGTO)
        self.gk = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=gatekeeper), base_url=GATEKEEPER
        )

    async def sign_in(
        self, *, sub: str, email: str, verified: bool = True, return_to: str = "/app/missions"
    ) -> httpx.Response:
        await self.logto.post(
            "/_stub/next-user",
            json={"sub": sub, "email": email, "email_verified": verified, "name": sub},
        )
        start = await self.client.get("/api/v1/auth/login", params={"return_to": return_to})
        assert start.status_code == 302, start.text
        auth = urlparse(start.headers["location"])
        assert f"{auth.scheme}://{auth.netloc}" == LOGTO
        q = parse_qs(auth.query)
        assert q["code_challenge_method"] == ["S256"] and q["client_id"] == [STUB_CLIENT_ID]
        assert "client_secret" not in auth.query
        back = await self.logto.get(f"{auth.path}?{auth.query}")
        assert back.status_code == 302
        cb = urlparse(back.headers["location"])
        return await self.client.get(f"{cb.path}?{cb.query}")

    async def webhook(
        self,
        event_type: str,
        customer: str,
        status: str | None = None,
        *,
        created_at: int | None = None,
        event_id: str | None = None,
    ) -> httpx.Response:
        data: dict[str, Any] = {
            "customer_id": customer,
            "id": f"sub-{customer}",
            "price_model_id": "pm-fleet-monthly",
        }
        if status:
            data["status"] = status
        event = {
            "id": event_id or f"evt-{event_type}-{time.time_ns()}",
            "event_type": event_type,
            "created_at": created_at or int(time.time()),
            "data": data,
        }
        raw, sig = sign_webhook(event)
        return await self.client.post(
            "/api/v1/marketplace/webhooks",
            content=raw,
            headers={
                "Sensifai-Signature": sig,
                "Content-Type": "application/json",
                "Idempotency-Key": str(event["id"]),
            },
        )

    async def close(self) -> None:
        await self.client.aclose()
        await self.logto.aclose()
        await self.gk.aclose()


def _hosted_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for k, v in {
        "ROBOTOPS_EDITION": "enterprise",
        "ROBOTOPS_DEPLOYMENT_MODE": "sensifai_hosted",
        "ROBOTOPS_ENVIRONMENT": "dev",
        "ROBOTOPS_LOGIN_OIDC_ENDPOINT": LOGTO,
        "ROBOTOPS_LOGIN_OIDC_CLIENT_ID": STUB_CLIENT_ID,
        "ROBOTOPS_LOGIN_OIDC_CLIENT_SECRET": STUB_CLIENT_SECRET,
        "ROBOTOPS_PUBLIC_URL": APP,
        "ROBOTOPS_SESSION_SECRET": "x" * 48,
        "ROBOTOPS_GATEKEEPER_BASE_URL": GATEKEEPER,
        "ROBOTOPS_GATEKEEPER_API_KEY": STUB_API_KEY,
        "ROBOTOPS_GATEKEEPER_WEBHOOK_SECRET": STUB_WEBHOOK_SECRET,
        "ROBOTOPS_MARKETPLACE_APP_ID": "robotops-test",
        "ROBOTOPS_MARKETPLACE_PLAN_MAP_JSON": '{"pm-fleet-monthly": "fleet"}',
    }.items():
        monkeypatch.setenv(k, v)


def _patch_transports(app: Any, logto: Any, gatekeeper: Any) -> None:
    ctr = app.state.container
    ctr.browser_login._transport = httpx.ASGITransport(app=logto)
    source = getattr(ctr.billing_port, "subscription_source", None)
    if source is not None:
        source._transport = httpx.ASGITransport(app=gatekeeper)


async def test_self_hosted_community_uses_any_oidc_and_joins_default_org() -> None:
    settings = RobotOpsSettings(
        edition="community",
        use_in_memory_repos=True,
        strict_runtime_role_check=False,
        login_oidc_endpoint=LOGTO,
        login_oidc_client_id=STUB_CLIENT_ID,
        login_oidc_client_secret=STUB_CLIENT_SECRET,
        login_oidc_display_name="Acme SSO",
        public_url=APP,
        default_org_id="org-acme",
        default_org_display_name="Acme",
    )
    app = create_control_app(settings=settings)
    logto, gk = build_stub_logto(base_url=LOGTO), build_stub_gatekeeper()
    _patch_transports(app, logto, gk)
    rig = Rig(app, logto, gk)
    try:
        cfg = (await rig.client.get("/api/v1/auth/config")).json()
        assert cfg["provider"] == "oidc" and cfg["provider_name"] == "Acme SSO"
        assert app.state.container.hosted is None

        await rig.sign_in(sub="kc-first", email="first@acme.test")
        me = (await rig.client.get("/api/v1/auth/me")).json()
        assert me["organizations"] == [
            {"org_id": "org-acme", "display_name": "Acme", "role": "owner"}
        ]
        await rig.client.post("/api/v1/auth/logout", headers=ORIGIN)

        await rig.sign_in(sub="kc-second", email="second@acme.test")
        me = (await rig.client.get("/api/v1/auth/me")).json()
        assert me["organizations"][0]["role"] == "viewer"

        sub = (await rig.client.get("/api/v1/orgs/org-acme/subscription")).json()
        assert sub["billing_state"] == "community_open_core" and sub["subscription"] is None
        hook = await rig.client.post("/api/v1/marketplace/webhooks", content=b"{}")
        assert hook.status_code == 503
    finally:
        await rig.close()


def test_hosted_mode_refuses_unsafe_configuration() -> None:
    with pytest.raises(RuntimeError, match="requires edition=enterprise"):
        RobotOpsSettings(
            deployment_mode="sensifai_hosted", edition="community"
        ).validate_deployment()
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        RobotOpsSettings(
            edition="enterprise",
            deployment_mode="sensifai_hosted",
            environment="production",
            login_oidc_endpoint="https://auth.sensifai.com",
            login_oidc_client_id="c",
            login_oidc_client_secret="s",
            public_url="https://robotops.sensifai.com",
            gatekeeper_base_url="https://gatekeeper.sensifai.com",
            gatekeeper_api_key="smp_live_abcdefghijk",
            gatekeeper_webhook_secret="whsec_x",
            marketplace_app_id="app",
        ).validate_deployment()
    with pytest.raises(RuntimeError, match="smp_live_"):
        RobotOpsSettings(gatekeeper_api_key="sk_live_nope").validate_deployment()


def test_access_mapping_is_safety_preserving() -> None:
    now = datetime.now(UTC)

    def p(status: str, **kw: Any) -> BillingProfile:
        return BillingProfile(org_id="o", payer_logto_id="u", status=status, checked_at=now, **kw)

    expected = {
        "active": "active",
        "trialing": "active",
        "past_due": "grace",
        "unpaid": "grace",
        "incomplete": "readonly_non_safety",
        "paused": "readonly_non_safety",
        "canceled": "readonly_non_safety",
        "incomplete_expired": "readonly_non_safety",
        "none": "readonly_non_safety",
    }
    for status, state in expected.items():
        assert decide_access(p(status)).state == state, status
    assert decide_access(None).reason == "no_subscription"
    stale = BillingProfile(
        org_id="o", payer_logto_id="u", status="active", checked_at=now - timedelta(days=8)
    )
    assert decide_access(stale).reason == "stale"


