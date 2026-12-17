#!/usr/bin/env python3
"""
Ontvangt de metingen van de gsm van de bewoner en slaat ze op de hub op. Stuurt elke avond een korte
dagsamenvatting naar de familie.

    python ths_bewoner.py /config/ths/hub.json --db /config/ths/bewoner.db --naam Jan --uur 20

Wat de gsm stuurt (versleuteld, via <topic>-b):
  loc (lat, lon, acc), thuis / weg, stappen (in status), scherm_aan / scherm_uit / ontgrendeld,
  laden_aan / laden_uit, ble (bakens met signaalsterkte), val_vermoed / val_ok / val_alarm, sos, ok, status.

De ruwe gegevens blijven op de hub (SQLite). Naar de familie gaat enkel de dagsamenvatting;
SOS en vallen stuurt de gsm zelf al rechtstreeks door.

Kamers: zet in /config/ths/bakens.json welke baken in welke kamer hangt, bv.
    {"AA:BB:CC:DD:EE:FF": "keuken", "e2c56db5...:1:2": "slaapkamer"}
"""
import argparse, base64, datetime as dt, json, os, sqlite3, sys, threading, time, urllib.request

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ths_melding import Melder  # noqa: E402

HA = None  # ha_staat-module als --ha: laatste stand ook als entiteiten in Home Assistant


def stappen_vandaag(db):
    nu = dt.datetime.now()
    begin = dt.datetime.combine(nu.date() if nu.hour >= 4 else nu.date() - dt.timedelta(days=1), dt.time(4, 0))
    tot = 0
    for (d,) in db.execute("SELECT data FROM bewoner_events WHERE type='status' AND ts>=?", (int(begin.timestamp()),)):
        try:
            tot += max(0, int(json.loads(d or "{}").get("stappen", 0)))
        except (ValueError, TypeError):
            pass
    return tot


def open_db(pad):
    db = sqlite3.connect(pad, check_same_thread=False)
    db.execute("CREATE TABLE IF NOT EXISTS bewoner_events (ts INTEGER, type TEXT, data TEXT)")
    db.execute("CREATE INDEX IF NOT EXISTS i_ts ON bewoner_events(ts)")
    db.execute("CREATE TABLE IF NOT EXISTS stand (k TEXT PRIMARY KEY, v TEXT)")
    db.commit()
    return db


def stand(db, k, v=None):
    if v is None:
        r = db.execute("SELECT v FROM stand WHERE k=?", (k,)).fetchone()
        return r[0] if r else None
    db.execute("INSERT OR REPLACE INTO stand VALUES (?,?)", (k, v))
    db.commit()


def luister(cfg, db, slot):
    aes = AESGCM(base64.b64decode(cfg["key"]))
    url = cfg["server"].rstrip("/") + "/" + cfg["topic"] + "-b/json"
    wacht = 2
    while True:
        since = stand(db, "since") or "24h"
        try:
            with urllib.request.urlopen(f"{url}?since={since}", timeout=120) as r:
                wacht = 2
                for lijn in r:
                    try:
                        m = json.loads(lijn)
                    except ValueError:
                        continue
                    if m.get("event") != "message":
                        continue
                    try:
                        raw = base64.b64decode(m["message"])
                        p = json.loads(aes.decrypt(raw[:12], raw[12:], None))
                    except Exception:
                        stand(db, "since", m["id"])
                        continue
                    nieuw = []
                    with slot:
                        for e in p.get("ev", []):
                            rij = (int(e.pop("ts", m.get("time", time.time()))), e.pop("t", "?"), e)
                            db.execute("INSERT INTO bewoner_events VALUES (?,?,?)", (rij[0], rij[1], json.dumps(e)))
                            nieuw.append(rij)
                        db.commit()
                        stand(db, "since", m["id"])
                        st = stappen_vandaag(db) if HA else None
                    if HA:
                        for ts, t, e in nieuw:
                            HA.verwerk(ts, t, e, st)
        except Exception as ex:
            print(f"ths_bewoner: verbinding: {ex}", file=sys.stderr)
        time.sleep(wacht)
        wacht = min(wacht * 2, 60)


