#!/usr/bin/env bash
# One-command stage & local demo launcher for PIGEON (8 GB M2 Air safe).
#
# Usage:
#   ./deploy/start_demo.sh [--port 5173] [--with-hub] [--dual]
#
# Behavior:
#   - Starts `sender/` static preview on http://127.0.0.1:<port> (default 5173; auto-falls
#     back to 5190+ if 5173 is already in use by another process). PID in state/pids/sender.pid.
#   - Checks `state/pids/llama8080.pid` (and `llama_tuned.pid`) so an already-running
#     llama-server is cleanly detected; inspects `models/` for GGUF weights and prints the
#     exact memory-safe single-server `llama-server` command for an 8 GB M2 Air (NEVER
#     launches 2 servers unless `--dual` is explicitly passed).
#   - With `--with-hub`, starts single-worker FastAPI Hub on http://127.0.0.1:8000
#     (PID in state/pids/hub.pid).
#   - Stop everything cleanly with `./deploy/stop_demo.sh`.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_DIR="${REPO_ROOT}/state/pids"
LOG_DIR="${REPO_ROOT}/state/logs"
MODELS_DIR="${REPO_ROOT}/models"
SENDER_DIR="${REPO_ROOT}/sender"

WITH_HUB=false
DUAL_MODE=false
SENDER_PORT="${SENDER_PORT:-5173}"
PORT_EXPLICIT=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-hub)
      WITH_HUB=true
      shift
      ;;
    --dual)
      DUAL_MODE=true
      shift
      ;;
    --port)
      if [[ $# -lt 2 || ! "$2" =~ ^[0-9]+$ ]]; then
        echo "ERROR: --port requires a numeric port value" >&2
        exit 2
      fi
      SENDER_PORT="$2"
      PORT_EXPLICIT=true
      shift 2
      ;;
    --port=*)
      SENDER_PORT="${1#*=}"
      if [[ ! "${SENDER_PORT}" =~ ^[0-9]+$ ]]; then
        echo "ERROR: --port requires a numeric port value" >&2
        exit 2
      fi
      PORT_EXPLICIT=true
      shift
      ;;
    -h|--help)
      sed -n '2,18p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $1 (use --port <num>, --with-hub, --dual, or --help)" >&2
      exit 2
      ;;
  esac
done

mkdir -p "${PID_DIR}" "${LOG_DIR}"

is_pid_alive() {
  local pid_file="$1"
  if [[ -f "${pid_file}" ]]; then
    local pid
    pid="$(tr -d '[:space:]' <"${pid_file}" 2>/dev/null || true)"
    if [[ -n "${pid}" && "${pid}" =~ ^[0-9]+$ ]] && kill -0 "${pid}" 2>/dev/null; then
      return 0
    fi
    rm -f "${pid_file}"
  fi
  return 1
}

is_port_in_use() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"${port}" -sTCP:LISTEN >/dev/null 2>&1
    return $?
  fi
  python3 -c "import socket, sys; s = socket.socket(); s.settimeout(0.2); sys.exit(0 if s.connect_ex(('127.0.0.1', int(sys.argv[1]))) == 0 else 1)" "${port}" 2>/dev/null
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

# 1. Start Sender static preview on 127.0.0.1:${SENDER_PORT} (auto-fallback to 5190+ if occupied)
SENDER_PID_FILE="${PID_DIR}/sender.pid"
SENDER_PORT_FILE="${PID_DIR}/sender.port"
if is_pid_alive "${SENDER_PID_FILE}"; then
  RUNNING_PORT="$(cat "${SENDER_PORT_FILE}" 2>/dev/null || echo "${SENDER_PORT}")"
  echo "[sender] Already running (PID $(cat "${SENDER_PID_FILE}")) -> http://127.0.0.1:${RUNNING_PORT}"
