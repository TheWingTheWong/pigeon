#!/usr/bin/env bash
# One-command stage & local demo launcher for PIGEON (8 GB M2 Air safe).
#
# Usage:
#   ./deploy/start_demo.sh [--model <path>] [--base-model <path>] [--port 5173] [--with-hub] [--dual] [--no-download] [--dry-run]
#
# Behavior:
#   - Resolves tuned GGUF via explicit ordered priority (NEVER alphabetical glob!):
#       1. --model <path>
#       2. models/LOCKED_STAGE_WINNER.gguf (symlink/pointer)
#       3. r5*q4_k_m*/r5* -> r4*q8_0* (non-0.8b -> any) -> r4* -> r2*q8_0* -> r2* -> r1*q8_0* -> r1*
#     If no tuned GGUF exists locally (and neither --dry-run nor --no-download is passed),
#     automatically invokes `deploy/download_models.sh` to fetch & SHA-256-verify the locked
#     stage winner from GitHub Release `models-v1.0` (and `--base` in `--dual` mode).
#     Prints resolved GGUF filename, size, and SHA-256 prefix for stage verification.
#   - Starts `sender/` static preview on http://127.0.0.1:<port> (default 5173; auto-falls
#     back to 5190+ if 5173 is already in use by another process). PID in state/pids/sender.pid.
#   - Checks `state/pids/llama8080.pid` (and `llama_tuned.pid`) so an already-running
#     llama-server is cleanly detected; prints the exact memory-safe single-server
#     `llama-server` command for an 8 GB M2 Air (NEVER launches 2 servers unless `--dual`).
#   - With `--with-hub`, starts single-worker FastAPI Hub on http://127.0.0.1:8000.
#   - With `--dry-run`, prints resolved model + SHA-256 + commands without launching processes.
#   - Stop everything cleanly with `./deploy/stop_demo.sh`.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_DIR="${REPO_ROOT}/state/pids"
LOG_DIR="${REPO_ROOT}/state/logs"
MODELS_DIR="${REPO_ROOT}/models"
SENDER_DIR="${REPO_ROOT}/sender"

