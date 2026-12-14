#!/bin/sh
# Leest de opties van de add-on en start Tailscale via containerboot.
# Met funnel (standaard aan) krijgt de box ook een publiek https-adres: https://<hostname>.<tailnet>.ts.net.
# Zo bereikt de app de box over internet, ook zonder Tailscale op de gsm. Home Assistant vraagt altijd aanmelding.
# Tailscale ontcijfert het https-verkeer en geeft het als gewone TCP door aan Home Assistant.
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
    fi
    # Het publieke adres stuurt de versleutelde verbinding als gewone TCP door naar Home Assistant (geen
    # HTTP-proxy). Zo voegt de tunnel geen X-Forwarded-For toe en hoeft Home Assistant niets te weten
    # van een proxy: geen aanpassing in configuration.yaml nodig, op elke box hetzelfde.
    sed "s/__POORT__/$POORT/" /serve.json > /data/serve.json
    export TS_SERVE_CONFIG=/data/serve.json
    echo "THS Tunnel: publiek adres aan, voorlopig naar poort $POORT"
    # Op welke poort Home Assistant echt luistert, zien we pas als het draait (8123, of 80 bij sommige boxen).
    # containerboot volgt dit bestand: als de poort verandert, past het publieke adres zich vanzelf aan.
    (
        HUIDIG="$POORT"
        while true; do
            for P in 8123 80; do
                if wget -q -T 5 -O /dev/null "http://127.0.0.1:$P/manifest.json" 2>/dev/null; then
                    if [ "$P" != "$HUIDIG" ]; then
                        sed "s/__POORT__/$P/" /serve.json > /data/serve.json.nieuw && mv /data/serve.json.nieuw /data/serve.json
                        echo "THS Tunnel: Home Assistant luistert op poort $P, publiek adres aangepast"
                        HUIDIG="$P"
                    fi
                    break
                fi
            done
            sleep 60
        done
    ) &
fi

echo "THS Tunnel start als ${TS_HOSTNAME:-hub}"
exec /usr/local/bin/containerboot
