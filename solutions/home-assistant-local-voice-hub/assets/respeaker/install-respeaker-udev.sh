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
#      power management off for 2886:001a and 2886:0024 (add and change events),
#      plus immediate sysfs application for already-attached devices.
#
# Idempotent: safe to re-run on every deploy.
# DRY_RUN=1 prints actions without modifying host files.
# DEST_ROOT overrides the destination root (for offline testing).
# SYS_USB_DEVICES overrides /sys/bus/usb/devices (for offline testing).
set -eu

DRY_RUN="${DRY_RUN:-0}"
DEST_ROOT="${DEST_ROOT:-}"
SYS_USB_DEVICES="${SYS_USB_DEVICES:-/sys/bus/usb/devices}"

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

apply_usb_no_autosuspend_now() {
    local applied=0
    if [ ! -d "$SYS_USB_DEVICES" ]; then
        echo "USB autosuspend: sysfs directory $SYS_USB_DEVICES not present (deferred to udev)"
        return 0
    fi
    for dev in "$SYS_USB_DEVICES"/*; do
        [ -d "$dev" ] || continue
        [ -r "$dev/idVendor" ] && [ -r "$dev/idProduct" ] || continue
        local vid pid
        vid="$(cat "$dev/idVendor" 2>/dev/null || true)"
        pid="$(cat "$dev/idProduct" 2>/dev/null || true)"
        if [ "$vid" = "2886" ] && { [ "$pid" = "001a" ] || [ "$pid" = "0024" ]; }; then
            if [ -w "$dev/power/control" ] || [ "$DRY_RUN" = 1 ]; then
                if [ "$DRY_RUN" = 1 ]; then
                    echo "[dry-run] echo on > $dev/power/control ($vid:$pid)"
                else
                    printf 'on\n' > "$dev/power/control"
                    echo "USB autosuspend disabled now: $dev ($vid:$pid)"
                fi
                applied=$((applied + 1))
            else
                echo "ERROR: cannot write $dev/power/control for attached reSpeaker $vid:$pid" >&2
                return 1
            fi
        fi
    done
    if [ "$applied" -eq 0 ]; then
        echo "USB autosuspend: no attached 2886:001a/2886:0024 device now (udev rule armed for hotplug)"
    fi
    return 0
}

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

cat > "$STAGE/respeaker-volume.sh" <<'EOF'
#!/bin/bash
# Pin reSpeaker XVF3800 UAC playback mixer level to 85% and unmute.
# Tries both XVF3800 USB card IDs: r44mm (2886:0024) and Array (2886:001a).
#
# Exit codes:
#   0  - volume 85% successfully applied (and re-verified) on an attached card
#   2  - no supported reSpeaker card is currently attached (deferred to udev)
#   1  - amixer missing or mixer command failed on an attached card
set -eu

LEVEL="${RESPEAKER_VOLUME:-85%}"
CARDS="${RESPEAKER_CARDS:-r44mm Array}"
WAIT_SECONDS="${RESPEAKER_WAIT_SECONDS:-30}"
SETTLE_SECONDS="${RESPEAKER_SETTLE_SECONDS:-2}"
CARDS_FILE="${ASOUND_CARDS_FILE:-/proc/asound/cards}"
AMIXER="${AMIXER_BIN:-amixer}"

card_present() {
    [ -r "$CARDS_FILE" ] && grep -Eq "\\[$1[[:space:]]*\\]" "$CARDS_FILE"
}

apply_to() {
    "$AMIXER" -q -D "hw:$1" sset "PCM",0 "$LEVEL" unmute >/dev/null 2>&1 || return 1
    # Query available mixer controls explicitly; fail if scontrols itself fails.
    local controls
    controls="$("$AMIXER" -D "hw:$1" scontrols 2>/dev/null)" || return 1
    if printf '%s\n' "$controls" | grep -Fq "'PCM',1"; then
        "$AMIXER" -q -D "hw:$1" sset "PCM",1 "$LEVEL" unmute >/dev/null 2>&1 || return 1
    fi
    return 0
}

elapsed=0
while :; do
    for CARD in $CARDS; do
        if card_present "$CARD"; then
            if ! command -v "$AMIXER" >/dev/null 2>&1; then
                echo "ERROR: amixer (alsa-utils) not found; cannot set $LEVEL on attached hw:$CARD" >&2
                exit 1
            fi
            if ! apply_to "$CARD"; then
                echo "ERROR: failed to set reSpeaker mixer level $LEVEL on hw:$CARD" >&2
                exit 1
            fi
            if [ "$SETTLE_SECONDS" != "0" ]; then
                sleep "$SETTLE_SECONDS"
            fi
            if ! apply_to "$CARD"; then
                echo "ERROR: failed to re-apply reSpeaker mixer level $LEVEL on hw:$CARD after settle" >&2
                exit 1
            fi
            echo "reSpeaker mixer applied: $LEVEL on hw:$CARD"
            exit 0
        fi
    done
    if [ "$elapsed" -ge "$WAIT_SECONDS" ]; then
        break
    fi
    sleep 1
    elapsed=$((elapsed + 1))
done

echo "reSpeaker card ($CARDS) not attached right now; udev will apply $LEVEL on plug-in"
exit 2
EOF

cat > "$STAGE/89-respeaker-volume.rules" <<'EOF'
# reSpeaker XVF3800 -> (re)apply 85% mixer level on every USB enumeration.
ACTION=="add", SUBSYSTEM=="sound", ATTRS{idVendor}=="2886", ATTRS{idProduct}=="001a", TAG+="systemd", ENV{SYSTEMD_WANTS}+="respeaker-volume.service"
ACTION=="add", SUBSYSTEM=="sound", ATTRS{idVendor}=="2886", ATTRS{idProduct}=="0024", TAG+="systemd", ENV{SYSTEMD_WANTS}+="respeaker-volume.service"
EOF

cat > "$STAGE/90-respeaker-no-autosuspend.rules" <<'EOF'
# Keep USB runtime PM away from the reSpeaker XVF3800 so continuous capture never drops.
ACTION=="add|change", SUBSYSTEM=="usb", TEST=="power/control", ATTR{idVendor}=="2886", ATTR{idProduct}=="001a", ATTR{power/control}="on"
ACTION=="add|change", SUBSYSTEM=="usb", TEST=="power/control", ATTR{idVendor}=="2886", ATTR{idProduct}=="0024", ATTR{power/control}="on"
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

apply_usb_no_autosuspend_now

if [ -z "$DEST_ROOT" ]; then
    if command -v udevadm >/dev/null 2>&1; then
        run udevadm control --reload-rules || true
        run udevadm trigger --action=add --subsystem-match=usb --attr-match=idVendor=2886 || true
        run udevadm trigger --action=add --subsystem-match=sound --attr-match=idVendor=2886 || true
    fi
    if command -v systemctl >/dev/null 2>&1; then
        run systemctl daemon-reload || true
    fi
    if [ "$DRY_RUN" = 1 ]; then
        echo "[dry-run] RESPEAKER_WAIT_SECONDS=5 /usr/local/sbin/respeaker-volume.sh"
        echo "reSpeaker XVF3800 host audio setup dry-run OK"
    else
        rc=0
        RESPEAKER_WAIT_SECONDS="${RESPEAKER_WAIT_SECONDS:-5}" /usr/local/sbin/respeaker-volume.sh || rc=$?
        case "$rc" in
            0)
                echo "reSpeaker XVF3800 host audio setup OK (rules installed and 85% mixer applied)"
                ;;
            2)
                echo "reSpeaker XVF3800 host audio rules installed (device not attached yet; 85% mixer deferred to udev)"
                ;;
            *)
                echo "ERROR: reSpeaker XVF3800 host audio rules installed, but failed to apply 85% mixer level (exit $rc)" >&2
                exit "$rc"
                ;;
        esac
    fi
else
    echo "reSpeaker XVF3800 host audio rules staged under $DEST_ROOT"
fi
