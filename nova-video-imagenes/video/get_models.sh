#!/usr/bin/env bash
# Descarga la voz Kokoro (ONNX, licencia Apache 2.0) si todavía no está. ~120 MB, una sola vez.
set -euo pipefail
DIR="${NOVA_MODELOS:-$(dirname "$0")/modelos}"
BASE="https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
mkdir -p "$DIR"
[ -s "$DIR/kokoro-v1.0.int8.onnx" ] || curl -fsSL -o "$DIR/kokoro-v1.0.int8.onnx" "$BASE/kokoro-v1.0.int8.onnx"
[ -s "$DIR/voices-v1.0.bin" ] || curl -fsSL -o "$DIR/voices-v1.0.bin" "$BASE/voices-v1.0.bin"
ls -la "$DIR"
