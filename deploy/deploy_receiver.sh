#!/usr/bin/env bash
# One-command build & static Vercel deployment for PIGEON Zero-AI Offline Receiver PWA.
# Serves `/r#PGN1:<37-char-Base32>` — the packet sits strictly in the URL fragment,
# never sent to any HTTP server, and opens immediately in the user's browser language.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RECEIVER_DIR="${REPO_ROOT}/receiver"
VERCEL_CONFIG="${REPO_ROOT}/deploy/vercel.json"

if [[ ! -d "${RECEIVER_DIR}" ]]; then
  echo "ERROR: ${RECEIVER_DIR} does not exist yet (owned by Agent B)." >&2
  exit 1
fi

if ! command -v vercel >/dev/null 2>&1; then
  echo "ERROR: 'vercel' CLI not found. Install via: npm i -g vercel" >&2
  exit 1
fi

echo "[1/3] Building PIGEON Receiver PWA in ${RECEIVER_DIR}..."
(
  cd "${RECEIVER_DIR}"
  if [[ -f "package-lock.json" ]]; then
    npm ci
  else
    npm install
  fi
  npm run build
)

DIST_DIR="${RECEIVER_DIR}/dist"
if [[ ! -d "${DIST_DIR}" ]]; then
  echo "ERROR: Expected build output at ${DIST_DIR} not found." >&2
  exit 1
fi

echo "[2/3] Staging deploy/vercel.json into ${DIST_DIR}/vercel.json..."
cp "${VERCEL_CONFIG}" "${DIST_DIR}/vercel.json"

echo "[3/3] Deploying ${DIST_DIR} to Vercel (--prod)..."
vercel deploy "${DIST_DIR}" --prod --yes

echo "Done. Test fragment privacy with: https://<your-host>/r#PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA"
