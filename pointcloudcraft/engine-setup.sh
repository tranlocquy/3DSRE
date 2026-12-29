#!/bin/bash
# Apple Silicon toolchain for the native engine and WebAssembly text builds.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"
[[ "$(uname -sm)" = "Darwin arm64" ]] || { echo 'Expected macOS arm64.' >&2; exit 1; }
mkdir -p .local/downloads
if [[ ! -x .local/tools/bin/cmake || ! -x .local/tools/bin/ninja ]]; then
  if command -v uv >/dev/null; then
    [[ -d .local/tools ]] || uv venv --python 3.12 .local/tools
    uv pip install --python .local/tools/bin/python cmake==3.31.10 ninja==1.13.2
  else
    python3 -m venv .local/tools
    .local/tools/bin/python -m pip install cmake==3.31.10 ninja==1.13.2
  fi
fi
[[ "${1:-}" != "--native" ]] || exit 0
if [[ ! -x .local/wabt/bin/wasm2wat ]]; then
  arch=.local/downloads/wabt.tgz
  if [[ ! -e "$arch" ]]; then
    curl --proto '=https' --proto-redir '=https' --retry 2 -fsSL \
      https://github.com/WebAssembly/wabt/releases/download/1.0.42/wabt-1.0.42-macos-arm64.tar.gz -o "$arch.partial"
    mv "$arch.partial" "$arch"
  fi
  echo "3f654779b436c628db3ca4323c51538815f5fbc887a6d5f3bb1c18d36281e240  $arch" | shasum -a 256 -c -
  mkdir -p .local/wabt
  tar xzf "$arch" --strip-components 1 -C .local/wabt
fi
if [[ ! -f /opt/homebrew/opt/openssl@3/lib/libcrypto.3.dylib ]]; then
  lib=/Applications/Inkscape.app/Contents/Resources/lib
  if [[ ! -f "$lib/libcrypto.3.dylib" ]]; then
    echo 'WABT requires OpenSSL 3. Install openssl@3 with Homebrew.' >&2
    exit 1
  fi
  export DYLD_LIBRARY_PATH="$lib"
fi
.local/wabt/bin/wasm2wat --version
