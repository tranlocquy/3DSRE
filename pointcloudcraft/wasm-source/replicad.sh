#!/usr/bin/env bash
set -eo pipefail
source "$(dirname "$0")/env.sh"
case "${1:-single}" in
    single) out=build-replicad; multi=OFF ;;
    multi)  out=build-replicad-multi; multi=ON ;;
    *) echo "Usage: $0 [single|multi]" >&2; exit 2 ;;
esac
python3 "$scripts/upstream.py" replicad
python3 "$scripts/prepare_replicad.py"
emcmake cmake -G Ninja -S replicad-build -B "$out" -DMULTI="$multi" -DCMAKE_BUILD_TYPE=MinSizeRel \
    -DCMAKE_CXX_FLAGS_MINSIZEREL='-O1 -DNDEBUG' -DCMAKE_C_FLAGS_MINSIZEREL='-O1 -DNDEBUG'
ninja -C "$out" -j"${JOBS:-8}"
if [[ "$multi" == ON ]]; then
    python3 "$scripts/worker.py" "$out"
fi
node --no-warnings "$scripts/test_replicad.mjs" "${1:-single}"
