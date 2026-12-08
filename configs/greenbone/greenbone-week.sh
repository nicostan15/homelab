#!/bin/sh
# Maandagmiddag: scanner aanzetten, bijwerken + scannen, melding sturen, weer uitzetten.
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
LOG=/var/log/greenbone-week.log
exec >>$LOG 2>&1
echo "=== $(date '+%F %T') start"
pct start 106 2>/dev/null
sleep 30
pct exec 106 -- python3 /opt/greenbone/weekscan.py "$@"
echo "=== $(date '+%F %T') klaar, scanner uitzetten"
pct pull 106 /opt/greenbone/rapport.json /var/lib/scanrapport.json
pct exec 106 -- docker image prune -af >/dev/null 2>&1   # oude Greenbone versies weg, anders loopt de schijf vol
pct fstrim 106 >/dev/null 2>&1   # vrijgekomen ruimte teruggeven voor hij uitgaat
pct shutdown 106 --timeout 120 || pct stop 106
