#!/bin/sh
set -eu

backup_dir="${BACKUP_DIR:-/app/backups}"
interval="${BACKUP_INTERVAL_SECONDS:-86400}"

while true; do
  python manage.py backup

  latest="$(ls -1t "$backup_dir"/vault-backup-* 2>/dev/null | head -n 1 || true)"
  if [ -n "$latest" ]; then
    python manage.py verify_backup "$latest"
  fi

  sleep "$interval"
done
