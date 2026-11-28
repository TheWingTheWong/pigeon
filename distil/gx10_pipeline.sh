#!/usr/bin/env bash
# Turnkey GX10 merge -> GGUF -> quantize pipeline for PIGEON (pinned llama.cpp b12774).
# Usage:
#   ./distil/gx10_pipeline.sh --slm-id <distil-slm-id> --name r1a-qwen35-2b --quant Q4_K_M
#   ./distil/gx10_pipeline.sh --adapter-dir ./models/r1a --name r1a-qwen35-2b --quant Q4_K_M
set -euo pipefail

LLAMA_TAG="${LLAMA_TAG:-b12774}"
LLAMA_DIR="${LLAMA_DIR:-$HOME/llama.cpp-b12774}"
MERGE_PY="${MERGE_PY:-$HOME/distil-hackathon/examples/tools/merge.py}"
VENV_PY="${VENV_PY:-$HOME/pigeon-gx10-venv/bin/python}"
OUT_ROOT="${OUT_ROOT:-$HOME/pigeon-artifacts}"
SLM_ID=""
ADAPTER_DIR=""
RUN_NAME=""
QUANT="Q4_K_M"
KEEP_TMP=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --slm-id) SLM_ID="$2"; shift 2 ;;
    --adapter-dir) ADAPTER_DIR="$2"; shift 2 ;;
    --name) RUN_NAME="$2"; shift 2 ;;
    --quant) QUANT="$2"; shift 2 ;;
    --keep-tmp) KEEP_TMP=1; shift 1 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$RUN_NAME" ]]; then
  echo "ERROR: --name is required (e.g. --name r1a-qwen35-2b)" >&2
  exit 2
fi
if [[ -z "$SLM_ID" && -z "$ADAPTER_DIR" ]]; then
  echo "ERROR: provide either --slm-id <id> or --adapter-dir <path>" >&2
  exit 2
fi

WORKDIR="${OUT_ROOT}/${RUN_NAME}"
mkdir -p "$WORKDIR"

if [[ ! -d "$LLAMA_DIR" ]]; then
  echo "[1/5] Cloning llama.cpp@${LLAMA_TAG} into ${LLAMA_DIR}..."
  git clone --depth 1 --branch "$LLAMA_TAG" https://github.com/ggml-org/llama.cpp "$LLAMA_DIR"
fi

QUANT_BIN="$(command -v llama-quantize || echo "${LLAMA_DIR}/build/bin/llama-quantize")"
if [[ ! -x "$QUANT_BIN" ]]; then
  echo "ERROR: llama-quantize not found at ${QUANT_BIN}. Build llama.cpp ${LLAMA_TAG} first." >&2
  exit 1
fi

if [[ -n "$SLM_ID" ]]; then
  ADAPTER_DIR="${WORKDIR}/adapter"
  mkdir -p "$ADAPTER_DIR"
  echo "[2/5] Downloading Distil SLM ${SLM_ID}..."
  distil slm download --destination "$ADAPTER_DIR" "$SLM_ID"
  if [[ -f "${ADAPTER_DIR}/model.tar" ]]; then
    tar -xf "${ADAPTER_DIR}/model.tar" -C "$ADAPTER_DIR"
  fi
fi

MERGED_DIR="${WORKDIR}/merged"
F16_GGUF="${WORKDIR}/${RUN_NAME}-f16.gguf"
FINAL_GGUF="${WORKDIR}/${RUN_NAME}-${QUANT}.gguf"

echo "[3/5] Merging LoRA adapter (${ADAPTER_DIR} -> ${MERGED_DIR})..."
"$VENV_PY" "$MERGE_PY" "$ADAPTER_DIR" "$MERGED_DIR"

echo "[4/5] Converting merged HF weights to F16 GGUF (${F16_GGUF})..."
"$VENV_PY" "${LLAMA_DIR}/convert_hf_to_gguf.py" "$MERGED_DIR" --outfile "$F16_GGUF" --outtype f16

echo "[5/5] Quantizing to ${QUANT} (${FINAL_GGUF})..."
"$QUANT_BIN" "$F16_GGUF" "$FINAL_GGUF" "$QUANT"

if [[ "$KEEP_TMP" -eq 0 ]]; then
  rm -rf "$MERGED_DIR" "$F16_GGUF"
fi

SHA="$(sha256sum "$FINAL_GGUF" | awk '{print $1}')"
SIZE_H="$(du -h "$FINAL_GGUF" | awk '{print $1}')"
echo "${SHA}  $(basename "$FINAL_GGUF")" > "${FINAL_GGUF}.sha256"

echo "============================================================"
echo "SUCCESS: ${FINAL_GGUF}"
echo "Size:    ${SIZE_H}"
echo "SHA-256: ${SHA}"
echo "Serve:   llama-server -m ${FINAL_GGUF} --jinja --port 8080 --chat-template-kwargs '{\"enable_thinking\": false}'"
echo "============================================================"
