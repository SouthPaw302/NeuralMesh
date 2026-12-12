#!/usr/bin/env bash
set -euo pipefail
ARM="$1"
if [ "$ARM" = qwen-legacy ]; then
  bash research_archive/ldv-rsi/setup-stage07.sh 4B stage04-baseline/runtime-sha256.txt
  exit 0
fi
LOCK=research_archive/rae/stage16_models.json
REPO=$(jq -er --arg a "$ARM" '.[$a].repo' "$LOCK")
REV=$(jq -er --arg a "$ARM" '.[$a].revision' "$LOCK")
FILE=$(jq -er --arg a "$ARM" '.[$a].file' "$LOCK")
HASH=$(jq -er --arg a "$ARM" '.[$a].sha256' "$LOCK")
mkdir -p runtime
curl -fL --retry 3 --max-time 300 https://github.com/ggml-org/llama.cpp/releases/download/b8355/llama-b8355-bin-ubuntu-x64.tar.gz -o runtime/llama.tar.gz
echo "330711580f58a70c4ea08faf07e39afd31a0e414a92b8ba145c3f8039ad2bf7a  runtime/llama.tar.gz" | sha256sum -c -
tar -xzf runtime/llama.tar.gz -C runtime
SERVER=$(find "$PWD/runtime" -type f -name llama-server -print -quit)
test -n "$SERVER"
chmod +x "$SERVER"
curl -fL --retry 3 --max-time 900 "https://huggingface.co/$REPO/resolve/$REV/$FILE" -o "$RUNNER_TEMP/model.gguf"
echo "$HASH  $RUNNER_TEMP/model.gguf" | sha256sum -c -
echo "LLAMA_SERVER=$SERVER" >> "$GITHUB_ENV"
echo "LD_LIBRARY_PATH=$(dirname "$SERVER")" >> "$GITHUB_ENV"
echo "MODEL_PATH=$RUNNER_TEMP/model.gguf" >> "$GITHUB_ENV"
echo "MODEL_SHA=$HASH" >> "$GITHUB_ENV"
