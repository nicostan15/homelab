#!/usr/bin/env python3
"""Korte Wazuh-samenvatting voor het dashboard (cron, elke 5 min) -> /opt/wazuh-samenvatting.json"""
import json, subprocess, time

D = ["docker", "compose", "-f", "/opt/wazuh-docker/single-node/docker-compose.yml", "exec", "-T", "wazuh.manager"]


def run(*cmd):
    return subprocess.run(D + list(cmd), capture_output=True, text=True, timeout=120).stdout


agents = [l for l in run("/var/ossec/bin/agent_control", "-l").splitlines() if "ID:" in l and "ID: 000" not in l]
actief = sum("Active" in l for l in agents)

ernstig = aandacht = totaal = honeypot = 0
for l in run("cat", "/var/ossec/logs/alerts/alerts.json").splitlines():
    try:
        a = json.loads(l)
        rule = a["rule"]
        if rule["id"] == "510" and "/dev/.lxc" in a.get("full_log", ""):
            continue  # oude meldingen van voor de uitzonderingsregel
        lvl = int(rule["level"])
    except Exception:
        continue
    if "sca" in rule.get("groups", []):
        continue  # CIS-controles van de configuratie: staan apart in Wazuh zelf
    totaal += 1
    if rule["id"] in ("100200", "100201"):
        honeypot += 1
    if lvl >= 10:
        ernstig += 1
    elif lvl >= 7:
        aandacht += 1

json.dump({
    "toestellen": f"{actief}/{len(agents)}",
    "ernstig": ernstig,
    "aandacht": aandacht,
    "totaal": totaal,
    "honeypot": honeypot,
    "bijgewerkt": time.strftime("%H:%M"),
}, open("/opt/wazuh-samenvatting.json", "w"))
