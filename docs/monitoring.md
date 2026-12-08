# Monitoring

## How

| Part | Where | What |
|---|---|---|
| Prometheus | Grafana container | Scrapes everything every 30 seconds, keeps 90 days (max 3 GB) |
| Grafana | Grafana container | Dashboards, reachable at `grafana.thuis` through Caddy |
| node exporter | Proxmox host | CPU, RAM, temperatures, disks, network |
| pve exporter | Proxmox host | Status, CPU and RAM per container through the Proxmox API |
| `homelab-metrics.py` | Proxmox host, every minute | My own metrics, written to a file that node exporter picks up |

The exporters only listen on the LAN address of the host, and Prometheus only on localhost inside its container. The Proxmox token has the `PVEAuditor` role, so it can read everything but change nothing.

## My own metrics

The dashboard on Homepage already had a small API with power usage, Wazuh numbers and backup status. Instead of building that again, `homelab-metrics.py` reads that API and turns it into Prometheus metrics:

```
homelab_power_watts 15.4
homelab_wazuh_agents{state="active"} 8
homelab_wazuh_alerts_today{level="high"} 4
homelab_honeypot_hits_today 4
homelab_backup_last_timestamp 1796739245
homelab_scan_findings{severity="medium"} 6
```

It uses the textfile collector of node exporter, so I didn't need to run another service for it.

## Dashboards

- **Homelab**: my own overview. Uptime, power and cost per month, temperatures, CPU and RAM per container, disk usage, Wazuh alerts, honeypot, last scan and backups
- **Node Exporter Full** (grafana.com 1860): every detail of the host
- **Proxmox via Prometheus** (grafana.com 10347): per container

The cost per month is the average power of the last 24 hours times 0.30 EUR per kWh.
