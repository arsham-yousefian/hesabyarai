#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m app.maintenance backup --directory "${BACKUP_DIR:-./backups}"
