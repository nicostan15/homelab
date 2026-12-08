#!/bin/sh
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
# Controleert de server en stuurt een melding (ntfy) bij een NIEUW probleem en wanneer het weer opgelost is.
# Gebruik: server-meldingen.sh            -> controle (elke 5 min via cron)
#          server-meldingen.sh stuur "titel" "tekst" [prioriteit]
. /etc/server-meldingen.conf
STATE=/var/lib/server-meldingen; mkdir -p $STATE

stuur() { curl -fsS -m 15 -H "Title: $1" -H "Priority: ${3:-default}" -H "Tags: ${4:-warning}" -d "$2" "$NTFY_URL" >/dev/null 2>&1 || true; }
if [ "$1" = stuur ]; then stuur "$2" "$3" "${4:-default}" "${5:-bell}"; exit 0; fi

# controle <sleutel> <probleem? 0/1> <titel> <tekst> [prioriteit]
# probleem moet 2 controles na elkaar blijven (10 min) voor er een melding komt; herstel meteen.
controle() {
  K=$1; BAD=$2; F=$STATE/$K
  if [ "$BAD" = 1 ]; then
    N=$(( $(cat $F.teller 2>/dev/null || echo 0) + 1 )); echo $N > $F.teller
    if [ $N -eq 2 ] && [ ! -f $F.gemeld ]; then stuur "$3" "$4" "${5:-high}" warning; touch $F.gemeld; fi
  else
    rm -f $F.teller
    if [ -f $F.gemeld ]; then stuur "Opgelost: $3" "Is weer in orde." low white_check_mark; rm -f $F.gemeld; fi
  fi
}

# Temperaturen
CPU=$(( $(cat /sys/class/hwmon/hwmon*/temp1_input 2>/dev/null | sort -n | tail -1) / 1000 ))
PKG=$(for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = coretemp ] && cat $h/temp1_input; done); PKG=$(( ${PKG:-0} / 1000 ))
SSD=$(for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = nvme ] && cat $h/temp1_input; done); SSD=$(( ${SSD:-0} / 1000 ))
controle cpu-temp $([ $PKG -ge 85 ] && echo 1 || echo 0) "Server te warm" "CPU is ${PKG}°C (grens 85°C)." urgent
controle ssd-temp $([ $SSD -ge 70 ] && echo 1 || echo 0) "SSD te warm" "SSD is ${SSD}°C (grens 70°C)." high

# Containers die automatisch moeten draaien
for id in $(grep -l "^onboot: 1" /etc/pve/lxc/*.conf | xargs -n1 basename | cut -d. -f1); do
  [ "$id" = 105 ] && continue   # Minecraft mag bewust uit staan (knop op dashboard)
  NAME=$(awk -F': ' '/^hostname/{print $2}' /etc/pve/lxc/$id.conf)
  controle ct-$id $(pct status $id | grep -q running && echo 0 || echo 1) "$NAME is uitgevallen" "Container $id ($NAME) draait niet meer."
done

# Diensten
controle jellyfin $(curl -fsS -m 10 -o /dev/null http://192.168.0.101:8096/health && echo 0 || echo 1) "Jellyfin reageert niet" "http://192.168.0.101:8096 geeft geen antwoord."
controle pihole $(python3 -c "import socket,struct;s=socket.socket(2,2);s.settimeout(5);s.sendto(bytes.fromhex('aaaa01000001000000000000')+b'\x03nos\x02nl\x00\x00\x01\x00\x01',('192.168.0.150',53));s.recv(512)" 2>/dev/null && echo 0 || echo 1) "Pi-hole (DNS) werkt niet" "Apparaten in huis kunnen geen websites meer opzoeken. Zet Pi-hole (container 102) aan of zet de DNS van de router tijdelijk op 8.8.8.8."  urgent
controle dashboard $(curl -fsS -m 10 -o /dev/null http://192.168.0.151/ -H "Host: 192.168.0.151" && echo 0 || echo 1) "Dashboard reageert niet" "http://192.168.0.151 geeft geen antwoord." low

# Opslag
ROOT=$(df --output=pcent / | tail -1 | tr -dc 0-9)
LVM=$(lvs --noheadings -o data_percent pve/data | tr -d ' ' | cut -d. -f1)
controle disk-root $([ $ROOT -ge 90 ] && echo 1 || echo 0) "Hoofdschijf bijna vol" "Hoofdschijf is ${ROOT}% vol."
controle disk-lvm $([ $LVM -ge 85 ] && echo 1 || echo 0) "Container-opslag bijna vol" "local-lvm is ${LVM}% vol. Als dit 100% wordt, kunnen containers vastlopen." urgent

# Back-up ouder dan 2 dagen? (dagelijkse back-up naar de Backup Server)
NEWEST=$(pvesh get /nodes/pve/storage/pbs/content --output-format json 2>/dev/null | python3 -c "import sys,json;print(max([x.get(\"ctime\",0) for x in json.load(sys.stdin)] or [0]))" 2>/dev/null || echo 0)
AGE=$(( ( $(date +%s) - ${NEWEST:-0} ) / 3600 ))
controle backup-oud $([ $AGE -ge 48 ] && echo 1 || echo 0) "Geen recente back-up" "De laatste back-up is ${AGE} uur oud."
exit 0
