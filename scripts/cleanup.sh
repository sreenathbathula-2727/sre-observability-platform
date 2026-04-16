#!/usr/bin/env bash
set -euo pipefail
echo "Stopping and cleaning up SRE Observability Platform..."
docker compose down -v --remove-orphans
docker system prune -f
echo "✅ Cleanup complete"
