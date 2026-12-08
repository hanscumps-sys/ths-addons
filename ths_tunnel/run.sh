#!/bin/sh
# Leest de opties van de add-on en start Tailscale via containerboot.
set -e
OPT=/data/options.json
export TS_AUTHKEY="$(jq -r '.authkey // ""' $OPT)"
HN="$(jq -r '.hostname // ""' $OPT)"
TAGS="$(jq -r '.tags // "tag:hub"' $OPT)"
[ -n "$HN" ] && export TS_HOSTNAME="$HN"
export TS_STATE_DIR=/data/tailscale
export TS_USERSPACE=false
export TS_AUTH_ONCE=true
export TS_EXTRA_ARGS="--advertise-tags=$TAGS --accept-dns=false"
mkdir -p "$TS_STATE_DIR"
echo "THS Tunnel start als ${TS_HOSTNAME:-hub}"
exec /usr/local/bin/containerboot
