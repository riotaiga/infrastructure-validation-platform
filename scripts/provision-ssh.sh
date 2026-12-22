#!/usr/bin/env bash
# Set up SSH so control can log in to node01 and node02 using its key.
set -e

# Vagrant passes "control" as the first argument only on the controller.
if [[ "${1:-}" == control ]]; then
  # Map each SSH alias to its IP and use the controller's key without prompts.
  sudo tee /etc/ssh/ssh_config.d/00-vagrant-lab.conf >/dev/null <<'SSH'
Host node01
    HostName 192.168.56.251
Host node02
    HostName 192.168.56.252
Host node01 node02 192.168.56.251 192.168.56.252
    User vagrant
    IdentityFile ~/.ssh/lab_ed25519
    IdentitiesOnly yes
    BatchMode yes
    StrictHostKeyChecking accept-new
SSH
  # The controller is ready. Only the managed nodes need the steps below.
  exit 0
fi

# On each target, keep new SSH files private to the vagrant user.
umask 077
# SSH checks this file to decide which public keys can log in as vagrant.
authorized_keys="$HOME/.ssh/authorized_keys"
# Vagrant shares the controller's public key with both nodes through this folder.
public_key=/mnt/lab-ssh/control.pub

# Stop if the shared folder's public key is missing or empty.
if [[ ! -s "$public_key" ]]; then
  echo "Control's public key is missing." >&2
  exit 1
fi

# Restrict access to the SSH directory and its list of authorized keys.
mkdir -p -m 700 "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
touch "$authorized_keys"
chmod 600 "$authorized_keys"

# Skip an exact match. Otherwise, replace any old lab-control key.
if ! grep -qxF -f "$public_key" "$authorized_keys"; then
  sed -i '/^ssh-ed25519 .* lab-control$/d' "$authorized_keys"
  cat "$public_key" >> "$authorized_keys"
fi
