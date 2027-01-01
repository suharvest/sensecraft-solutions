#!/usr/bin/env bash
# qa_video.sh — technical check for a demo recording before it is published.
#
# It catches encoding faults, black gaps and stalled live pictures. It cannot tell
# whether a picture is genuine or a timeline was edited: a person still has to
# watch the video and look through the contact sheet this script writes.
#
# The stall limit follows the solution, not a fixed number. A detector that draws
# 6 new pictures a second holds each one for 0.17 s, which is normal. Losing three
# in a row holds one picture for 4 x 0.17 = 0.67 s, which viewers see as a stall.
# Pass that rate with --content-fps. Holds under 0.25 s are never reported.
#
# Compatible with bash 3.2 (macOS). Needs ffmpeg and ffprobe.

set -euo pipefail

usage() {
  cat <<'EOF'
Usage: qa_video.sh <video.mp4> (--content-fps <n> | --no-live-picture) [options]

  --content-fps <n>      New pictures per second in the live view: the rate measured
                         for this solution, not the container frame rate. A stall is
                         3 pictures lost in a row, i.e. one held for 4 / n seconds
                         (at least 0.25).
  --no-live-picture      The video has no moving picture (voice, dashboard, console).
                         Skips the stall check; real waiting time stays in the video.

Options:
  --region <w:h:x:y>     Check stalls only inside the live view (ffmpeg crop syntax).
                         Use it whenever a clock or cursor moves elsewhere on screen.
  --static-ok <a-b,...>  Seconds where the live view is legitimately still or hidden,
                         e.g. 18-21,30.5-33 while an alert detail page is open.
  --max-stall <s>        Set the stall limit directly instead of 4 / content-fps.
  --fps <n>              Require this container frame rate.
  --require-audio        Fail when the audio track is missing or silent.
  --sheet <file.jpg>     Contact sheet path (default: <video>-sheet.jpg in TMPDIR).
  -h, --help             Show this help.

Exit codes: 0 passed, 1 problems found, 2 wrong usage or unreadable file.
EOF
}

die() { echo "[qa_video] $1" >&2; exit 2; }
is_positive() { awk -v v="$1" 'BEGIN{exit !(v ~ /^[0-9]+([.][0-9]+)?$/ && v + 0 > 0)}'; }

VIDEO="" CONTENT_FPS="" NO_LIVE=0 REGION="" STATIC_OK="" MAX_STALL="" TARGET_FPS="" REQUIRE_AUDIO=0 SHEET=""
while [ $# -gt 0 ]; do
  case "$1" in
    --content-fps|--region|--static-ok|--max-stall|--fps|--sheet)
      [ $# -ge 2 ] || die "$1 needs a value"
      case "$1" in
        --content-fps) CONTENT_FPS="$2" ;;
        --region) REGION="$2" ;;
        --static-ok) STATIC_OK="$2" ;;
        --max-stall) MAX_STALL="$2" ;;
        --fps) TARGET_FPS="$2" ;;
        --sheet) SHEET="$2" ;;
      esac
      shift 2 ;;
    --no-live-picture) NO_LIVE=1; shift ;;
    --require-audio) REQUIRE_AUDIO=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) usage >&2; die "unknown option: $1" ;;
    *) [ -z "$VIDEO" ] || die "only one video at a time: $1"; VIDEO="$1"; shift ;;
  esac
done

[ -n "$VIDEO" ] || { usage >&2; exit 2; }
[ -f "$VIDEO" ] || die "file not found: $VIDEO"
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || die "ffmpeg and ffprobe are required"
for v in "$CONTENT_FPS" "$MAX_STALL" "$TARGET_FPS"; do
  [ -z "$v" ] || is_positive "$v" || die "not a positive number: $v"
done
if [ "$NO_LIVE" -eq 1 ]; then
  [ -z "$CONTENT_FPS$MAX_STALL$REGION$STATIC_OK" ] || die "--no-live-picture cannot be combined with stall options"
