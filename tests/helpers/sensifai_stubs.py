"""Local stand-ins for Sensifai Logto (OIDC) and Gatekeeper, for tests only.

They follow the documented contracts closely enough to exercise RobotOps end to end:
discovery, authorization code + PKCE (S256), client_secret_post, signed ID tokens with nonce,
userinfo, end-session; Gatekeeper's X-API-Key subscription and usage routes; and Sensifai-signed
marketplace webhooks. They are not security implementations and must never be deployed.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any
from urllib.parse import urlencode

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel

STUB_CLIENT_ID = "robotops-stub-client"
STUB_CLIENT_SECRET = "stub-client-secret-not-for-production"
STUB_API_KEY = "smp_live_stub_robotops_key"
STUB_WEBHOOK_SECRET = "whsec_stub_robotops_webhook"


class StubUser(BaseModel):
    sub: str
    email: str
    email_verified: bool = True
    name: str = "Test User"


class SetSub(BaseModel):
    logto_id: str
    status: str | None = None
    price_model_name: str = "RobotOps Fleet"
    price_model_id: str = "pm-fleet-monthly"


class SignBody(BaseModel):
    event_type: str
    customer_id: str
    status: str | None = None


def build_stub_logto(*, base_url: str) -> FastAPI:
    """A Logto-shaped OIDC provider. Sign-in auto-approves the user set with /_stub/next-user."""
    issuer = base_url.rstrip("/") + "/oidc"
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk.update({"kid": "stub-k1", "use": "sig", "alg": "RS256"})
    state: dict[str, Any] = {
        "next_user": StubUser(sub="logto-user-1", email="ada@example.com", name="Ada"),
        "codes": {},
        "access": {},
        "tamper": None,
    }
    app = FastAPI()

    @app.get("/oidc/.well-known/openid-configuration")
    async def discovery() -> dict[str, Any]:
        return {
            "issuer": issuer,
            "authorization_endpoint": f"{issuer}/auth",
            "token_endpoint": f"{issuer}/token",
            "userinfo_endpoint": f"{issuer}/me",
            "jwks_uri": f"{issuer}/jwks",
            "end_session_endpoint": f"{issuer}/session/end",
            "code_challenge_methods_supported": ["S256"],
        }

    @app.get("/oidc/jwks")
    async def jwks() -> dict[str, Any]:
        return {"keys": [jwk]}

    @app.get("/oidc/auth")
    async def authorize(request: Request) -> Response:
        q = request.query_params
        if q.get("client_id") != STUB_CLIENT_ID or q.get("response_type") != "code":
            raise HTTPException(400, "bad client or response_type")
        if q.get("code_challenge_method") != "S256" or not q.get("code_challenge"):
            raise HTTPException(400, "PKCE S256 required")
        if "openid" not in (q.get("scope") or "").split():
            raise HTTPException(400, "openid scope required")
        code = secrets.token_urlsafe(16)
        state["codes"][code] = {
            "nonce": q.get("nonce"),
            "challenge": q.get("code_challenge"),
            "redirect_uri": q.get("redirect_uri"),
            "user": state["next_user"],
        }
        target = f"{q.get('redirect_uri')}?{urlencode({'code': code, 'state': q.get('state')})}"
        return RedirectResponse(target, status_code=302)

    @app.post("/oidc/token")
    async def token(
        grant_type: str = Form(...),
        code: str = Form(...),
        redirect_uri: str = Form(...),
        client_id: str = Form(...),
        client_secret: str = Form(...),
        code_verifier: str = Form(...),
    ) -> JSONResponse:
        pending = state["codes"].pop(code, None)
        if grant_type != "authorization_code" or pending is None:
            return JSONResponse({"error": "invalid_grant"}, status_code=400)
        if client_id != STUB_CLIENT_ID or client_secret != STUB_CLIENT_SECRET:
            return JSONResponse({"error": "invalid_client"}, status_code=401)
        if redirect_uri != pending["redirect_uri"]:
            return JSONResponse({"error": "invalid_grant", "d": "redirect_uri"}, status_code=400)
        digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        if challenge != pending["challenge"]:
            return JSONResponse({"error": "invalid_grant", "d": "pkce"}, status_code=400)
        user: StubUser = pending["user"]
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": issuer,
            "sub": user.sub,
            "aud": STUB_CLIENT_ID,
            "iat": now,
            "exp": now + 3600,
            "nonce": pending["nonce"],
            "email": user.email,
            "email_verified": user.email_verified,
            "name": user.name,
        }
        tamper = state["tamper"]
        if tamper == "nonce":
            claims["nonce"] = "someone-else"
        elif tamper == "aud":
            claims["aud"] = "another-app"
        elif tamper == "iss":
            claims["iss"] = "https://evil.example/oidc"
        id_token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "stub-k1"})
        access = secrets.token_urlsafe(24)
        state["access"][access] = user
        return JSONResponse(
            {
                "id_token": id_token,
                "access_token": access,
                "token_type": "Bearer",
                "expires_in": 3600,
            }
        )

    @app.get("/oidc/me")
    async def userinfo(authorization: str = Header(default="")) -> dict[str, Any]:
        user = state["access"].get(authorization.removeprefix("Bearer ").strip())
        if user is None:
            raise HTTPException(401, "invalid token")
        return {
            "sub": user.sub,
            "email": user.email,
            "email_verified": user.email_verified,
            "name": user.name,
        }

    @app.get("/oidc/session/end")
    async def end_session(post_logout_redirect_uri: str = "/") -> Response:
        return RedirectResponse(post_logout_redirect_uri, status_code=302)

    @app.post("/_stub/next-user")
    async def next_user(user: StubUser) -> dict[str, str]:
        state["next_user"] = user
        return {"ok": "true"}

    @app.post("/_stub/tamper")
    async def set_tamper(body: dict[str, Any]) -> dict[str, str]:
        state["tamper"] = body.get("mode")
        return {"ok": "true"}

    app.state.stub = state
    return app


def sign_webhook(
    event: dict[str, Any], *, secret: str = STUB_WEBHOOK_SECRET, ts: int | None = None
) -> tuple[bytes, str]:
    raw = json.dumps(event, separators=(",", ":")).encode("utf-8")
    t = int(time.time()) if ts is None else ts
    mac = hmac.new(
        secret.encode("utf-8"), f"{t}.".encode("ascii") + raw, hashlib.sha256
    ).hexdigest()
    return raw, f"t={t},v1={mac}"


def build_stub_gatekeeper() -> FastAPI:
    """Gatekeeper's API-key routes with a settable subscription per Logto user."""
    state: dict[str, Any] = {"subs": {}, "usage": [], "calls": 0}
    app = FastAPI()

    def _auth(key: str) -> None:
        if key != STUB_API_KEY:
            raise HTTPException(401, {"detail": "invalid or revoked API key"})

    @app.get("/api/v1/external/subscriptions/{logto_id}")
    async def subscription(logto_id: str, x_api_key: str = Header(default="")) -> Response:
        _auth(x_api_key)
        state["calls"] += 1
        sub = state["subs"].get(logto_id)
        headers = {"X-RateLimit-Limit": "800", "X-RateLimit-Remaining": "799"}
        if sub is None:
            return JSONResponse(
                {
                    "type": "about:blank",
                    "title": "Not Found",
                    "status": 404,
                    "detail": "no subscription",
                },
                status_code=404,
                headers=headers,
            )
        return JSONResponse(sub, headers=headers)

    @app.post("/api/v1/external/events/usages")
    async def usages(body: dict[str, Any], x_api_key: str = Header(default="")) -> Response:
        _auth(x_api_key)
        state["usage"].extend(body.get("events", []))
        return Response(status_code=204)

    @app.post("/_stub/subscription")
    async def set_sub(body: SetSub) -> dict[str, str]:
        if body.status is None:
            state["subs"].pop(body.logto_id, None)
        else:
            now = int(time.time())
            state["subs"][body.logto_id] = {
                "id": f"sub-{body.logto_id}",
                "status": body.status,
                "currency": "eur",
                "current_period_start": now - 86400,
                "current_period_end": now + 29 * 86400,
                "trial_end": None,
                "cancel_at_period_end": False,
                "price_model": {
                    "id": body.price_model_id,
                    "name": body.price_model_name,
                    "model_type": "flat_rate",
                    "amount": 49900,
                    "interval": "month",
                    "interval_count": 1,
                },
            }
        return {"ok": "true"}

    @app.post("/_stub/sign-webhook")
    async def sign(body: SignBody) -> dict[str, str]:
        data: dict[str, Any] = {
            "customer_id": body.customer_id,
            "id": f"sub-{body.customer_id}",
            "price_model_id": "pm-fleet-monthly",
        }
        if body.status:
            data["status"] = body.status
        event = {
            "id": f"evt-{secrets.token_hex(6)}",
            "event_type": body.event_type,
            "created_at": int(time.time()),
            "data": data,
        }
        raw, sig = sign_webhook(event)
        return {"body": raw.decode("utf-8"), "signature": sig, "event_id": str(event["id"])}

    app.state.stub = state
    return app
