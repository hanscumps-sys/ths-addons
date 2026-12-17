#!/usr/bin/env python3
"""
Stuurt meldingen en status van de hub naar de app The House Is Safe.

Gebruik in ons huis-platform:
    from ths_melding import Melder
    m = Melder("/config/ths/hub.json")
    m.melding("Geen beweging", "Sinds 10:30 geen beweging gezien in de woonkamer.", niveau="let_op")
    m.status(beweging="keuken om 10:12")      # elke 15 minuten

Of vanaf de command line (test):
    python ths_melding.py /config/ths/hub.json test

Alles wordt versleuteld (AES-256-GCM) voor het naar de meldingsserver gaat: die ziet enkel onleesbare tekst.
Niveaus: "dringend" (alarmgeluid), "let_op", "info".
"""
import base64, json, os, sys, time, urllib.request, uuid

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class Melder:
    def __init__(self, pad: str):
        with open(pad, encoding="utf-8") as f:
            c = json.load(f)
        self.url = c["server"].rstrip("/") + "/" + c["topic"]
        self.aes = AESGCM(base64.b64decode(c["key"]))

    def _stuur(self, data: dict) -> bool:
        nonce = os.urandom(12)
        body = base64.b64encode(nonce + self.aes.encrypt(nonce, json.dumps(data).encode(), None))
        req = urllib.request.Request(self.url, data=body, method="POST", headers={"Content-Type": "text/plain"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return 200 <= r.status < 300
        except Exception as e:
            print(f"ths_melding: versturen mislukt: {e}", file=sys.stderr)
            return False

    def melding(self, titel: str, tekst: str, niveau: str = "let_op", id: str | None = None) -> bool:
        return self._stuur({"type": "melding", "id": id or uuid.uuid4().hex, "niveau": niveau,
                            "titel": titel, "tekst": tekst, "tijd": int(time.time())})

    def status(self, beweging: str | None = None) -> bool:
        d = {"type": "status", "tijd": int(time.time())}
        if beweging:
            d["beweging"] = beweging
        return self._stuur(d)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("gebruik: ths_melding.py <hub.json> test|status|dringend")
    m = Melder(sys.argv[1])
    actie = sys.argv[2]
    if actie == "status":
        print(m.status(beweging="test"))
    elif actie == "dringend":
        print(m.melding("Testmelding dringend", "Dit is een test van het alarmgeluid.", niveau="dringend"))
    else:
        print(m.status() and m.melding("Testmelding", "De hub kan meldingen sturen naar de app.", niveau="info"))
