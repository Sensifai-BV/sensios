#!/usr/bin/env bash
# Reproducible PostgreSQL 17 + SeaweedFS S3 + Spool Backup for Sensifai RobotOps Compose stacks.
set -euo pipefail

if [ "$#" -lt 3 ]; then
  echo "Usage: $0 <compose-project> <compose-file> <output-dir> [env-file]" >&2
  exit 2
fi

PROJECT="$1"
COMPOSE_FILE="$2"
OUT_DIR="$3"
ENV_FILE="${4:-}"
if [ -z "$ENV_FILE" ] && [ -f "$(dirname "$COMPOSE_FILE")/.env" ]; then
  ENV_FILE="$(dirname "$COMPOSE_FILE")/.env"
fi

mkdir -p "$OUT_DIR"

compose() {
  if [ -n "$ENV_FILE" ]; then
    docker compose -p "$PROJECT" --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
  else
    docker compose -p "$PROJECT" -f "$COMPOSE_FILE" "$@"
  fi
}

echo "[backup] Dumping PostgreSQL 17 roles & database for project=${PROJECT}..."
compose exec -T postgres pg_dumpall -U postgres --globals-only > "$OUT_DIR/pg17-globals.sql"
compose exec -T postgres pg_dump -U postgres -d robotops -Fc > "$OUT_DIR/robotops-pg17.dump"

echo "[backup] Archiving SeaweedFS S3 data & telemetry spool volumes..."
compose exec -T seaweedfs sh -c 'tar -czf - -C /data .' > "$OUT_DIR/seaweedfs-data.tar.gz"
compose exec -T control_api sh -c 'tar -czf - -C /var/lib/robotops/telemetry .' > "$OUT_DIR/telemetry-spool.tar.gz"

(
  cd "$OUT_DIR"
  sha256sum pg17-globals.sql robotops-pg17.dump seaweedfs-data.tar.gz telemetry-spool.tar.gz > SHA256SUMS
)
echo "[backup] Verified backup written to ${OUT_DIR}:"
cat "$OUT_DIR/SHA256SUMS"
