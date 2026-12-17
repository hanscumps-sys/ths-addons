#!/usr/bin/env python3
"""Start ths_bewoner met de opties van de add-on. Alles blijft in /data (zit mee in de back-ups van de hub)."""
import json, os, sys

opt = json.load(open("/data/options.json", encoding="utf-8"))
if not opt.get("topic") or not opt.get("key"):
    print("ths_bewoner: geen topic of sleutel ingesteld; de installatie-app vult die in.", file=sys.stderr)
    sys.exit(1)
cfg = {"server": opt["server"], "topic": opt["topic"], "key": opt["key"]}
with open("/data/hub.json", "w", encoding="utf-8") as f:
    json.dump(cfg, f)
os.chmod("/data/hub.json", 0o600)
args = ["/app/ths_bewoner.py", "/data/hub.json", "--db", "/data/bewoner.db",
        "--naam", opt.get("naam") or "de bewoner", "--uur", str(opt.get("uur_samenvatting", 20)),
        "--ha"]
if os.path.exists("/data/bakens.json"):
    args += ["--bakens", "/data/bakens.json"]
os.execv(sys.executable, [sys.executable, "-u"] + args)
