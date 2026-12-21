#!/usr/bin/env bash
set -euo pipefail
work="${RUNNER_TEMP:?}/inference"
mkdir -p "$work"
cd "$work"
fetch() {
  curl --fail --silent --show-error --location --max-time 400 --retry 2 "$1" -o "$2"
  echo "$3  $2" | sha256sum -c -
}
fetch https://github.com/ggml-org/llama.cpp/releases/download/b8260/llama-b8260-bin-ubuntu-x64.tar.gz llama.tar.gz 88fc6bf4766ce854d21d5d92e81e31d5bc300e4954051204ceacc0de62350bc0
tar -xzf llama.tar.gz --strip-components=1
fetch https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf qwen.gguf 3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597
LD_LIBRARY_PATH="$work" ./llama-server -m qwen.gguf --host 127.0.0.1 --port 8093 -c 16384 -np 1 --alias writer -t 4 --chat-template chatml --reasoning-format none > server.log 2>&1 &
pid=$!
for i in {1..60}; do
  curl -fs http://127.0.0.1:8093/health && exit 0
  kill -0 "$pid" 2>/dev/null || break
  sleep 2
done
tail -20 server.log
exit 1
