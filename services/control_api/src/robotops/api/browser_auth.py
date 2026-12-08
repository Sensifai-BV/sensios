"""Browser sign-in routes, server-side sessions and first sign-in provisioning."""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from robotops.domain.errors import (
    AuthenticationError,
    ConflictError,
    PermissionDeniedError,
    QuotaExceededError,
)
from robotops.domain.models import (
    AuthenticatedPrincipal,
    OrganizationRecord,
    OrgMembershipRecord,
    OrgRole,
    PrincipalKind,
    WorkspaceKind,
    WorkspaceRecord,
)
from robotops.iam.browser_login import VerifiedIdentity
from robotops.ports.interfaces import BrowserSession

if TYPE_CHECKING:
    from robotops.api.app import ControlPlaneContainer

log = logging.getLogger(__name__)

SESSION_COOKIE = "robotops_session"
STATE_COOKIE = "robotops_oidc_state"
ATTEMPT_MAX_AGE_S = 600
CALLBACK_PATH = "/api/v1/auth/callback"
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
# Roles an identity provider may grant on first sign-in to a self-hosted install (never owner).
IDP_GRANTABLE_ROLES: tuple[OrgRole, ...] = (
    OrgRole.ADMIN,
    OrgRole.OPERATOR,
    OrgRole.REVIEWER,
    OrgRole.AUDITOR,
    OrgRole.VIEWER,
)


class SessionCookies:
    """HMAC-signed cookie values; the session id itself is random and stored server-side."""

    def __init__(self, *, secret: str, secure: bool, ttl_s: int) -> None:
        self._key = secret.encode("utf-8")
        self.secure = secure
        self.ttl_s = ttl_s

    def _mac(self, value: str) -> str:
        return hmac.new(self._key, value.encode("utf-8"), hashlib.sha256).hexdigest()

    def sign(self, value: str) -> str:
        return f"{value}.{self._mac(value)}"

    def unsign(self, cookie: str | None) -> str | None:
        if not cookie or "." not in cookie:
            return None
        value, _, mac = cookie.rpartition(".")
        if not value or not hmac.compare_digest(self._mac(value), mac):
            return None
        return value

    def set(self, response: Response, name: str, value: str, *, max_age: int, path: str) -> None:
        response.set_cookie(
            name,
            self.sign(value),
            max_age=max_age,
            path=path,
            httponly=True,
            secure=self.secure,
            samesite="lax",
        )

    def clear(self, response: Response, name: str, *, path: str) -> None:
        response.delete_cookie(name, path=path, httponly=True, secure=self.secure, samesite="lax")


def _public_base(ctr: ControlPlaneContainer, request: Request) -> str:
    if ctr.settings.public_url:
        return ctr.settings.public_url.rstrip("/")
    return str(request.base_url).rstrip("/")


def _safe_return_to(value: str | None) -> str:
    """Only same-site absolute paths; anything else goes to the overview."""
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return "/app/overview"
    parsed = urlparse(value)
    if parsed.scheme or parsed.netloc:
        return "/app/overview"
    return value[:512]


def assert_same_origin(ctr: ControlPlaneContainer, request: Request) -> None:
    """CSRF guard for cookie-authenticated state changes."""
    if request.method not in UNSAFE_METHODS:
        return
    allowed = {_public_base(ctr, request).lower()}
    allowed.add(str(request.base_url).rstrip("/").lower())
    origin = request.headers.get("origin")
    if origin:
        if origin.rstrip("/").lower() in allowed:
            return
        raise PermissionDeniedError("Cross-site request rejected (Origin does not match)")
    referer = request.headers.get("referer")
    if referer:
        parsed = urlparse(referer)
        if f"{parsed.scheme}://{parsed.netloc}".lower() in allowed:
            return
    raise PermissionDeniedError("Cross-site request rejected (missing Origin)")


async def principal_from_session(
    ctr: ControlPlaneContainer, request: Request
) -> AuthenticatedPrincipal | None:
    """Resolve the session cookie to the member's current role in the requested organization."""
    cookies = ctr.session_cookies
    if cookies is None or ctr.identity_store is None:
        return None
    session_id = cookies.unsign(request.cookies.get(SESSION_COOKIE))
    if session_id is None:
        return None
    session = await ctr.identity_store.get_session(session_id=session_id)
    if session is None:
        raise AuthenticationError("Your session has expired. Sign in again.")
    assert_same_origin(ctr, request)

    org_id = request.path_params.get("org_id") or request.headers.get("x-robotops-org")
    if not org_id:
        orgs = await ctr.tenant_repo.list_user_organizations(user_id=session.subject)
        if not orgs:
            raise PermissionDeniedError("You are not a member of any organization yet")
        org_id = orgs[0].org_id
    members = await ctr.tenant_repo.list_org_members(org_id=str(org_id))
    match = next((m for m in members if m.user_id == session.subject), None)
    if match is None or match.status != "active":
        raise PermissionDeniedError(f"You are not an active member of organization {org_id!r}")
    return AuthenticatedPrincipal(
        sub=session.subject,
        org_id=str(org_id),
        kind=PrincipalKind.USER,
        role=match.role,
        email=session.email,
        issuer=session.issuer,
    )


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:40] or "org"


