# Automated Infrastructure Validation Platform — Vagrant lab
# Subnet: 192.168.56.0/24

Vagrant.configure("2") do |config|
  config.vm.box = "bento/ubuntu-24.04"
  config.vm.box_version = "202510.26.0"
  config.ssh.insert_key = true
  config.vm.synced_folder ".", "/vagrant", disabled: true

  config.vm.provision "file", source: "scripts/discover-hardware.sh",
    destination: "discover-hardware.sh"
  config.vm.provision "shell", privileged: false, inline: 'chmod +x "$HOME/discover-hardware.sh"'

  config.vm.define "node01" do |node|
    node.vm.hostname = "node01"
    node.vm.network "private_network", ip: "192.168.56.251"
    node.vm.synced_folder ".vagrant/ssh-exchange", "/mnt/lab-ssh", create: true, mount_options: ["ro"]

    node.vm.provider "virtualbox" do |vb|
      vb.memory = 1024
      vb.cpus = 1
    end

    node.vm.provision "copy-control-key", type: "shell", run: "never",
      path: "scripts/provision-ssh.sh", privileged: false
  end

  config.vm.define "node02" do |node|
    node.vm.hostname = "node02"
    node.vm.network "private_network", ip: "192.168.56.252"
    node.vm.synced_folder ".vagrant/ssh-exchange", "/mnt/lab-ssh", create: true, mount_options: ["ro"]

    node.vm.provider "virtualbox" do |vb|
      vb.memory = 1024
      vb.cpus = 1
    end

    node.vm.provision "copy-control-key", type: "shell", run: "never",
      path: "scripts/provision-ssh.sh", privileged: false
  end

  config.vm.define "control" do |control|
    control.vm.boot_timeout = 600
    control.vm.hostname = "control"
    control.vm.network "private_network", ip: "192.168.56.250"
    control.vm.synced_folder ".vagrant/ssh-exchange", "/mnt/lab-ssh", create: true

    control.vm.provision "file", source: "scripts/collect-inventory.py",
      destination: "collect-inventory.py"
    control.vm.provision "file", source: "scripts/validate-inventory.py",
      destination: "validate-inventory.py"
    control.vm.provision "file", source: "expected-hardware.json",
      destination: "expected-hardware.json"

    control.vm.provider "virtualbox" do |vb|
      vb.memory = 2048
      vb.cpus = 2
    end

    control.vm.provision "shell", privileged: false, inline: <<~'SHELL'
      set -e
      mkdir -p -m 700 "$HOME/.ssh"
      key="$HOME/.ssh/lab_ed25519"
      if [ ! -f "$key" ]; then
        ssh-keygen -q -t ed25519 -N '' -C lab-control -f "$key"
      fi
      cp "$key.pub" /mnt/lab-ssh/control.pub
    SHELL

    control.vm.provision "shell", path: "scripts/provision-ssh.sh",
      privileged: false, args: ["control"]

    # Install the public key after control finishes starting.
    control.trigger.after :up do |trigger|
      trigger.run = { inline: "vagrant provision node01 node02 --provision-with copy-control-key" }
    end
  end
end
