"""In-memory identity & hosted-billing store (dev sandbox and tests only)."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from robotops.domain.billing import BillingProfile
from robotops.domain.models import OrgMembershipRecord
from robotops.iam.browser_login import LoginAttempt
from robotops.infrastructure.memory_repositories import InMemoryTenantOrgRepository
from robotops.ports.interfaces import BrowserSession


def invitation_user_id(email: str) -> str:
    return f"invite:{email.strip().lower()}"


class InMemoryIdentityStore:
    def __init__(self, tenant_repo: InMemoryTenantOrgRepository | None = None) -> None:
        self._tenant_repo = tenant_repo
        self._attempts: dict[str, LoginAttempt] = {}
        self._sessions: dict[str, BrowserSession] = {}
        self._profiles: dict[str, BillingProfile] = {}
        self._webhooks: dict[str, str] = {}

    async def save_login_attempt(self, *, attempt: LoginAttempt) -> None:
        now = time.time()
        self._attempts = {k: v for k, v in self._attempts.items() if now - v.created_at < 3600}
        self._attempts[attempt.state] = attempt

    async def consume_login_attempt(self, *, state: str, max_age_s: int) -> LoginAttempt | None:
        attempt = self._attempts.pop(state, None)
        if attempt is None or time.time() - attempt.created_at > max_age_s:
            return None
        return attempt

    async def create_session(self, *, session: BrowserSession) -> None:
        self._sessions[session.session_id] = session

    async def get_session(self, *, session_id: str) -> BrowserSession | None:
        sess = self._sessions.get(session_id)
        if sess is None:
            return None
        if sess.expires_at <= datetime.now(UTC):
            self._sessions.pop(session_id, None)
            return None
        return sess

    async def delete_session(self, *, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    async def claim_invitations(self, *, subject: str, email: str) -> list[str]:
        repo = self._tenant_repo
        if repo is None:
            return []
        placeholder = invitation_user_id(email)
        claimed: list[str] = []
        for (org_id, uid), mem in list(repo.org_members.items()):
            if uid != placeholder or mem.status != "invited":
                continue
            if (org_id, subject) in repo.org_members:
                repo.org_members.pop((org_id, uid))
                continue
            repo.org_members.pop((org_id, uid))
            repo.org_members[(org_id, subject)] = OrgMembershipRecord(
                org_id=org_id,
                user_id=subject,
                email=mem.email,
                role=mem.role,
                status="active",
                created_at=mem.created_at,
            )
            claimed.append(org_id)
        return claimed

    async def get_billing_profile(self, *, org_id: str) -> BillingProfile | None:
        return self._profiles.get(org_id)

    async def save_billing_profile(self, *, profile: BillingProfile) -> None:
        self._profiles[profile.org_id] = profile

    async def orgs_for_payer(self, *, payer_logto_id: str) -> list[str]:
        return sorted(o for o, p in self._profiles.items() if p.payer_logto_id == payer_logto_id)

    async def record_webhook_event(
        self, *, event_id: str, event_type: str, payload_sha256: str
    ) -> bool:
        status = self._webhooks.get(event_id)
        if status is not None and status != "failed":
            return False
        self._webhooks[event_id] = "processing"
        return True

    async def finish_webhook_event(self, *, event_id: str, status: str) -> None:
        self._webhooks[event_id] = status
