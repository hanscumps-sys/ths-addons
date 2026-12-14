#!/bin/sh
# Zorgt dat Home Assistant de tunnel (127.0.0.1) als proxy vertrouwt; anders weigert HA verzoeken via het publieke adres.
# Raakt niets aan als het al goed staat. Een wijziging werkt na de volgende herstart van Home Assistant.
CONF="$1"
grep -q '^[[:space:]]*-[[:space:]]*127\.0\.0\.1' "$CONF" && grep -q 'use_x_forwarded_for:[[:space:]]*true' "$CONF" && { echo "THS Tunnel: proxy staat al goed"; exit 0; }
if grep -q 'trusted_proxies' "$CONF"; then
    echo "THS Tunnel: er staat al een eigen trusted_proxies in configuration.yaml; voeg 127.0.0.1 en ::1 zelf toe"
    exit 0
fi
cp "$CONF" "$CONF.ths-voor-tunnel"
BLOK='  use_x_forwarded_for: true\n  trusted_proxies:\n    - 127.0.0.1\n    - ::1'
if grep -q '^http:[[:space:]]*$' "$CONF"; then
    awk -v blok="$BLOK" '{print} /^http:[[:space:]]*$/ && !gedaan {gsub(/\\n/,"\n",blok); print blok; gedaan=1}' "$CONF.ths-voor-tunnel" > "$CONF"
elif grep -q '^http:' "$CONF"; then
    echo "THS Tunnel: http: in configuration.yaml heeft een vorm die ik niet aanpas"
    exit 0
else
    printf '\nhttp:\n%b\n' "$BLOK" >> "$CONF"
fi
touch /data/herstart-nodig
echo "THS Tunnel: proxy-instelling toegevoegd; werkt na een herstart van Home Assistant"
