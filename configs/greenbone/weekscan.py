#!/usr/bin/env python3
"""Wekelijkse Greenbone-scan: lekkenlijst bijwerken, thuisnetwerk scannen, melding sturen."""
import os, subprocess, sys, time, urllib.request
import xml.etree.ElementTree as ET

DIR = "/opt/greenbone"
TASK = open(f"{DIR}/task-id").read().strip() if os.path.exists(f"{DIR}/task-id") else ""
NTFY = open(f"{DIR}/ntfy-url").read().strip()
FULL_AND_FAST = "daba56c8-73ec-11df-a475-002264764cea"


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def gmp(xml):
    out = subprocess.run([f"{DIR}/gmp.sh", xml], capture_output=True, text=True).stdout
    try:
        return ET.fromstring(out)
    except ET.ParseError:
        return None


def ntfy(title, msg, prio="default", tags="shield"):
    req = urllib.request.Request(NTFY, data=msg.encode(), method="POST",
                                 headers={"Title": title, "Priority": prio, "Tags": tags,
                                          "Click": "http://192.168.0.2:9101/scanrapport"})
    urllib.request.urlopen(req, timeout=20)


def ready():
    feeds = gmp("<get_feeds/>")
    cfg = gmp(f'<get_configs config_id="{FULL_AND_FAST}"/>')
    if feeds is None or cfg is None or cfg.find("config") is None:
        return False
    return not any(f.find("currently_syncing") is not None for f in feeds.iter("feed"))


def task_info():
    t = gmp(f'<get_tasks task_id="{TASK}"/>')
    return None if t is None else t.find("task")


def main():
    update = "--geen-update" not in sys.argv
    if update:
        log("lekkenlijst bijwerken")
        subprocess.run(["docker", "compose", "-f", f"{DIR}/docker-compose.yml", "pull", "-q"])
        subprocess.run(["docker", "compose", "-f", f"{DIR}/docker-compose.yml", "up", "-d"])

    log("wachten tot Greenbone klaar is")
    deadline = time.time() + 4 * 3600
    while not ready():
        if time.time() > deadline:
            ntfy("Beveiligingsscan mislukt", "Greenbone werd niet klaar binnen 4 uur.", "high", "warning")
            return 1
        time.sleep(60)

    log("scan starten")
    gmp(f'<start_task task_id="{TASK}"/>')
    deadline = time.time() + 8 * 3600
    while True:
        time.sleep(60)
        t = task_info()
        status = t.findtext("status") if t is not None else "?"
        if status in ("Done", "Stopped", "Interrupted"):
            break
        if time.time() > deadline:
            gmp(f'<stop_task task_id="{TASK}"/>')
            status = "te lang"
            break
    log(f"scan klaar: {status}")

    t = task_info()
    rep = t.find("last_report/report") if t is not None else None
    if status != "Done" or rep is None:
        ntfy("Beveiligingsscan mislukt", f"De scan stopte met status: {status}.", "high", "warning")
        return 1

    r = rapport(rep.get("id"))
    hoog, middel, laag = r["hoog"], r["middel"], r["laag"]
    sys.path.insert(0, DIR)
    import scanbericht
    tekst = scanbericht.bericht(r)
    if hoog:
        ntfy("Ernstige lekken gevonden!", tekst, "high", "rotating_light")
    elif middel:
        ntfy("Beveiligingsscan: aandachtspunten", tekst, "default", "warning")
    else:
        ntfy("Beveiligingsscan: alles in orde", tekst, "low", "white_check_mark")
    log(tekst)
    return 0


def rapport(rid):
    """Bevindingen bewaren als JSON, zodat het rapport ook leesbaar is als de scanner uit staat."""
    import json
    r = gmp(f'<get_results filter="report_id={rid} severity>0 rows=500 sort-reverse=severity min_qod=70"/>')
    items = []
    for res in r.findall("result") if r is not None else []:
        if float(res.findtext("severity") or 0) <= 0:
            continue
        h = res.find("host")
        nvt = res.find("nvt")
        tags = dict(p.split("=", 1) for p in (nvt.findtext("tags") or "").split("|") if "=" in p) if nvt is not None else {}
        items.append({
            "ernst": float(res.findtext("severity") or 0),
            "ip": (h.text or "").strip() if h is not None else "",
            "naam": (h.findtext("hostname") or "") if h is not None else "",
            "poort": res.findtext("port") or "",
            "titel": res.findtext("name") or "",
            "uitleg": tags.get("summary", ""),
            "oplossing": (nvt.findtext("solution") if nvt is not None else "") or tags.get("solution", ""),
        })
    out = {
        "datum": time.strftime("%d/%m %H:%M"),
        "hoog": sum(i["ernst"] >= 7 for i in items),
        "middel": sum(4 <= i["ernst"] < 7 for i in items),
        "laag": sum(0 < i["ernst"] < 4 for i in items),
        "toestellen": len({i["ip"] for i in items}),
        "bevindingen": items,
    }
    with open(f"{DIR}/rapport.json", "w") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


if __name__ == "__main__":
    sys.exit(main())
