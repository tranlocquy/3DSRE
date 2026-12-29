#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
lib="$PWD/.local/occt-build/mac64/clang/lib"
out="$PWD/.local/native"
if [ "${1:-}" = "--bundled-libs" ]; then
  lib="$PWD/.local/kern"
  out="$PWD/.local/native-dev"
fi
mkdir -p "$out"
incs="$PWD/.local/occt-build/include/opencascade"
libs=()
for k in TKOffset TKFillet TKBool TKMesh TKBO TKPrim TKShHealing TKTopAlgo TKGeomAlgo TKBRep TKGeomBase TKG3d TKG2d TKMath TKernel; do
  libs+=("-l$k")
  cp -p "$lib/lib$k.7.8.dylib" "$out/lib$k.7.8.dylib"
done
for name in kernel fixtures; do
  if [[ $name = fixtures && ! -e native/fixtures.cpp ]]; then continue; fi
  exe="$name"
  if [[ "$name" = kernel ]]; then exe=3dsre-kern; fi
  clang++ -std=c++17 -O2 -DNDEBUG -isystem "$incs" "native/$name.cpp" -L"$lib" "${libs[@]}" -Wl,-rpath,@loader_path -o "$out/$exe"
done
"$out/3dsre-kern" ping
