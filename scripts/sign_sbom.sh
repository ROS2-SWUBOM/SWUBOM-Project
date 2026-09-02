#!/usr/bin/env bash
set -e
SBOM="${1:-output/ros2_sbom.cdx.json}"
export COSIGN_PASSWORD=""
cosign sign-blob --key keys/swubom.key \
  --bundle "${SBOM}.bundle" --new-bundle-format --yes "$SBOM"
cosign verify-blob --key keys/swubom.pub \
  --bundle "${SBOM}.bundle" --new-bundle-format \
  --insecure-ignore-tlog "$SBOM"
