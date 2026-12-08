"""Maakt van een scanrapport een korte meldingstekst in gewone taal."""

TOESTELLEN = {
    "192.168.0.1": "Router",
    "192.168.0.2": "Proxmox-server",
    "192.168.0.101": "Jellyfin",
    "192.168.0.112": "Apple TV",
    "192.168.0.133": "iSponsorBlockTV",
    "192.168.0.150": "Pi-hole",
    "192.168.0.151": "Dashboard",
    "192.168.0.152": "Scanner",
}

KORT = [
    ("(SSH)", "oude versleuteling voor beheer op afstand"),
    ("Source Control Management", "interne bestanden zichtbaar op webpagina"),
    ("DNS Cache Snooping", "verraadt welke sites bezocht zijn"),
    ("TCP Timestamps", "verraadt hoe lang het aan staat"),
    ("ICMP Timestamp", "verraadt zijn klok"),
    ("Default Credentials", "STANDAARDWACHTWOORD in gebruik"),
    ("Default Password", "STANDAARDWACHTWOORD in gebruik"),
    ("End of Life", "verouderde software zonder updates"),
    ("Telnet", "onbeveiligde toegang (Telnet) staat open"),
    ("FTP", "onbeveiligde bestandsoverdracht (FTP)"),
    ("SSL/TLS", "verouderde of zwakke beveiligde verbinding"),
]


def kort(titel):
    for woord, tekst in KORT:
        if woord.lower() in titel.lower():
            return tekst
    return titel


def toestel(i):
    return TOESTELLEN.get(i["ip"]) or i.get("naam") or ("onbekend toestel " + i["ip"])


def bericht(r):
    """Hoog en middel apart per toestel opsommen; laag alleen tellen."""
    regels = []
    for niveau, test, icoon in (("Hoog", lambda e: e >= 7, "🔴"), ("Middel", lambda e: 4 <= e < 7, "🟠")):
        per = {}
        for i in r["bevindingen"]:
            if test(i["ernst"]):
                per.setdefault(toestel(i), set()).add(kort(i["titel"]))
        if per:
            regels.append(f"{icoon} {niveau}:")
            for t, probs in sorted(per.items()):
                regels.append(f"• {t}: " + "; ".join(sorted(probs)))
    if r["laag"]:
        regels.append(f"🔵 Laag: {r['laag']} onschuldige details")
    if not regels:
        regels.append("Niets gevonden. 👍")
    tekst = "\n".join(regels)
    if len(tekst) > 3800:
        tekst = tekst[:3800] + "\n…"
    return tekst
