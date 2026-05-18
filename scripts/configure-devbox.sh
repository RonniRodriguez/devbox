#!/bin/bash
# Slim user-data when launching from golden AMI (~30s vs ~10min full bootstrap).
set -euo pipefail

ENGINEER_NAME="${engineer_name}"
DEVBOX_ID="${devbox_id}"

if [[ -f /var/lib/devbox-golden-ami ]]; then
  echo "Golden AMI detected — running configure-only path"
else
  echo "No golden AMI marker — falling back to full bootstrap"
  exec /opt/devbox/bootstrap.sh
fi

systemctl start docker || true

cat > /etc/motd <<EOF

  ╔══════════════════════════════════════╗
  ║           ZIP DEVBOX                 ║
  ╠══════════════════════════════════════╣
  ║  Engineer: $${ENGINEER_NAME}
  ║  Devbox:   $${DEVBOX_ID}
  ║  Workspace: ~/workspace
  ║  AMI:      golden
  ╚══════════════════════════════════════╝

EOF

touch /var/lib/devbox-configured
echo "Devbox $${DEVBOX_ID} configured for $${ENGINEER_NAME}"
