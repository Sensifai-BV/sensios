# Local Dev Sandbox Quickstart

Use `--sandbox-seed` for local interactive testing, frontend Playwright acceptance suites, and MCP workflow evaluation **without external Docker dependencies**.

> **Warning:** `--sandbox-seed` activates `InMemoryTenantOrgRepository` and development tokens (`allow_insecure_local_dev_tokens=True`). `create_seeded_sandbox_app()` raises `RuntimeError` if `ROBOTOPS_ENVIRONMENT=production`. Never use sandbox mode for production robotics deployments.

## Start API & Web UI

```bash
# Terminal 1: Community Control API with seeded Alpha org + sim/prod workspaces
uv sync --all-packages --python 3.13
.venv/bin/robotops serve --host 127.0.0.1 --port 8000 --sandbox-seed

# Terminal 2: Web Console
cd web
npm ci
ROBOTOPS_API_PROXY=http://127.0.0.1:8000 npm run dev
```

Navigate to `http://127.0.0.1:5173/app/sites`, switch to the `Dev Sandbox` login tab (when sandbox seeding is enabled), and test `rob-lyrical-01`, `rob-jazzy-02`, workspace switching (`SIMULATION` / `PRODUCTION`), and SHA-256 mission approvals.
