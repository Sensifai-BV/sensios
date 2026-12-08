"""Provider-agnostic OIDC / JWKS bearer token verifier (Keycloak, Logto RFC 8707, OIDC)."""

from __future__ import annotations

import time
from typing import Any

import httpx
import jwt

from robotops.domain.errors import AuthenticationError
from robotops.domain.models import AuthenticatedPrincipal, OrgRole, PrincipalKind
from robotops_contracts import RiskClass

ALLOWED_JWT_ALGS: tuple[str, ...] = ("RS256", "ES256", "EdDSA")


def _extract_org_role(claims: dict[str, Any]) -> OrgRole:
    raw_role = claims.get("robotops_role")
    if isinstance(raw_role, str):
        try:
            return OrgRole(raw_role.lower())
        except ValueError:
            pass
    realm_access = claims.get("realm_access")
    if isinstance(realm_access, dict):
        roles = realm_access.get("roles")
        if isinstance(roles, list):
            for candidate in (
                OrgRole.OWNER,
                OrgRole.ADMIN,
                OrgRole.OPERATOR,
                OrgRole.REVIEWER,
                OrgRole.AUDITOR,
                OrgRole.VIEWER,
            ):
                if candidate.value in roles or f"robotops:{candidate.value}" in roles:
                    return candidate
    return OrgRole.VIEWER


def _extract_str_set(value: Any) -> frozenset[str]:
    if isinstance(value, (list, tuple, set, frozenset)):
        return frozenset(str(x) for x in value if isinstance(x, str) and x)
    if isinstance(value, str) and value.strip():
        return frozenset(part.strip() for part in value.split(",") if part.strip())
    return frozenset()


class OIDCJWKSVerifier:
    """Verifies bearer JWTs via cached JWKS using strict asymmetric algs and trust_env=False."""

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_url: str | None = None,
        required_resource: str | None = None,
        jwks_cache_ttl_s: int = 300,
        http_timeout_s: float = 5.0,
        static_jwks: dict[str, Any] | None = None,
    ) -> None:
        self._issuer = issuer.rstrip("/")
        self._audience = audience
        self._jwks_url = jwks_url
        req_res = required_resource.strip() if required_resource is not None else ""
        self._required_resource = req_res or None
        self._ttl_s = jwks_cache_ttl_s
        self._timeout_s = http_timeout_s
        self._static_jwks = static_jwks
        self._cached_jwks: dict[str, Any] | None = static_jwks
        self._cached_at: float = 0.0

    async def _fetch_jwks(self, *, force_refresh: bool = False) -> dict[str, Any]:
        if self._static_jwks is not None:
            return self._static_jwks
        now = time.monotonic()
        if (
            not force_refresh
            and self._cached_jwks is not None
            and (now - self._cached_at) < self._ttl_s
        ):
            return self._cached_jwks
        if not self._jwks_url:
            raise AuthenticationError("JWKS endpoint is not configured")
        try:
            async with httpx.AsyncClient(
                trust_env=False,
                timeout=self._timeout_s,
            ) as client:
                resp = await client.get(self._jwks_url)
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            raise AuthenticationError(f"Failed to fetch OIDC JWKS: {exc}") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("keys"), list):
            raise AuthenticationError("Malformed JWKS document returned by OIDC provider")
        self._cached_jwks = payload
        self._cached_at = now
        return payload

    async def _resolve_signing_key(self, token: str) -> Any:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise AuthenticationError(f"Malformed JWT header: {exc}") from exc

        alg = header.get("alg")
        if alg not in ALLOWED_JWT_ALGS:
            raise AuthenticationError(f"Disallowed JWT signing algorithm: {alg!r}")

        kid = header.get("kid")
        for force_refresh in (False, True):
            jwks_dict = await self._fetch_jwks(force_refresh=force_refresh)
            jwk_set = jwt.PyJWKSet.from_dict(jwks_dict)
            if kid is not None:
                for key in jwk_set.keys:
                    if key.key_id == kid:
                        return key.key
            elif len(jwk_set.keys) == 1:
                return jwk_set.keys[0].key
            if self._static_jwks is not None:
                break
        raise AuthenticationError(f"No matching JWKS key found for kid={kid!r}")

    async def verify_bearer_token(self, token: str) -> AuthenticatedPrincipal:
        if not token or not token.strip():
            raise AuthenticationError("Empty bearer token")
        raw = token.removeprefix("Bearer ").strip()
        signing_key = await self._resolve_signing_key(raw)
        try:
            claims: dict[str, Any] = jwt.decode(
                raw,
                key=signing_key,
                algorithms=list(ALLOWED_JWT_ALGS),
                audience=self._audience,
                options={
                    "require": ["sub", "exp", "iss", "aud"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iss": False,
                    "verify_aud": True,
                },
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError(f"Invalid bearer token: {exc}") from exc

        token_iss = str(claims.get("iss", "")).rstrip("/")
        if token_iss != self._issuer:
            raise AuthenticationError(
                f"Issuer mismatch: expected {self._issuer!r}, got {token_iss!r}"
            )

        if self._required_resource is not None:
            resource_claim = claims.get("resource") or claims.get("aud")
            allowed_resources = (
                set(resource_claim)
                if isinstance(resource_claim, list)
                else {str(resource_claim)}
            )
            if self._required_resource not in allowed_resources:
                raise AuthenticationError("Token missing required RFC 8707 resource claim")

        org_id = (
            claims.get("org_id")
            or claims.get("organization_id")
            or claims.get("robotops_org_id")
        )
        if not isinstance(org_id, str) or len(org_id.strip()) < 2:
            raise AuthenticationError("Token missing valid tenant org_id claim")

        kind_raw = str(claims.get("principal_kind", PrincipalKind.USER.value))
        try:
            kind = PrincipalKind(kind_raw)
        except ValueError as exc:
            raise AuthenticationError(f"Unsupported principal_kind: {kind_raw!r}") from exc

        role = _extract_org_role(claims)
        delegated_role: OrgRole | None = None
        if isinstance(claims.get("delegated_role"), str):
            try:
                delegated_role = OrgRole(str(claims["delegated_role"]).lower())
            except ValueError as exc:
                raise AuthenticationError("Invalid delegated_role claim") from exc

        max_risk_raw = str(claims.get("max_risk_class", RiskClass.DESTRUCTIVE.value))
        try:
            max_risk_class = RiskClass(max_risk_raw)
        except ValueError as exc:
            raise AuthenticationError(f"Invalid max_risk_class: {max_risk_raw!r}") from exc

        return AuthenticatedPrincipal(
            sub=str(claims["sub"]),
            org_id=org_id.strip(),
            kind=kind,
            role=role,
            email=claims.get("email") if isinstance(claims.get("email"), str) else None,
            delegated_user_id=(
                claims.get("delegated_user_id")
                if isinstance(claims.get("delegated_user_id"), str)
                else None
            ),
            agent_id=(
                claims.get("agent_id") if isinstance(claims.get("agent_id"), str) else None
            ),
            allowed_workspace_ids=_extract_str_set(claims.get("workspace_scope")),
            allowed_site_ids=_extract_str_set(claims.get("site_scope")),
            allowed_capabilities=_extract_str_set(claims.get("capability_scope")),
            max_risk_class=max_risk_class,
            issuer=token_iss,
            audience=self._audience,
            token_jti=claims.get("jti") if isinstance(claims.get("jti"), str) else None,
            delegated_role=delegated_role,
        )
