#!/usr/bin/env bash
# Cleanly stops all PIGEON demo services tracked in state/pids/ with zero zombie processes.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_DIR="${REPO_ROOT}/state/pids"

if [[ ! -d "${PID_DIR}" ]]; then
  echo "[stop_demo] No state/pids directory found; nothing to stop."
  exit 0
fi

stop_tree() {
  local name="$1"
  local pid="$2"

  if ! kill -0 "${pid}" 2>/dev/null; then
    echo "[stop_demo] ${name} (PID ${pid}) already stopped."
    return 0
  fi

  # Terminate direct children first (e.g., npx -> vite child) so no orphans linger
  if command -v pkill >/dev/null 2>&1; then
    pkill -TERM -P "${pid}" 2>/dev/null || true
  fi
  kill -TERM "${pid}" 2>/dev/null || true

  for _ in $(seq 1 15); do
    if ! kill -0 "${pid}" 2>/dev/null; then
      echo "[stop_demo] Stopped ${name} (PID ${pid})."
      return 0
    fi
    sleep 0.2
  done

  # Hard kill fallback if still alive after 3s
  if command -v pkill >/dev/null 2>&1; then
    pkill -KILL -P "${pid}" 2>/dev/null || true
  fi
  kill -KILL "${pid}" 2>/dev/null || true
  sleep 0.1
  echo "[stop_demo] Force-killed ${name} (PID ${pid})."
}

FOUND=false
shopt -s nullglob
for pid_file in "${PID_DIR}"/*.pid; do
  FOUND=true
  name="$(basename "${pid_file}" .pid)"
  pid="$(tr -d '[:space:]' <"${pid_file}" 2>/dev/null || true)"
  if [[ -n "${pid}" && "${pid}" =~ ^[0-9]+$ ]]; then
    stop_tree "${name}" "${pid}"
  fi
  rm -f "${pid_file}"
  if [[ "${name}" == "sender" ]]; then
    rm -f "${PID_DIR}/sender.port"
  fi
done
shopt -u nullglob

if [[ "${FOUND}" == false ]]; then
  echo "[stop_demo] No running PID files found in ${PID_DIR}."
else
  echo "[stop_demo] All tracked PIGEON demo processes stopped cleanly."
fi