async def provision_member(
    ctr: ControlPlaneContainer, identity: VerifiedIdentity
) -> list[OrganizationRecord]:
    """Make sure a verified person can reach at least one organization; return their orgs."""
    store = ctr.identity_store
    assert store is not None
    subject = identity.subject
    if identity.email and identity.email_verified:
        claimed = await store.claim_invitations(subject=subject, email=identity.email)
        if claimed:
            log.info("bound %d invitation(s) on sign-in", len(claimed))
    orgs = await ctr.tenant_repo.list_user_organizations(user_id=subject)
    if orgs:
        return orgs

    email = identity.email if identity.email and identity.email_verified else None
    member_email = email or "unverified@sign-in.invalid"
    settings = ctr.settings
    if settings.is_sensifai_hosted:
        digest = hashlib.sha256(f"{identity.issuer}|{subject}".encode()).hexdigest()[:12]
        org_id = f"org-{digest}"
        label = identity.name or (email.split("@", 1)[0] if email else "My")
        org = OrganizationRecord(
            org_id=org_id,
            slug=f"{_slugify(label)}-{digest[:6]}",
            display_name=f"{label}'s organization"[:120],
            edition="enterprise",
        )
        try:
            await ctr.tenant_repo.create_organization(
                org=org,
                owner=OrgMembershipRecord(
                    org_id=org_id, user_id=subject, email=member_email, role=OrgRole.OWNER
                ),
            )
        except ConflictError:
            pass
        for kind, name in ((WorkspaceKind.PROD, "Production"), (WorkspaceKind.SIM, "Simulation")):
            try:
                await ctr.tenant_repo.create_workspace(
                    workspace=WorkspaceRecord(
                        workspace_id=f"ws-{digest}-{kind.value}",
                        org_id=org_id,
                        slug=kind.value,
                        kind=kind,
                        display_name=name,
                    )
                )
            except ConflictError:
                pass
        if ctr.hosted is not None:
            await ctr.hosted.ensure_profile(org_id=org_id, payer_logto_id=subject)
        return await ctr.tenant_repo.list_user_organizations(user_id=subject)

    # Self-hosted: everyone who signs in joins the installation's organization.
    org_id = settings.default_org_id
    existing = await ctr.tenant_repo.get_organization(org_id=org_id)
    if existing is None:
        count = int(await ctr.tenant_repo.count_total_organizations())
        await ctr.quotas.assert_quota_allows(
            org_id=org_id, resource="orgs", current_count=count, action="org.create"
        )
        await ctr.tenant_repo.create_organization(
            org=OrganizationRecord(
                org_id=org_id,
                slug=_slugify(org_id),
                display_name=settings.default_org_display_name,
                edition=settings.edition,
            ),
            owner=OrgMembershipRecord(
                org_id=org_id, user_id=subject, email=member_email, role=OrgRole.OWNER
            ),
        )
    else:
        members = await ctr.tenant_repo.list_org_members(org_id=org_id)
        await ctr.quotas.assert_quota_allows(
            org_id=org_id, resource="users", current_count=len(members)
        )
        role = next(
            (
                r
                for r in IDP_GRANTABLE_ROLES
                if r.value in identity.roles or f"robotops:{r.value}" in identity.roles
            ),
            OrgRole.VIEWER,
        )
        await ctr.tenant_repo.add_org_member(
            member=OrgMembershipRecord(
                org_id=org_id, user_id=subject, email=member_email, role=role
            )
        )
    return await ctr.tenant_repo.list_user_organizations(user_id=subject)


def _login_config(ctr: ControlPlaneContainer) -> dict[str, Any]:
    s = ctr.settings
    return {
        "browser_sign_in": ctr.browser_login is not None,
        "provider": "sensifai" if s.is_sensifai_hosted else "oidc",
        "provider_name": "Sensifai" if s.is_sensifai_hosted else s.login_oidc_display_name,
        "login_url": "/api/v1/auth/login" if ctr.browser_login is not None else None,
        "bearer_tokens": True,
        "dev_sandbox": s.allow_insecure_local_dev_tokens and s.environment != "production",
        "deployment_mode": s.deployment_mode,
    }


