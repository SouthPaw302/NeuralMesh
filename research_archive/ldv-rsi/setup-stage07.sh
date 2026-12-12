#!/usr/bin/env bash
set -euo pipefail
SIZE="$1"
CHECKSUM_FILE="$2"
case "$SIZE" in
  4B) HASH=7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5 ;;
  8B) HASH=d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785 ;;
  *) exit 2 ;;
esac
mkdir -p runtime
curl -fL --retry 3 https://github.com/ggml-org/llama.cpp/releases/download/b6000/llama-b6000-bin-ubuntu-x64.zip -o runtime/llama.zip
sha256sum -c "$CHECKSUM_FILE"
unzip -q runtime/llama.zip -d runtime
SERVER=$(find "$PWD/runtime" -type f -name llama-server -print -quit)
test -n "$SERVER"
chmod +x "$SERVER"
echo "LLAMA_SERVER=$SERVER" >> "$GITHUB_ENV"
echo "LD_LIBRARY_PATH=$(dirname "$SERVER")" >> "$GITHUB_ENV"
FILE="Qwen3-${SIZE}-Q4_K_M.gguf"
curl -fL --retry 3 --max-time 900 "https://huggingface.co/Qwen/Qwen3-${SIZE}-GGUF/resolve/main/$FILE" -o "$RUNNER_TEMP/$FILE"
echo "$HASH  $RUNNER_TEMP/$FILE" | sha256sum -c -
echo "MODEL_PATH=$RUNNER_TEMP/$FILE" >> "$GITHUB_ENV"
echo "MODEL_SHA=$HASH" >> "$GITHUB_ENV"
