#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: bash deploy-local.sh /path/to/soarm-image.tar" >&2
  exit 2
fi
if [[ "$(uname -m)" != aarch64 ]] ||
   ! grep -q '^# R36 (release), REVISION: 4\.3,' /etc/nv_tegra_release; then
  echo "This candidate requires Jetson ARM64 with L4T 36.4.3." >&2
  exit 1
fi
docker compose version >/dev/null
if ! docker info --format '{{json .Runtimes}}' | grep -q '"nvidia"'; then
  echo "Docker's NVIDIA runtime is required." >&2
  exit 1
fi

image=soarm-screw-inspection:0.1.0-rc1-r36.4.3
archive="$(realpath "$1")"
if [[ ! -r "$archive" || ! -r "$archive.sha256" ]] || ! (
  cd "$(dirname "$archive")"
  sha256sum -c -- "$(basename "$archive").sha256"
); then
  echo "The Docker image archive or its checksum is missing or invalid." >&2
  exit 1
fi
assets="$(cd "$(dirname "$0")/.." && pwd)"
docker load -i "$archive"
docker image inspect "$image" >/dev/null
SOARM_IMAGE="$image" docker compose -f "$assets/docker-compose.yml" up -d --pull never --wait --wait-timeout 125
printf 'SO-ARM operator dashboard: http://<Jetson IP>:%s/\n' "${SOARM_OPERATOR_PORT:-18849}"
printf 'Local camera setup: http://127.0.0.1:18850/\n'
