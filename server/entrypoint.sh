#!/bin/sh
set -eu

APP_USER="${APP_USER:-app}"
APP_HOME="${APP_HOME:-/home/app}"
MEDIA_PATH="${MEDIA_ROOT:-/app/media}"
BACKUP_PATH="${BACKUP_DIR:-/app/backups}"
export HOME="$APP_HOME"

if [ "$(id -u)" = "0" ]; then
  APP_UID="$(id -u "$APP_USER")"
  APP_GID="$(id -g "$APP_USER")"

  mkdir -p "$APP_HOME" "$MEDIA_PATH" "$BACKUP_PATH" /app/staticfiles
  chown -R "$APP_UID:$APP_GID" "$APP_HOME" "$MEDIA_PATH" "$BACKUP_PATH" /app/staticfiles

  # Render mounts persistent disks as root. Re-exec as the app user after
  # repairing ownership; fail closed if privilege dropping is unavailable.
  exec setpriv --reuid="$APP_UID" --regid="$APP_GID" --init-groups \
    sh -c 'exec sh /app/entrypoint.sh'
fi

# A mounted disk that is still root-owned would fail later on the first upload.
# Stop at boot with a clear error instead.
if ! touch "$MEDIA_PATH/.write-check" 2>/dev/null; then
  echo "Media path $MEDIA_PATH is not writable by $(id -un)." >&2
  exit 1
fi
rm -f "$MEDIA_PATH/.write-check"

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${GUNICORN_WORKERS:-3}" \
  --timeout "${GUNICORN_TIMEOUT:-60}" \
  --access-logfile - \
  --error-logfile -
