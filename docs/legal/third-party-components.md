# Third-Party Components Inventory

This inventory reflects verified runtime and build dependencies inside `Sensifai-BV/sensios`. Full resolved package versions live in `uv.lock`, [deploy/requirements.community.txt](../../deploy/requirements.community.txt), and [web/package-lock.json](../../web/package-lock.json).

## 1. Python Dependencies Observed in Environment & Lockfile

- **Permissive Core Web/Schema/Security:** `fastapi` (`MIT`), `uvicorn` (`BSD-3-Clause`), `starlette` (`BSD-3-Clause`), `sse-starlette` (`BSD-3-Clause`), `pydantic` (`MIT`), `pydantic-settings` (`MIT`), `mcp` (`2.3.0`, `MIT`), `httpx` (`BSD-3-Clause`), `PyJWT` (`MIT`), `cryptography` (`Apache-2.0 OR BSD-3-Clause`), `mcap` (`MIT`), `sqlalchemy` (`MIT`), `alembic` (`MIT`), `structlog` (`MIT OR Apache-2.0`), `opentelemetry-api` (`Apache-2.0`).
- **Weak-Copyleft / File-Level:**
  - `psycopg` & `psycopg-binary` (`3.3.10`): **`LGPL-3.0-only`**. Used solely as the standard PostgreSQL database driver via SQLAlchemy (`async`). Binary wheel distribution (`psycopg-binary`) warrants explicit legal sign-off in commercial container distributions.
  - `certifi`, `fqdn`, `pathspec`, `hypothesis`: **`MPL-2.0`**.
- **Excluded CopyLeft / Incompatible Dependencies:** `phonemizer` (`GPL-3.0`), `espeak-ng` (`GPL-3.0`), archived `MinIO CE`, `Garage` (`AGPL-3.0`), `Zitadel` (`AGPL-3.0`). Verified absent via [scripts/check_boundaries.py](../../scripts/check_boundaries.py).

## 2. Frontend (`web/`) Runtime Dependencies

Verified from `web/package-lock.json` (`dev: false` entries): `react`, `react-dom`, `react-router-dom`, `tailwindcss`, `@tailwindcss/vite` (`MIT`), and `lucide-react` (`ISC`). Zero GPL/AGPL runtime dependencies (`npm audit --omit=dev` verified zero vulnerabilities in RC1 baseline). Dev/test dependencies (`@playwright/test`, `@axe-core/playwright`) include `MPL-2.0`, `Apache-2.0`, `MIT`, and `BSD-3-Clause` development packages omitted from the production nginx image built by [deploy/Dockerfile.web](../../deploy/Dockerfile.web).

## 3. Infrastructure & External Images

- `postgres:17-alpine` — PostgreSQL License.
- `chrislusf/seaweedfs:latest` — Apache-2.0 core.
- `quay.io/keycloak/keycloak:26.8.2` — Apache-2.0.
- `ros:lyrical-ros-base`, `ros:jazzy-ros-base`, `ros:humble-ros-base` — Upstream OSRF ROS 2 images (Apache-2.0/BSD ecosystem).
- `ros:noetic-ros-base` — Isolated ROS 1 Noetic image only (Noetic reached EOL May 2025; zero `rospy` installed in Control Plane).

For formal notice listings see [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md).
