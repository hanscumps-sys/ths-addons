# Officieel Tailscale-image (multi-arch). Supervisor geeft BUILD_FROM mee; we gebruiken een vaste basis.
ARG BUILD_FROM
FROM tailscale/tailscale:stable
RUN apk add --no-cache jq
COPY run.sh /run.sh
COPY zet_proxy.sh /zet_proxy.sh
COPY serve.json /serve.json
RUN chmod a+x /run.sh /zet_proxy.sh
CMD ["/run.sh"]
