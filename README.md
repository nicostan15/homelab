# homelab

My home server. Started out as a way to stream movies, turned into a small lab where I mostly mess around with networking and security.

Everything runs on one mini PC with Proxmox. Every service lives in its own LXC container, so I can break things without taking the rest down with it.

## Hardware

- Mini PC with an Intel i5-12450H
- 20 GB RAM
- 512 GB NVMe SSD for Proxmox and the containers
- 1 TB 2.5" hard drive (WD Blue, USB 3) for movies and shows, mounted by UUID with `nofail` so the server still boots without it. The empty mount point is `chattr +i`, so if the drive is ever missing nothing can fill up the NVMe by writing into it
- Regular TP-Link router, nothing special

## What's running

| Container | What it does |
|---|---|
| Pi-hole | DNS for the whole house, blocks ads and trackers. Also local names like `jellyfin.thuis` |
| Jellyfin | Streaming movies and shows from the hard drive, with hardware transcoding on the iGPU (Intel QSV) |
| Dashboard | [Homepage](https://gethomepage.dev) with all services, temperatures, power usage and buttons. Caddy in front as reverse proxy |
| Wazuh | SIEM. Collects logs from every container and the host, sends alerts and blocks attackers |
| Honeypot | OpenCanary pretending to be a NAS. Nobody should ever go there, so every touch is suspicious |
| Greenbone | Vulnerability scanner. Scans the whole network every Monday and is turned off the rest of the week |
| Backup Server | Proxmox Backup Server, daily incremental backups with deduplication |
| Grafana | Grafana + Prometheus. Graphs of everything on the server, kept for 90 days |
| Minecraft | Paper server with Crafty as admin panel. Java and Bedrock players (consoles too) can play together through Geyser |
| iSponsorBlockTV | Skips sponsored segments in YouTube on the Apple TV |

Remote access goes through Tailscale, no ports are open on the router.

## Security

The security side is the part I spent the most time on. Short version:

- **Wazuh** with an agent on every container and on the Proxmox host
- **Custom detection rules**, for the honeypot and to filter out false positives caused by LXC
- **Locked agent enrollment**: new Wazuh agents need a password, found by my own scan
- **Active response**: an SSH brute force or a login attempt on the honeypot gets the IP blocked for 10 minutes on every machine at once
- **Honeypot** with fake services (FTP, SSH, Telnet, a NAS login page, MySQL, VNC, Redis)
- **Weekly scan** with Greenbone, the report shows up as a short summary on my phone
- **Hardened SSH**: weak MAC algorithms disabled, found by my own scan
- **Pi-hole** also blocks adult sites for the whole network

More in [docs/security.md](docs/security.md).

## Backups

Every night a backup goes to Proxmox Backup Server. It only stores what changed, so 24 GB worth of backups takes up about 5 GB. After that the whole datastore is synced encrypted (rclone crypt) to OneDrive. Every Saturday the backup server checks that everything is still readable.

More in [docs/backups.md](docs/backups.md).

## Monitoring

Prometheus collects metrics every 30 seconds and Grafana turns them into graphs:

- **node exporter** on the Proxmox host: CPU, RAM, temperatures, disk and network
- **pve exporter** with a read only API token: CPU and RAM per container
- **my own metrics** through a small Python script: power usage, Wazuh alerts, honeypot hits, backup status and the last Greenbone scan

My own "Homelab" dashboard puts all of that on one page, next to two community dashboards for the details. More in [docs/monitoring.md](docs/monitoring.md).

On the Homepage dashboard itself:

- **Internet speed**: [Speedtest Tracker](https://github.com/alexjustesen/speedtest-tracker) runs a test every 2 hours and keeps a year of results, so I can see when the connection is slow
- **Network traffic**: the dashboard API measures the traffic of every container every 10 seconds and shows which one is the busiest right now

## Maintenance

- **Updates**: on the first Sunday of the month a script updates the host and every container. It takes a snapshot first, cleans up old kernels and downloaded packages and sends a summary afterwards
- **Notifications** through [ntfy](https://ntfy.sh): container down, disk almost full, backup failed, attack detected…
- **Disk health** with Scrutiny (SMART) every 6 hours for the NVMe and the hard drive. smartd runs a short self-test every Sunday and a long one every month, and sends problems (bad sectors, failed test, too hot) to my phone through ntfy
- **Power modes**: at night the CPU runs in power-saving mode without turbo, during the day it's allowed to boost. Can also be switched with buttons on the dashboard

## Folders

```
configs/
  proxmox/     scripts on the host: updates, alerts, API for the dashboard
  dashboard/   Homepage, Caddy and docker-compose
  wazuh/       custom rules, active response, ntfy integration
  honeypot/    OpenCanary config
  greenbone/   weekly scan and summary
  backup/      backup jobs and the OneDrive hook
  grafana/     Prometheus config, my own metrics script and the Homelab dashboard
docs/          explanations
```

Passwords and tokens are replaced with `<PLACEHOLDERS>`. The comments and messages in the scripts are in Dutch, since the notifications go to my own phone.

## What I learned

- How a SIEM works and how much noise you get if you don't tune it. On day one I had almost 500 alerts about "hidden files" that are just normal inside an LXC container
- That a vulnerability scan also finds things in your own setup (weak SSH settings, an exposed `.git` folder in Pi-hole)
- How reverse proxies, cookies and https fit together. Wazuh and the backup server didn't work behind Caddy at first because their login cookie was `Secure` and I was using plain http
- Backups only matter if you actually check them
- Scripts that work fine when you run them yourself can fail in cron. Cron has a much shorter `PATH`, so `pct` wasn't found. Because of that my "container down" alert never worked and the weekly scan stopped after 30 seconds. Now every script sets its own `PATH`
- Check the whole path before buying new cables. My server was stuck at 100 Mbit/s, and a new cable changed nothing. `ethtool` showed the other side only offered 10/100: the old TP-Link router behind the Proximus box was the bottleneck
- Docker doesn't clean up after itself. Every Greenbone update left the old images behind until the disk was 100% full and the database crashed. The weekly job now removes old images after every scan
- Not every M.2 slot takes every M.2 SSD. The old laptop SSD (Kingston, B+M key) is SATA, the free slot in the mini PC only speaks NVMe. `lspci -vv` showed the slot saw a card (`PresDet+`) but never got a link (`Width x0`). The notches and the "Serial ATA" logo on the label tell you before you open the case