def create_browser_auth_router(ctr: ControlPlaneContainer) -> APIRouter:
    router = APIRouter()

    @router.get("/api/v1/auth/config")
    async def auth_config() -> dict[str, Any]:
        return _login_config(ctr)

    @router.get("/api/v1/auth/login")
    async def login(request: Request, return_to: str | None = None) -> Response:
        if ctr.browser_login is None or ctr.identity_store is None or ctr.session_cookies is None:
            return JSONResponse(
                status_code=503,
                content={
                    "error": {
                        "code": "SIGN_IN_NOT_CONFIGURED",
                        "message": "Browser sign-in is not configured",
                    }
                },
            )
        redirect_uri = _public_base(ctr, request) + CALLBACK_PATH
        attempt, url = await ctr.browser_login.start(
            redirect_uri=redirect_uri, return_to=_safe_return_to(return_to)
        )
        await ctr.identity_store.save_login_attempt(attempt=attempt)
        response = RedirectResponse(url, status_code=302)
        ctr.session_cookies.set(
            response, STATE_COOKIE, attempt.state, max_age=ATTEMPT_MAX_AGE_S, path="/api/v1/auth"
        )
        return response

    def _fail(code: str, message: str) -> Response:
        response = RedirectResponse(f"/app/overview?sign_in_error={code}", status_code=302)
        if ctr.session_cookies is not None:
            ctr.session_cookies.clear(response, STATE_COOKIE, path="/api/v1/auth")
        log.info("browser sign-in failed: %s (%s)", code, message)
        return response

    @router.get(CALLBACK_PATH)
    async def callback(
        request: Request,
        code: str | None = None,
        state: str | None = None,
        error: str | None = None,
        error_description: str | None = None,
    ) -> Response:
        if ctr.browser_login is None or ctr.identity_store is None or ctr.session_cookies is None:
            return _fail("not_configured", "browser sign-in disabled")
        if error:
            return _fail(
                re.sub(r"[^a-z_]", "", error.lower())[:40] or "provider_error",
                error_description or error,
            )
        if not code or not state:
            return _fail("missing_code", "callback without code/state")
        bound = ctr.session_cookies.unsign(request.cookies.get(STATE_COOKIE))
        if bound is None or not hmac.compare_digest(bound, state):
            return _fail("state_mismatch", "state cookie missing or different")
        attempt = await ctr.identity_store.consume_login_attempt(
            state=state, max_age_s=ATTEMPT_MAX_AGE_S
        )
        if attempt is None:
            return _fail("expired", "unknown or expired sign-in attempt")
        try:
            identity = await ctr.browser_login.finish(attempt=attempt, code=code)
            orgs = await provision_member(ctr, identity)
        except AuthenticationError as exc:
            return _fail("verification_failed", str(exc))
        except (PermissionDeniedError, QuotaExceededError) as exc:
            return _fail("not_allowed", str(exc))

        if ctr.hosted is not None:
            for org in orgs:
                await ctr.hosted.refresh(org_id=org.org_id, force=True)

        now = datetime.now(UTC)
        session_id = secrets.token_urlsafe(32)
        await ctr.identity_store.create_session(
            session=BrowserSession(
                session_id=session_id,
                issuer=identity.issuer,
                subject=identity.subject,
                email=identity.email if identity.email_verified else None,
                name=identity.name,
                created_at=now,
                expires_at=now + timedelta(seconds=ctr.session_cookies.ttl_s),
            )
        )
        response = RedirectResponse(attempt.return_to, status_code=302)
        ctr.session_cookies.clear(response, STATE_COOKIE, path="/api/v1/auth")
        ctr.session_cookies.set(
            response, SESSION_COOKIE, session_id, max_age=ctr.session_cookies.ttl_s, path="/"
        )
        return response

    @router.get("/api/v1/auth/me")
    async def me(request: Request) -> dict[str, Any]:
        base = {"authenticated": False, "sign_in": _login_config(ctr)}
        cookies = ctr.session_cookies
        if cookies is None or ctr.identity_store is None:
            return base
        session_id = cookies.unsign(request.cookies.get(SESSION_COOKIE))
        if session_id is None:
            return base
        session = await ctr.identity_store.get_session(session_id=session_id)
        if session is None:
            return base
        orgs = await ctr.tenant_repo.list_user_organizations(user_id=session.subject)
        memberships: list[dict[str, Any]] = []
        for org in orgs:
            members = await ctr.tenant_repo.list_org_members(org_id=org.org_id)
            mine = next((m for m in members if m.user_id == session.subject), None)
            if mine is not None and mine.status == "active":
                memberships.append(
                    {
                        "org_id": org.org_id,
                        "display_name": org.display_name,
                        "role": mine.role.value,
                    }
                )
        return {
            **base,
            "authenticated": True,
            "user": {
                "subject": session.subject,
                "email": session.email,
                "name": session.name,
                "issuer": session.issuer,
            },
            "organizations": memberships,
            "active_org_id": memberships[0]["org_id"] if memberships else None,
            "session_expires_at": session.expires_at.isoformat(),
        }

    @router.post("/api/v1/auth/logout")
    async def logout(request: Request) -> Response:
        cookies = ctr.session_cookies
        end_session_url: str | None = None
        if cookies is not None and ctr.identity_store is not None:
            session_id = cookies.unsign(request.cookies.get(SESSION_COOKIE))
            if session_id is not None:
                assert_same_origin(ctr, request)
                await ctr.identity_store.delete_session(session_id=session_id)
        if ctr.browser_login is not None:
            try:
                end_session_url = await ctr.browser_login.logout_url(
                    post_logout_redirect_uri=_public_base(ctr, request) + "/"
                )
            except AuthenticationError:
                end_session_url = None
        response = JSONResponse({"logged_out": True, "end_session_url": end_session_url})
        if cookies is not None:
            cookies.clear(response, SESSION_COOKIE, path="/")
        return response

    return router
