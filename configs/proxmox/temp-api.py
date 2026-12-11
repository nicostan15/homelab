#!/usr/bin/env python3
# Klein read-only endpoint met temperaturen voor het dashboard (alleen standaard Python).
import glob, json, os, subprocess, time
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, HTTPServer
import scanpagina
import mcpagina

def read(p):
    try: return int(open(p).read().strip())
    except Exception: return None

def temps():
    out = {}
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        name = open(h + "/name").read().strip()
        vals = {}
        for f in glob.glob(h + "/temp*_input"):
            v = read(f)
            if v is None: continue
            lbl = f.replace("_input", "_label")
            key = open(lbl).read().strip() if os.path.exists(lbl) else os.path.basename(f)
            vals[key] = round(v / 1000, 1)
        out[name] = vals
    cpu = out.get("coretemp", {})
    cores = [v for k, v in cpu.items() if k.startswith("Core")]
    nvme = out.get("nvme", {})
    return {
        "cpu_package": cpu.get("Package id 0"),
        "cpu_core_max": max(cores) if cores else None,
        "nvme": nvme.get("Composite", next(iter(nvme.values()), None)),
        "board": next(iter(out.get("acpitz", {}).values()), None),
    }


NAMES = {"night": "Stil", "day": "Normaal", "performance": "Performance"}

def conf():
    c = {}
    for line in open("/etc/pve-quiet.conf"):
        if "=" in line and not line.startswith("#"):
            k, v = line.strip().split("=", 1); c[k] = int(v)
    return c

def mode():
    c = conf(); s, e = c["NIGHT_START"], c["NIGHT_END"]
    try: cur = open("/run/pve-quiet.state").read().strip()
    except Exception: cur = "?"
    ovr = None
    if os.path.exists("/etc/pve-quiet.override"):
        m, until = open("/etc/pve-quiet.override").read().split()
        ovr = (m, int(until))
    h = time.localtime().tm_hour
    night = (h >= s or h < e) if s > e else (s <= h < e)
    nxt_h = e if night else s
    nxt_mode = "day" if night else "night"
    return {
        "stand": NAMES.get(cur, cur),
        "bron": ("Handmatig tot " + time.strftime("%H:%M", time.localtime(ovr[1]))) if ovr else "Automatisch",
        "schema": f"Stil {s:02d}:00-{e:02d}:00",
        "volgende": f"{nxt_h:02d}:00 naar {NAMES[nxt_mode]}",
    }

PAGE = """<!DOCTYPE html><html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Uren stille stand</title><style>
body{font-family:system-ui,sans-serif;background:#1e293b;color:#e2e8f0;display:flex;justify-content:center;padding:40px 16px}
.c{background:#273449;border-radius:12px;padding:24px 28px;max-width:360px;width:100%}
h1{font-size:20px;font-weight:500;margin:0 0 6px}p{color:#94a3b8;font-size:14px;margin:0 0 20px}
label{display:flex;justify-content:space-between;align-items:center;margin:12px 0;font-size:15px}
select{background:#1e293b;color:#e2e8f0;border:1px solid #475569;border-radius:8px;padding:6px 10px;font-size:15px}
.b{display:flex;gap:10px;margin-top:22px}button,a{flex:1;text-align:center;padding:9px;border-radius:8px;font-size:15px;text-decoration:none;cursor:pointer}
button{background:#3b82f6;color:#fff;border:0}a{color:#e2e8f0;border:1px solid #475569}.e{color:#f87171;font-size:14px}
</style></head><body><form class="c" action="/schema" method="get"><h1>Uren stille stand</h1>
<p>Tussen deze uren draait de server stil. Daarbuiten in de stand Normaal.</p>{err}
<label>Stil vanaf <select name="start">{s}</select></label>
<label>Stil tot <select name="end">{e}</select></label>
<div class="b"><a href="http://192.168.0.151/">Annuleren</a><button type="submit">Opslaan</button></div></form></body></html>"""

def opts(sel):
    return "".join(f'<option value="{h}"{" selected" if h == sel else ""}>{h:02d}:00</option>' for h in range(24))

def write_conf(s, e):
    open("/etc/pve-quiet.conf", "w").write(f"# Uren van de stille nachtstand (0-23)\nNIGHT_START={s}\nNIGHT_END={e}\n")
    subprocess.run(["/usr/local/sbin/pve-quiet.sh", "auto"], check=False)