elif [[ -d "${SENDER_DIR}" && -f "${SENDER_DIR}/package.json" ]]; then
  if is_port_in_use "${SENDER_PORT}"; then
    if [[ "${PORT_EXPLICIT}" == true ]]; then
      echo "[sender] ERROR: Requested port ${SENDER_PORT} is already in use." >&2
      exit 1
    fi
    echo "[sender] Port ${SENDER_PORT} is already in use; falling back to 5190+..."
    SENDER_PORT=5190
    while is_port_in_use "${SENDER_PORT}" && [[ "${SENDER_PORT}" -lt 5210 ]]; do
      SENDER_PORT=$((SENDER_PORT + 1))
    done
    if is_port_in_use "${SENDER_PORT}"; then
      echo "[sender] ERROR: Could not find a free port in 5190..5209." >&2
      exit 1
    fi
  fi

  if [[ ! -d "${SENDER_DIR}/dist" ]]; then
    echo "[sender] Building sender/dist first..."
    npm --prefix "${SENDER_DIR}" run build
  fi
  echo "[sender] Starting Vite preview on http://127.0.0.1:${SENDER_PORT}..."
  nohup npx --prefix "${SENDER_DIR}" vite preview --host 127.0.0.1 --port "${SENDER_PORT}" --strictPort \
    >"${LOG_DIR}/sender.log" 2>&1 &
  SENDER_PID=$!
  echo "${SENDER_PID}" >"${SENDER_PID_FILE}"
  echo "${SENDER_PORT}" >"${SENDER_PORT_FILE}"
  if wait_for_http "http://127.0.0.1:${SENDER_PORT}" 25; then
    echo "[sender] Ready (PID ${SENDER_PID}) -> http://127.0.0.1:${SENDER_PORT}"
  else
    echo "[sender] Started (PID ${SENDER_PID}), check ${LOG_DIR}/sender.log if not responding yet."
  fi
else
  echo "[sender] Skipped: ${SENDER_DIR}/package.json not found yet."
fi

# 2. Check running llama-server PIDs (`llama8080.pid` / `llama_tuned.pid`) & GGUF models
echo ""
if is_pid_alive "${PID_DIR}/llama8080.pid"; then
  echo "[llm] llama-server already running on :8080 (PID $(cat "${PID_DIR}/llama8080.pid"), tracked via state/pids/llama8080.pid)"
elif is_pid_alive "${PID_DIR}/llama_tuned.pid"; then
  echo "[llm] llama-server already running on :8080 (PID $(cat "${PID_DIR}/llama_tuned.pid"), tracked via state/pids/llama_tuned.pid)"
elif is_port_in_use 8080; then
  echo "[llm] Port 8080 is already listening (external llama-server or service active)."
fi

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
    if [[ -z "${TUNED_GGUF}" && ( "${lower_g}" == *r2*q8_0* || "${lower_g}" == *tuned* || "${lower_g}" == *pigeon* || "${lower_g}" == *r2* || "${lower_g}" == *r1* ) ]]; then
      TUNED_GGUF="${g}"
    elif [[ -z "${BASE_GGUF}" && "${lower_g}" == *base* ]]; then
      BASE_GGUF="${g}"
    fi
  done
  [[ -z "${TUNED_GGUF}" ]] && TUNED_GGUF="${GGUFS[0]}"
else
  echo "[llm] No *.gguf files found in ${MODELS_DIR} yet."
  TUNED_GGUF="${MODELS_DIR}/r2-qwen35-2b-Q8_0.gguf"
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
    if ! is_pid_alive "${PID_DIR}/llama8080.pid" && ! is_pid_alive "${PID_DIR}/llama_tuned.pid" && ! is_port_in_use 8080; then
      nohup llama-server -m "${TUNED_GGUF}" --host 127.0.0.1 --port 8080 "${LLAMA_COMMON_ARGS[@]}" \
        >"${LOG_DIR}/llama8080.log" 2>&1 &
      echo $! >"${PID_DIR}/llama8080.pid"
      echo "[llm] Launched tuned llama-server :8080 (PID $(cat "${PID_DIR}/llama8080.pid"))"
    fi
    if ! is_pid_alive "${PID_DIR}/llama8081.pid" && ! is_pid_alive "${PID_DIR}/llama_base.pid" && ! is_port_in_use 8081; then
      nohup llama-server -m "${BASE_GGUF}" --host 127.0.0.1 --port 8081 "${LLAMA_COMMON_ARGS[@]}" \
        >"${LOG_DIR}/llama8081.log" 2>&1 &
      echo $! >"${PID_DIR}/llama8081.pid"
      echo "[llm] Launched base  llama-server :8081 (PID $(cat "${PID_DIR}/llama8081.pid"))"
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
  elif is_port_in_use 8000; then
    echo "[hub] Port 8000 is already in use; skipping Hub launch."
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
