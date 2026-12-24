#!/bin/sh
# Create the broker accounts for one door, or change their passwords.
#
#   add-door.sh <config dir> <device ID> <relay ID>
#
# Passwords come from CONSOLE_MQTT_PASSWORD, DOOR_MQTT_PASSWORD and
# RELAY_MQTT_PASSWORD. The console's is only needed the first time. Files are
# rewritten in place because they are bind-mounted into the broker container.
set -eu

DIR=$1 DEVICE=$2 RELAY=$3
IMAGE=${MOSQUITTO_IMAGE:-eclipse-mosquitto:2.0}
CONTAINER=${MOSQUITTO_CONTAINER:-usa-mosquitto}

fail() { echo "$1" >&2; exit 1; }
for id in "$DEVICE" "$RELAY"; do
    case "$id" in
        "" | [!A-Za-z0-9]* | *[!A-Za-z0-9_.-]*) fail "invalid ID: '$id' (letters, digits, _ . - only)" ;;
    esac
done

mkdir -p "$DIR"
touch "$DIR/passwd" "$DIR/acl"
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
account "relay-$RELAY" "${RELAY_MQTT_PASSWORD:-}"

# Hash them, then keep every other account that was already there.
docker run --rm -u "$(id -u):$(id -g)" -v "$NEW:/work" "$IMAGE" mosquitto_passwd -U /work/passwd
awk -F: 'NR == FNR { new[$1] = 1; next } !($1 in new)' "$NEW/passwd" "$DIR/passwd" > "$NEW/kept"
cat "$NEW/kept" >> "$NEW/passwd"

# One "user" block per account; this door's two blocks are replaced.
if ! grep -qx 'user console' "$DIR/acl"; then
    cat > "$NEW/acl" <<ACL
user console
topic read access/v1/#
topic write access/v1/commands/#
topic readwrite recamera/#
ACL
fi
awk -v a="user door-$DEVICE" -v b="user relay-$RELAY" \
    '/^user / { skip = ($0 == a || $0 == b) } !skip' "$DIR/acl" >> "$NEW/acl"
cat >> "$NEW/acl" <<ACL
user door-$DEVICE
topic write access/v1/events
topic write access/v1/receipts/#
topic write access/v1/status/$DEVICE
topic write access/v1/facedb/status/$DEVICE
topic read access/v1/commands/$DEVICE
topic write access/v1/relay/$RELAY/set
topic read access/v1/relay/$RELAY/state
user relay-$RELAY
topic read access/v1/relay/$RELAY/set
topic write access/v1/relay/$RELAY/state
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
echo "accounts ready: door-$DEVICE, relay-$RELAY"
