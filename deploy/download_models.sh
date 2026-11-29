#!/usr/bin/env bash
# Idempotent, SHA-256-verified downloader for PIGEON offline GGUF models.
#
# Usage:
#   ./deploy/download_models.sh               # Locked stage winner (r5b-qwen35-4b-Q4_K_M.gguf)
#   ./deploy/download_models.sh --base        # Untrained Base model (qwen3.5-2b-base-Q4_K_M.gguf)
#   ./deploy/download_models.sh --challenger  # 0.8B Challenger (r4c-qwen35-0.8b-Q8_0.gguf)
#   ./deploy/download_models.sh --all         # Winner + Challenger + Base
#
# Fetches pinned assets from GitHub Release `models-v1.0`, verifies SHA-256 on macOS
# (`shasum -a 256`) or Linux (`sha256sum`), reassembles the 2-part winner atomically,
# writes `.sha256` sidecars, and points `models/LOCKED_STAGE_WINNER.gguf` at the winner.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODELS_DIR="${REPO_ROOT}/models"
RELEASE_REPO="TheWingTheWong/pigeon"
RELEASE_TAG="models-v1.0"
RELEASE_BASE_URL="https://github.com/${RELEASE_REPO}/releases/download/${RELEASE_TAG}"

# Pinned cryptographic SHA-256 digests (matching SHA256SUMS.txt in models-v1.0)
WINNER_FILE="r5b-qwen35-4b-Q4_K_M.gguf"
WINNER_SHA256="54eacaae4f89ed505ea0d1fd67cc8c39a0bd2bd547dc2bfe846d8179ba493b51"
WINNER_PART00_FILE="r5b-qwen35-4b-Q4_K_M.gguf.part00"
WINNER_PART00_SHA256="d69035aba1455a048d00173a7fc5f73204d4c892d63ea27fec17a146e0046403"
WINNER_PART01_FILE="r5b-qwen35-4b-Q4_K_M.gguf.part01"
WINNER_PART01_SHA256="431ab6ae0053fa124efecf164c1eff012eab04fa26e9730647378c90f4aa83c5"

CHALLENGER_FILE="r4c-qwen35-0.8b-Q8_0.gguf"
CHALLENGER_SHA256="d898b86ef8deb443f1c6e03d3beda465d59617431e8bb8a2570f48ccd25f906b"

BASE_FILE="qwen3.5-2b-base-Q4_K_M.gguf"
BASE_SHA256="8bf9bfbe4ab711b37a54ae065451e4df95eba551b192ac9cea5a021499a695dd"

WANT_WINNER=false
WANT_CHALLENGER=false
WANT_BASE=false

if [[ $# -eq 0 ]]; then
  WANT_WINNER=true
else
  for arg in "$@"; do
    case "${arg}" in
      --winner)
        WANT_WINNER=true
        ;;
      --challenger)
        WANT_CHALLENGER=true
        ;;
      --base)
        WANT_BASE=true
        ;;
      --all)
        WANT_WINNER=true
        WANT_CHALLENGER=true
        WANT_BASE=true
        ;;
      -h|--help)
        sed -n '2,13p' "$0"
        exit 0
        ;;
      *)
        echo "Unknown option: ${arg} (use --winner, --challenger, --base, --all, or --help)" >&2
        exit 2
        ;;
    esac
  done
fi

mkdir -p "${MODELS_DIR}"

sha256_file() {
  local path="$1"
  if command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "${path}" | awk '{print $1}'
  elif command -v sha256sum >/dev/null 2>&1; then
    sha256sum "${path}" | awk '{print $1}'
  else
    echo "ERROR: Neither shasum nor sha256sum is installed." >&2
    exit 1
  fi
}

verify_sha256() {
  local path="$1"
  local expected="$2"
  [[ -f "${path}" ]] || return 1
  local actual
  actual="$(sha256_file "${path}")"
  [[ "${actual}" == "${expected}" ]]
}

download_asset() {
  local asset_name="$1"
  local dest_path="$2"
  local url="${RELEASE_BASE_URL}/${asset_name}"

  local curl_args=(-fSL --retry 3 --retry-delay 2 -o "${dest_path}")
  if [[ -n "${GITHUB_TOKEN:-}" ]]; then
    curl_args+=(-H "Authorization: Bearer ${GITHUB_TOKEN}")
  fi

  if curl "${curl_args[@]}" "${url}" 2>/dev/null; then
    return 0
  fi

  # Fallback for private-repo access via authenticated gh CLI
  if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    echo "[download] Using authenticated gh CLI for ${asset_name}..."
    rm -f "${dest_path}"
    gh release download "${RELEASE_TAG}" --repo "${RELEASE_REPO}" -p "${asset_name}" -O "${dest_path}"
    return 0
  fi

  echo "ERROR: Failed to download ${url}" >&2
  return 1
}

