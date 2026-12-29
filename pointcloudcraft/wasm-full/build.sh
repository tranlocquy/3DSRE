#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.local/tools/bin:$PATH"
if [[ ! -f .local/emsdk/emsdk_env.sh ]]; then
  echo "Missing Emscripten 3.1.74 in .local/emsdk" >&2
  exit 1
fi
# The SDK setup expects some variables to be unset.
set +u
source .local/emsdk/emsdk_env.sh >/dev/null 2>&1
set -u
export PYTHONDONTWRITEBYTECODE=1
python3 wasm-source/upstream.py full
python3 wasm-full/prepare.py "${1:-all}"
emcmake cmake -G Ninja -S .local/wasm-full -B .local/wasm-full/build \
  -DCMAKE_BUILD_TYPE=MinSizeRel -DCMAKE_CXX_FLAGS_MINSIZEREL="-O1 -DNDEBUG" \
  -DCMAKE_C_FLAGS_MINSIZEREL="-O1 -DNDEBUG"
ninja -C .local/wasm-full/build -j"${JOBS:-4}" -k8
if [[ "${1:-all}" != core ]]; then
  python3 wasm-full/fix-embind.py
fi
