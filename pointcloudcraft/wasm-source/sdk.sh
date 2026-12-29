#!/bin/bash
# Install a local, pinned Emscripten SDK. Keep the host PATH and user profile intact.
set -euo pipefail
cd "$(dirname "$0")/.."
pin=8a318c8b9a41a21936328f0fdff3498d46b7b518
sdk=.local/emsdk
if [[ ! -d "$sdk" ]]; then
  mkdir -p .local
  git init --quiet "$sdk"
  git -C "$sdk" remote add origin https://github.com/emscripten-core/emsdk.git
fi
if [[ ! -f "$sdk/emsdk" ]]; then
  git -C "$sdk" fetch --depth 1 origin "$pin"
  git -C "$sdk" checkout -q --detach "$pin"
fi
cd "$sdk"
if [[ ! -f .emscripten || ! -x upstream/emscripten/em++ ]]; then
  ./emsdk install 3.1.74
  ./emsdk activate 3.1.74
fi
grep -q '^"3\.1\.74"$' upstream/emscripten/emscripten-version.txt || {
  echo "The local SDK differs from the tested version 3.1.74" >&2
  exit 1
}
