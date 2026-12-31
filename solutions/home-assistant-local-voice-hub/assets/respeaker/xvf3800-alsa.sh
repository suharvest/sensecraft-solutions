#!/bin/sh
# ALSA capture/playback wrapper for wyoming-satellite with reSpeaker XVF3800.
#
# Resolves both Seeed XVF3800 USB variants by stable ALSA card ID (never a
# fragile numeric card index):
#   - 2886:0024  reSpeaker XVF3800 4-Mic 44mm   -> ALSA card id "r44mm"
#                (hardware-locked 48 kHz capture only)
#   - 2886:001a  reSpeaker XVF3800 4-Mic Array  -> ALSA card id "Array"
#
# Using `plughw:CARD=<id>,DEV=0` inserts ALSA's plug/rate/route layer so:
#   - capture (`mic`) resamples 48 kHz hardware audio cleanly down to
#     16 kHz / S16_LE / mono for openWakeWord + Wyoming STT;
#   - playback (`snd`) matches XVF3800_SND_RATE (default 48000 Hz) and maps
#     mono TTS audio onto the stereo USB playback endpoint.
#
# Fail-closed when auto-detecting: if neither supported XVF3800 card appears
# after bounded enumeration retries, exits non-zero rather than silently
# capturing from an unrelated onboard sound card. Set AUDIO_ALSA_DEVICE
# explicitly to override auto-detection.
#
# Environment overrides:
#   AUDIO_ALSA_DEVICE        Explicit ALSA PCM (e.g. "plughw:CARD=r44mm,DEV=0");
#                            "auto" or unset probes ASOUND_CARDS_FILE.
#   XVF3800_SND_RATE         Playback sample rate in Hz (default: 48000).
#   XVF3800_DETECT_RETRIES   Enumeration attempts before failing (default: 5).
#   XVF3800_DETECT_INTERVAL  Seconds between retries (default: 1).
#   ASOUND_CARDS_FILE        Path to cards table (default: /proc/asound/cards).
#   ARECORD_BIN              Capture binary (default: arecord).
#   APLAY_BIN                Playback binary (default: aplay).
set -eu

MODE="${1:-}"
CARDS_FILE="${ASOUND_CARDS_FILE:-/proc/asound/cards}"
ARECORD="${ARECORD_BIN:-arecord}"
APLAY="${APLAY_BIN:-aplay}"
SND_RATE="${XVF3800_SND_RATE:-48000}"
DETECT_RETRIES="${XVF3800_DETECT_RETRIES:-5}"
DETECT_INTERVAL="${XVF3800_DETECT_INTERVAL:-1}"

case "$MODE" in
    mic|snd|detect) ;;
    *)
        echo "usage: $0 <mic|snd|detect>" >&2
        exit 2
        ;;
esac

resolve_device() {
    if [ -n "${AUDIO_ALSA_DEVICE:-}" ] && [ "${AUDIO_ALSA_DEVICE}" != "auto" ]; then
        printf '%s\n' "${AUDIO_ALSA_DEVICE}"
        return 0
    fi
    attempt=1
    while [ "$attempt" -le "$DETECT_RETRIES" ]; do
        if [ -r "$CARDS_FILE" ]; then
            for card in r44mm Array; do
                if grep -Eq "\\[${card}[[:space:]]*\\]" "$CARDS_FILE"; then
                    printf 'plughw:CARD=%s,DEV=0\n' "$card"
                    return 0
                fi
            done
        fi
        if [ "$attempt" -lt "$DETECT_RETRIES" ] && [ "$DETECT_INTERVAL" != "0" ]; then
            sleep "$DETECT_INTERVAL"
        fi
        attempt=$((attempt + 1))
    done
    echo "XVF3800_AUDIO_NOT_FOUND: neither reSpeaker XVF3800 44mm (card 'r44mm', 2886:0024) nor 4-Mic Array (card 'Array', 2886:001a) was found in $CARDS_FILE; connect the USB microphone or set AUDIO_ALSA_DEVICE explicitly" >&2
    return 1
}

DEV="$(resolve_device)"

case "$MODE" in
    mic)
        exec "$ARECORD" -D "$DEV" -r 16000 -c 1 -f S16_LE -t raw
        ;;
    snd)
        exec "$APLAY" -D "$DEV" -r "$SND_RATE" -c 1 -f S16_LE -t raw
        ;;
    detect)
        printf '%s\n' "$DEV"
        ;;
esac
