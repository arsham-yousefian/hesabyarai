#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <backup.dump> <NEW_EMPTY_DATABASE_NAME>" >&2
  exit 2
fi
cd "$(dirname "$0")"
ARCHIVE="$1"
TARGET="$2"
if [[ -f "${ARCHIVE}.sha256" ]]; then
  (cd "$(dirname "$ARCHIVE")" && sha256sum -c "$(basename "${ARCHIVE}.sha256")")
else
  echo "WARNING: no checksum sidecar found; verify archive provenance manually." >&2
fi
python -m app.maintenance restore --archive "$ARCHIVE" --target-database "$TARGET"
