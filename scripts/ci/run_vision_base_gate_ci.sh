#!/usr/bin/env bash
# Protected CI entrypoint for sensecraft-solutions PR-B monotonic vision-base ratchet.
# Invoked directly by .github/workflows/guard.yml (and exercised offline in tests/test_vision_base_gate.py).
set -euo pipefail

EVENT_NAME="${EVENT_NAME:-}"
PR_BASE_SHA="${PR_BASE_SHA:-}"
MG_BASE_SHA="${MG_BASE_SHA:-}"
PUSH_BEFORE_SHA="${PUSH_BEFORE_SHA:-}"
REPO_ROOT="${GITHUB_WORKSPACE:-$(pwd)}"
GIT_REMOTE="${GIT_REMOTE:-origin}"
RUNNER_TEMP_DIR="${RUNNER_TEMP:-/tmp}"

case "$EVENT_NAME" in
  pull_request) BASE_SHA="$PR_BASE_SHA" ;;
  merge_group)  BASE_SHA="$MG_BASE_SHA" ;;
  push)         BASE_SHA="$PUSH_BEFORE_SHA" ;;
  *)            echo "FAIL: unsupported event '$EVENT_NAME'" >&2; exit 1 ;;
esac

if ! printf '%s' "$BASE_SHA" | grep -Eq '^[0-9a-f]{40}$'; then
  echo "FAIL: invalid BASE_SHA '$BASE_SHA' (fail-closed)" >&2
  exit 1
fi
if [ "$BASE_SHA" = "0000000000000000000000000000000000000000" ]; then
  echo "FAIL: all-zero BASE_SHA rejected (fail-closed)" >&2
  exit 1
fi

git -C "$REPO_ROOT" fetch --no-tags --depth=1 "$GIT_REMOTE" "$BASE_SHA" || {
  echo "FAIL: git fetch of BASE_SHA $BASE_SHA failed (fail-closed)" >&2
  exit 1
}

TRUSTED_BASE="$(mktemp -d "${RUNNER_TEMP_DIR}/vb-gate-base.XXXXXX")"
trap 'chmod -R u+w "$TRUSTED_BASE" 2>/dev/null || true; rm -rf "$TRUSTED_BASE"' EXIT
mkdir -p "$TRUSTED_BASE/scripts/ci"

for f in \
  scripts/ci/check_vision_base_gate.py \
  scripts/ci/vision_base_auxiliary_services.json \
  scripts/ci/vision_base_compliant_registry.json \
  scripts/ci/vision_base_legacy_allowlist.json; do
  git -C "$REPO_ROOT" show "${BASE_SHA}:${f}" > "$TRUSTED_BASE/${f}" || {
    echo "FAIL: missing trusted base file ${f} at ${BASE_SHA} (fail-closed)" >&2
    exit 1
  }
done
chmod -R a-w "$TRUSTED_BASE"

if [ -n "${VB_GATE_PYTHON:-}" ]; then
  "$VB_GATE_PYTHON" "$TRUSTED_BASE/scripts/ci/check_vision_base_gate.py" \
    --repo-root "$REPO_ROOT" \
    --mode ratchet \
    --base-dir "$TRUSTED_BASE/scripts/ci" \
    --base-sha "$BASE_SHA"
else
  uv run --isolated --no-project --python 3.11 --with "pyyaml==6.0.2" \
    python "$TRUSTED_BASE/scripts/ci/check_vision_base_gate.py" \
    --repo-root "$REPO_ROOT" \
    --mode ratchet \
    --base-dir "$TRUSTED_BASE/scripts/ci" \
    --base-sha "$BASE_SHA"
fi
