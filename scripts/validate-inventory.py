import argparse
import json
import sys
from ipaddress import IPv4Address, IPv4Interface
from pathlib import Path

NODES = ("node01", "node02")
GIB = 1024**3


def read_object(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def read_integer(data, field):
    value = data[field]
    if type(value) is not int or value <= 0:
        raise ValueError(f"{field} must be a positive integer")
    return value


def check_hardware(inventory, expected):
    cpu_count = read_integer(inventory, "cpu_count")
    memory_mib = read_integer(inventory, "memory_mib")
    expected_cpus = read_integer(expected, "cpu_count")
    expected_memory = read_integer(expected, "min_memory_mib")
    expected_disk = read_integer(expected, "min_disk_gib")
    expected_ip = IPv4Address(str(expected["private_ip"]))

    disks = inventory["disks"]
    if not isinstance(disks, list):
        raise ValueError("disks must be a list")
    largest_disk = max((read_integer(disk, "size") for disk in disks), default=0)

    interfaces = inventory["ipv4_addresses"]
    if not isinstance(interfaces, dict):
        raise ValueError("ipv4_addresses must be a JSON object")
    addresses = set()
    for interface, entries in interfaces.items():
        if not isinstance(entries, list):
            raise ValueError(f"IPv4 addresses for {interface} must be a list")
        addresses.update(IPv4Interface(str(entry)).ip for entry in entries)
    reported_ips = ", ".join(str(address) for address in sorted(addresses)) or "none"

    return [
        ("CPU count", cpu_count == expected_cpus,
         f"expected {expected_cpus}, found {cpu_count}"),
        ("Memory", memory_mib >= expected_memory,
         f"expected at least {expected_memory} MiB, found {memory_mib} MiB"),
        ("Largest disk", largest_disk >= expected_disk * GIB,
         f"expected at least {expected_disk} GiB, found {largest_disk / GIB:g} GiB"),
        ("Private IP", expected_ip in addresses,
         f"expected {expected_ip}, found {reported_ips}"),
    ]

def main():
    parser = argparse.ArgumentParser(description="Validate saved Linux hardware inventories.")
    parser.add_argument("node", nargs="?", choices=NODES, help="Defaults to both nodes.")
    parser.add_argument("--expected", type=Path, default=Path("expected-hardware.json"))
    parser.add_argument("--inventory-dir", type=Path, default=Path.home() / "data")
    args = parser.parse_args()

    try:
        expected = read_object(args.expected)
    except (OSError, ValueError) as error:
        print(f"ERROR {args.expected}: {error}", file=sys.stderr)
        return 2

    nodes = (args.node,) if args.node else NODES
    exit_code = 0
    for node in nodes:
        inventory_path = args.inventory_dir / f"{node}.json"

        # Error exception
        try:
            inventory = read_object(inventory_path)
            checks = check_hardware(inventory, expected[node])
        except (OSError, KeyError, TypeError, ValueError) as error:
            print(f"{node} ERROR: {error}", file=sys.stderr)
            exit_code = 2
            continue

        for name, passed, detail in checks:
            status = "PASS" if passed else "FAIL"
            print(f"{node} {status} {name}: {detail}")
        if not all(passed for _, passed, _ in checks):
            exit_code = max(exit_code, 1)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())