# ---- Stroomverbruik (RAPL) en kosten ----

_schijf = {"t": 0, "d": {}}
HDD = "/dev/disk/by-id/ata-WDC_WD10SPZX-21Z10T0_WD-WXN1E18H22CA"

def schijf():
    # SMART-gegevens van de NVMe, 10 min gecachet
    if time.time() - _schijf["t"] < 600: return _schijf["d"]
    d = {}
    try:
        j = json.loads(subprocess.run(["smartctl", "-j", "-H", "-A", "/dev/nvme0"], capture_output=True, text=True, timeout=20).stdout)
        h = j.get("nvme_smart_health_information_log", {})
        ok = j.get("smart_status", {}).get("passed")
        d["schijf_status"] = "Gezond" if ok and h.get("media_errors", 0) == 0 else "LET OP"
        d["schijf_slijtage"] = f"{h.get('percentage_used', 0)} %"
        d["schijf_geschreven"] = f"{h.get('data_units_written', 0) * 512000 / 1e12:.1f} TB"
        d["schijf_uren"] = f"{h.get('power_on_hours', 0)} u"
    except Exception: pass
    # Harde schijf (USB): -n standby zodat het dashboard een slapende schijf niet wakker maakt
    try:
        j = json.loads(subprocess.run(["smartctl", "-j", "-n", "standby", "-H", "-A", "-d", "sat", HDD], capture_output=True, text=True, timeout=20).stdout)
        if "ata_smart_attributes" in j:
            a = {x["id"]: x["raw"]["value"] for x in j["ata_smart_attributes"]["table"]}
            fout = a.get(5, 0) + a.get(197, 0) + a.get(198, 0)
            ok = j.get("smart_status", {}).get("passed")
            d["hdd_status"] = "Gezond" if ok and fout == 0 else "LET OP"
            d["hdd_temp"] = f"{j.get('temperature', {}).get('current', '?')} °C"
            d["hdd_fouten"] = str(fout)
            d["hdd_uren"] = f"{a.get(9, 0)} u"
        elif _schijf["d"].get("hdd_status"):
            for k in ("hdd_status", "hdd_temp", "hdd_fouten", "hdd_uren"):
                d[k] = _schijf["d"].get(k, "?")
            d["hdd_temp"] = "slaapt"
        else:
            d["hdd_status"] = "Niet gevonden"
    except Exception: pass
    _schijf.update(t=time.time(), d=d)
    return d


_wazuh = {"t": 0, "d": {}}
def wazuh():
    # samenvatting uit de Wazuh-container (107), 2 min gecachet
    if time.time() - _wazuh["t"] < 120: return _wazuh["d"]
    d = {}
    try:
        out = subprocess.run(["pct", "exec", "107", "--", "cat", "/opt/wazuh-samenvatting.json"], capture_output=True, text=True, timeout=20).stdout
        d = {"wazuh": json.loads(out)}
    except Exception: pass
    _wazuh.update(t=time.time(), d=d)
    return d

import threading

# --- netwerkverkeer: elke 10 s meten, per container en voor de hele server ---
VERKEER = {}
def _bytes(dev):
    try:
        return int(read(f"/sys/class/net/{dev}/statistics/rx_bytes")) + int(read(f"/sys/class/net/{dev}/statistics/tx_bytes"))
    except Exception:
        return None
def _namen():
    n = {}
    for f in glob.glob("/etc/pve/lxc/*.conf"):
        try:
            for r in open(f):
                if r.startswith("hostname:"): n[os.path.basename(f)[:-5]] = r.split(":", 1)[1].strip()
        except Exception: pass
    return n
