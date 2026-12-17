"""
Zet de laatste stand van de gsm van de bewoner als entiteiten in Home Assistant, zodat de familie-app,
het teamdashboard en de geschiedenis van HA ze zien zonder dat iets buiten de hub moet draaien.
Geen locatie in HA: enkel thuis/weg, stappen, batterij en de laatste melding. De ruwe gegevens staan in bewoner.db.
"""
import datetime as dt, json, os, sys, urllib.request

URL = "http://supervisor/core/api/states/"


def _zet(entiteit, staat, attr):
    token = os.environ.get("SUPERVISOR_TOKEN")
    if not token:
        return
    req = urllib.request.Request(URL + entiteit, method="POST",
                                 data=json.dumps({"state": staat, "attributes": attr}).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10).close()
    except Exception as e:
        print(f"ths_bewoner: HA bijwerken mislukt ({entiteit}): {e}", file=sys.stderr)


def tijd(ts):
    return dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


MELDINGEN = {"val_vermoed": "Mogelijke val", "val_alarm": "Valalarm", "val_ok": "Val: ik ben OK",
             "val_klap": "Klap, geen val", "sos": "SOS"}


def verwerk(ts, t, d, stappen_vandaag=None):
    """Eén gebeurtenis van de gsm doorgeven aan HA (enkel wat nuttig is om te tonen)."""
    if t in ("thuis", "weg"):
        _zet("binary_sensor.ths_bewoner_thuis", "on" if t == "thuis" else "off",
             {"friendly_name": "Bewoner thuis", "device_class": "presence", "sinds": tijd(ts)})
    elif t == "status":
        if stappen_vandaag is not None:
            _zet("sensor.ths_bewoner_stappen_vandaag", int(stappen_vandaag),
                 {"friendly_name": "Stappen bewoner vandaag", "unit_of_measurement": "stappen", "icon": "mdi:walk"})
        if int(d.get("batterij", -1)) >= 0:
            _zet("sensor.ths_bewoner_gsm_batterij", int(d["batterij"]),
                 {"friendly_name": "Gsm bewoner batterij", "unit_of_measurement": "%", "device_class": "battery"})
    elif t in MELDINGEN:
        a = {"friendly_name": "Laatste melding bewoner", "icon": "mdi:alert", "tijd": tijd(ts)}
        for k in ("g", "kanteling", "sd", "stappen", "reden", "ruw"):
            if k in d:
                a[k] = d[k]
        _zet("sensor.ths_bewoner_laatste_melding", MELDINGEN[t], a)
    _zet("sensor.ths_bewoner_laatst_gehoord", tijd(ts),
         {"friendly_name": "Gsm bewoner laatst gehoord", "device_class": "timestamp"})
