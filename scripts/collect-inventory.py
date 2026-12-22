import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

NODES = ("node01", "node02")


def collect_inventory(node):
    # Run discovery over SSH without prompting for a password. --json requests structured output.
    result = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
         node, "./discover-hardware.sh --json"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    # Convert the JSON response into Python data and check that it is a dictionary.
    inventory = json.loads(result.stdout)
    if not isinstance(inventory, dict):
        raise ValueError("Expected a JSON inventory object")

    # Check the hostname so we don't save another node's inventory under this name.
    reported_hostname = inventory.get("hostname")
    if not reported_hostname:
        raise ValueError("Inventory is missing the hostname")
    if reported_hostname != node:
        raise ValueError(f"Expected hostname {node}, received {reported_hostname!r}")
    return inventory


def save_inventory(node, inventory):
    destination = Path.home() / "data" / f"{node}.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Write the complete file before replacing the previous inventory in ~/data.
    with TemporaryDirectory(dir=destination.parent) as directory:
        staged = Path(directory) / destination.name
        staged.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
        staged.replace(destination)
    return destination


def main():
    parser = argparse.ArgumentParser(description="Collect Linux inventories over SSH.")
    parser.add_argument("node", nargs="?", choices=NODES, help="Defaults to both nodes.")
    args = parser.parse_args()
    # Collect from the requested node, or both nodes if no name was supplied.
    nodes = (args.node,) if args.node else NODES

    # Keep going after a node fails, but return 1 if any collection or save fails.
    exit_code = 0
    for node in nodes:
        try:
            inventory = collect_inventory(node)
            destination = save_inventory(node, inventory)
            print(f"{node}: saved {destination}")
        except subprocess.CalledProcessError as error:
            print(f"{node} ERROR: {error.stderr.strip() or error}", file=sys.stderr)
            exit_code = 1
        except (subprocess.TimeoutExpired, OSError, ValueError) as error:
            print(f"{node} ERROR: {error}", file=sys.stderr)
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
