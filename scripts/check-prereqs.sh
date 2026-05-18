#!/usr/bin/env bash
# Verify Devbox prerequisites. Run: ./scripts/check-prereqs.sh
set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

ok() { echo -e "${GREEN}✓${NC} $1"; }
fail() { echo -e "${RED}✗${NC} $1"; }
warn() { echo -e "${YELLOW}!${NC} $1"; }

echo "Devbox prerequisite check"
echo "========================="

for cmd in python3 node npm terraform aws ssh-keygen git packer; do
  if command -v "$cmd" &>/dev/null; then
    ok "$cmd → $(command -v "$cmd")"
  else
    fail "$cmd not found"
  fi
done

if [[ -f "$HOME/.devbox/devbox.pub" ]]; then
  ok "SSH keys at ~/.devbox/"
else
  warn "SSH keys missing — run: devbox init"
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -f "$ROOT/web/dist/index.html" ]]; then
  ok "Web dashboard built (web/dist/)"
else
  warn "Web not built — run: devbox web build"
fi

if aws sts get-caller-identity &>/dev/null; then
  ok "AWS credentials configured"
  aws sts get-caller-identity --output table 2>/dev/null || true
else
  warn "AWS credentials NOT configured (required to create devboxes)"
  echo "    Run: aws configure   OR   aws sso login"
fi

echo ""
echo "Start app: devbox up  →  http://localhost:8080"
