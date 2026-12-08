# Development Setup

## Requirements

- **Python:** `3.13` or `3.14` (`uv` package manager)
- **Node.js:** `24.x` (`npm ci` for `web/`)
- **Docker:** Optional locally for PostgreSQL 17, SeaweedFS S3, Keycloak, ROS 2 (`Lyrical`, `Jazzy`), ROS 1 (`Noetic`), and headless simulation container checks

## Python Workspace Bootstrap

```bash
uv sync --all-packages --python 3.13
.venv/bin/ruff check packages sdk services adapters tests scripts
.venv/bin/mypy --strict packages sdk services adapters/ros2/src adapters/ros1_noetic/src adapters/fleet/src tests scripts
```

## Web Console Bootstrap

```bash
cd web
npm ci
npm run build
```

## Lockfile & Runtime Requirements Export

Whenever `pyproject.toml` dependencies change, regenerate both `uv.lock` and [deploy/requirements.community.txt](../../deploy/requirements.community.txt):

```bash
uv lock
uv export --no-dev --no-hashes --package robotops-control --no-emit-workspace -o deploy/requirements.community.txt
```
