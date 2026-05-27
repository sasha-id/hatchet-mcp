#!/usr/bin/env bash
# Fetch a pinned snapshot of Hatchet's OpenAPI spec and bundle $refs.
# Usage:  ./scripts/fetch-spec.sh [HATCHET_SHA_OR_TAG]
# Default: main

set -euo pipefail

HATCHET_REF="${1:-main}"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "${REPO_ROOT}/hatchet_mcp"
TARGET="${REPO_ROOT}/hatchet_mcp/hatchet-openapi.yaml"
TMPDIR="$(mktemp -d)"
trap 'rm -rf "$TMPDIR"' EXIT

echo "Cloning hatchet-dev/hatchet @ ${HATCHET_REF} into ${TMPDIR}..."
git clone --quiet --depth 1 --branch "${HATCHET_REF}" \
    https://github.com/hatchet-dev/hatchet.git "${TMPDIR}/hatchet" 2>/dev/null \
  || (git clone --quiet https://github.com/hatchet-dev/hatchet.git "${TMPDIR}/hatchet" \
      && git -C "${TMPDIR}/hatchet" checkout --quiet "${HATCHET_REF}")

RESOLVED_SHA="$(git -C "${TMPDIR}/hatchet" rev-parse HEAD)"

echo "Bundling OpenAPI spec via @redocly/cli..."
cd "${TMPDIR}/hatchet/api-contracts"
npx --yes @redocly/cli bundle ./openapi/openapi.yaml \
    --output "${TMPDIR}/hatchet-bundled.yaml" --ext yaml

{
  echo "# Hatchet OpenAPI spec, bundled and pinned."
  echo "# Source: hatchet-dev/hatchet @ ${RESOLVED_SHA}"
  echo "# Re-fetched via: ./scripts/fetch-spec.sh ${HATCHET_REF}"
  echo "# Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  cat "${TMPDIR}/hatchet-bundled.yaml"
} > "${TARGET}"

echo "Wrote ${TARGET}"
echo "Pinned SHA: ${RESOLVED_SHA}"
