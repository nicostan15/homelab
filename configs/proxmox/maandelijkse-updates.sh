#!/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
# Maandelijkse updates: eerste zondag van de maand om 05:00 (na de back-up).
# Werkt de Proxmox-server en de draaiende containers bij en stuurt een samenvatting via ntfy.
# Gebruik: maandelijkse-updates.sh [--nu] [--test]
#   --nu    niet controleren of het de eerste zondag is
#   --test  niets installeren, alleen tonen wat er bijgewerkt zou worden
export LC_ALL=C.UTF-8 LANG=C.UTF-8
. /etc/server-meldingen.conf
LOG=/var/log/maandelijkse-updates.log
NU=0; TEST=0
for a in "$@"; do [ "$a" = --nu ] && NU=1; [ "$a" = --test ] && TEST=1; done
# cron draait op dag 1-7; alleen doorgaan als het zondag is
[ $NU = 1 ] || [ "$(date +%u)" = 7 ] || exit 0
exec >>$LOG 2>&1
echo "=== $(date '+%F %T') start (test=$TEST)"

# niet tegelijk met een back-up of upload
for i in $(seq 1 120); do pgrep -x vzdump >/dev/null || pgrep -x rclone >/dev/null || break; sleep 60; done

APT='DEBIAN_FRONTEND=noninteractive apt-get -q -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold'
RAPPORT=""; FOUT=""; HERSTART=""

# Lijst van bij te werken pakketten (naam), voor de samenvatting
lijst() { # $1 = commando-prefix ("" voor de server, "pct exec ID --" voor een container)
  $1 sh -c "apt-get -qq update >/dev/null 2>&1; apt list --upgradable 2>/dev/null | sed -n 's#/.*##p'"
}
samenvat() { # $1 naam, $2 pakketten (regels)
  local n=$(printf '%s\n' "$2" | grep -c .)
  [ "$n" = 0 ] && { RAPPORT+="• $1: al up-to-date"$'\n'; return; }
  # alleen de pakketten tonen die iets zeggen
  local top=$(printf '%s\n' "$2" | grep -E '^(jellyfin-server|pve-manager|proxmox-ve|proxmox-kernel.*|tailscale|openssh-server|openssl|docker.*|php[0-9.]+-cgi|sudo|systemd|libc6|curl)$' \
    | sed -E 's/^jellyfin-server$/Jellyfin/; s/^pve-manager$/Proxmox/; s/^proxmox-kernel.*/kernel/; s/^tailscale$/Tailscale/; s/^openssh-server$/SSH/; s/^openssl$/OpenSSL (beveiliging)/; s/^php.*/PHP/; s/^libc6$/libc/' \
    | sort -u | head -5 | paste -sd, | sed 's/,/, /g')
  RAPPORT+="• $1: $n updates${top:+ (o.a. $top)}"$'\n'
}

# --- Proxmox-server zelf ---
P=$(lijst "")
echo "server: $(echo $P)"
if [ $TEST = 0 ] && [ -n "$P" ]; then
  eval "$APT dist-upgrade" >/dev/null || FOUT+="Proxmox-server, "
