#!/bin/bash

#######################
# Used for current host only, lists out with json format as well as stdout.
#######################

set -euo pipefail

# With --json, Python prints the inventory for the controller and exits.
if [[ "${1:-}" == --json ]]; then
  exec python3 - <<'PYTHON'
import json
import os
import platform
import subprocess

# Linux reports total usable memory in KiB. The inventory stores MiB.
with open("/proc/meminfo", encoding="utf-8") as meminfo:
    memory_kib = int(next(line for line in meminfo if line.startswith("MemTotal:")).split()[1])

# Read disk sizes in bytes and IPv4 addresses for each interface.
storage = subprocess.check_output(
    ["lsblk", "--json", "--bytes", "--nodeps", "--output", "NAME,SIZE,TYPE,MODEL"],
    text=True,
)
network = subprocess.check_output(["ip", "-j", "-4", "address", "show"], text=True)

# Keep whole disks and skip the loopback interface (lo).
inventory = {
    "hostname": platform.node(),
    "operating system": platform.system(),
    "kernel": platform.release(),
    "cpu_count": os.cpu_count(),
    "memory_mib": memory_kib // 1024,
    "disks": [disk for disk in json.loads(storage)["blockdevices"] if disk["type"] == "disk"],
    "ipv4_addresses": {
        interface["ifname"]: [
            f'{address["local"]}/{address["prefixlen"]}'
            for address in interface.get("addr_info", [])
        ]
        for interface in json.loads(network) if interface["ifname"] != "lo"
    },
}
print(json.dumps(inventory, indent=2))
PYTHON
fi

# Without --json, print a readable report in the terminal.
echo '=== System ==='
echo "Hostname: $(hostname)"
echo "Kernel: $(uname -a)"
echo "OS: $(lsb_release -a)"
echo
echo '=== CPU ==='
lscpu

echo
echo '=== Memory (MiB) ==='
free -m

echo
echo '=== Storage ==='
lsblk -o NAME,SIZE,TYPE,MODEL,MOUNTPOINTS

echo
echo '=== Network interfaces ==='
ip -br address
