# Backup & Restore Runbook

SensiOS ships checksum-verified backup and restore shell scripts covering PostgreSQL 17 globals/database, SeaweedFS S3 data, and Control Plane telemetry spool volumes:
- [deploy/scripts/backup-stack.sh](../../deploy/scripts/backup-stack.sh)
- [deploy/scripts/restore-stack.sh](../../deploy/scripts/restore-stack.sh)

## Backup Command

```bash
./deploy/scripts/backup-stack.sh sensios-comm deploy/community/compose.yaml /var/backups/sensios-$(date +%F) deploy/community/.env
```

Generates `pg17-globals.sql`, `robotops-pg17.dump`, `seaweedfs-data.tar.gz`, `telemetry-spool.tar.gz`, and `SHA256SUMS`.

## Restore & Verification Command

```bash
./deploy/scripts/restore-stack.sh sensios-comm deploy/community/compose.yaml /var/backups/sensios-YYYY-MM-DD deploy/community/.env
```

`restore-stack.sh` verifies `sha256sum -c SHA256SUMS`, stops `web` & `control_api`, restores SeaweedFS data and telemetry spool, re-creates and restores the PostgreSQL database (`pg_restore`), restarts `control_api` & `web`, and asserts `/readyz` + SeaweedFS S3 connectivity cleanly before exiting `0`.
