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
        "login_oidc_endpoint",
        "login_oidc_discovery_url",
        "login_oidc_client_id",
        "login_oidc_client_secret",
        "public_url",
        "session_secret",
        "gatekeeper_base_url",
        "gatekeeper_api_key",
        "marketplace_app_id",
        "marketplace_url",
        "gatekeeper_webhook_secret",
        mode="before",
    )
    @classmethod
    def _empty_str_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    edition: Literal["community", "enterprise"] = "community"
    # self_hosted: Community or Enterprise run by the customer (generic OIDC / offline licence).
    # sensifai_hosted: Enterprise operated by Sensifai (Logto sign-in + Gatekeeper subscription).
    deployment_mode: Literal["self_hosted", "sensifai_hosted"] = "self_hosted"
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

    # Browser sign-in (OIDC authorization code + PKCE, server is the confidential client).
    # Sensifai-hosted: Logto at https://auth.sensifai.com (prod) / https://auth-dev.sensifai.com.
    login_oidc_endpoint: str | None = None
    login_oidc_discovery_url: str | None = None
    login_oidc_client_id: str | None = None
    login_oidc_client_secret: str | None = None
    login_oidc_scopes: str = "openid profile email"
    login_oidc_display_name: str = "single sign-on"
    public_url: str | None = None
    session_secret: str | None = None
    session_ttl_s: int = Field(default=8 * 3600, ge=300, le=7 * 86400)
    # Self-hosted: organization that people who sign in for the first time join.
    default_org_id: str = "org-default"
    default_org_display_name: str = "My organization"

    # Sensifai Gatekeeper / Marketplace (sensifai_hosted only).
    gatekeeper_base_url: str | None = None
    gatekeeper_api_key: str | None = None
    gatekeeper_webhook_secret: str | None = None
    gatekeeper_http_timeout_s: float = Field(default=10.0, gt=0.5, le=60.0)
    marketplace_app_id: str | None = None
    marketplace_url: str | None = None
    marketplace_plan_map_json: str = "{}"
    subscription_refresh_s: int = Field(default=900, ge=15, le=86400)
    subscription_max_stale_s: int = Field(default=7 * 86400, ge=3600, le=30 * 86400)

    @property
    def login_oidc_enabled(self) -> bool:
        return bool(
            (self.login_oidc_endpoint or self.login_oidc_discovery_url)
            and self.login_oidc_client_id
            and self.login_oidc_client_secret
        )

    @property
    def is_sensifai_hosted(self) -> bool:
        return self.deployment_mode == "sensifai_hosted"

    def login_discovery_url(self) -> str | None:
        if self.login_oidc_discovery_url:
            return self.login_oidc_discovery_url
        if self.login_oidc_endpoint:
            return self.login_oidc_endpoint.rstrip("/") + "/oidc/.well-known/openid-configuration"
        return None

    def marketplace_listing_url(self) -> str | None:
        if self.marketplace_url:
            return self.marketplace_url
        if self.marketplace_app_id:
            return f"https://sensifai.com/marketplace/spi-{self.marketplace_app_id}"
        return None

    def validate_deployment(self) -> None:
        """Fail fast on settings that would weaken sign-in or billing for the chosen mode."""
        problems: list[str] = []
        if self.is_sensifai_hosted:
            if self.edition != "enterprise":
                problems.append(
                    "ROBOTOPS_DEPLOYMENT_MODE=sensifai_hosted requires edition=enterprise"
                )
            if not self.login_oidc_enabled:
                problems.append(
                    "sensifai_hosted requires ROBOTOPS_LOGIN_OIDC_ENDPOINT, "
                    "ROBOTOPS_LOGIN_OIDC_CLIENT_ID and ROBOTOPS_LOGIN_OIDC_CLIENT_SECRET"
                )
            if self.environment in {"staging", "production"}:
                for name in (
                    "gatekeeper_base_url",
                    "gatekeeper_api_key",
                    "gatekeeper_webhook_secret",
                    "marketplace_app_id",
                    "public_url",
                ):
                    if not getattr(self, name):
                        problems.append(f"sensifai_hosted requires ROBOTOPS_{name.upper()}")
        if self.gatekeeper_api_key and not self.gatekeeper_api_key.startswith("smp_live_"):
            problems.append("ROBOTOPS_GATEKEEPER_API_KEY must start with smp_live_")
        if self.login_oidc_enabled and self.environment in {"staging", "production"}:
            if not self.public_url:
                problems.append("Browser sign-in requires ROBOTOPS_PUBLIC_URL")
            if not self.session_secret or len(self.session_secret) < 32:
                problems.append("Browser sign-in requires ROBOTOPS_SESSION_SECRET (32+ chars)")
        if problems:
            raise RuntimeError("; ".join(problems))
