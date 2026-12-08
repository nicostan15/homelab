#!/bin/sh
# vzdump-hook voor de dagelijkse back-up naar de Proxmox Backup Server (storage "pbs").
# Na afloop wordt de hele back-upopslag versleuteld naar OneDrive gespiegeld
# (alleen nieuwe stukjes worden geüpload) en de status voor het dashboard bijgehouden.
PHASE="$1"
export RCLONE_CONFIG=/root/.config/rclone/rclone.conf
STATUS=/var/lib/backup-status.json
LOG=/var/log/backup-onedrive.log
FAIL=/run/backup-fouten
DATA=/var/lib/pbs-data

status() { # $1 back-up  $2 onedrive  $3 grootte
  echo "{\"backup\": \"$1\", \"onedrive\": \"$2\", \"laatste\": \"$(date '+%d-%m %H:%M')\", \"grootte\": \"$3\"}" > $STATUS
}

case "$PHASE" in
  job-start)
    rm -f $FAIL
    status Bezig Wacht - ;;
  backup-abort)
    echo "$3" >> $FAIL ;;
  job-end|job-abort)
    if [ "$PHASE" = job-end ] && [ ! -s $FAIL ]; then B="Gelukt"; else B="Mislukt"; fi
    SIZE=$(du -sh $DATA 2>/dev/null | cut -f1)
    status "$B" "Uploaden..." "$SIZE"
    if rclone sync $DATA backup:pbs --exclude "/.lock" --transfers 4 --checkers 16 --log-file $LOG --log-level NOTICE; then O="Gelukt"; else O="Mislukt"; fi
    status "$B" "$O" "$SIZE"
    if [ "$B" = Mislukt ] || [ "$O" = Mislukt ]; then
      /usr/local/sbin/server-meldingen.sh stuur "Back-up mislukt" "Back-up: $B, OneDrive: $O. Mislukte containers: $(tr '\n' ' ' < $FAIL 2>/dev/null)" high warning
    fi ;;
esac
exit 0
