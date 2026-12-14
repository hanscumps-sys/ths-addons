#!/bin/sh
# Leest de opties van de add-on en start Tailscale via containerboot.
# Met funnel (standaard aan) krijgt de box ook een publiek https-adres: https://<hostname>.<tailnet>.ts.net.
# Zo bereikt de app de box over internet, ook zonder Tailscale op de gsm. Home Assistant vraagt altijd aanmelding.
set -e
OPT=/data/options.json
export TS_AUTHKEY="$(jq -r '.authkey // ""' $OPT)"
HN="$(jq -r '.hostname // ""' $OPT)"
TAGS="$(jq -r '.tags // "tag:hub"' $OPT)"
FUNNEL="$(jq -r 'if .funnel == false then "false" else "true" end' $OPT)"
[ -n "$HN" ] && export TS_HOSTNAME="$HN"
export TS_STATE_DIR=/data/tailscale
export TS_USERSPACE=false
export TS_AUTH_ONCE=true
export TS_EXTRA_ARGS="--advertise-tags=$TAGS --accept-dns=false"
mkdir -p "$TS_STATE_DIR"

if [ "$FUNNEL" = "true" ]; then
    CONF=/homeassistant/configuration.yaml
    POORT=8123
    if [ -f "$CONF" ]; then
        P="$(sed -n 's/^[[:space:]]*server_port:[[:space:]]*\([0-9][0-9]*\).*/\1/p' "$CONF" | head -n1)"
        [ -n "$P" ] && POORT="$P"
        /zet_proxy.sh "$CONF" || echo "THS Tunnel: kon de proxy-instelling niet zetten"
    fi
    sed "s/__POORT__/$POORT/" /serve.json > /data/serve.json
    export TS_SERVE_CONFIG=/data/serve.json
    echo "THS Tunnel: publiek adres aan, naar Home Assistant op poort $POORT"
fi

echo "THS Tunnel start als ${TS_HOSTNAME:-hub}"
exec /usr/local/bin/containerboot
