#!/bin/bash
set -euo pipefail

ENGINEER_NAME="${engineer_name}"
DEVBOX_ID="${devbox_id}"
LOG="/var/log/devbox-bootstrap.log"

exec > >(tee -a "$LOG") 2>&1
echo "=== Devbox bootstrap started at $(date -u) ==="
echo "Engineer: $ENGINEER_NAME | Devbox: $DEVBOX_ID"

# --- System packages ---
# AL2023 ships curl-minimal; installing "curl" conflicts — use --allowerasing or omit curl.
dnf upgrade -y --allowerasing || dnf upgrade -y
dnf install -y --allowerasing \
  git wget unzip jq htop tmux vim \
  docker postgresql15 redis6 \
  gcc gcc-c++ make openssl-devel \
  libffi-devel zlib-devel bzip2-devel \
  readline-devel sqlite-devel curl-minimal

systemctl enable --now docker
usermod -aG docker ec2-user

# --- Node.js (via nvm for ec2-user) ---
sudo -u ec2-user bash <<'NVM'
export NVM_DIR="$HOME/.nvm"
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash
source "$NVM_DIR/nvm.sh"
nvm install --lts
nvm alias default 'lts/*'
NVM

# --- Python (pyenv) ---
sudo -u ec2-user bash <<'PYENV'
curl https://pyenv.run | bash
export PYENV_ROOT="$HOME/.pyenv"
export PATH="$PYENV_ROOT/bin:$PATH"
eval "$(pyenv init -)"
pyenv install 3.12.7
pyenv global 3.12.7
pip install --upgrade pip poetry uv
PYENV

# --- Go ---
GO_VERSION="1.23.4"
curl -fsSL "https://go.dev/dl/go$${GO_VERSION}.linux-amd64.tar.gz" | tar -C /usr/local -xz
echo 'export PATH=$PATH:/usr/local/go/bin' >> /home/ec2-user/.bashrc

# --- AWS CLI v2 (usually pre-installed on AL2023, ensure latest) ---
curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o /tmp/awscliv2.zip
unzip -q /tmp/awscliv2.zip -d /tmp
/tmp/aws/install --update

# --- Terraform ---
TF_VERSION="1.9.8"
curl -fsSL "https://releases.hashicorp.com/terraform/$${TF_VERSION}/terraform_$${TF_VERSION}_linux_amd64.zip" -o /tmp/terraform.zip
unzip -q /tmp/terraform.zip -d /usr/local/bin

# --- kubectl ---
curl -fsSL -o /usr/local/bin/kubectl "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x /usr/local/bin/kubectl

# --- Docker Compose ---
curl -fsSL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64" -o /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose

# --- Devbox workspace ---
mkdir -p /home/ec2-user/workspace
chown -R ec2-user:ec2-user /home/ec2-user

# --- MOTD / welcome ---
cat > /etc/motd <<EOF

  ╔══════════════════════════════════════╗
  ║           ZIP DEVBOX                 ║
  ╠══════════════════════════════════════╣
  ║  Engineer: $${ENGINEER_NAME}
  ║  Devbox:   $${DEVBOX_ID}
  ║  Workspace: ~/workspace
  ╚══════════════════════════════════════╝

  Tools: node, python, go, docker, terraform, kubectl, aws cli
  Connect: devbox ssh $${DEVBOX_ID}

EOF

# --- Bootstrap complete marker ---
touch /var/lib/devbox-bootstrapped
echo "=== Devbox bootstrap completed at $(date -u) ==="