elif [ -z "$CONTENT_FPS$MAX_STALL" ]; then
  die "pass --content-fps with this solution's measured rate, or --no-live-picture"
fi
if [ -n "$STATIC_OK" ]; then
  printf '%s\n' "$STATIC_OK" | grep -Eq '^[0-9.]+-[0-9.]+(,[0-9.]+-[0-9.]+)*$' || die "--static-ok expects a-b,c-d in seconds"
fi

FAIL=0
fail() { echo "FAIL  $1"; FAIL=1; }
pass() { echo "ok    $1"; }

# --- 1. Encoding ---------------------------------------------------------------
INFO="$(ffprobe -v error -select_streams v:0 \
  -show_entries stream=codec_name,pix_fmt,width,height,avg_frame_rate \
  -show_entries format=duration -of default=noprint_wrappers=1 "$VIDEO")" || die "cannot read $VIDEO"
field() { printf '%s\n' "$INFO" | awk -F= -v k="$1" '$1==k{print $2; exit}'; }
CODEC="$(field codec_name)"; PIX="$(field pix_fmt)"; DURATION="$(field duration)"
[ -n "$CODEC" ] || die "no video track in $VIDEO"
is_positive "$DURATION" || die "no usable duration in $VIDEO"
FPS="$(field avg_frame_rate | awk -F/ '{printf "%.3f", ($2 > 0) ? $1 / $2 : $1}')"
echo "$(field width)x$(field height)  ${FPS} fps  ${DURATION} s"

[ "$CODEC" = h264 ] && pass "codec h264" || fail "codec is $CODEC, browsers need h264"
[ "$PIX" = yuv420p ] && pass "pixel format yuv420p" || fail "pixel format is $PIX, Safari and QuickTime need yuv420p"
if [ -n "$TARGET_FPS" ]; then
  awk -v a="$FPS" -v t="$TARGET_FPS" 'BEGIN{d=a-t; exit !(d<0.05 && d>-0.05)}' \
    && pass "container frame rate $TARGET_FPS" || fail "container frame rate is $FPS, expected $TARGET_FPS"
fi

AUDIO="$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of default=nw=1:nk=1 "$VIDEO")"
if [ -n "$AUDIO" ]; then
  [ "$AUDIO" = aac ] && pass "audio aac" || fail "audio is $AUDIO, expected aac"
  if [ "$REQUIRE_AUDIO" -eq 1 ]; then
    MEAN="$(ffmpeg -hide_banner -nostdin -i "$VIDEO" -vn -af volumedetect -f null - 2>&1 | awk '/mean_volume:/{print $(NF-1)}')"
    awk -v v="${MEAN:--999}" 'BEGIN{exit !(v + 0 > -70)}' && pass "audio level ${MEAN} dB" || fail "audio is silent (${MEAN:-no level} dB)"
  fi
elif [ "$REQUIRE_AUDIO" -eq 1 ]; then
  fail "no audio track"
fi

# A cut-off upload or download still opens and plays up to the damage.
DAMAGE="$(ffmpeg -v error -nostdin -i "$VIDEO" -f null - 2>&1 | head -3)" || true
if [ -z "$DAMAGE" ]; then
  pass "decodes to the end"
else
  fail "file is damaged or incomplete:"
  printf '%s\n' "$DAMAGE" | sed 's/^/      /'
  echo "RESULT: FAILED"
  exit 1
fi

# --- 2. Timestamps ---------------------------------------------------------------
BACK="$(ffprobe -v error -select_streams v:0 -show_entries frame=pts_time -of csv=p=0 "$VIDEO" \
  | awk 'NR>1 && $1+0 < p {n++} {p=$1+0} END{print n+0}')"
[ "$BACK" -eq 0 ] && pass "timestamps only move forward" || fail "$BACK frame(s) go back in time"

# --- 3. Black gaps -----------------------------------------------------------------
BLACK="$(ffmpeg -hide_banner -nostdin -i "$VIDEO" -vf blackdetect=d=0.5:pix_th=0.10 -an -f null - 2>&1 \
  | sed -n 's/.*black_start:\([0-9.]*\) black_end:\([0-9.]*\).*/\1-\2/p')"
