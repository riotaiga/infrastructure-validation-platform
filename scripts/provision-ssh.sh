#!/usr/bin/env bash
set -e

if [[ "${1:-}" == control ]]; then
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
  exit 0
fi

umask 077
authorized_keys="$HOME/.ssh/authorized_keys"
public_key=/mnt/lab-ssh/control.pub

if [[ ! -s "$public_key" ]]; then
  echo "Control's public key is missing." >&2
  exit 1
fi

mkdir -p -m 700 "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
touch "$authorized_keys"
chmod 600 "$authorized_keys"

if ! grep -qxF -f "$public_key" "$authorized_keys"; then
  sed -i '/^ssh-ed25519 .* lab-control$/d' "$authorized_keys"
  cat "$public_key" >> "$authorized_keys"
fi
