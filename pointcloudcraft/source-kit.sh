#!/bin/bash
# A portable working tree of C++ sources and recipes. No Electron install,
# app assets, original WASM files, native libraries, or local user projects.
set -euo pipefail
cd "$(dirname "$0")"
export COPYFILE_DISABLE=1
kit=.local/PointCloudCraft-engine-source.tar.gz
paths=(
  .gitignore Makefile *.command *.sh *.md *.py *.cjs
  native wasm quadriflow wasm-source wasm-full
  .local/occt/adm
  .local/quadriflow/{LICENSE.txt,EIGEN-LICENSE-MPL2.txt,PCG32-LICENSE-APACHE2.txt}
  .local/quadriflow/QuadriFlow/{LICENSE.txt,src,3rd/pcg32}
  .local/quadriflow/src
  .local/wasm-source/occt-import-js/{CMakeLists.txt,LICENSE.md,occt-import-js/src,test}
  .local/wasm-source/replicad-occt/.*.patch
  .local/wasm-source/replicad/LICENSE
  .local/wasm-source/replicad/packages/replicad-opencascadejs/{LICENSE,build-config}
  .local/wasm-source/replicad-build/bindings
  .local/wasm-source/rapidjson/{license.txt,include}
  .local/wasm-source/{opencascade-full,opencascade.js}/{src,LICENSE}
  .local/wasm-full/{bindings,ft-source,rapidjson,freetype}
)
for dir in .local/occt .local/wasm-source/occt-import-js/occt .local/wasm-source/replicad-occt .local/wasm-full/occt; do
  paths+=("$dir"/{src,CMakeLists.txt,LICENSE_LGPL_21.txt,OCCT_LGPL_EXCEPTION.txt})
done
for path in "${paths[@]}"; do
  [[ -e "$path" ]] || { echo "Missing source $path" >&2; exit 1; }
done
tar -czf "$kit.partial" --exclude .DS_Store --exclude __pycache__ --exclude '*.wasm' \
  --exclude '*.dylib' --exclude '*.o' --exclude '*.a' --exclude '*.exe' \
  -s ',^,pointcloudcraft/,' "${paths[@]}"
tar -tzf "$kit.partial" > "$kit.list"
grep -qx 'pointcloudcraft/native/kernel.cpp' "$kit.list"
grep -qx 'pointcloudcraft/.local/wasm-source/replicad-build/bindings/BinTools.cpp' "$kit.list"
grep -qx 'pointcloudcraft/.local/wasm-full/bindings/STEPControl_Writer.cpp' "$kit.list"
mv "$kit.partial" "$kit"
shasum -a 256 "$kit" > "$kit.sha256"
ls -lh "$kit"
