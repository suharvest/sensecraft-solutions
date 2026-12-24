#!/bin/sh
# Start the solution on a box: IMAGE=<image:tag> ./run.sh <device-id>
set -eu
cd "$(dirname "$0")"
compose="boards/${1:?usage: IMAGE=<image:tag> ./run.sh <device-id>}/docker-compose.yml"
[ -f "$compose" ] || { echo "no $compose" >&2; exit 1; }
exec docker compose -f "$compose" up -d
