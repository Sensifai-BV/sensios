"""Core runtime configuration for Sensifai RobotOps Control Plane."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class RobotOpsSettings(BaseSettings):
    """Environment-driven settings for Community and Enterprise Control Plane."""

    model_config = SettingsConfigDict(
        env_prefix="ROBOTOPS_",
        env_file=".env",
        extra="ignore",
    )

    @field_validator(
        "oidc_required_resource",
        "telemetry_endpoint",
        "offline_license_path",
        mode="before",
    )
    @classmethod
    def _empty_str_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    edition: Literal["community", "enterprise"] = "community"
    environment: Literal["dev", "test", "staging", "production"] = "dev"

    # Non-privileged runtime role (NOSUPERUSER NOBYPASSRLS) MUST be used here.
    database_url: str = (
        "postgresql+psycopg://robotops_app:robotops_app_dev@127.0.0.1:5432/robotops"
    )
    # Admin/migration URL used only during schema migration or role bootstrap.
    database_admin_url: str = (
        "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/robotops"
    )

    # Provider-agnostic OIDC/JWKS configuration (Keycloak / Logto / Enterprise OIDC).
    oidc_issuer: str = "http://127.0.0.1:8180/realms/robotops"
    oidc_jwks_url: str = (
        "http://127.0.0.1:8180/realms/robotops/protocol/openid-connect/certs"
    )
    oidc_audience: str = "robotops-api"
    oidc_required_resource: str | None = None
    oidc_jwks_cache_ttl_s: int = Field(default=300, ge=10, le=86400)
    oidc_http_timeout_s: float = Field(default=5.0, gt=0.1, le=30.0)

    # Community soft quotas (PROV-02: never gate safety/security/ROS1/ROS2/MCP/reconcile).
    community_max_orgs: int = Field(default=1, ge=1)
    community_max_workspaces_per_org: int = Field(default=3, ge=1)
    community_max_robots_per_org: int = Field(default=25, ge=1)
    community_max_users_per_org: int = Field(default=25, ge=1)

    # Telemetry & archive settings
    telemetry_bucket: str = "robotops-telemetry"
    telemetry_endpoint: str | None = None
    telemetry_spool_dir: str = "./var/telemetry"

    # Security & persistence defaults (NEVER fall back to in-memory in production!)
    strict_runtime_role_check: bool = True
    use_in_memory_repos: bool = False
    allow_insecure_local_dev_tokens: bool = False
    auto_migrate_on_startup: bool = False
    offline_license_path: str | None = None
    installation_id: str = "inst-local-01"
