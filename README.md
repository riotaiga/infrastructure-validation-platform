# Automated Infrastructure Validation Platform

Before assigning a test to a Linux server, an engineer needs to know whether the server is reachable and has the hardware the test requires. This project lets one controller collect hardware inventories over SSH and compare them with rules for each server.

**Today**, an engineer runs the checks from a terminal. The controller saves one JSON inventory per target and prints the expected and actual values for each check.

**The goal** is a fleet dashboard where an engineer can see when each server was last checked, investigate failures, and compare performance over time. Scheduled monitoring will track how systems behave over time. A validation run answers a specific question at a particular moment, such as whether every server has a large enough disk for a test.

## How the lab works

Vagrant builds three Ubuntu 24.04 VMs in VirtualBox on the private management network `192.168.56.0/24`. The two targets form the fleet. The controller runs the automation.

| VM | Role | Private IP | vCPUs | Assigned RAM |
| --- | --- | --- | ---: | ---: |
| `control` | Collect and validate inventories | `192.168.56.250` | 2 | 2 GiB |
| `node01` | Report local hardware | `192.168.56.251` | 1 | 1 GiB |
| `node02` | Report local hardware | `192.168.56.252` | 1 | 1 GiB |

```mermaid
flowchart TD
    User["Engineer on the host"] -->|vagrant ssh control| Collector["Python collector on control"]
    Collector -->|SSH command| A["Discovery on node01"]
    Collector -->|SSH command| B["Discovery on node02"]
    A -->|JSON over SSH| Collector
    B -->|JSON over SSH| Collector
    Collector --> Files["Saved inventories on control"]
    Files --> Validator["Python validator on control"]
    Rules["expected-hardware.json"] --> Validator
    Validator --> Results["Terminal results · PASS / FAIL / ERROR"]
```

The lab reports virtual hardware. The long-term design lets the same validation logic work with physical Linux servers by configuring their addresses, credentials and expected hardware independently of Vagrant.

## Run a fleet check

### 1. Start the lab from the host

Use an x86-64 host with Vagrant, VirtualBox and 4 GiB of RAM available for the guests, plus memory for the host. Run these commands in PowerShell from the project directory.

```powershell
vagrant validate
vagrant up --provider=virtualbox --no-parallel
vagrant status
```

Expect all three VMs to show `running (virtualbox)`. The targets start first. Once `control` starts, a Vagrant trigger installs its public key on both targets. The private key stays on `control`.

### 2. Connect to the controller and inspect one target

```powershell
vagrant ssh control
```

Run the remaining Linux commands inside `control`, starting in the `vagrant` user's home directory.

```bash
ssh node01 hostname
ssh node02 hostname
ssh node01 './discover-hardware.sh --json'
```

The first two commands should print `node01` and `node02` without password prompts. The third shows the JSON that the collector receives. Run `ssh node01 ./discover-hardware.sh` for a human-readable report.

### 3. Collect and validate both targets

```bash
python3 collect-inventory.py && python3 validate-inventory.py
```

The collector saves `~/data/node01.json` and `~/data/node02.json` on the controller. Each successful collection replaces that node's previous snapshot. By default, the validator reads the snapshots from `~/data/` and `expected-hardware.json` from the current directory.

**Why use `&&`?** If a target is unreachable, the collector reports the error, tries the other node and returns a nonzero exit code. An older snapshot may still exist. The `&&` skips validation for that run so an old result cannot be mistaken for a fresh check.

To inspect one node at a time, pass its name to both scripts.

```bash
python3 collect-inventory.py node01 && python3 validate-inventory.py node01
cat ~/data/node01.json
```

### 4. Read the results

A previous lab run on `node01` produced this output.

```text
node01 PASS CPU count: expected 1, found 1
node01 PASS Memory: expected at least 950 MiB, found 961 MiB
node01 PASS Largest disk: expected at least 64 GiB, found 64 GiB
node01 PASS Private IP: expected 192.168.56.251, found 10.0.2.15, 192.168.56.251
```

Linux reported 961 MiB of usable memory from the 1 GiB assigned to the VM. The rule allows for that difference. The disk check compares the largest whole disk with the minimum size. Free space on the root filesystem requires a separate check. The IP check looks for the expected address among all reported IPv4 addresses.

| Validator result | Meaning | Exit code |
| --- | --- | ---: |
| PASS | All evaluated checks met their rules. | 0 |
| FAIL | At least one measured value missed its rule. | 1 |
| ERROR | A problem such as unreadable or malformed JSON prevented validation. | 2 |