WITH_HUB=false
DUAL_MODE=false
DRY_RUN=false
NO_DOWNLOAD=false
SENDER_PORT="${SENDER_PORT:-5173}"
PORT_EXPLICIT=false
MODEL_OVERRIDE=""
BASE_MODEL_OVERRIDE=""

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
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --no-download)
      NO_DOWNLOAD=true
      shift
      ;;
    --model)
      if [[ $# -lt 2 || -z "$2" ]]; then
        echo "ERROR: --model requires a GGUF file path" >&2
        exit 2
      fi
      MODEL_OVERRIDE="$2"
      shift 2
      ;;
    --model=*)
      MODEL_OVERRIDE="${1#*=}"
      if [[ -z "${MODEL_OVERRIDE}" ]]; then
        echo "ERROR: --model requires a GGUF file path" >&2
        exit 2
      fi
      shift
      ;;
    --base-model)
      if [[ $# -lt 2 || -z "$2" ]]; then
        echo "ERROR: --base-model requires a GGUF file path" >&2
        exit 2
      fi
      BASE_MODEL_OVERRIDE="$2"
      shift 2
      ;;
    --base-model=*)
      BASE_MODEL_OVERRIDE="${1#*=}"
      if [[ -z "${BASE_MODEL_OVERRIDE}" ]]; then
        echo "ERROR: --base-model requires a GGUF file path" >&2
        exit 2
      fi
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
      sed -n '2,21p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $1 (use --model, --base-model, --port, --with-hub, --dual, --dry-run, or --help)" >&2
      exit 2
      ;;
  esac
done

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

resolve_sha256_prefix() {
  local file_path="$1"
  if [[ ! -f "${file_path}" ]]; then
    echo "missing"
    return 0
  fi
  local real_path="${file_path}"
  if [[ -L "${file_path}" ]]; then
    local link_target
    link_target="$(readlink "${file_path}")"
    if [[ "${link_target}" = /* ]]; then
      real_path="${link_target}"
    else
      real_path="$(dirname "${file_path}")/${link_target}"
    fi
  fi
  local sidecar=""
  if [[ -f "${file_path}.sha256" ]]; then
    sidecar="${file_path}.sha256"
  elif [[ -f "${real_path}.sha256" ]]; then
    sidecar="${real_path}.sha256"
  fi
  if [[ -n "${sidecar}" ]]; then
    local hex
    hex="$(awk '{print $1}' "${sidecar}" | head -n 1 | tr -d '[:space:]')"
    if [[ -n "${hex}" ]]; then
      echo "${hex:0:16} (sidecar .sha256)"
      return 0
    fi
  fi
  if command -v shasum >/dev/null 2>&1; then
    local hex
    hex="$(shasum -a 256 "${real_path}" | awk '{print $1}')"
    echo "${hex:0:16} (computed)"
  else
    echo "unavailable"
  fi
}

file_size_human() {
  local file_path="$1"
  if [[ -f "${file_path}" ]]; then
    ls -lhL "${file_path}" | awk '{print $5}'
  else
    echo "missing"
  fi
}

# Match first non-base GGUF whose lowercase basename matches $1 (and does NOT match optional $2)
pick_tuned_match() {
  local include_pat="$1"
  local exclude_pat="${2:-}"
  local f base
  for f in "${GGUFS[@]}"; do
    base="$(basename "${f}" | tr '[:upper:]' '[:lower:]')"
    [[ "${base}" == *base* ]] && continue
    [[ "${base}" == "locked_stage_winner.gguf" ]] && continue
    if [[ "${base}" == ${include_pat} ]]; then
      if [[ -n "${exclude_pat}" && "${base}" == ${exclude_pat} ]]; then
        continue
      fi
      echo "${f}"
      return 0
    fi
  done
  return 1
}

pick_base_match() {
  local include_pat="$1"
  local f base
  for f in "${GGUFS[@]}"; do
    base="$(basename "${f}" | tr '[:upper:]' '[:lower:]')"
    [[ "${base}" != *base* ]] && continue
    if [[ "${base}" == ${include_pat} ]]; then
      echo "${f}"
      return 0
    fi
  done
  return 1
}

echo "=== PIGEON Stage Demo Launcher ==="

# 1. Resolve GGUF models using explicit ordered priority (NEVER alphabetical glob!)
scan_ggufs() {
  GGUFS=()
  if [[ -d "${MODELS_DIR}" ]]; then
    while IFS= read -r -d '' f; do
      GGUFS+=("$f")
    done < <(find "${MODELS_DIR}" -maxdepth 2 \( -type f -o -type l \) -name '*.gguf' -print0 | sort -z)
  fi
}

scan_ggufs

# Auto-download locked stage winner on fresh clone when no tuned GGUF is present locally
LOCKED_POINTER="${MODELS_DIR}/LOCKED_STAGE_WINNER.gguf"
if [[ -z "${MODEL_OVERRIDE}" && ! -f "${LOCKED_POINTER}" && "${DRY_RUN}" == false && "${NO_DOWNLOAD}" == false ]]; then
  HAS_LOCAL_TUNED=false
  if [[ ${#GGUFS[@]} -gt 0 ]] && pick_tuned_match '*' >/dev/null 2>&1; then
    HAS_LOCAL_TUNED=true
  fi
  if [[ "${HAS_LOCAL_TUNED}" == false && -x "${REPO_ROOT}/deploy/download_models.sh" ]]; then
    echo "[llm] No local tuned GGUF found in models/ — fetching locked winner via deploy/download_models.sh..."
    "${REPO_ROOT}/deploy/download_models.sh"
    scan_ggufs
  fi
fi

# In --dual mode, also auto-download base model if missing locally
if [[ "${DUAL_MODE}" == true && -z "${BASE_MODEL_OVERRIDE}" && "${DRY_RUN}" == false && "${NO_DOWNLOAD}" == false ]]; then
  HAS_LOCAL_BASE=false
  if [[ ${#GGUFS[@]} -gt 0 ]] && pick_base_match '*' >/dev/null 2>&1; then
    HAS_LOCAL_BASE=true
  fi
  if [[ "${HAS_LOCAL_BASE}" == false && -x "${REPO_ROOT}/deploy/download_models.sh" ]]; then
    echo "[llm] No local base GGUF found for --dual — fetching via deploy/download_models.sh --base..."
    "${REPO_ROOT}/deploy/download_models.sh" --base
    scan_ggufs
  fi
fi

TUNED_GGUF=""
TUNED_REASON=""

if [[ -n "${MODEL_OVERRIDE}" ]]; then
  if [[ "${MODEL_OVERRIDE}" = /* ]]; then
    TUNED_GGUF="${MODEL_OVERRIDE}"
  else
    TUNED_GGUF="${REPO_ROOT}/${MODEL_OVERRIDE}"
  fi
  if [[ ! -f "${TUNED_GGUF}" ]]; then
    echo "ERROR: --model file not found: ${TUNED_GGUF}" >&2
    exit 1
  fi
  TUNED_REASON="explicit --model"
elif [[ -f "${LOCKED_POINTER}" ]]; then
  TUNED_GGUF="${LOCKED_POINTER}"
  TUNED_REASON="models/LOCKED_STAGE_WINNER.gguf pointer"
elif [[ ${#GGUFS[@]} -gt 0 ]]; then
  # Strict ordered preference: r5 -> r4 Q8_0 -> r4 -> r2 Q8_0 -> r2 -> r1 Q8_0 -> r1 (prefer main over 0.8b)
  if m="$(pick_tuned_match 'r5*q6_k*' '*0.8b*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r5 Q6_K)"
  elif m="$(pick_tuned_match 'r5*q4_k_m*' '*0.8b*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r5 Q4_K_M)"
  elif m="$(pick_tuned_match 'r5*q8_0*' '*0.8b*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r5 Q8_0)"
  elif m="$(pick_tuned_match 'r5*' '*0.8b*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r5)"
  elif m="$(pick_tuned_match 'r4*q8_0*' '*0.8b*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r4 Q8_0)"
  elif m="$(pick_tuned_match 'r4*q8_0*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r4 Q8_0 0.8b)"
  elif m="$(pick_tuned_match 'r4*' '*0.8b*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r4)"
  elif m="$(pick_tuned_match 'r4*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r4 0.8b)"
  elif m="$(pick_tuned_match 'r2*q8_0*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r2 Q8_0)"
  elif m="$(pick_tuned_match 'r2*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r2)"
  elif m="$(pick_tuned_match 'r1*q8_0*' '*0.8b*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r1 Q8_0)"
  elif m="$(pick_tuned_match 'r1*q8_0*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r1 Q8_0 0.8b)"
  elif m="$(pick_tuned_match 'r1*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (r1)"
  elif m="$(pick_tuned_match '*q8_0*')"; then
    TUNED_GGUF="${m}"; TUNED_REASON="auto-priority (Q8_0 fallback)"
  else
    TUNED_GGUF="${GGUFS[0]}"; TUNED_REASON="auto-priority (first available)"
  fi
else
  TUNED_GGUF="${MODELS_DIR}/r5b-qwen35-4b-Q4_K_M.gguf"
  TUNED_REASON="default (run ./deploy/download_models.sh to fetch)"
fi

BASE_GGUF=""
if [[ -n "${BASE_MODEL_OVERRIDE}" ]]; then
  if [[ "${BASE_MODEL_OVERRIDE}" = /* ]]; then
    BASE_GGUF="${BASE_MODEL_OVERRIDE}"
  else
    BASE_GGUF="${REPO_ROOT}/${BASE_MODEL_OVERRIDE}"
  fi
  if [[ ! -f "${BASE_GGUF}" ]]; then
    echo "ERROR: --base-model file not found: ${BASE_GGUF}" >&2
    exit 1
  fi
elif [[ ${#GGUFS[@]} -gt 0 ]]; then
  tuned_lower="$(basename "${TUNED_GGUF}" | tr '[:upper:]' '[:lower:]')"
  if [[ "${tuned_lower}" == *4b* ]] && m="$(pick_base_match '*4b*')"; then
    BASE_GGUF="${m}"
  elif m="$(pick_base_match '*2b*')"; then
    BASE_GGUF="${m}"
  elif m="$(pick_base_match '*')"; then
    BASE_GGUF="${m}"
  fi
fi
[[ -z "${BASE_GGUF}" ]] && BASE_GGUF="${MODELS_DIR}/qwen3.5-2b-base-Q4_K_M.gguf"

TUNED_REAL="${TUNED_GGUF}"
if [[ -L "${TUNED_GGUF}" ]]; then
  LINK_TARGET="$(readlink "${TUNED_GGUF}")"
  TUNED_REAL="${TUNED_GGUF} -> ${LINK_TARGET}"
fi
TUNED_SHA="$(resolve_sha256_prefix "${TUNED_GGUF}")"
TUNED_SIZE="$(file_size_human "${TUNED_GGUF}")"
BASE_SHA="$(resolve_sha256_prefix "${BASE_GGUF}")"
BASE_SIZE="$(file_size_human "${BASE_GGUF}")"

echo "[llm] Resolved TUNED model : $(basename "${TUNED_GGUF}") (${TUNED_SIZE}) · sha256=${TUNED_SHA}"
echo "      Path                 : ${TUNED_REAL} [${TUNED_REASON}]"
echo "[llm] Resolved BASE  model : $(basename "${BASE_GGUF}") (${BASE_SIZE}) · sha256=${BASE_SHA}"
echo "      Path                 : ${BASE_GGUF}"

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

if [[ "${DRY_RUN}" == true ]]; then
  echo ""
  echo "[dry-run] Complete. No services were started."
  exit 0
fi

mkdir -p "${PID_DIR}" "${LOG_DIR}"

# 2. Start Sender static preview on 127.0.0.1:${SENDER_PORT} (auto-fallback to 5190+ if occupied)
echo ""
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

# 3. Check running llama-server PIDs (`llama8080.pid` / `llama_tuned.pid`) & optional --dual
if is_pid_alive "${PID_DIR}/llama8080.pid"; then
  echo "[llm] llama-server already running on :8080 (PID $(cat "${PID_DIR}/llama8080.pid"), tracked via state/pids/llama8080.pid)"
elif is_pid_alive "${PID_DIR}/llama_tuned.pid"; then
  echo "[llm] llama-server already running on :8080 (PID $(cat "${PID_DIR}/llama_tuned.pid"), tracked via state/pids/llama_tuned.pid)"
elif is_port_in_use 8080; then
  echo "[llm] Port 8080 is already listening (external llama-server or service active)."
fi

if [[ "${DUAL_MODE}" == true ]]; then
  echo ""
  echo "[llm] --dual enabled (close Chrome/IDE on 8 GB M2 Air before running two models ~3.4 GB RSS):"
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

# 4. Optional single-worker FastAPI Hub on 127.0.0.1:8000 (--with-hub)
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
