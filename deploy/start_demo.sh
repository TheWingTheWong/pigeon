#!/usr/bin/env bash
# One-command stage & local demo launcher for PIGEON (8 GB M2 Air safe).
#
# Usage:
#   ./deploy/start_demo.sh [--with-hub] [--dual]
#
# Behavior:
#   - Starts `sender/` static preview on http://127.0.0.1:5173 (PID in state/pids/sender.pid).
#   - Inspects `models/` for GGUF weights and prints the exact memory-safe single-server
#     `llama-server` command for an 8 GB M2 Air (NEVER launches 2 servers unless `--dual`).
#   - With `--with-hub`, starts single-worker FastAPI Hub on http://127.0.0.1:8000
#     (PID in state/pids/hub.pid).
#   - With `--dual`, prints (and starts if `llama-server` + both tuned/base GGUFs exist)
#     dual :8080 (tuned) + :8081 (base) servers for Diff Theatre.
#   - Stop everything cleanly with `./deploy/stop_demo.sh`.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_DIR="${REPO_ROOT}/state/pids"
LOG_DIR="${REPO_ROOT}/state/logs"
MODELS_DIR="${REPO_ROOT}/models"
SENDER_DIR="${REPO_ROOT}/sender"

WITH_HUB=false
DUAL_MODE=false

for arg in "$@"; do
  case "${arg}" in
    --with-hub)
      WITH_HUB=true
      ;;
    --dual)
      DUAL_MODE=true
      ;;
    -h|--help)
      sed -n '2,18p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: ${arg} (use --with-hub, --dual, or --help)" >&2
      exit 2
      ;;
  esac
done

mkdir -p "${PID_DIR}" "${LOG_DIR}"