[ -z "$BLACK" ] && pass "no black gap" || fail "black picture at $(echo $BLACK) s"

# --- 4. Stalls in the live picture -----------------------------------------------
if [ "$NO_LIVE" -eq 1 ]; then
  echo "skip  stall check (no live picture in this video)"
else
  LIMIT="${MAX_STALL:-$(awk -v f="$CONTENT_FPS" 'BEGIN{v = 4 / f; printf "%.3f", (v < 0.25) ? 0.25 : v}')}"
  # Holds of about two pictures are collected too. One is harmless; when they fill
  # more than half the video, the picture runs well below the stated rate (typical
  # cause: recording a page that polls snapshots instead of showing the stream).
  HOLD="$LIMIT"
  [ -z "$CONTENT_FPS" ] || HOLD="$(awk -v f="$CONTENT_FPS" -v l="$LIMIT" 'BEGIN{v = 1.8 / f; printf "%.3f", (v < l) ? v : l}')"
  FILTER="freezedetect=n=0.001:d=${HOLD}"
  [ -z "$REGION" ] || FILTER="crop=${REGION},${FILTER}"
  LOG="$(ffmpeg -hide_banner -nostdin -i "$VIDEO" -vf "$FILTER" -an -f null - 2>&1)" \
    || die "stall check could not run; check --region $REGION"
  # A hold that lasts to the end of the file has a start and no end.
  HOLDS="$(printf '%s\n' "$LOG" | awk -v ok="$STATIC_OK" -v dur="$DURATION" -v limit="$LIMIT" '
    function report(a, b,   i) {
      for (i = 1; i <= n; i++) { split(r[i], x, "-"); if (a >= x[1] - 0.1 && b <= x[2] + 0.1) return }
      held += b - a
      if (b - a >= limit - 0.001) printf "      %.2f-%.2f s (%.2f s)\n", a, b, b - a
    }
    BEGIN { n = split(ok, r, ","); live = dur
            for (i = 1; i <= n; i++) { split(r[i], x, "-"); live -= x[2] - x[1] } }
    /freeze_start:/ { s = $NF; open = 1 }
    /freeze_end:/ { report(s + 0, $NF + 0); open = 0 }
    END { if (open) report(s + 0, dur + 0); printf "share %.0f\n", (live > 0) ? 100 * held / live : 0 }')"
  SHARE="$(printf '%s\n' "$HOLDS" | awk '$1=="share"{print $2}')"
  STALLS="$(printf '%s\n' "$HOLDS" | grep -v '^share' || true)"
  if [ -z "$STALLS" ]; then
    pass "live picture never stalls for ${LIMIT} s"
  else
    fail "live picture stalls for ${LIMIT} s or longer:"
    printf '%s\n' "$STALLS"
  fi
  if [ -n "$CONTENT_FPS" ]; then
    [ "$SHARE" -le 50 ] && pass "picture rate fits ${CONTENT_FPS} per second" \
      || fail "picture runs well below ${CONTENT_FPS} per second (held pictures fill ${SHARE}% of the live view)"
  fi
fi

# --- 5. Contact sheet for the person who signs off -------------------------------
NAME="$(basename "$VIDEO")"
SHEET="${SHEET:-${TMPDIR:-/tmp}/${NAME%.*}-sheet.jpg}"
mkdir -p "$(dirname "$SHEET")"
# 24 evenly spaced pictures, whatever the length.
ffmpeg -v error -nostdin -y -i "$VIDEO" -vf "fps=24/${DURATION},scale=480:-2,tile=4x6" -frames:v 1 "$SHEET" \
  || die "could not write $SHEET"
echo "sheet $SHEET"

if [ "$FAIL" -ne 0 ]; then echo "RESULT: FAILED"; exit 1; fi
echo "RESULT: PASSED (now watch the video once and check the sheet)"
