#!/usr/bin/env bash
# Run Aikido Security static code, dependency, and full-git-history secret scans on PIGEON.
# Mirrors SPEC.md §4 (Aikido Security side-prize gate: 0 Critical / 0 High).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

if command -v aikido-local-scanner >/dev/null 2>&1; then
  echo "[Aikido] Running aikido-local-scanner on ${REPO_ROOT}..."
  aikido-local-scanner scan "${REPO_ROOT}" \
    --scan-types code dependencies secrets \
    --secrets-scanning-full-git-history \
    --fail-on high \
    --no-snippets
  echo "[Aikido] Scan passed with 0 Critical / 0 High findings."
else
  cat <<'EOF'
[Aikido] 'aikido-local-scanner' CLI is not installed in PATH.

Option A — Install Aikido Local Scanner CLI:
  brew install aikidosec/tap/aikido-local-scanner
  # or: npm i -g @aikidosec/local-scanner
  # Authenticate with AIKIDO_API_KEY (from Aikido dashboard -> Local Scanner)
  ./deploy/run_aikido.sh

Option B — Run via Aikido MCP / GitHub App:
  1. Connect the Aikido GitHub App on TheWingTheWong/pigeon (first push).
  2. Or invoke MCP tools `aikido_full_scan` / `aikido_scan_paths` after `aikido_login`.
  3. Record findings and remediations in SECURITY.md.
EOF
  exit 2
fi
