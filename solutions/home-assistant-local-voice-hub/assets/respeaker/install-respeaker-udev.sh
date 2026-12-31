#!/bin/bash
# Host audio setup for wired USB reSpeaker XVF3800 on reComputer RK3588.
#
# Covers both XVF3800 USB variants:
#   - 2886:0024  reSpeaker XVF3800 4-Mic 44mm   (ALSA card id "r44mm")
#   - 2886:001a  reSpeaker XVF3800 4-Mic Array  (ALSA card id "Array")
#
# Installs:
#   1. /usr/local/sbin/respeaker-volume.sh      — pins UAC 'PCM',0 & 'PCM',1 to
#      85% (-9 dB, unmuted) on hw:r44mm / hw:Array so replies stay audible
#      without clipping the 5W speaker / LM48511 amp.
#   2. /etc/systemd/system/respeaker-volume.service — udev-triggered oneshot.
#   3. /etc/udev/rules.d/89-respeaker-volume.rules  — reapplies volume on every
#      USB sound-card enumeration for 2886:001a and 2886:0024.
#   4. /etc/udev/rules.d/90-respeaker-no-autosuspend.rules — keeps USB runtime
#      power management off for 2886:001a and 2886:0024.
#
# Idempotent: safe to re-run on every deploy.
# DRY_RUN=1 prints actions without modifying host files.
# DEST_ROOT overrides the destination root (for offline testing).
set -eu

DRY_RUN="${DRY_RUN:-0}"
DEST_ROOT="${DEST_ROOT:-}"

if [ "$(id -u)" != 0 ] && [ "$DRY_RUN" != 1 ] && [ -z "$DEST_ROOT" ]; then
    echo "ERROR: must run as root (sudo)" >&2
    exit 1
fi

run() {
    if [ "$DRY_RUN" = 1 ]; then
        echo "[dry-run] $*"
    else
        "$@"
    fi
}

install_file() {
    local src="$1" dest="${DEST_ROOT}$2" mode="$3"
    if [ -f "$dest" ] && cmp -s "$src" "$dest"; then
        echo "unchanged: $dest"
        return 0
    fi
    if [ "$DRY_RUN" = 1 ]; then
        echo "[dry-run] install -D -m $mode $src $dest"
    else
        install -D -m "$mode" "$src" "$dest"
        echo "installed: $dest"
    fi
}

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

cat > "$STAGE/respeaker-volume.sh" <<'EOF'
#!/bin/bash
# Pin reSpeaker XVF3800 UAC playback mixer level to 85% and unmute.
# Tries both XVF3800 USB card IDs: r44mm (2886:0024) and Array (2886:001a).
LEVEL="${RESPEAKER_VOLUME:-85%}"
CARDS="${RESPEAKER_CARDS:-r44mm Array}"

if ! command -v amixer >/dev/null 2>&1; then
    echo "WARN: amixer (alsa-utils) not found; skipping reSpeaker mixer level" >&2
    exit 0
fi

apply_to() {
    amixer -q -D "hw:$1" sset "PCM",0 "$LEVEL" unmute >/dev/null 2>&1 || return 1
    amixer -q -D "hw:$1" sset "PCM",1 "$LEVEL" unmute >/dev/null 2>&1 || true
    return 0
}

for _ in $(seq 1 30); do
    for CARD in $CARDS; do
        if apply_to "$CARD"; then
            sleep 2
            apply_to "$CARD"
            echo "reSpeaker mixer -> $LEVEL on hw:$CARD"
            exit 0
        fi
    done
    sleep 1
done

echo "reSpeaker card ($CARDS) not present yet; udev will apply $LEVEL when plugged in"
exit 0
EOF

cat > "$STAGE/89-respeaker-volume.rules" <<'EOF'
# reSpeaker XVF3800 -> (re)apply 85% mixer level on every USB enumeration.
ACTION=="add", SUBSYSTEM=="sound", ATTRS{idVendor}=="2886", ATTRS{idProduct}=="001a", TAG+="systemd", ENV{SYSTEMD_WANTS}+="respeaker-volume.service"
ACTION=="add", SUBSYSTEM=="sound", ATTRS{idVendor}=="2886", ATTRS{idProduct}=="0024", TAG+="systemd", ENV{SYSTEMD_WANTS}+="respeaker-volume.service"
EOF

cat > "$STAGE/90-respeaker-no-autosuspend.rules" <<'EOF'
# Keep USB runtime PM away from the reSpeaker XVF3800 so continuous capture never drops.
ACTION=="add", SUBSYSTEM=="usb", TEST=="power/control", ATTR{idVendor}=="2886", ATTR{idProduct}=="001a", ATTR{power/control}="on"
ACTION=="add", SUBSYSTEM=="usb", TEST=="power/control", ATTR{idVendor}=="2886", ATTR{idProduct}=="0024", ATTR{power/control}="on"
EOF

cat > "$STAGE/respeaker-volume.service" <<'EOF'
[Unit]
Description=Set reSpeaker XVF3800 mixer level (85%) and unmute
After=sound.target

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/respeaker-volume.sh
EOF

install_file "$STAGE/respeaker-volume.sh" /usr/local/sbin/respeaker-volume.sh 0755
install_file "$STAGE/89-respeaker-volume.rules" /etc/udev/rules.d/89-respeaker-volume.rules 0644
install_file "$STAGE/90-respeaker-no-autosuspend.rules" /etc/udev/rules.d/90-respeaker-no-autosuspend.rules 0644
install_file "$STAGE/respeaker-volume.service" /etc/systemd/system/respeaker-volume.service 0644

if [ -z "$DEST_ROOT" ]; then
    if command -v udevadm >/dev/null 2>&1; then
        run udevadm control --reload-rules || true
        run udevadm trigger --subsystem-match=sound --subsystem-match=usb || true
    fi
    if command -v systemctl >/dev/null 2>&1; then
        run systemctl daemon-reload || true
    fi
    if [ "$DRY_RUN" = 1 ]; then
        echo "[dry-run] /usr/local/sbin/respeaker-volume.sh"
    else
        /usr/local/sbin/respeaker-volume.sh || true
    fi
fi

echo "reSpeaker XVF3800 host audio setup OK"
