# REST / OpenAPI Route Reference

All routes exposed by [services/control_api/src/robotops/api/app.py](../../services/control_api/src/robotops/api/app.py):

## System & Edition Metadata
- `GET /healthz` — Process liveness check
- `GET /readyz` — Readiness check verifying PostgreSQL persistence mode
- `GET /api/v1/meta/edition` — Active edition (`community` | `enterprise`), environment, and contract version

## Organizations, Workspaces, Sites, Teams, Members & AI Agents
- `GET /api/v1/orgs` · `POST /api/v1/orgs` · `GET /api/v1/orgs/{org_id}`
- `GET /api/v1/orgs/{org_id}/workspaces` · `POST /api/v1/orgs/{org_id}/workspaces`
- `GET /api/v1/orgs/{org_id}/sites` · `POST /api/v1/orgs/{org_id}/sites`
- `GET /api/v1/orgs/{org_id}/teams` · `POST /api/v1/orgs/{org_id}/teams` · `POST /api/v1/orgs/{org_id}/teams/{team_id}/members`
- `GET /api/v1/orgs/{org_id}/members` · `POST /api/v1/orgs/{org_id}/members` · `PATCH /api/v1/orgs/{org_id}/members/{user_id}` · `DELETE /api/v1/orgs/{org_id}/members/{user_id}`
- `GET /api/v1/orgs/{org_id}/agents` · `POST /api/v1/orgs/{org_id}/agents` · `POST /api/v1/orgs/{org_id}/agents/{agent_id}/revoke`

## Robots, Adapter Endpoints & Emergency Stop
- `GET /api/v1/orgs/{org_id}/robots` · `POST /api/v1/orgs/{org_id}/robots` · `GET /api/v1/orgs/{org_id}/robots/{robot_id}`
- `PUT /api/v1/orgs/{org_id}/robots/{robot_id}/adapter-endpoint`
- `POST /api/v1/orgs/{org_id}/robots/{robot_id}/probe`
- `POST /api/v1/orgs/{org_id}/robots/{robot_id}/estop` · `POST /api/v1/orgs/{org_id}/robots/{robot_id}/estop/clear`

## Missions (16-State FSM), Approvals, Reconciliation & Evidence
- `GET /api/v1/orgs/{org_id}/missions` · `POST /api/v1/orgs/{org_id}/missions` · `GET /api/v1/orgs/{org_id}/missions/{mission_id}`
- `GET /api/v1/orgs/{org_id}/missions/{mission_id}/evidence`
- `POST /api/v1/orgs/{org_id}/missions/{mission_id}/approve`
- `POST /api/v1/orgs/{org_id}/missions/{mission_id}/dispatch`
- `POST /api/v1/orgs/{org_id}/missions/{mission_id}/retry`
- `POST /api/v1/orgs/{org_id}/missions/{mission_id}/cancel`
- `POST /api/v1/orgs/{org_id}/missions/{mission_id}/reconcile`

## Telemetry (MCAP), Simulation, Edge Sync, Diagnostics, Audit & Entitlements
- `GET /api/v1/orgs/{org_id}/telemetry` · `POST /api/v1/orgs/{org_id}/telemetry/record` · `GET /api/v1/orgs/{org_id}/telemetry/{artifact_id}/messages`
- `GET /api/v1/orgs/{org_id}/sim/runs` · `POST /api/v1/orgs/{org_id}/sim/runs` · `POST /api/v1/orgs/{org_id}/sim/validate-weights`
- `GET /api/v1/orgs/{org_id}/edge/gateways` · `POST /api/v1/edge/sync`
- `GET /api/v1/orgs/{org_id}/diagnostics`
- `GET /api/v1/orgs/{org_id}/audit` · `GET /api/v1/orgs/{org_id}/audit/verify`
- `GET /api/v1/orgs/{org_id}/entitlements`
- `GET /api/v1/orgs/{org_id}/events/stream` (Org-isolated SSE)

## Enterprise Extension Endpoints (`403` Under Community Core)
- `GET /api/v1/orgs/{org_id}/enterprise/status`
- `POST /api/v1/orgs/{org_id}/enterprise/license`
- `POST /api/v1/orgs/{org_id}/enterprise/billing/webhook`
- `POST /api/v1/orgs/{org_id}/enterprise/scim/users`
