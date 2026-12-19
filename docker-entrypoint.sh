#!/bin/sh
set -e

# Mounted volumes/disks (Docker volumes, Render disks) are often root-owned:
# fix ownership, then drop privileges to the unprivileged app user.
if [ "$(id -u)" = "0" ]; then
  mkdir -p /app/chroma_db /app/data/documents
  chown -R appuser:appuser /app/chroma_db /app/data 2>/dev/null || true
  [ -n "$CHROMA_DB_PATH" ] && mkdir -p "$CHROMA_DB_PATH" && chown -R appuser:appuser "$CHROMA_DB_PATH" 2>/dev/null || true
  exec runuser -u appuser -- "$0" "$@"
fi

echo "Applying database migrations..."
python -m alembic upgrade head
exec "$@"
