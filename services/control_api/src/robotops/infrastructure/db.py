"""SQLAlchemy async session management, strict NOBYPASSRLS verification, and RLS binding."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from robotops.domain.errors import CrossTenantAccessError
from robotops.iam.isolation import assert_rls_context_bound


def create_app_engine(database_url: str) -> AsyncEngine:
    """Create async SQLAlchemy engine using psycopg3 driver."""
    return create_async_engine(database_url, pool_pre_ping=True)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create async session factory with expire_on_commit=False."""
    return async_sessionmaker(engine, expire_on_commit=False)


async def assert_runtime_role_not_bypass_rls(engine: AsyncEngine) -> tuple[str, bool, bool]:
    """Verify PostgreSQL runtime role is NOSUPERUSER and NOBYPASSRLS (RLS guard)."""
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT current_user, r.rolsuper, r.rolbypassrls "
                    "FROM pg_roles r WHERE r.rolname = current_user"
                )
            )
        ).one()
    role_name, is_super, is_bypass = str(row[0]), bool(row[1]), bool(row[2])
    if is_super or is_bypass:
        raise RuntimeError(
            f"Unsafe PostgreSQL runtime role {role_name!r}: "
            f"rolsuper={is_super}, rolbypassrls={is_bypass}. "
            "Runtime database_url MUST use a NOSUPERUSER NOBYPASSRLS role."
        )
    return role_name, is_super, is_bypass


@asynccontextmanager
async def tenant_transaction(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    org_id: str,
) -> AsyncIterator[AsyncSession]:
    """Open a transaction and bind `app.current_org_id` locally for PostgreSQL RLS."""
    clean_org = assert_rls_context_bound(org_id)
    async with session_factory() as session:
        async with session.begin():
            await session.execute(
                text("SELECT set_config('app.current_org_id', :org_id, true)"),
                {"org_id": clean_org},
            )
            yield session


@asynccontextmanager
async def unbound_transaction(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Open a transaction explicitly WITHOUT setting `app.current_org_id` (fail-closed test)."""
    async with session_factory() as session:
        async with session.begin():
            await session.execute(
                text("SELECT set_config('app.current_org_id', '', true)")
            )
            yield session


def raise_if_cross_tenant_db_error(exc: Exception) -> None:
    """Translate PostgreSQL RLS / composite-FK errors into clean CrossTenantAccessError."""
    msg = str(exc)
    if "row-level security policy" in msg or "42501" in msg:
        raise CrossTenantAccessError("Blocked by PostgreSQL Row-Level Security policy") from exc
