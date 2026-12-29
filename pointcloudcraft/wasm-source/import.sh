#!/usr/bin/env bash
set -eo pipefail
source "$(dirname "$0")/env.sh"
python3 "$scripts/upstream.py" import
python3 "$scripts/prepare_import.py"
emcmake cmake -G Ninja -S ci -B build -DCMAKE_BUILD_TYPE=MinSizeRel \
    -DCMAKE_CXX_FLAGS_MINSIZEREL='-O1 -DNDEBUG -w' -DCMAKE_C_FLAGS_MINSIZEREL='-O1 -DNDEBUG -w'
ninja -C build -j"${JOBS:-7}"

# Run the original Mocha-style tests with Node's own compatible test API.
cd occt-import-js
{
    echo 'const { describe, it, before } = require("node:test")'
    sed "s|require ('../build/wasm/Release/occt-import-js.js')|require (process.env.IMPORT_MODULE)|" test/test.js
} > ../test-import.cjs
IMPORT_MODULE="$PWD/../build/MinSizeRel/occt-import-js.js" node --test ../test-import.cjs
if [[ "${COMPARE_VENDOR:-0}" == 1 ]]; then
    IMPORT_MODULE="$local_root/src/web/vendor/cdn.jsdelivr.net/npm/occt-import-js@0.0.23/dist/occt-import-js.js" \
        node --test ../test-import.cjs
fi
