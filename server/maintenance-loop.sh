#!/bin/sh
set -eu

while true; do
  python manage.py expire_release_requests
  sleep "${MAINTENANCE_INTERVAL_SECONDS:-86400}"
done
