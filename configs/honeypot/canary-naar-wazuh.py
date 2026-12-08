#!/usr/bin/env python3
"""Volgt /var/log/opencanary.log en schrijft elke regel naar /var/log/opencanary-wazuh.log
met een extra veld "srcip" (kopie van src_host). Wazuh's firewall-drop heeft dat veld nodig
om het IP-adres van de aanvaller te blokkeren."""
import json, os, time

IN = "/var/log/opencanary.log"
UIT = "/var/log/opencanary-wazuh.log"


def volg(pad):
    while not os.path.exists(pad):
        time.sleep(2)
    f = open(pad)
    f.seek(0, 2)  # alleen nieuwe regels
    ino = os.fstat(f.fileno()).st_ino
    while True:
        regel = f.readline()
        if regel:
            yield regel
            continue
        time.sleep(0.5)
        try:
            if os.stat(pad).st_ino != ino or os.path.getsize(pad) < f.tell():
                f.close(); f = open(pad); ino = os.fstat(f.fileno()).st_ino
        except FileNotFoundError:
            pass


with open(UIT, "a", buffering=1) as uit:
    for regel in volg(IN):
        try:
            d = json.loads(regel)
        except ValueError:
            continue
        if d.get("src_host"):
            d["srcip"] = d["src_host"]
        uit.write(json.dumps(d) + "\n")
