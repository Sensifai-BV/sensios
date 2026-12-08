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
| `NO_PROXY` | — | Include `127.0.0.1,localhost` where HTTP proxies are configured in shell environments |

Edge Gateway (`robotops-edge`) and Adapter containers also recognize `ROBOTOPS_GATEWAY_ID`, `ROBOTOPS_ORG_ID`, `ROBOTOPS_SITE_ID`, `ROBOTOPS_UPSTREAM_URL`, `ROBOTOPS_ADAPTER_URL`, `ROBOTOPS_ROBOT_ID`, `ROBOTOPS_ROS_DISTRO`, `ROS_DOMAIN_ID`, `ROBOTOPS_USE_SIM_TIME`, and `ROBOTOPS_MUX_CMD_TOPIC`.
