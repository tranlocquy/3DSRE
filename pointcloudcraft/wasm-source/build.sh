#!/bin/bash
# Build each Emscripten configuration separately. The optional fast path is
# used by the launcher after a successful full compilation on this machine.
set -eo pipefail
cd "$(dirname "$0")/.."
bash engine-setup.sh --native
bash wasm-source/sdk.sh
wasm=.local/wasm-source
if [[ "$1" != --missing || ! -s .local/quadriflow/qf.wasm || ! -s .local/quadriflow/qf_mt.wasm ]]; then
  bash quadriflow/build.sh
fi
if [[ "$1" != --missing || ! -s "$wasm/build/MinSizeRel/occt-import-js.wasm" || ! -s "$wasm/build/MinSizeRel/occt-import-js.js" ]]; then
  bash wasm-source/import.sh
fi
if [[ "$1" != --missing || ! -s "$wasm/build-replicad/replicad_single.wasm" || ! -s "$wasm/build-replicad/replicad_single.js" ]]; then
  bash wasm-source/replicad.sh single
fi
if [[ "$1" != --missing || ! -s "$wasm/build-replicad-multi/replicad_multi.wasm" || ! -s "$wasm/build-replicad-multi/replicad_multi.worker.js" || ! -s "$wasm/build-replicad-multi/replicad_multi.js" ]]; then
  bash wasm-source/replicad.sh multi
fi
if [[ "$1" != --missing || ! -s .local/wasm-full/build/opencascade.full.wasm || ! -s .local/wasm-full/build/opencascade.full.js ]]; then
  bash wasm-full/build.sh
fi
