#!/bin/sh
# Create the broker account of one door device, or change its password.
#
#   add-door.sh <config dir> <device ID> [door ID]
#
# The door ID is the one unlock commands are addressed to. On a camera it is the
# device ID; an AI host has one of its own. An ID another device already uses is
# refused unless SHARE_DOOR=yes is set.
#
# Passwords come from CONSOLE_MQTT_PASSWORD and DOOR_MQTT_PASSWORD. The console's is only needed the first time. Files are
# rewritten in place because they are bind-mounted into the broker container.
set -eu

DIR=$1 DEVICE=$2 DOOR=${3:-$2}
IMAGE=${MOSQUITTO_IMAGE:-eclipse-mosquitto:2.0}
CONTAINER=${MOSQUITTO_CONTAINER:-usa-mosquitto}

fail() { echo "$1" >&2; exit 1; }
case "$DEVICE" in
    "" | [!A-Za-z0-9]* | *[!A-Za-z0-9_.-]*) fail "invalid ID: '$DEVICE' (letters, digits, _ . - only)" ;;
esac

case "$DOOR" in
    [!A-Za-z0-9]* | *[!A-Za-z0-9_.:-]*) fail "invalid door ID: '$DOOR' (letters, digits, _ . : - only)" ;;
esac

mkdir -p "$DIR"
touch "$DIR/passwd" "$DIR/acl"
# Two hosts under one door ID would both open on every remote unlock.
OWNER=$(awk -v topic="topic read access/v1/commands/$DOOR" -v me="door-$DEVICE" '
    /^user / { user = substr($0, 6) }
    $0 == topic && user == me { mine = 1 }
    $0 == topic && user != me { other = substr(user, 6) }
    END { if (!mine) print other }' "$DIR/acl")
if [ -n "$OWNER" ] && [ "${SHARE_DOOR:-}" != yes ]; then
    fail "door ID '$DOOR' is already used by '$OWNER'; a remote unlock would open both. Choose another door ID, or run this command again with SHARE_DOOR=yes in front if '$DEVICE' replaces '$OWNER'.
门编号「$DOOR」已被「$OWNER」占用，远程开门会同时打开两边。请换一个门编号；如果「$DEVICE」是用来替换「$OWNER」的，在命令前加 SHARE_DOOR=yes 再执行一次。"
fi
NEW=$(mktemp -d)
trap 'rm -rf "$NEW"' EXIT
umask 077
: > "$NEW/passwd"

account() {   # account <user> <password>
    [ "${#2}" -ge 12 ] || fail "the password of $1 must have at least 12 characters"
    case "$2" in *[!A-Za-z0-9_+/=.-]*) fail "the password of $1 may only use letters, digits and _+/=.-" ;; esac
    printf '%s:%s\n' "$1" "$2" >> "$NEW/passwd"
}
if [ -n "${CONSOLE_MQTT_PASSWORD:-}" ]; then
    account console "$CONSOLE_MQTT_PASSWORD"
elif ! grep -q '^console:' "$DIR/passwd"; then
    fail "CONSOLE_MQTT_PASSWORD is required the first time"
fi
account "door-$DEVICE" "${DOOR_MQTT_PASSWORD:-}"

# Hash them, then keep every other account that was already there.
docker run --rm -u "$(id -u):$(id -g)" -v "$NEW:/work" "$IMAGE" mosquitto_passwd -U /work/passwd
awk -F: 'NR == FNR { new[$1] = 1; next } !($1 in new)' "$NEW/passwd" "$DIR/passwd" > "$NEW/kept"
cat "$NEW/kept" >> "$NEW/passwd"

# One "user" block per account; this door's block is replaced.
if ! grep -qx 'user console' "$DIR/acl"; then
    cat > "$NEW/acl" <<ACL
user console
topic read access/v1/#
topic write access/v1/commands/#
topic readwrite recamera/#
ACL
fi
awk -v user="user door-$DEVICE" '/^user / { skip = ($0 == user) } !skip' "$DIR/acl" >> "$NEW/acl"
cat >> "$NEW/acl" <<ACL
user door-$DEVICE
topic write access/v1/events
topic write access/v1/receipts/#
topic write access/v1/status/$DEVICE
topic write access/v1/facedb/status/$DEVICE
topic read access/v1/commands/$DOOR
ACL

# The broker reads both files as its own user, so they are world-readable; the
# directory is not.
chmod 700 "$DIR"
cat "$NEW/passwd" > "$DIR/passwd"
cat "$NEW/acl" > "$DIR/acl"
chmod 644 "$DIR/passwd" "$DIR/acl"
if docker inspect "$CONTAINER" >/dev/null 2>&1; then
    docker kill -s HUP "$CONTAINER" >/dev/null 2>&1 || true
fi
echo "account ready: door-$DEVICE"
