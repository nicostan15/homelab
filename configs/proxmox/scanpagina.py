"""Rapportpagina van de beveiligingsscan (wordt ingeladen door temp-api.py)."""
import html, json, os

BESTAND = "/var/lib/scanrapport.json"

TOESTELLEN = {
    "192.168.0.1": "Router (TP-Link)",
    "192.168.0.2": "Proxmox-server",
    "192.168.0.101": "Jellyfin",
    "192.168.0.133": "iSponsorBlockTV",
    "192.168.0.150": "Pi-hole",
    "192.168.0.151": "Dashboard",
    "192.168.0.152": "Beveiligingsscanner",
    "192.168.0.153": "Minecraft-server",
    "192.168.0.154": "Wazuh (beveiligingsmonitor)",
    "192.168.0.155": "Backup Server",
    "192.168.0.156": "Honeypot (nep-NAS, mag verdacht lijken)",
    "192.168.0.157": "Grafana (grafieken)",
    "192.168.0.112": "Apple-toestel (Apple TV?)",
}

# Uitleg in gewone taal voor bevindingen die vaak voorkomen: (zoekwoord, wat is het, wat doen)
UITLEG = [
    ("(SSH)", "Het toestel laat oudere, zwakkere versleuteling toe voor beheer op afstand (SSH). "
              "Alleen iemand die al op je eigen netwerk zit, zou hier misbruik van kunnen maken.",
     "Router: kijk of er een firmware-update is. Servers: dit kan Claude voor je dichtzetten."),
    ("Source Control Management", "De webpagina laat interne programmeerbestanden (.git) zien. "
              "Daarin staat geen persoonlijke info, en het is alleen zichtbaar binnen je eigen netwerk.",
     "Weinig risico. Kan dichtgezet worden in de webserver van Pi-hole."),
    ("DNS Cache Snooping", "Dit toestel beantwoordt DNS-vragen op een manier waardoor anderen op je netwerk "
              "kunnen raden welke websites onlangs bezocht zijn.",
     "Zoek uit welk toestel dit is; vaak een slim toestel of een tweede router."),
    ("TCP Timestamps", "Het toestel verraadt ongeveer hoe lang het al aan staat. Onschuldig.",
     "Niets nodig."),
    ("ICMP Timestamp", "Het toestel antwoordt met zijn klok op een ping. Onschuldig.",
     "Niets nodig."),
]


def _uitleg(titel):
    for woord, wat, doen in UITLEG:
        if woord in titel:
            return wat, doen
    return None, None


def lees():
    if not os.path.exists(BESTAND):
        return None
    with open(BESTAND) as f:
        return json.load(f)


def samenvatting():
    r = lees()
    if not r:
        return {"datum": "nog geen", "hoog": "-", "middel": "-", "laag": "-"}
    return {k: r[k] for k in ("datum", "hoog", "middel", "laag")}


def pagina():
    r = lees()
    e = html.escape
    if not r:
        body = "<p>Er is nog geen scan gedaan.</p>"
    else:
        rijen = []
        for i in sorted(r["bevindingen"], key=lambda x: -x["ernst"]):
            niveau = "hoog" if i["ernst"] >= 7 else "middel" if i["ernst"] >= 4 else "laag"
            toestel = TOESTELLEN.get(i["ip"]) or i["naam"] or "Onbekend toestel"
            wat, doen = _uitleg(i["titel"])
            wat = wat or i["uitleg"]
            doen = doen or i["oplossing"]
            rijen.append(
                f'<div class="kaart {niveau}"><div class="kop"><span class="lbl {niveau}">{niveau}</span>'
                f'<b>{e(i["titel"])}</b></div>'
                f'<div class="wie">{e(toestel)} · {e(i["ip"])} · poort {e(i["poort"])}</div>'
                f'<p>{e(wat)}</p>' + (f'<p class="doen"><b>Wat doen:</b> {e(doen)}</p>' if doen else "") + "</div>")
        body = (f'<div class="tel"><div class="hoog"><b>{r["hoog"]}</b>hoog</div>'
                f'<div class="middel"><b>{r["middel"]}</b>middel</div>'
                f'<div class="laag"><b>{r["laag"]}</b>laag</div></div>'
                f'<p class="sub">Scan van {e(r["datum"])} · {r["toestellen"]} toestellen met bevindingen</p>'
                + "".join(rijen))
    return f"""<!DOCTYPE html><html lang="nl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Beveiligingsscan</title><style>
body{{margin:0;font-family:system-ui,sans-serif;background:linear-gradient(160deg,#0b1220,#111827 60%,#1e1b4b);color:#e5e7eb;min-height:100vh}}
main{{max-width:820px;margin:auto;padding:24px 16px}}h1{{font-size:22px;margin:0 0 4px}}
.sub{{color:#9ca3af;font-size:14px}}a{{color:#93c5fd}}
.tel{{display:flex;gap:12px;margin:16px 0 4px}}.tel div{{flex:1;text-align:center;padding:12px;border-radius:14px;background:#ffffff0d;font-size:13px;text-transform:uppercase}}
.tel b{{display:block;font-size:28px}}.tel .hoog b{{color:#f87171}}.tel .middel b{{color:#fbbf24}}.tel .laag b{{color:#60a5fa}}
.kaart{{background:#ffffff0d;border:1px solid #ffffff14;border-left:4px solid #60a5fa;border-radius:12px;padding:12px 14px;margin:10px 0}}
.kaart.hoog{{border-left-color:#f87171}}.kaart.middel{{border-left-color:#fbbf24}}
.kop{{display:flex;gap:8px;align-items:center}}.lbl{{font-size:11px;font-weight:700;text-transform:uppercase;padding:2px 8px;border-radius:99px;background:#60a5fa33;color:#93c5fd}}
.lbl.hoog{{background:#f8717133;color:#fca5a5}}.lbl.middel{{background:#fbbf2433;color:#fcd34d}}
.wie{{color:#9ca3af;font-size:13px;margin:4px 0}}p{{margin:6px 0;font-size:14px;line-height:1.45}}.doen{{color:#d1d5db}}
</style></head><body><main><h1>🛡️ Beveiligingsscan</h1>
<p class="sub">Volledig rapport (met de scanner aan): <a href="http://scan.thuis">scan.thuis</a> · <a href="http://192.168.0.151/">terug naar dashboard</a></p>
{body}</main></body></html>"""
