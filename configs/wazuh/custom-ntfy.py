#!/var/ossec/framework/python/bin/python3
"""Wazuh -> ntfy: stuurt belangrijke beveiligingsmeldingen naar de gsm.
Wordt door wazuh-integratord aangeroepen met: <alert-bestand> <api-key> <hook-url>"""
import json, os, ssl, sys, time, urllib.request

STAAT = "/var/ossec/integrations/.ntfy-laatst.json"
STIL = 30 * 60  # zelfde regel op zelfde toestel: max. 1 melding per half uur
# regels waarop Wazuh het IP automatisch blokkeert (active response) en de uitzonderingen
BLOKKEER = {"5712", "5720", "5763", "100201"}
WIT = {"127.0.0.1", "192.168.0.1", "192.168.0.2", "192.168.0.150", "192.168.0.151",
       "192.168.0.152", "192.168.0.154", "192.168.0.155"}


def main():
    alert = json.load(open(sys.argv[1]))
    url = sys.argv[3]
    rule = alert.get("rule", {})
    niveau = int(rule.get("level", 0))
    toestel = alert.get("agent", {}).get("name", "?")
    sleutel = f"{toestel}:{rule.get('id')}"

    try:
        staat = json.load(open(STAAT))
    except Exception:
        staat = {}
    nu = time.time()
    if nu - staat.get(sleutel, 0) < STIL:
        return

    regels = [f"Toestel: {toestel}", f"Ernst: {niveau} van 15"]
    data = alert.get("data", {})
    if data.get("srcip") or data.get("src_host"):
        regels.append(f"Van IP: {data.get('srcip') or data.get('src_host')}")
    if data.get("dst_port") and data.get("node_id"):
        regels.append(f"Op poort: {data['dst_port']} van de nep-NAS (honeypot)")
    logdata = data.get("logdata") if isinstance(data.get("logdata"), dict) else {}
    if logdata.get("USERNAME"):
        regels.append(f"Geprobeerde gebruiker: {logdata['USERNAME']}")
    if data.get("dstuser") or data.get("srcuser"):
        regels.append(f"Gebruiker: {data.get('dstuser') or data.get('srcuser')}")
    if alert.get("syscheck", {}).get("path"):
        regels.append(f"Bestand: {alert['syscheck']['path']}")
    regels.append(f"Regel {rule.get('id')}: {rule.get('description', '')}")
    if str(rule.get("id")) in BLOKKEER and (data.get("srcip") or data.get("src_host")) not in WIT:
        regels.append("🚫 Dit IP-adres is automatisch 10 minuten geblokkeerd op alle toestellen.")

    req = urllib.request.Request(url, data="\n".join(regels).encode(), method="POST", headers={
        "Title": f"Wazuh: {rule.get('description', 'beveiligingsmelding')}"[:120].encode("latin-1", "replace").decode("latin-1"),
        "Priority": "high" if niveau >= 12 else "default",
        "Tags": "rotating_light" if niveau >= 12 else "shield",
        "Click": "http://wazuh.thuis",
    })
    ctx = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
    urllib.request.urlopen(req, timeout=15, context=ctx)
    # pas na een geslaagde verzending onthouden
    staat = {k: v for k, v in staat.items() if nu - v < STIL}
    staat[sleutel] = nu
    json.dump(staat, open(STAAT, "w"))


if __name__ == "__main__":
    main()
