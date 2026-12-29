#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.local/tools/bin:$PATH"
mkdir -p .local/downloads
src=.local/occt
if [[ ! -e $src/CMakeLists.txt ]]; then
  archive=.local/downloads/occt-781.tar.gz
  curl -fLsS --retry 2 https://codeload.github.com/Open-Cascade-SAS/OCCT/tar.gz/refs/tags/V7_8_1 -o "$archive"
  echo "7321af48c34dc253bf8aae3f0430e8cb10976961d534d8509e72516978aa82f5  $archive" | shasum -a 256 -c -
  mkdir -p "$src"
  tar xzf "$archive" --strip-components 1 -C "$src"
fi
cmake -S "$src" -B .local/occt-build -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG" \
  -DCMAKE_INSTALL_PREFIX="$PWD/.local/occt-install" -DBUILD_LIBRARY_TYPE=Shared \
  -DBUILD_MODULE_Visualization=OFF -DBUILD_MODULE_ApplicationFramework=OFF \
  -DBUILD_MODULE_DataExchange=OFF -DBUILD_MODULE_Draw=OFF \
  -DUSE_TK=OFF -DUSE_FREETYPE=OFF -DUSE_TBB=OFF -DUSE_OpenGL=OFF \
  -DCMAKE_PROJECT_INCLUDE="$PWD/native/pch.cmake"
cmake --build .local/occt-build --parallel "${JOBS:-8}" --target TKOffset TKMesh
