#!/bin/sh
# Zorgt dat Home Assistant de tunnel (127.0.0.1) als proxy vertrouwt; anders weigert HA verzoeken via het publieke adres (400).
# Kan met: een http:-blok in configuration.yaml, "http: !include bestand.yaml", of geen http: (dan voegen we het toe).
# Raakt niets aan als het al goed staat. Een wijziging werkt na de volgende herstart van Home Assistant.
CONF="$1"
MAP="$(dirname "$CONF")"

# Waar staat de http-instelling?
DOEL="$CONF"
INC="$(sed -n 's/^http:[[:space:]]*!include[[:space:]]\{1,\}\([^[:space:]#]\{1,\}\).*/\1/p' "$CONF" | head -n1)"
if [ -n "$INC" ]; then DOEL="$MAP/$INC"; [ -f "$DOEL" ] || : > "$DOEL"; fi
echo "THS Tunnel: http-instelling in $(basename "$DOEL")"
grep -n -E '^(http:|[[:space:]]*(server_port|use_x_forwarded_for|trusted_proxies|ssl_certificate):|[[:space:]]*-[[:space:]]*(127|::1|172))' "$DOEL" | sed 's/^/THS Tunnel:   /'

if grep -q 'use_x_forwarded_for:[[:space:]]*true' "$DOEL" && grep -q '^[[:space:]]*-[[:space:]]*127\.0\.0\.1' "$DOEL"; then
    echo "THS Tunnel: proxy staat al goed"; exit 0
fi
if grep -q 'trusted_proxies' "$DOEL"; then
    echo "THS Tunnel: er staat al een eigen trusted_proxies; voeg 127.0.0.1 en ::1 zelf toe"; exit 0
fi
cp "$DOEL" "$DOEL.ths-voor-tunnel"
if [ -n "$INC" ]; then
    # Bestand met enkel de inhoud van http: (zonder inspringen)
    printf '\nuse_x_forwarded_for: true\ntrusted_proxies:\n  - 127.0.0.1\n  - ::1\n' >> "$DOEL"
elif grep -q '^http:[[:space:]]*\(#.*\)\{0,1\}$' "$CONF"; then
    awk '{print} /^http:[[:space:]]*(#.*)?$/ && !gedaan {print "  use_x_forwarded_for: true"; print "  trusted_proxies:"; print "    - 127.0.0.1"; print "    - ::1"; gedaan=1}' "$CONF.ths-voor-tunnel" > "$CONF"
elif grep -q '^http:' "$CONF"; then
    echo "THS Tunnel: http: in configuration.yaml heeft een vorm die ik niet aanpas"; exit 0
else
    printf '\nhttp:\n  use_x_forwarded_for: true\n  trusted_proxies:\n    - 127.0.0.1\n    - ::1\n' >> "$CONF"
fi
touch /data/herstart-nodig
echo "THS Tunnel: proxy-instelling toegevoegd in $(basename "$DOEL"); werkt na een herstart van Home Assistant"
