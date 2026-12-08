# Security

## Overview

```
                 ┌──────────────┐
  attacker ────▶ │  Honeypot    │──┐
                 │ (OpenCanary) │  │ log
                 └──────────────┘  ▼
  containers + host ──agents──▶ ┌────────┐ ──▶ ntfy (phone)
                                │ Wazuh  │
                                └────────┘ ──▶ firewall-drop on every agent
  Greenbone (Monday) ──scan──▶ whole 192.168.0.0/24 ──▶ report + ntfy
```

## Wazuh

Runs in Docker (single-node) in its own container. Every container and the Proxmox host has an agent.

What I changed:

- **Passwords**: replaced every default password for the indexer, dashboard and API, including the users you don't see right away (`kibanaro`, `logstash`, …)
- **Filtering noise**: rootcheck throws hundreds of alerts about files in `/dev/.lxc` inside an LXC container. Rule `100100` sets those to level 0
- **Alerts**: everything level 10 and up goes to my phone through a custom integration (`custom-ntfy.py`). The same rule on the same machine only gets through once every 30 minutes
- **Storage**: alerts older than 30 days are deleted with an ISM policy

## Honeypot

A container pretending to be a NAS (`NAS-BACKUP`), with fake services on the usual ports: FTP 21, SSH 22, Telnet 23, HTTP/HTTPS with a NAS login page, TFTP, MySQL, VNC and Redis.

There's no reason for a normal device to ever connect to it. So every connection is an alert (rule `100200`, level 12), and every login attempt even more so (rule `100201`, level 14, including the username that was tried).

OpenCanary logs the IP as `src_host`, but Wazuh's `firewall-drop` expects `srcip`. A small script (`canary-naar-wazuh.py`) rewrites the log.

The Greenbone scanner is on the ignore list, otherwise I'd get an alarm every Monday.

## Active response

For these rules the attacker's IP gets blocked for 10 minutes on **every** agent at the same time:

| Rule | What |
|---|---|
| 5712, 5720, 5763 | SSH brute force |
| 100201 | Login attempt on the honeypot |

The router, host, Pi-hole, dashboard, scanner, Wazuh and the backup server are whitelisted, so the server can never lock itself out. My own PC and phone are deliberately not on that list.

Tested by letting the honeypot attack itself: within 2 seconds the IP was in iptables on the host and on every container, and after 10 minutes it was removed again.

## Greenbone

A full scan uses a lot of RAM (about 6 GB), so the container is off and only starts on Monday afternoon:

1. container on
2. update the feeds, run "Full and fast" over the whole /24 network
3. results as JSON to the host, so the report is still readable when the scanner is off again
4. short summary in plain language to my phone
5. container off

The first scan found weak SSH MACs among other things (fixed with `sshd-10-sterk.conf` on every machine) and a `.git` folder that was reachable through Pi-hole's web server.

The second scan found something worse: Wazuh's agent enrollment (port 1515) accepted anyone without a password. The scanner proved it by registering a fake agent called `ospd-openvas.local`. Enrollment now needs a password (`use_password` in `ossec.conf`), existing agents kept working, and the fake one is removed.

It also found the Pi-hole `.git` folder again. A Pi-hole update had pulled the web interface back in. The folder is now `chmod 700`, so the web server (running as `pihole`) can't read it, and the monthly update script sets that again after every Pi-hole update.

The Wazuh API on port 55000 also accepted old CBC cipher suites over TLS 1.2. `ssl_ciphers` in `api.yaml` now only allows ECDHE with AES-GCM or ChaCha20, plus TLS 1.3.
