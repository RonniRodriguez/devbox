#!/bin/bash
# Run ON the devbox if bootstrap failed on curl conflict (Amazon Linux 2023).
set -euo pipefail

echo "Fixing packages and continuing devbox bootstrap..."
sudo dnf install -y --allowerasing \
  git wget unzip jq htop tmux vim \
  docker postgresql15 redis6 \
  gcc gcc-c++ make openssl-devel \
  libffi-devel zlib-devel bzip2-devel \
  readline-devel sqlite-devel curl-minimal

sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user

if [[ ! -f /var/lib/devbox-bootstrapped ]]; then
  echo "Re-run full bootstrap from repo, or destroy and recreate with fixed scripts."
  echo "Quick check: curl --version && docker --version"
fi

curl --version
docker --version || echo "Start docker: sudo systemctl start docker"