def samenvatting(db, naam, dag, bakens):
    begin = int(dt.datetime.combine(dag, dt.time(4, 0)).timestamp())
    eind = begin + 24 * 3600
    rijen = db.execute("SELECT ts, type, data FROM bewoner_events WHERE ts>=? AND ts<? ORDER BY ts",
                       (begin, eind)).fetchall()
    if not rijen:
        return None
    stappen, weg_sec, weg_sinds = 0, 0, None
    eerste, laatste, kamers, val, sos = None, None, {}, 0, 0
    for ts, t, d in rijen:
        d = json.loads(d or "{}")
        if t == "status":
            stappen += max(0, int(d.get("stappen", 0)))
        elif t == "weg":
            weg_sinds = ts
        elif t == "thuis" and weg_sinds:
            weg_sec += ts - weg_sinds
            weg_sinds = None
        elif t in ("ontgrendeld", "scherm_aan"):
            eerste = eerste or ts
            laatste = ts
        elif t == "ble" and d.get("b"):
            sterkste = d["b"][0]
            kamer = bakens.get(sterkste.get("id")) or bakens.get(sterkste.get("n"))
            if kamer:
                kamers[kamer] = kamers.get(kamer, 0) + 1
        elif t == "val_alarm":
            val += 1
        elif t == "sos":
            sos += 1
    uur = lambda ts: dt.datetime.fromtimestamp(ts).strftime("%H:%M")
    delen = []
    if eerste:
        delen.append(f"gsm voor het eerst gebruikt om {uur(eerste)}, laatst om {uur(laatste)}")
    delen.append(f"{stappen} stappen")
    if weg_sec:
        delen.append(f"{weg_sec // 3600} u {weg_sec % 3600 // 60} min buitenshuis")
    else:
        delen.append("de hele dag thuis")
    if kamers:
        top = sorted(kamers.items(), key=lambda kv: -kv[1])[:3]
        delen.append("meest in " + ", ".join(k for k, _ in top))
    if val or sos:
        delen.append(f"{val} valalarm(en), {sos} SOS")
    return f"Dag van {naam}: " + "; ".join(delen) + "."


def avond(cfg_pad, db, slot, naam, uur, bakens_pad):
    melder = Melder(cfg_pad)
    while True:
        nu = dt.datetime.now()
        vandaag = nu.date().isoformat()
        if nu.hour >= uur and stand(db, "samenvatting") != vandaag:
            bakens = {}
            if bakens_pad and os.path.exists(bakens_pad):
                with open(bakens_pad, encoding="utf-8") as f:
                    bakens = json.load(f)
            with slot:
                tekst = samenvatting(db, naam, nu.date(), bakens)
            if tekst:
                melder.melding(f"Dag van {naam}", tekst, niveau="info")
            stand(db, "samenvatting", vandaag)
        time.sleep(60)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("hub_json")
    a.add_argument("--db", default="bewoner.db")
    a.add_argument("--naam", default="de bewoner")
    a.add_argument("--uur", type=int, default=20, help="uur van de dagsamenvatting")
    a.add_argument("--bakens", default=None, help="json met baken -> kamer")
    a.add_argument("--nu", action="store_true", help="toon de samenvatting van vandaag en stop")
    a.add_argument("--ha", action="store_true", help="laatste stand ook als entiteiten in Home Assistant (add-on)")
    x = a.parse_args()
    with open(x.hub_json, encoding="utf-8") as f:
        cfg = json.load(f)
    db = open_db(x.db)
    if x.ha:
        global HA
        import ha_staat as HA
    slot = threading.Lock()
    if x.nu:
        bakens = json.load(open(x.bakens, encoding="utf-8")) if x.bakens else {}
        print(samenvatting(db, x.naam, dt.date.today(), bakens) or "Nog geen gegevens vandaag.")
        return
    threading.Thread(target=avond, args=(x.hub_json, db, slot, x.naam, x.uur, x.bakens), daemon=True).start()
    luister(cfg, db, slot)


if __name__ == "__main__":
    main()