The validator prints one line per completed check. An error takes priority over a failure in the process exit code. The collector has its own exit codes, 0 for success and 1 for a collection failure.

### 5. Stop the lab

Run `exit` to return to the host, then `vagrant halt` to shut down the VMs and keep their disks. Vagrant copies the scripts during provisioning. To refresh the guest copies after editing local files, run `vagrant up --no-parallel --provision` from the project directory.

## Follow one CPU check through the code

1. **Discover.** On the target, the Bash script's `--json` branch runs Python. It reads the logical CPU count with `os.cpu_count()` and prints it as `cpu_count` in a JSON object. [discover-hardware.sh](scripts/discover-hardware.sh)
2. **Collect.** On `control`, Python's `subprocess.run()` starts SSH. SSH returns the target's printed data through standard output and diagnostic messages through standard error. The collector parses the JSON, then saves it under the requested node's name. [collect-inventory.py](scripts/collect-inventory.py)
3. **Set expectations.** The engineer specifies `"cpu_count": 1` for each target. This file records the requirements independently of any measurements. [expected-hardware.json](expected-hardware.json)
4. **Compare.** The validator reads both numbers. The expression `cpu_count == expected_cpus` asks whether they are equal. A measured value of 1 and an expected value of 2 produce a CPU failure. [validate-inventory.py](scripts/validate-inventory.py)

**Try it yourself.** After collecting `node01`, predict which check will fail if the requirement changes to two CPUs. Inside `control`, run the following commands with a temporary copy of the rules.

```bash
trial=$(mktemp)
python3 - > "$trial" <<'PY'
import json

with open("expected-hardware.json") as source:
    rules = json.load(source)
rules["node01"]["cpu_count"] = 2
print(json.dumps(rules))
PY
python3 validate-inventory.py node01 --expected "$trial"
echo "$?"
rm "$trial"
```

With the sample inventory, the CPU check prints `node01 FAIL CPU count: expected 2, found 1` and the exit code is `1`. To see an input error, run `python3 validate-inventory.py node01 --inventory-dir /dev/null`. The validator reports `ERROR` and exits with code `2`.

## Lab setup files

| File | Responsibility |
| --- | --- |
| [Vagrantfile](Vagrantfile) | Defines the machines, copies scripts and rules, creates the controller key pair and triggers public-key installation. |
| [provision-ssh.sh](scripts/provision-ssh.sh) | Configures target aliases on the controller and installs the controller's public key in each target's `authorized_keys`. SSH accepts a host key on first contact and checks it on later connections. |
| [.gitignore](.gitignore) | Excludes local VM state, keys stored under `ssh/`, generated data and local settings from Git. |
| [.gitattributes](.gitattributes) | Uses Linux line endings for shell scripts and the Vagrantfile. |

## Progress and roadmap

| Phase | Status | Scope |
| --- | --- | --- |
| 1. Virtual infrastructure | Working lab | Three Ubuntu guests, private networking and passwordless SSH verified in the lab. |
| 2. Remote discovery | Partial | Hostname, kernel, CPU count, memory, disks and IPv4 inventory work. OS release, filesystem capacity, PCIe devices, link details and kernel logs remain. |
| 3. Python inventory | Partial | Collection works for two hardcoded names. Configurable targets, identity checks and snapshot timestamps remain. |
| 4. Hardware validation | Partial | Four checks run per target. Hostname, OS, filesystem, required interface and device checks, upper limits, fleet summaries and JSON validation reports remain. |
| 5. Reliability | Partial | SSH timeouts and per-node collection errors work. Retries, structured logs and tracking the outcome of each collection remain. |
| 6–9. Fleet operations and QA | Planned | Ansible configuration, performance benchmarks, NUMA and PCIe analysis, and pytest regression coverage. |
| 10–12. Services and deployment | Planned | FastAPI, SQLite history, a fleet dashboard, monitoring, Docker and GitHub Actions. |
| 13. Hardware extensions | Optional | Physical server management, Redfish, GPU discovery and workload validation on suitable hardware. |

### Next milestone — verify server identity

The collector currently accepts any nonempty hostname. If an SSH alias points to the wrong machine, the collector can save that machine's data under the requested name. A standalone validation can also read an older snapshot after a failed collection.

Start with the identity check in [collect-inventory.py](scripts/collect-inventory.py). For this lab, the SSH alias and hostname should match. Accept a matching report, reject a missing or mismatched hostname before saving, preserve the previous snapshot, continue with the other node and return a nonzero exit code on error.
