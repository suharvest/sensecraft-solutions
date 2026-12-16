#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 4 ]]; then
  echo "Usage: bash build.sh SOURCE SNAPSHOT_WHEELS NEW_BUILD_DIR IMAGE_TAG" >&2
  exit 2
fi

assets="$(cd "$(dirname "$0")/.." && pwd)"
python3 "$assets/runtime/snapshot.py" "$1" "$2" "$3"
(cd "$3" && sha256sum --quiet -c SHA256SUMS)
docker build --platform linux/arm64 --progress plain -t "$4" \
  --build-arg "BASE_IMAGE=${SOARM_BASE_IMAGE:-nvcr.io/nvidia/l4t-jetpack:r36.4.0}" \
  --build-arg "PREINSTALLED_RUNTIME=${SOARM_PREINSTALLED_RUNTIME:-0}" "$3"
