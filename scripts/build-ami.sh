#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REGION="${AWS_REGION:-us-west-2}"
VERSION="${DEVBOX_AMI_VERSION:-v1}"

echo "Building Devbox golden AMI in ${REGION}..."
cd "${ROOT}/packer"

packer init devbox.pkr.hcl
packer build \
  -var "aws_region=${REGION}" \
  -var "ami_version=${VERSION}" \
  devbox.pkr.hcl

MANIFEST="${ROOT}/packer/manifest.json"
if [[ -f "${MANIFEST}" ]]; then
  AMI_ID=$(python3 -c "
import json
m = json.load(open('${MANIFEST}'))
print(m['builds'][0]['artifact_id'].split(':')[-1])
")
  echo ""
  echo "Golden AMI built: ${AMI_ID}"
  echo "Use with: devbox create my-box --golden-ami"
  echo "Or export: DEVBOX_GOLDEN_AMI_ID=${AMI_ID}"
  mkdir -p "${HOME}/.devbox"
  echo "${AMI_ID}" > "${HOME}/.devbox/golden-ami-id"
  echo "${AMI_ID}" > "${ROOT}/.golden-ami-id"
fi
