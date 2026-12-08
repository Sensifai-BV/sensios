"""PostgreSQL identity & hosted-billing store (migration 0003_signin_marketplace)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from robotops.domain.billing import BillingProfile
from robotops.iam.browser_login import LoginAttempt
from robotops.infrastructure.db import tenant_transaction, unbound_transaction
from robotops.ports.interfaces import BrowserSession


def _sid_hash(session_id: str) -> str:
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()


def _profile_to_json(profile: BillingProfile) -> str:
    data = asdict(profile)
    for key in ("as_of", "checked_at", "last_event_at"):
        value = data.get(key)
        data[key] = value.isoformat() if isinstance(value, datetime) else None
    return json.dumps(data, default=str)


def _profile_from_json(raw: dict[str, Any]) -> BillingProfile:
    data = dict(raw)
    for key in ("as_of", "checked_at", "last_event_at"):
        value = data.get(key)
        data[key] = datetime.fromisoformat(value) if isinstance(value, str) else None
    allowed = set(BillingProfile.__dataclass_fields__)
    return BillingProfile(**{k: v for k, v in data.items() if k in allowed})


class PgIdentityStore:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sf = session_factory

    async def save_login_attempt(self, *, attempt: LoginAttempt) -> None:
        async with unbound_transaction(self._sf) as session:
            await session.execute(
                text(
                    "DELETE FROM browser_login_attempts "
                    "WHERE created_at < now() - interval '1 hour'"
                )
            )
            await session.execute(
                text(
                    "INSERT INTO browser_login_attempts "
                    "(state, nonce, code_verifier, redirect_uri, return_to, created_at) "
                    "VALUES (:state, :nonce, :cv, :ru, :rt, :ca)"
                ),
                {
                    "state": attempt.state,
                    "nonce": attempt.nonce,
                    "cv": attempt.code_verifier,
                    "ru": attempt.redirect_uri,
                    "rt": attempt.return_to,
                    "ca": datetime.fromtimestamp(attempt.created_at, tz=UTC),
                },
            )

    async def consume_login_attempt(self, *, state: str, max_age_s: int) -> LoginAttempt | None:
        async with unbound_transaction(self._sf) as session:
            row = (
                (
                    await session.execute(
                        text(
                            "DELETE FROM browser_login_attempts WHERE state = :state "
                            "RETURNING nonce, code_verifier, redirect_uri, return_to, created_at"
                        ),
                        {"state": state},
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        created: datetime = row["created_at"]
        if (datetime.now(UTC) - created).total_seconds() > max_age_s:
            return None
        return LoginAttempt(
            state=state,
            nonce=str(row["nonce"]),
            code_verifier=str(row["code_verifier"]),
            redirect_uri=str(row["redirect_uri"]),
            return_to=str(row["return_to"]),
            created_at=created.timestamp(),
        )

    async def create_session(self, *, session: BrowserSession) -> None:
        async with unbound_transaction(self._sf) as db:
            await db.execute(text("DELETE FROM browser_sessions WHERE expires_at < now()"))
            await db.execute(
                text(
                    "INSERT INTO browser_sessions (session_id_sha256, issuer, subject, email, "
                    "name, created_at, expires_at) VALUES (:sid, :iss, :sub, :email, :name, "
                    ":ca, :ea)"
                ),
                {
                    "sid": _sid_hash(session.session_id),
                    "iss": session.issuer,
                    "sub": session.subject,
                    "email": session.email,
                    "name": session.name,
                    "ca": session.created_at,
                    "ea": session.expires_at,
                },
            )

    async def get_session(self, *, session_id: str) -> BrowserSession | None:
        async with unbound_transaction(self._sf) as db:
            row = (
                (
                    await db.execute(
                        text(
                            "SELECT issuer, subject, email, name, created_at, expires_at "
                            "FROM browser_sessions WHERE session_id_sha256 = :sid "
                            "AND expires_at > now()"
                        ),
                        {"sid": _sid_hash(session_id)},
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return BrowserSession(
            session_id=session_id,
            issuer=str(row["issuer"]),
            subject=str(row["subject"]),
            email=row["email"],
            name=row["name"],
            created_at=row["created_at"],
            expires_at=row["expires_at"],
        )

    async def delete_session(self, *, session_id: str) -> None:
        async with unbound_transaction(self._sf) as db:
            await db.execute(
                text("DELETE FROM browser_sessions WHERE session_id_sha256 = :sid"),
                {"sid": _sid_hash(session_id)},
            )

    async def claim_invitations(self, *, subject: str, email: str) -> list[str]:
        async with unbound_transaction(self._sf) as db:
            rows = await db.execute(
                text("SELECT * FROM robotops_claim_invitations(:sub, :email)"),
                {"sub": subject, "email": email},
            )
            return [str(r[0]) for r in rows]

    async def get_billing_profile(self, *, org_id: str) -> BillingProfile | None:
        async with tenant_transaction(self._sf, org_id=org_id) as db:
            row = (
                await db.execute(
                    text("SELECT profile_json FROM org_billing_profiles WHERE org_id = :org"),
                    {"org": org_id},
                )
            ).first()
        if row is None:
            return None
        raw = row[0] if isinstance(row[0], dict) else json.loads(row[0])
        return _profile_from_json(raw)

    async def save_billing_profile(self, *, profile: BillingProfile) -> None:
        async with tenant_transaction(self._sf, org_id=profile.org_id) as db:
            await db.execute(
                text(
                    "INSERT INTO org_billing_profiles (org_id, payer_logto_id, profile_json, "
                    "updated_at) VALUES (:org, :payer, CAST(:pj AS JSONB), now()) "
                    "ON CONFLICT (org_id) DO UPDATE SET payer_logto_id = EXCLUDED.payer_logto_id, "
                    "profile_json = EXCLUDED.profile_json, updated_at = now()"
                ),
                {
                    "org": profile.org_id,
                    "payer": profile.payer_logto_id,
                    "pj": _profile_to_json(profile),
                },
            )

    async def orgs_for_payer(self, *, payer_logto_id: str) -> list[str]:
        async with unbound_transaction(self._sf) as db:
            rows = await db.execute(
                text("SELECT * FROM robotops_orgs_for_payer(:payer)"), {"payer": payer_logto_id}
            )
            return [str(r[0]) for r in rows]

    async def record_webhook_event(
        self, *, event_id: str, event_type: str, payload_sha256: str
    ) -> bool:
        async with unbound_transaction(self._sf) as db:
            row = (
                await db.execute(
                    text(
                        "INSERT INTO marketplace_webhook_events "
                        "(event_id, event_type, payload_sha256, status) "
                        "VALUES (:id, :type, :hash, 'processing') "
                        "ON CONFLICT (event_id) DO UPDATE SET status = 'processing', "
                        "finished_at = NULL WHERE marketplace_webhook_events.status = 'failed' "
                        "RETURNING event_id"
                    ),
                    {"id": event_id, "type": event_type, "hash": payload_sha256},
                )
            ).first()
            return row is not None

    async def finish_webhook_event(self, *, event_id: str, status: str) -> None:
        async with unbound_transaction(self._sf) as db:
            await db.execute(
                text(
                    "UPDATE marketplace_webhook_events SET status = :status, "
                    "finished_at = now() WHERE event_id = :id"
                ),
                {"id": event_id, "status": status},
            )