fi
samenvat "Proxmox-server" "$P"
# --- opruimen: oude kernels (houdt de draaiende + de 2 nieuwste), apt-cache ---
opruimen_server() {
  local nieuwste=$(ls -v /boot/vmlinuz-*-pve 2>/dev/null | tail -2 | sed 's#.*/vmlinuz-##' | paste -sd" ")
  local houd="$(uname -r) $nieuwste" weg=""
  for p in $(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' 'proxmox-kernel-*-pve-signed' 2>/dev/null | awk '$1=="ii"{print $2}'); do
    v=${p#proxmox-kernel-}; v=${v%-signed}
    case " $houd " in *" $v "*) ;; *) weg="$weg $p";; esac
  done
  for p in $(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' 'proxmox-kernel-[0-9]*' 2>/dev/null | awk '$1=="ii" && $2 !~ /-pve/ {print $2}'); do
    s=${p#proxmox-kernel-}
    echo " $houd " | grep -q " $s\." || weg="$weg $p"
  done
  [ -n "$weg" ] && { echo "oude kernels weg:$weg"; eval "$APT purge $weg" >/dev/null; }
  eval "$APT autoremove --purge" >/dev/null
  apt-get clean
}
[ $TEST = 0 ] && opruimen_server

NIEUW=$(ls -t /boot/vmlinuz-* 2>/dev/null | head -1 | sed 's#.*/vmlinuz-##')
[ -n "$NIEUW" ] && [ "$NIEUW" != "$(uname -r)" ] && HERSTART=1
[ -f /run/reboot-required ] && HERSTART=1

# --- draaiende containers (scanner 106 werkt zichzelf bij tijdens de weekscan) ---
for id in $(pct list | awk 'NR>1 && $2=="running" && $1!=106 {print $1}'); do
  NAAM=$(pct config $id | sed -n 's/^hostname: //p')
  case "$NAAM" in jellyfin) MOOI=Jellyfin;; pihole) MOOI=Pi-hole;; isponsorblocktv) MOOI=iSponsorBlockTV;; dashboard) MOOI=Dashboard;; *) MOOI=$NAAM;; esac
  P=$(lijst "pct exec $id --")
  echo "$NAAM: $(echo $P)"
  if [ $TEST = 0 ]; then
    # vangnet: momentopname vlak voor de update (vorige maand wordt opgeruimd)
    pct delsnapshot $id voor-update >/dev/null 2>&1
    pct snapshot $id voor-update --description "Automatisch, voor de maandelijkse update" >/dev/null 2>&1
    if [ -n "$P" ]; then
      pct exec $id -- sh -c "$APT dist-upgrade >/dev/null && apt-get -q -y autoremove --purge >/dev/null" || FOUT+="$MOOI, "
    fi
  fi
  [ $TEST = 0 ] && pct exec $id -- apt-get clean
  EXTRA=""
  # Pi-hole: ook Pi-hole zelf bijwerken
  if [ "$NAAM" = pihole ] && pct exec $id -- test -x /usr/local/bin/pihole; then
    if [ $TEST = 0 ]; then
      pct exec $id -- /usr/local/bin/pihole -up >/tmp/pihole-up.log 2>&1 && EXTRA=" + Pi-hole zelf" || FOUT+="Pi-hole-update, "
      # .git van de webinterface niet via de webserver tonen (gevonden door Greenbone)
      pct exec $id -- chmod 700 /var/www/html/admin/.git /var/www/html/admin/.github /var/www/html/admin.old 2>/dev/null
    fi
  fi
  # Docker-apps (dashboard, prijsalarm): nieuwste versies ophalen
  if pct exec $id -- test -f /opt/homepage/docker-compose.yml; then
    if [ $TEST = 0 ]; then
      OUT=$(pct exec $id -- sh -c "cd /opt/homepage && docker compose pull 2>&1 && docker compose up -d 2>&1 && docker image prune -af >/dev/null")
      echo "$OUT" | grep -qiE "Recreate|Pulled|Downloaded newer" && EXTRA=" + apps vernieuwd"
      echo "$OUT" | grep -qi "error" && FOUT+="Docker-apps, "
    fi
  fi
  # container herstarten als een update dat vraagt (bv. nieuwe systeembibliotheken)
  [ $TEST = 0 ] && pct exec $id -- test -f /run/reboot-required 2>/dev/null && pct reboot $id >/dev/null 2>&1
  samenvat "$MOOI" "$P"
  [ -n "$EXTRA" ] && RAPPORT="${RAPPORT%$'\n'}$EXTRA"$'\n'
done

# --- melding ---
TEKST="$RAPPORT"
[ -n "$HERSTART" ] && TEKST+=$'\n'"🔁 De server heeft een nieuwe kernel: herstart hem als het jou uitkomt."
[ -n "$FOUT" ] && TEKST+=$'\n'"⚠️ Niet gelukt: ${FOUT%, }. Vraag Claude om te kijken (log: $LOG)."
[ $TEST = 1 ] && TEKST="(TEST - er is niets geïnstalleerd)"$'\n'"$TEKST"
if [ -n "$FOUT" ]; then T="Maandelijkse updates: deels mislukt"; PR=high; TG=warning
else T="Maandelijkse updates klaar"; PR=low; TG=package; fi
curl -fsS -m 15 -H "Title: $T" -H "Priority: $PR" -H "Tags: $TG" --data-binary "$TEKST" "$NTFY_URL" >/dev/null
echo "$TEKST"
echo "=== $(date '+%F %T') klaar"
