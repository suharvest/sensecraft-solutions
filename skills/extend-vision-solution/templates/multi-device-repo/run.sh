#!/usr/bin/env bash
# Start the stack for one device: ./run.sh [device|auto] [mode]
# Everything specific to a solution is read from project.yaml.
set -euo pipefail
cd "$(dirname "$0")"

die() { echo "$*" >&2; exit 1; }

top() { awk -v key="$1:" '$0 ~ "^" key {sub(/^[^:]*: */, ""); gsub(/[][,]/, " "); $1 = $1; print; exit}' project.yaml; }

# items <devices|models> "<key> <key>..." [device] [mode]
# Prints the keys, tab-separated, of every entry for that device and mode.
# Reads one "key: value" per line, lists as [a, b], and one nested level.
items() {
  awk -v section="$1" -v want="$2" -v device="${3:-}" -v mode="${4:-}" '
    function value(s) {
      sub(/^ *[^ ]+ */, "", s); sub(/ +#.*$/, "", s)
      if (s ~ /^\[.*\]$/) { s = substr(s, 2, length(s) - 2); gsub(/, */, " ", s) }
      else gsub(/^["\047]|["\047]$/, "", s)
      return s
    }
    function allows(list, word) { return word == "" || list == "" || index(" " list " ", " " word " ") }
    /^[^ #]/ { on = ($1 == section ":"); next }
    !on || /^ *(#|$)/ { next }
    /^  - / { n++; sub(/- /, "  ") }
    /^    [^ ]/ { key = $1; sub(/:$/, "", key); parent = key; v[n, key] = value($0) }
    /^      [^ ]/ { key = $1; sub(/:$/, "", key); v[n, parent "." key] = value($0) }
    END {
      count = split(want, keys, " ")
      for (i = 1; i <= n; i++) {
        owner = section == "devices" ? v[i, "id"] : v[i, "devices"]
        if (!allows(owner, device) || !allows(v[i, "modes"], mode)) continue
        line = v[i, keys[1]]
        for (k = 2; k <= count; k++) line = line "\t" v[i, keys[k]]
        print line
      }
    }' project.yaml
}
field() { items devices "$1" "$device" "$mode"; }
list_and_exit() { die "$1 Choose one of: $(items devices id | awk '!seen[$0]++' | paste -sd' ' -)"; }

device=${1:-auto}
modes=$(top modes)
mode=${2:-${modes%% *}}
case " $modes " in
  *" $mode "*) ;;
  *) die "Unknown mode: $mode. ${modes:+Choose one of: $modes}" ;;
esac

if [ "$device" = auto ]; then
  device=
  soc=$(tr '\0' '\n' 2>/dev/null < "${DEVICE_TREE_COMPATIBLE:-/proc/device-tree/compatible}" || true)
  while IFS=$'\t' read -r id patterns; do
    for pattern in $patterns; do
      case "$soc" in *"$pattern"*) device=$id ;; esac
    done
  done < <(items devices "id match")
  [ -n "$device" ] || list_and_exit "Could not detect the device."
  echo "Detected $device"
else
  # Accept rk3588 for recomputer_rk3588 and recamera-pro for recamera_pro.
  name=${device//-/_}
  device=$(items devices id | awk -v name="$name" '$0 == name || $0 == "recomputer_" name {print; exit}')
  [ -n "$device" ] || list_and_exit "Unknown device: $1."
fi

runtime=$(field runtime)
[ -n "$runtime" ] || die "$device does not support mode $mode."
if [ "$runtime" != box ]; then
  die "$device runs its own package, not this container: $(field package.name) $(field package.version)
Source: $(field source.repo) ($(field source.path), commit $(field source.commit))"
fi

backend=$(field backend)
board=$(field board)
export IMAGE=${IMAGE:-$(field image)}
export APP_MODE=$mode
workspace=$(field trt_workspace_mib)
project=$(top id)
models=$(items models "url sha256" "$device" "$mode")
cd "boards/${board:-$device}"

config=config/config${mode:+.$mode}.json
if [ ! -f "$config" ]; then
  cp "${config%.json}.example.json" "$config"
  die "Created boards/${board:-$device}/$config. Set source.uri to your camera and run again."
fi
if grep -q '<camera-ip>' "$config"; then
  die "Set source.uri in boards/${board:-$device}/$config to your camera first."
fi

mkdir -p models
while IFS=$'\t' read -r url sum; do
  [ -n "$url" ] || continue
  file=models/${url##*/}
  if [ ! -f "$file" ]; then
    echo "Downloading ${url##*/}"
    curl -fL --retry 2 -o "$file.part" "$url"
    mv "$file.part" "$file"
  fi
  echo "$sum  $file" | sha256sum -c --quiet - || die "Delete boards/${board:-$device}/$file and run again."
done <<< "$models"

case "$backend" in
  rknn)
    if [ ! -d rknnsite ]; then
      site=$(python3 -c 'import os, rknnlite; print(os.path.dirname(os.path.dirname(rknnlite.__file__)))') ||
        die "Install rknn_toolkit_lite2 for the system python3 first."
      rm -rf rknnsite.part
      mkdir rknnsite.part
      for pkg in rknnlite ruamel psutil; do
        [ ! -e "$site/$pkg" ] || cp -rL "$site/$pkg" rknnsite.part/
      done
      mv rknnsite.part rknnsite
    fi
    ;;
  tensorrt)
    while IFS=$'\t' read -r url _; do
      onnx=models/${url##*/}
      engine=${onnx%.onnx}.engine
      [ -f "$engine" ] && continue
      echo "Building $engine (this can take several minutes)"
      /usr/src/tensorrt/bin/trtexec --onnx="$onnx" --saveEngine="$engine.part" \
        --fp16 --builderOptimizationLevel=2 --memPoolSize="workspace:${workspace:-1024}MiB" < /dev/null
      mv "$engine.part" "$engine"
    done <<< "$models"
    ;;
esac

# A changed config gets a new revision, so compose recreates the container.
CONFIG_REV=$(sha256sum "$config" | cut -c1-12)
export CONFIG_REV
docker compose -p "$project" up -d
