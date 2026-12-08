# Contributing to SensiOS Community Core

Thank you for contributing to **Sensifai SensiOS** (`One Platform. Every Robot.`).

By participating, you agree to follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). **Do not report security vulnerabilities in public issues.** Follow [SECURITY.md](SECURITY.md) instead.

## Scope & Open-Core Boundary

- `Sensifai-BV/sensios` hosts the Community Core (`packages/`, `sdk/`, `services/`, `adapters/`, `web/`, Community `deploy/`).
- Proprietary Enterprise modules belong strictly in the private repository `Sensifai-BV/sensios-enterprise`.
- Never introduce `robotops_enterprise` imports, GPL-3.0 / AGPL-3.0 runtime dependencies, proprietary UI assets, binary model weights, or secrets. See [docs/legal/open-core-boundary.md](docs/legal/open-core-boundary.md) and [docs/legal/licensing-matrix.md](docs/legal/licensing-matrix.md).

## Developer Setup

Requirements: Python 3.13 (or 3.14), `uv` 0.13+, Node.js 24+, and Docker (optional for PostgreSQL 17, SeaweedFS S3, Keycloak, and live ROS container tests).

```bash
uv sync --all-packages --python 3.13
.venv/bin/ruff check packages sdk services adapters tests scripts
.venv/bin/mypy --strict packages sdk services adapters/ros2/src adapters/ros1_noetic/src adapters/fleet/src tests scripts
.venv/bin/pytest tests/unit -v
python3 scripts/check_boundaries.py
python3 scripts/check_docs.py
```

### Web Console & E2E Tests

```bash
cd web
npm ci
npm run build
npx playwright install chromium
npm run test:e2e
```

## Coding & Documentation Standards

- **Compatibility first:** Preserve public identifiers (`robotops`, `robotops_contracts`, `/api/v1/...`, ROS 1 HTTP paths) unless executing an approved migration plan.
- **No status overclaims:** Follow [docs/README.md](docs/README.md) rules — every documented capability uses only `VERIFIED`, `IMPLEMENTED`, `EXPERIMENTAL`, `PLANNED`, `BLOCKED`, or `NOT SUPPORTED`, linked to observable code or executable tests.
- **Safety discipline:** Keep software strictly above physical Zone 3 safety PLCs and hardwired E-stops; never add automatic retries on non-idempotent `OUTCOME_UNKNOWN` transitions.