def _verkeer_lus():
    vorig, t0 = {}, time.time()
    while True:
        nu = {}
        for p in glob.glob("/sys/class/net/veth*i0"):
            nu[p.split("veth")[1][:-2]] = _bytes(os.path.basename(p))
        nu["server"] = _bytes("nic0")
        t = time.time(); dt = t - t0
        if vorig and dt > 0:
            rate = {k: (v - vorig[k]) * 8 / dt / 1e6 for k, v in nu.items() if v is not None and vorig.get(k) is not None and v >= vorig[k]}
            namen = _namen()
            ct = sorted(((v, k) for k, v in rate.items() if k != "server"), reverse=True)
            d = {"netwerk_nu": f"{rate.get('server', 0):.1f} Mbit/s"}
            if ct and ct[0][0] >= 0.05:
                d["drukste"] = f"{namen.get(ct[0][1], ct[0][1])} ({ct[0][0]:.1f} Mbit/s)"
            else:
                d["drukste"] = "rustig"
            VERKEER.clear(); VERKEER.update(d)
        vorig, t0 = nu, t
        time.sleep(10)
def verkeer():
    return dict(VERKEER)
RAPL = "/sys/class/powercap/intel-rapl:0"
EFILE = "/var/lib/server-energie.json"
ENERGIE = {"cpu_w": 0.0}

def kosten_conf():
    c = {"PRIJS_KWH": 0.30, "BASIS_W": 6.0}
    try:
        for line in open("/etc/server-kosten.conf"):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1); c[k] = float(v)
    except Exception: pass
    return c

def meter():
    try: st = json.load(open(EFILE))
    except Exception: st = {"dag": time.strftime("%Y-%m-%d"), "wh_dag": 0.0, "wh_totaal": 0.0, "sec_totaal": 0.0}
    maxr = int(open(RAPL + "/max_energy_range_uj").read())
    prev = int(open(RAPL + "/energy_uj").read()); pt = time.time(); n = 0
    while True:
        time.sleep(10)
        cur = int(open(RAPL + "/energy_uj").read()); now = time.time()
        d = cur - prev if cur >= prev else cur + maxr - prev
        dt = now - pt; prev, pt = cur, now
        cpu_w = d / 1e6 / dt
        tot_w = cpu_w + kosten_conf()["BASIS_W"]
        ENERGIE["cpu_w"] = cpu_w; ENERGIE["tot_w"] = tot_w
        if st["dag"] != time.strftime("%Y-%m-%d"):
            st["dag"] = time.strftime("%Y-%m-%d"); st["wh_dag"] = 0.0
        wh = tot_w * dt / 3600
        st["wh_dag"] += wh; st["wh_totaal"] += wh; st["sec_totaal"] += dt
        ENERGIE["st"] = st
        n += 1
        if n % 6 == 0:
            json.dump(st, open(EFILE + ".tmp", "w")); os.replace(EFILE + ".tmp", EFILE)

def energie():
    c = kosten_conf(); st = ENERGIE.get("st")
    if not st or st["sec_totaal"] < 60: return {"verbruik_nu": "meten...", "vandaag": "-", "per_maand": "-", "per_jaar": "-"}
    gem_w = st["wh_totaal"] / (st["sec_totaal"] / 3600)
    eur = lambda w, uren: w * uren / 1000 * c["PRIJS_KWH"]
    fmt = lambda x: ("€ %.2f" % x).replace(".", ",")
    return {
        "verbruik_nu": "%.1f W" % ENERGIE["tot_w"],
        "cpu_w": "%.1f W" % ENERGIE["cpu_w"],
        "gemiddeld": "%.1f W" % gem_w,
        "vandaag": ("%.0f Wh" % st["wh_dag"]) if st["wh_dag"] < 1000 else ("%.2f kWh" % (st["wh_dag"] / 1000)).replace(".", ","),
        "per_maand": fmt(eur(gem_w, 24 * 30.4)),
        "per_jaar": fmt(eur(gem_w, 24 * 365)),
        "prijs": ("€ %.2f/kWh" % c["PRIJS_KWH"]).replace(".", ","),
    }

