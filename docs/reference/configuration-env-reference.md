# Environment Configuration Reference (`ROBOTOPS_*`)

Defined in [services/control_api/src/robotops/config.py](../../services/control_api/src/robotops/config.py) (`RobotOpsSettings`, env prefix `ROBOTOPS_`).

| Variable | Default (`config.py`) | Production Guidance |
|---|---|---|
| `ROBOTOPS_EDITION` | `"community"` | `"community"` or `"enterprise"` (Enterprise requires plugin in `robotops.plugins`) |
| `ROBOTOPS_ENVIRONMENT` | `"dev"` | `"dev" \| "test" \| "staging" \| "production"` (`production` rejects in-memory & sandbox tokens) |
| `ROBOTOPS_DATABASE_URL` | `postgresql+psycopg://robotops_app:...@127.0.0.1:5432/robotops` | Use non-privileged `NOSUPERUSER NOBYPASSRLS` role |
| `ROBOTOPS_DATABASE_ADMIN_URL` | `postgresql+psycopg://postgres:...@127.0.0.1:5432/robotops` | Used strictly for Alembic schema migrations & role bootstrap |
| `ROBOTOPS_STRICT_RUNTIME_ROLE_CHECK` | `True` | Must stay `true` in production (`assert_runtime_role_not_bypass_rls`) |
| `ROBOTOPS_USE_IN_MEMORY_REPOS` | `False` | Forbidden (`RuntimeError`) when `environment="production"` |
| `ROBOTOPS_ALLOW_INSECURE_LOCAL_DEV_TOKENS` | `False` | Forbidden (`RuntimeError`) when `environment="production"` |
| `ROBOTOPS_OIDC_ISSUER` | `http://127.0.0.1:8180/realms/robotops` | Set to customer Keycloak / OIDC issuer URI |
| `ROBOTOPS_OIDC_JWKS_URL` | `http://127.0.0.1:8180/.../certs` | Internal reachable JWKS endpoint |
| `ROBOTOPS_OIDC_AUDIENCE` | `"robotops-api"` | Verified against JWT `aud` claim |
| `ROBOTOPS_OIDC_REQUIRED_RESOURCE` | `None` | Optional RFC 8707 resource indicator check |
| `ROBOTOPS_COMMUNITY_MAX_ORGS` | `1` | Soft limit (`402` above cap; safety actions exempt) |
| `ROBOTOPS_COMMUNITY_MAX_WORKSPACES_PER_ORG` | `3` | Soft limit per org in Community Edition |
| `ROBOTOPS_COMMUNITY_MAX_ROBOTS_PER_ORG` | `25` | Soft limit per org in Community Edition |
| `ROBOTOPS_COMMUNITY_MAX_USERS_PER_ORG` | `25` | Soft limit per org in Community Edition |
| `ROBOTOPS_TELEMETRY_ENDPOINT` | `None` | S3 HTTP endpoint (e.g. `http://seaweedfs:8333`); falls back to local spool POSIX if unset |
| `ROBOTOPS_TELEMETRY_BUCKET` | `"robotops-telemetry"` | S3 bucket name for org-prefixed MCAP objects |
| `ROBOTOPS_TELEMETRY_SPOOL_DIR` | `"./var/telemetry"` | Local spool root directory |
| `ROBOTOPS_AUTO_MIGRATE_ON_STARTUP` | `False` | Recommended `false` in multi-replica clusters (`migrate` Compose service runs Alembic once) |
| `ROBOTOPS_INSTALLATION_ID` | `"inst-local-01"` | Expected cluster `installation_id` bound into Enterprise `.lic.jws` licenses |
| `ROBOTOPS_OFFLINE_LICENSE_PATH` | `None` | Path to offline `.lic.jws` bundle (Enterprise plugin only) |
| `ROBOTOPS_DEPLOYMENT_MODE` | `"self_hosted"` | `self_hosted` (Community, or Enterprise with an offline licence) or `sensifai_hosted` (Enterprise operated by Sensifai: Logto sign-in + Marketplace subscriptions) |
| `ROBOTOPS_LOGIN_OIDC_ENDPOINT` | `None` | Browser sign-in issuer base, e.g. `https://auth.sensifai.com`; discovery at `/oidc/.well-known/openid-configuration`. Any OIDC provider works when self-hosted |
| `ROBOTOPS_LOGIN_OIDC_DISCOVERY_URL` | derived | Override the discovery document URL for non-Logto providers |
| `ROBOTOPS_LOGIN_OIDC_CLIENT_ID` / `_CLIENT_SECRET` | `None` | Confidential "traditional web" client (authorization code + PKCE); the secret stays server-side |
| `ROBOTOPS_LOGIN_OIDC_SCOPES` | `"openid profile email"` | Requested scopes |
| `ROBOTOPS_LOGIN_OIDC_DISPLAY_NAME` | `"single sign-on"` | Label on the "Continue with …" button |
| `ROBOTOPS_PUBLIC_URL` | `None` | External origin; redirect URI is `{PUBLIC_URL}/api/v1/auth/callback`. Required with sign-in in staging/production |
| `ROBOTOPS_SESSION_SECRET` | random in dev | 32+ characters; signs the `robotops_session` cookie. Required with sign-in in staging/production |
| `ROBOTOPS_SESSION_TTL_S` | `28800` | Browser session lifetime |
| `ROBOTOPS_DEFAULT_ORG_ID` / `_DISPLAY_NAME` | `"org-default"` | Self-hosted sign-in: organization new users join (the first user becomes owner) |
| `ROBOTOPS_GATEKEEPER_BASE_URL` / `_API_KEY` / `_WEBHOOK_SECRET` | `None` | Sensifai-hosted only: Marketplace subscription reads (`smp_live_…`) and `Sensifai-Signature` webhook verification (`whsec_…`) |
| `ROBOTOPS_MARKETPLACE_APP_ID` | `None` | Sensifai-hosted only: Marketplace application ID |
| `ROBOTOPS_MARKETPLACE_PLAN_MAP_JSON` | `"{}"` | Sensifai-hosted only: `{"<price_model_id>": "<plan_code>"}` |
| `ROBOTOPS_SUBSCRIPTION_REFRESH_S` / `_MAX_STALE_S` | `900` / `604800` | Sensifai-hosted only: subscription re-read interval and how long the last known status is trusted when Gatekeeper is unreachable |
| `NO_PROXY` | — | Include `127.0.0.1,localhost` where HTTP proxies are configured in shell environments |

Edge Gateway (`robotops-edge`) and Adapter containers also recognize `ROBOTOPS_GATEWAY_ID`, `ROBOTOPS_ORG_ID`, `ROBOTOPS_SITE_ID`, `ROBOTOPS_UPSTREAM_URL`, `ROBOTOPS_ADAPTER_URL`, `ROBOTOPS_ROBOT_ID`, `ROBOTOPS_ROS_DISTRO`, `ROS_DOMAIN_ID`, `ROBOTOPS_USE_SIM_TIME`, and `ROBOTOPS_MUX_CMD_TOPIC`.