is_pid_alive() {
  local pid_file="$1"
  if [[ -f "${pid_file}" ]]; then
    local pid
    pid="$(cat "${pid_file}" 2>/dev/null || true)"
    if [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null; then
      return 0
    fi
    rm -f "${pid_file}"
  fi
  return 1
}

wait_for_http() {
  local url="$1"
  local attempts="${2:-25}"
  for _ in $(seq 1 "${attempts}"); do
    if curl -fsS --max-time 1 "${url}" >/dev/null 2>&1; then
      return 0
    fi
    sleep 0.25
  done
  return 1
}

echo "=== PIGEON Stage Demo Launcher ==="

# 1. Start Sender static preview on 127.0.0.1:5173
SENDER_PID_FILE="${PID_DIR}/sender.pid"
if is_pid_alive "${SENDER_PID_FILE}"; then
  echo "[sender] Already running (PID $(cat "${SENDER_PID_FILE}")) -> http://127.0.0.1:5173"
elif [[ -d "${SENDER_DIR}" && -f "${SENDER_DIR}/package.json" ]]; then
  if [[ ! -d "${SENDER_DIR}/dist" ]]; then
    echo "[sender] Building sender/dist first..."
    npm --prefix "${SENDER_DIR}" run build
  fi
  echo "[sender] Starting Vite preview on http://127.0.0.1:5173..."
  nohup npx --prefix "${SENDER_DIR}" vite preview --host 127.0.0.1 --port 5173 --strictPort \
    >"${LOG_DIR}/sender.log" 2>&1 &
  SENDER_PID=$!
  echo "${SENDER_PID}" >"${SENDER_PID_FILE}"
  if wait_for_http "http://127.0.0.1:5173" 25; then
    echo "[sender] Ready (PID ${SENDER_PID}) -> http://127.0.0.1:5173"
  else
    echo "[sender] Started (PID ${SENDER_PID}), check ${LOG_DIR}/sender.log if not responding yet."
  fi
else
  echo "[sender] Skipped: ${SENDER_DIR}/package.json not found yet."
fi

# 2. Check GGUF models in models/ & print memory-safe llama-server command(s)
echo ""
echo "[llm] Checking ${MODELS_DIR} for GGUF models..."
GGUFS=()
if [[ -d "${MODELS_DIR}" ]]; then
  while IFS= read -r -d '' f; do
    GGUFS+=("$f")
  done < <(find "${MODELS_DIR}" -maxdepth 2 -type f -name '*.gguf' -print0 | sort -z)
fi

TUNED_GGUF=""
BASE_GGUF=""
if [[ ${#GGUFS[@]} -gt 0 ]]; then
  echo "[llm] Found ${#GGUFS[@]} GGUF file(s):"
  for g in "${GGUFS[@]}"; do
    echo "      - ${g}"
    lower_g="$(basename "${g}" | tr '[:upper:]' '[:lower:]')"
    if [[ -z "${TUNED_GGUF}" && ( "${lower_g}" == *tuned* || "${lower_g}" == *pigeon* || "${lower_g}" == *r1* || "${lower_g}" == *r2* ) ]]; then
      TUNED_GGUF="${g}"
    elif [[ -z "${BASE_GGUF}" && "${lower_g}" == *base* ]]; then
      BASE_GGUF="${g}"
    fi
  done
  [[ -z "${TUNED_GGUF}" ]] && TUNED_GGUF="${GGUFS[0]}"
else
  echo "[llm] No *.gguf files found in ${MODELS_DIR} yet."
  TUNED_GGUF="${MODELS_DIR}/pigeon-tuned-Q4_K_M.gguf"
  BASE_GGUF="${MODELS_DIR}/pigeon-base-Q4_K_M.gguf"
fi

LLAMA_COMMON_ARGS=(
  --ctx-size 4096
  --cache-type-k q8_0
  --cache-type-v q8_0
  --flash-attn on
  --parallel 1
  --n-gpu-layers 99
  --jinja
  --chat-template-kwargs '{"enable_thinking":false}'
)

echo ""
echo "[llm] Memory-safe SINGLE-SERVER command for 8 GB M2 Air (recommended default):"
echo "  llama-server -m \"${TUNED_GGUF}\" \\"
echo "    --host 127.0.0.1 --port 8080 --ctx-size 4096 \\"
echo "    --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on --parallel 1 \\"
echo "    --n-gpu-layers 99 --jinja --chat-template-kwargs '{\"enable_thinking\":false}'"

if [[ "${DUAL_MODE}" == true ]]; then
  echo ""
  echo "[llm] --dual enabled (close Chrome/IDE on 8 GB M2 Air before running two models ~3.4 GB RSS):"
  if [[ -z "${BASE_GGUF}" ]]; then
    BASE_GGUF="${MODELS_DIR}/pigeon-base-Q4_K_M.gguf"
  fi
  if command -v llama-server >/dev/null 2>&1 && [[ -f "${TUNED_GGUF}" && -f "${BASE_GGUF}" && "${TUNED_GGUF}" != "${BASE_GGUF}" ]]; then
    if ! is_pid_alive "${PID_DIR}/llama_tuned.pid"; then
      nohup llama-server -m "${TUNED_GGUF}" --host 127.0.0.1 --port 8080 "${LLAMA_COMMON_ARGS[@]}" \
        >"${LOG_DIR}/llama_tuned.log" 2>&1 &
      echo $! >"${PID_DIR}/llama_tuned.pid"
      echo "[llm] Launched tuned llama-server :8080 (PID $(cat "${PID_DIR}/llama_tuned.pid"))"
    fi
    if ! is_pid_alive "${PID_DIR}/llama_base.pid"; then
      nohup llama-server -m "${BASE_GGUF}" --host 127.0.0.1 --port 8081 "${LLAMA_COMMON_ARGS[@]}" \
        >"${LOG_DIR}/llama_base.log" 2>&1 &
      echo $! >"${PID_DIR}/llama_base.pid"
      echo "[llm] Launched base  llama-server :8081 (PID $(cat "${PID_DIR}/llama_base.pid"))"
    fi
  else
    echo "[llm] Both tuned & base GGUFs + llama-server binary are required to auto-launch --dual."
    echo "      Tuned (:8080): llama-server -m \"${TUNED_GGUF}\" --host 127.0.0.1 --port 8080 --ctx-size 4096 --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on --parallel 1 --n-gpu-layers 99 --jinja --chat-template-kwargs '{\"enable_thinking\":false}'"
    echo "      Base  (:8081): llama-server -m \"${BASE_GGUF}\" --host 127.0.0.1 --port 8081 --ctx-size 4096 --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on --parallel 1 --n-gpu-layers 99 --jinja --chat-template-kwargs '{\"enable_thinking\":false}'"
  fi
fi

# 3. Optional single-worker FastAPI Hub on 127.0.0.1:8000 (--with-hub)
if [[ "${WITH_HUB}" == true ]]; then
  echo ""
  HUB_PID_FILE="${PID_DIR}/hub.pid"
  UVICORN_BIN="${REPO_ROOT}/hub/.venv/bin/uvicorn"
  if is_pid_alive "${HUB_PID_FILE}"; then
    echo "[hub] Already running (PID $(cat "${HUB_PID_FILE}")) -> http://127.0.0.1:8000"
  elif [[ -x "${UVICORN_BIN}" ]]; then
    echo "[hub] Starting single-worker FastAPI Dispatch Hub on http://127.0.0.1:8000..."
    (
      cd "${REPO_ROOT}"
      export HUB_ALLOW_DEV_INGEST="${HUB_ALLOW_DEV_INGEST:-true}"
      export HUB_ALLOW_DEV_VERIFY="${HUB_ALLOW_DEV_VERIFY:-true}"
      export VONAGE_RESPONDER_ALLOWLIST="${VONAGE_RESPONDER_ALLOWLIST:-+491700000000}"
      nohup "${UVICORN_BIN}" hub.main:app --host 127.0.0.1 --port 8000 --workers 1 \
        >"${LOG_DIR}/hub.log" 2>&1 &
      echo $! >"${HUB_PID_FILE}"
    )
    HUB_PID="$(cat "${HUB_PID_FILE}")"
    if wait_for_http "http://127.0.0.1:8000/health" 30; then
      echo "[hub] Ready (PID ${HUB_PID}) -> http://127.0.0.1:8000"
    else
      echo "[hub] Started (PID ${HUB_PID}), check ${LOG_DIR}/hub.log for startup details."
    fi
  else
    echo "[hub] ERROR: ${UVICORN_BIN} not found. Create hub/.venv and install hub/requirements.txt." >&2
    exit 1
  fi
fi

echo ""
echo "PID files stored in: ${PID_DIR}"
echo "Stop cleanly with:   ./deploy/stop_demo.sh"
