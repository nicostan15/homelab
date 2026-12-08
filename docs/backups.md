# Backups

## How

| When | What |
|---|---|
| Every night 02:00 | All containers to Proxmox Backup Server (snapshot mode, no downtime) |
| Right after | Whole datastore encrypted to OneDrive (`rclone sync` to a crypt remote) |
| Every night 06:30 | Garbage collection on the backup server |
| Saturday 05:00 | Verify job: checks that every backup is still readable |

Retention: 7 daily, 4 weekly and 3 monthly.

The Greenbone and Wazuh containers are left out. They're big (mostly Wazuh's vulnerability database, about 13 GB) and easy to set up again.

## Why Proxmox Backup Server

At first I used plain `vzdump` files. Every backup was a full copy, and after a few days my disk was at 90%.

PBS cuts everything into chunks and only stores each chunk once. After the first backup, the second one reused 97–100%:

```
Original data usage: 23.9 GiB
On-Disk usage:        4.8 GiB
Deduplication factor: 5.00
```

Since only a few MB of new chunks show up each night, the upload to OneDrive is small too.

## Alerts

The vzdump hook (`backup-hook.sh`) keeps track of the status for the dashboard and sends an alert when the backup or the upload fails. A separate script warns me when the latest backup is older than 2 days.

## Restoring

- A whole container: pick the backup in Proxmox and hit *Restore*
- Single files: in the backup server's web interface, through *File Restore*
- If the server itself is gone: pull the OneDrive folder back with rclone, install a new PBS and add that folder as a datastore
