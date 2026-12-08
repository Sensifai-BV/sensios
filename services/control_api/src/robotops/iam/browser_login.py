"""Browser sign-in: OIDC authorization code flow with PKCE (server is the confidential client).

Implements the Sensifai Logto third-party application contract
(`integration-with-logto-third-party.md`) and works unchanged against any standards-compliant
OIDC provider (Keycloak, Entra ID, Okta) for self-hosted installs:

* endpoints are always discovered, never hard-coded;
* fresh `state`, `nonce` and PKCE `code_verifier` (S256) per attempt;
* `client_secret` is only ever sent in the server-to-server token exchange;
* the ID token is verified (JWKS signature, `iss`, `aud`, `nonce`, `exp`) before any claim is read.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt

from robotops.domain.errors import AuthenticationError

ID_TOKEN_ALGS: tuple[str, ...] = ("RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA")
CLOCK_SKEW_S = 120
DISCOVERY_TTL_S = 3600
JWKS_TTL_S = 600


@dataclass(frozen=True)
class LoginAttempt:
    """A pending sign-in, stored server-side and consumed exactly once by the callback."""

    state: str
    nonce: str
    code_verifier: str
    redirect_uri: str
    return_to: str
    created_at: float = field(default_factory=time.time)


@dataclass(frozen=True)
class VerifiedIdentity:
    """The provider-verified person behind a browser session."""

    issuer: str
    subject: str
    email: str | None
    email_verified: bool
    name: str | None
    picture: str | None
    roles: tuple[str, ...]
    raw_claims: dict[str, Any]


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def pkce_challenge(code_verifier: str) -> str:
    return _b64url(hashlib.sha256(code_verifier.encode("ascii")).digest())


def _extract_roles(claims: dict[str, Any], client_id: str) -> tuple[str, ...]:
    found: list[str] = []
    raw = claims.get("roles")
    if isinstance(raw, str):
        found.extend(p.strip() for p in raw.split(",") if p.strip())
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                found.append(item)
            elif isinstance(item, dict) and isinstance(item.get("name"), str):
                found.append(item["name"])
    if isinstance(claims.get("robotops_role"), str):
        found.append(str(claims["robotops_role"]))
    realm = claims.get("realm_access")
    if isinstance(realm, dict) and isinstance(realm.get("roles"), list):
        found.extend(str(r) for r in realm["roles"] if isinstance(r, str))
    resource = claims.get("resource_access")
    if isinstance(resource, dict):
        client = resource.get(client_id)
        if isinstance(client, dict) and isinstance(client.get("roles"), list):
            found.extend(str(r) for r in client["roles"] if isinstance(r, str))
    return tuple(dict.fromkeys(r.lower() for r in found))


class OIDCBrowserLogin:
    """Relying-party client for the browser sign-in flow."""

    def __init__(
        self,
        *,
        discovery_url: str,
        client_id: str,
        client_secret: str,
        scopes: str = "openid profile email",
        http_timeout_s: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._discovery_url = discovery_url
        self.client_id = client_id
        self._client_secret = client_secret
        self.scopes = scopes if "openid" in scopes.split() else f"openid {scopes}"
        self._timeout = http_timeout_s
        self._transport = transport
        self._discovery: dict[str, Any] | None = None
        self._discovery_at = 0.0
        self._jwks: dict[str, Any] | None = None
        self._jwks_at = 0.0

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=self._timeout,
            trust_env=False,
            follow_redirects=False,
            transport=self._transport,
        )

    async def discovery(self) -> dict[str, Any]:
        now = time.time()
        if self._discovery is not None and now - self._discovery_at < DISCOVERY_TTL_S:
            return self._discovery
        async with self._client() as client:
            resp = await client.get(self._discovery_url)
        if resp.status_code != 200:
            raise AuthenticationError(
                f"Sign-in provider discovery failed (HTTP {resp.status_code})"
            )
        doc = dict(resp.json())
        for key in ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri"):
            if not isinstance(doc.get(key), str) or not doc[key]:
                raise AuthenticationError(f"Sign-in provider discovery is missing {key!r}")
        self._discovery = doc
        self._discovery_at = now
        return doc

    async def _jwk_set(self, *, force: bool = False) -> dict[str, Any]:
        now = time.time()
        if not force and self._jwks is not None and now - self._jwks_at < JWKS_TTL_S:
            return self._jwks
        doc = await self.discovery()
        async with self._client() as client:
            resp = await client.get(str(doc["jwks_uri"]))
        if resp.status_code != 200:
            raise AuthenticationError(f"Sign-in provider JWKS fetch failed ({resp.status_code})")
        self._jwks = dict(resp.json())
        self._jwks_at = now
        return self._jwks

    async def start(self, *, redirect_uri: str, return_to: str) -> tuple[LoginAttempt, str]:
        """Create a fresh attempt and the provider URL to send the browser to."""
        doc = await self.discovery()
        attempt = LoginAttempt(
            state=secrets.token_urlsafe(32),
            nonce=secrets.token_urlsafe(32),
            code_verifier=secrets.token_urlsafe(64),
            redirect_uri=redirect_uri,
            return_to=return_to,
        )
        query = urlencode(
            {
                "client_id": self.client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": self.scopes,
                "state": attempt.state,
                "nonce": attempt.nonce,
                "code_challenge": pkce_challenge(attempt.code_verifier),
                "code_challenge_method": "S256",
            }
        )
        endpoint = str(doc["authorization_endpoint"])
        sep = "&" if "?" in endpoint else "?"
        return attempt, f"{endpoint}{sep}{query}"

    async def finish(self, *, attempt: LoginAttempt, code: str) -> VerifiedIdentity:
        """Exchange the code (server-to-server) and verify the ID token before trusting it."""
        doc = await self.discovery()
        async with self._client() as client:
            resp = await client.post(
                str(doc["token_endpoint"]),
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": attempt.redirect_uri,
                    "client_id": self.client_id,
                    "client_secret": self._client_secret,
                    "code_verifier": attempt.code_verifier,
                },
                headers={"Accept": "application/json"},
            )
        if resp.status_code != 200:
            raise AuthenticationError(f"Sign-in code exchange failed (HTTP {resp.status_code})")
        tokens = dict(resp.json())
        id_token = tokens.get("id_token")
        if not isinstance(id_token, str) or not id_token:
            raise AuthenticationError("Sign-in provider returned no ID token")
        claims = await self._verify_id_token(
            id_token, issuer=str(doc["issuer"]), nonce=attempt.nonce
        )

        profile: dict[str, Any] = {}
        access_token = tokens.get("access_token")
        userinfo_endpoint = doc.get("userinfo_endpoint")
        if isinstance(access_token, str) and isinstance(userinfo_endpoint, str):
            try:
                async with self._client() as client:
                    info = await client.get(
                        userinfo_endpoint, headers={"Authorization": f"Bearer {access_token}"}
                    )
                if info.status_code == 200:
                    data = dict(info.json())
                    # Never let userinfo switch the person: same subject or ignore it.
                    if data.get("sub") == claims["sub"]:
                        profile = data
            except (httpx.HTTPError, ValueError):
                profile = {}

        merged = {**claims, **{k: v for k, v in profile.items() if k not in {"sub", "iss", "aud"}}}
        email = merged.get("email") if isinstance(merged.get("email"), str) else None
        return VerifiedIdentity(
            issuer=str(claims["iss"]),
            subject=str(claims["sub"]),
            email=email.strip().lower() if email else None,
            email_verified=merged.get("email_verified") is True,
            name=str(merged["name"]) if isinstance(merged.get("name"), str) else None,
            picture=str(merged["picture"]) if isinstance(merged.get("picture"), str) else None,
            roles=_extract_roles(merged, self.client_id),
            raw_claims=claims,
        )

    async def _verify_id_token(self, token: str, *, issuer: str, nonce: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Malformed ID token") from exc
        alg = header.get("alg")
        if alg not in ID_TOKEN_ALGS:
            raise AuthenticationError(f"ID token algorithm {alg!r} is not allowed")
        kid = header.get("kid")

        key = None
        for force in (False, True):
            jwks = await self._jwk_set(force=force)
            for jwk in jwks.get("keys", []):
                if not isinstance(jwk, dict):
                    continue
                if kid is not None and jwk.get("kid") != kid:
                    continue
                try:
                    key = jwt.PyJWK.from_dict(jwk, algorithm=str(alg)).key
                except jwt.PyJWTError:
                    continue
                break
            if key is not None:
                break
        if key is None:
            raise AuthenticationError("No matching signing key for ID token")

        try:
            claims = dict(
                jwt.decode(
                    token,
                    key=key,
                    algorithms=[str(alg)],
                    audience=self.client_id,
                    issuer=issuer,
                    leeway=CLOCK_SKEW_S,
                    options={"require": ["exp", "iat", "iss", "aud", "sub"]},
                )
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError(f"ID token verification failed: {exc}") from exc
        if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
            raise AuthenticationError("ID token nonce does not match this sign-in attempt")
        return claims

    async def logout_url(self, *, post_logout_redirect_uri: str) -> str | None:
        doc = await self.discovery()
        endpoint = doc.get("end_session_endpoint")
        if not isinstance(endpoint, str) or not endpoint:
            return None
        query = urlencode(
            {"client_id": self.client_id, "post_logout_redirect_uri": post_logout_redirect_uri}
        )
        sep = "&" if "?" in endpoint else "?"
        return f"{endpoint}{sep}{query}"
