#!/usr/bin/env python3
"""Zet de status van de thuisserver (temp-api) om naar Prometheus metrics.
Draait elke minuut via cron, schrijft naar de textfile map van node-exporter."""
import json, os, re, subprocess, urllib.request

UIT = "/var/lib/prometheus/node-exporter/homelab.prom"


def getal(s):
    m = re.search(r"[-\d.,]+", str(s or ""))
    return float(m.group().replace(",", ".")) if m else None


def main():
    d = json.load(urllib.request.urlopen("http://192.168.0.2:9101/", timeout=20))
    r = []

    def m(naam, waarde, help_, labels=""):
        if waarde is None:
            return
        if not any(x.startswith(f"# HELP {naam} ") for x in r):
            r.append(f"# HELP {naam} {help_}")
            r.append(f"# TYPE {naam} gauge")
        r.append(f"{naam}{labels} {waarde}")

    m("homelab_power_watts", getal(d.get("verbruik_nu")), "Stroomverbruik van de hele server")
    m("homelab_cpu_power_watts", getal(d.get("cpu_w")), "Stroomverbruik van de processor")
    m("homelab_disk_wear_percent", getal(d.get("schijf_slijtage")), "Slijtage van de NVMe SSD")
    m("homelab_disk_healthy", 1 if d.get("schijf_status") == "Gezond" else 0, "SMART status van de SSD")

    w = d.get("wazuh") or {}
    if "/" in str(w.get("toestellen", "")):
        actief, totaal = w["toestellen"].split("/")
        m("homelab_wazuh_agents", actief, "Wazuh agents", '{state="active"}')
        m("homelab_wazuh_agents", totaal, "Wazuh agents", '{state="total"}')
    for k, lvl in (("ernstig", "high"), ("aandacht", "medium"), ("totaal", "all")):
        m("homelab_wazuh_alerts_today", w.get(k), "Wazuh meldingen vandaag", f'{{level="{lvl}"}}')
    m("homelab_honeypot_hits_today", w.get("honeypot"), "Meldingen van de honeypot vandaag")

    m("homelab_backup_ok", 1 if d.get("backup") == "Gelukt" else 0, "Laatste back-up gelukt")
    m("homelab_offsite_ok", 1 if d.get("onedrive") == "Gelukt" else 0, "Laatste upload naar OneDrive gelukt")
    try:
        snaps = json.loads(subprocess.run(
            ["pvesh", "get", "/nodes/pve/storage/pbs/content", "--output-format", "json"],
            capture_output=True, text=True, timeout=60).stdout)
        m("homelab_backup_last_timestamp", max(s["ctime"] for s in snaps), "Tijdstip van de nieuwste back-up")
        m("homelab_backup_snapshots", len(snaps), "Aantal back-ups op de Backup Server")
    except Exception:
        pass

    for k, sev in (("hoog", "high"), ("middel", "medium"), ("laag", "low")):
        m("homelab_scan_findings", (d.get("scan") or {}).get(k), "Bevindingen van de laatste Greenbone scan", f'{{severity="{sev}"}}')

    tmp = UIT + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(r) + "\n")
    os.replace(tmp, UIT)


if __name__ == "__main__":
    main()