write_sidecar() {
  local filename="$1"
  local digest="$2"
  printf '%s  %s\n' "${digest}" "${filename}" > "${MODELS_DIR}/${filename}.sha256"
}

ensure_winner() {
  local target="${MODELS_DIR}/${WINNER_FILE}"
  if verify_sha256 "${target}" "${WINNER_SHA256}"; then
    echo "[ok] ${WINNER_FILE} already verified (sha256=${WINNER_SHA256:0:16}...)"
  else
    echo "[fetch] Downloading ${WINNER_FILE} in 2 parallel parts from ${RELEASE_TAG}..."
    local tmpdir
    tmpdir="$(mktemp -d "${MODELS_DIR}/.tmp_winner.XXXXXX")"
    trap 'rm -rf "${tmpdir}"' RETURN

    local p0="${tmpdir}/${WINNER_PART00_FILE}"
    local p1="${tmpdir}/${WINNER_PART01_FILE}"

    download_asset "${WINNER_PART00_FILE}" "${p0}" &
    local pid0=$!
    download_asset "${WINNER_PART01_FILE}" "${p1}" &
    local pid1=$!

    wait "${pid0}"
    wait "${pid1}"

    echo "[verify] Checking part00 and part01 SHA-256 digests..."
    if ! verify_sha256 "${p0}" "${WINNER_PART00_SHA256}"; then
      echo "ERROR: SHA-256 mismatch on ${WINNER_PART00_FILE}" >&2
      exit 1
    fi
    if ! verify_sha256 "${p1}" "${WINNER_PART01_SHA256}"; then
      echo "ERROR: SHA-256 mismatch on ${WINNER_PART01_FILE}" >&2
      exit 1
    fi

    echo "[assemble] Concatenating parts atomically into ${WINNER_FILE}..."
    local assembled="${tmpdir}/${WINNER_FILE}.partial"
    cat "${p0}" "${p1}" > "${assembled}"
    rm -f "${p0}" "${p1}"

    if ! verify_sha256 "${assembled}" "${WINNER_SHA256}"; then
      echo "ERROR: Reassembled SHA-256 mismatch for ${WINNER_FILE}" >&2
      exit 1
    fi
    mv -f "${assembled}" "${target}"
    rm -rf "${tmpdir}"
    trap - RETURN
    echo "[ok] Downloaded & verified ${WINNER_FILE} (sha256=${WINNER_SHA256:0:16}...)"
  fi

  write_sidecar "${WINNER_FILE}" "${WINNER_SHA256}"
  ln -sfn "${WINNER_FILE}" "${MODELS_DIR}/LOCKED_STAGE_WINNER.gguf"
  echo "[link] models/LOCKED_STAGE_WINNER.gguf -> ${WINNER_FILE}"
}

ensure_single_model() {
  local filename="$1"
  local expected_sha="$2"
  local target="${MODELS_DIR}/${filename}"

  if verify_sha256 "${target}" "${expected_sha}"; then
    echo "[ok] ${filename} already verified (sha256=${expected_sha:0:16}...)"
  else
    echo "[fetch] Downloading ${filename} from ${RELEASE_TAG}..."
    local tmpfile="${MODELS_DIR}/.${filename}.partial.$$"
    trap 'rm -f "${tmpfile}"' RETURN
    download_asset "${filename}" "${tmpfile}"
    if ! verify_sha256 "${tmpfile}" "${expected_sha}"; then
      echo "ERROR: SHA-256 mismatch for ${filename}" >&2
      rm -f "${tmpfile}"
      exit 1
    fi
    mv -f "${tmpfile}" "${target}"
    trap - RETURN
    echo "[ok] Downloaded & verified ${filename} (sha256=${expected_sha:0:16}...)"
  fi

  write_sidecar "${filename}" "${expected_sha}"
}

if [[ "${WANT_WINNER}" == true ]]; then
  ensure_winner
fi
if [[ "${WANT_CHALLENGER}" == true ]]; then
  ensure_single_model "${CHALLENGER_FILE}" "${CHALLENGER_SHA256}"
fi
if [[ "${WANT_BASE}" == true ]]; then
  ensure_single_model "${BASE_FILE}" "${BASE_SHA256}"
fi