threading.Thread(target=meter, daemon=True).start()
threading.Thread(target=_verkeer_lus, daemon=True).start()

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/backup":
            running = subprocess.run(["pgrep", "-x", "vzdump"], stdout=subprocess.DEVNULL).returncode == 0 or subprocess.run(["pgrep", "-x", "rclone"], stdout=subprocess.DEVNULL).returncode == 0
            if not running:
                subprocess.Popen(["systemd-run", "--unit=backup-handmatig", "--collect", "--quiet",
                                  "vzdump", "--all", "1", "--exclude", "106,107,108", "--storage", "pbs", "--mode", "snapshot",
                                  "--quiet", "1"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            self.send_response(302); self.send_header("Location", "http://192.168.0.151/"); self.end_headers(); return
        if u.path == "/updates":
            bezig = subprocess.run(["pgrep", "-f", "maandelijkse-updates.sh"], stdout=subprocess.DEVNULL).returncode == 0
            if not bezig:
                subprocess.Popen(["systemd-run", "--unit=updates-handmatig", "--collect", "--quiet",
                                  "/usr/local/sbin/maandelijkse-updates.sh", "--nu"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            self.send_response(302); self.send_header("Location", "http://192.168.0.151/"); self.end_headers(); return
        if u.path == "/minecraft-uitleg":
            body = mcpagina.pagina().encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body); return
        if u.path == "/handleiding":
            body = open("/usr/local/share/handleiding.html", "rb").read()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body); return
        if u.path == "/scanrapport":
            body = scanpagina.pagina().encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body); return
        if u.path == "/minecraft":
            m = parse_qs(u.query).get("set", [""])[0]
            if m == "aan":
                subprocess.Popen(["systemd-run", "--unit=minecraft-aan", "--collect", "--quiet", "pct", "start", "105"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            elif m == "uit":
                subprocess.Popen(["systemd-run", "--unit=minecraft-uit", "--collect", "--quiet", "pct", "shutdown", "105", "--timeout", "180"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            self.send_response(302); self.send_header("Location", "http://192.168.0.151/"); self.end_headers(); return
        if u.path == "/scanner":
            m = parse_qs(u.query).get("set", [""])[0]
            bezig = subprocess.run(["pgrep", "-f", "greenbone-week.sh"], stdout=subprocess.DEVNULL).returncode == 0
            if m == "aan":
                subprocess.Popen(["systemd-run", "--unit=scanner-aan", "--collect", "--quiet", "pct", "start", "106"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            elif m == "uit" and not bezig:
                subprocess.Popen(["systemd-run", "--unit=scanner-uit", "--collect", "--quiet", "pct", "shutdown", "106", "--timeout", "120"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            self.send_response(302); self.send_header("Location", "http://192.168.0.151/"); self.end_headers(); return
        if u.path == "/scan":
            bezig = subprocess.run(["pgrep", "-f", "greenbone-week.sh"], stdout=subprocess.DEVNULL).returncode == 0
            if not bezig:
                subprocess.Popen(["systemd-run", "--unit=scan-handmatig", "--collect", "--quiet",
                                  "/usr/local/sbin/greenbone-week.sh"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            self.send_response(302); self.send_header("Location", "http://192.168.0.151/"); self.end_headers(); return
        if u.path == "/schema":
            q = parse_qs(u.query); err = ""
            if "start" in q and "end" in q:
                try:
                    s, e = int(q["start"][0]), int(q["end"][0])
                    if not (0 <= s <= 23 and 0 <= e <= 23) or s == e: raise ValueError
                    write_conf(s, e)
                    self.send_response(302); self.send_header("Location", "http://192.168.0.151/"); self.end_headers(); return
                except ValueError:
                    err = '<p class="e">Kies twee verschillende uren.</p>'
            c = conf()
            body = PAGE.replace("{err}", err).replace("{s}", opts(c["NIGHT_START"])).replace("{e}", opts(c["NIGHT_END"])).encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body); return
        if u.path == "/mode":
            m = parse_qs(u.query).get("set", [""])[0]
            if m in ("auto", "night", "day", "performance"):
                subprocess.run(["/usr/local/sbin/pve-quiet.sh", "set", m], check=False)
            self.send_response(302)
            self.send_header("Location", "http://192.168.0.151/")
            self.end_headers()
            return
        data = temps(); data.update(mode()); data.update(energie()); data.update(schijf()); data.update(wazuh()); data.update(verkeer())
        try:
            b = json.load(open('/var/lib/backup-status.json'))
            l = b.get('laatste', '-')
            if l != '-' and l.split()[0] == time.strftime('%d-%m'): b['laatste'] = l.split()[1]
            elif l != '-': b['laatste'] = l.split()[0].replace('-', '/')
            data.update(b)
        except Exception: pass
        try: data["scan"] = scanpagina.samenvatting()
        except Exception: pass
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a): pass

HTTPServer(("192.168.0.2", 9101), H).serve_forever()
