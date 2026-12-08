#!/usr/bin/env bash
# Verified PostgreSQL 17 + SeaweedFS S3 + Spool Restore for Sensifai RobotOps Compose stacks.
set -euo pipefail

if [ "$#" -lt 3 ]; then
  echo "Usage: $0 <compose-project> <compose-file> <backup-dir> [env-file]" >&2
  exit 2
fi

PROJECT="$1"
COMPOSE_FILE="$2"
BACKUP_DIR="$3"
ENV_FILE="${4:-}"
if [ -z "$ENV_FILE" ] && [ -f "$(dirname "$COMPOSE_FILE")/.env" ]; then
  ENV_FILE="$(dirname "$COMPOSE_FILE")/.env"
fi

compose() {
  if [ -n "$ENV_FILE" ]; then
    docker compose -p "$PROJECT" --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
  else
    docker compose -p "$PROJECT" -f "$COMPOSE_FILE" "$@"
  fi
}

echo "[restore] Verifying SHA-256 checksums in ${BACKUP_DIR}..."
(cd "$BACKUP_DIR" && sha256sum -c SHA256SUMS)

echo "[restore] Ensuring base stateful services are running..."
compose up -d --no-deps postgres seaweedfs keycloak
for _ in $(seq 1 30); do
  if compose exec -T postgres pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

echo "[restore] Stopping control_api and web before consistent restore..."
compose stop web control_api || true

echo "[restore] Restoring SeaweedFS S3 data & telemetry spool..."
compose exec -T seaweedfs sh -c 'rm -rf /data/* && tar -xzf - -C /data' < "$BACKUP_DIR/seaweedfs-data.tar.gz"
compose restart seaweedfs
compose run --rm -T --no-deps --entrypoint sh control_api -c 'rm -rf /var/lib/robotops/telemetry/* && tar -xzf - -C /var/lib/robotops/telemetry' < "$BACKUP_DIR/telemetry-spool.tar.gz"

echo "[restore] Restoring PostgreSQL 17 globals & database..."
compose exec -T postgres psql -U postgres -d postgres -v ON_ERROR_STOP=0 < "$BACKUP_DIR/pg17-globals.sql" >/dev/null
compose exec -T postgres psql -U postgres -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='robotops' AND pid <> pg_backend_pid();" >/dev/null || true
compose exec -T postgres psql -U postgres -d postgres -c "DROP DATABASE IF EXISTS robotops;"
compose exec -T postgres psql -U postgres -d postgres -c "CREATE DATABASE robotops OWNER postgres;"
compose exec -T postgres pg_restore -U postgres -d robotops --no-owner --role=postgres < "$BACKUP_DIR/robotops-pg17.dump"

echo "[restore] Starting control_api & web and waiting for /readyz + SeaweedFS S3..."
compose up -d --no-deps control_api web
for _ in $(seq 1 30); do
  if compose exec -T control_api python -c "import json, socket, urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=2); socket.create_connection(('seaweedfs', 8333), timeout=2).close(); topo = json.loads(urllib.request.urlopen('http://seaweedfs:9333/dir/status', timeout=2).read()).get('Topology') or {}; assert topo.get('DataCenters')" >/dev/null 2>&1; then
    echo "[restore] Stack restored and control_api /readyz + SeaweedFS S3 are healthy."
    exit 0
  fi
  sleep 2
done
echo "[restore] ERROR: control_api failed readiness after restore" >&2
exit 1
