#!/bin/sh
# smartd roept dit aan bij een schijfprobleem (-M exec): melding naar de telefoon via ntfy.
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
case "$SMARTD_DEVICE" in
  *WD10SPZX*|/dev/sd*) NAAM="Harde schijf (films/series)";;
  *nvme*) NAAM="NVMe-SSD (Proxmox)";;
  *) NAAM="$SMARTD_DEVICE";;
esac
case "$SMARTD_FAILTYPE" in
  EmailTest) T="Test: schijfmeldingen werken"; PR=low; TG=white_check_mark;;
  Temperature) T="$NAAM te warm"; PR=high; TG=thermometer;;
  *) T="Probleem met $NAAM"; PR=urgent; TG=warning;;
esac
/usr/local/sbin/server-meldingen.sh stuur "$T" "$SMARTD_MESSAGE ($SMARTD_FAILTYPE). Controleer Scrutiny: http://schijven.thuis" "$PR" "$TG"
