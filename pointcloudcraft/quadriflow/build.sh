#!/bin/sh
set -eu
cd "$(dirname "$0")"
here=$PWD
work=$PWD/../.local/quadriflow
mkdir -p "$work"
cd "$work"

# Keep exact input archives so a second build can run offline.
archive() {
    name=$1 url=$2 digest=$3 dest=$4
    if [ ! -f "$name" ]; then
        curl --fail --silent --show-error --location --retry 3 "$url" -o "$name.part"
        mv "$name.part" "$name"
    fi
    printf '%s  %s\n' "$digest" "$name" | shasum -a 256 -c -
    if [ ! -d "$dest" ]; then
        tmp=$(mktemp -d "$work/.unpack.XXXXXX")
        tar -xzf "$name" --strip-components=1 -C "$tmp"
        mv "$tmp" "$dest"
    fi
}
archive qf.tgz \
    https://codeload.github.com/hjwdzh/QuadriFlow/tar.gz/810b7a0967c35b0dc85b4464e3835e26a756c967 \
    3b222d1b4f94889f64c4e970ce6b10e4147c69f2d36a1f0d4c94989bea5b58b0 QuadriFlow
archive eigen.tgz \
    https://codeload.github.com/eigenteam/eigen-git-mirror/tar.gz/refs/tags/3.3.7 \
    a8d87c8df67b0404e97bcef37faf3b140ba467bc060e2b883192165b319cea8d eigen-git-mirror-3.3.7
if [ -z "${WASI_SDK_PATH:-}" ]; then
    if [ "$(uname -sm)" != "Darwin arm64" ]; then
        echo 'Set WASI_SDK_PATH to the absolute path of WASI SDK 24 for this host.' >&2
        exit 1
    fi
    archive wasi.tgz \
        https://github.com/WebAssembly/wasi-sdk/releases/download/wasi-sdk-24/wasi-sdk-24.0-arm64-macos.tar.gz \
        aeae999396d5f5caa5ce419f52e83c35869d5fd21d40af80acba2c80f51b0b3a wasi-sdk-24.0-arm64-macos
fi

cp QuadriFlow/LICENSE.txt LICENSE.txt
cp eigen-git-mirror-3.3.7/COPYING.MPL2 EIGEN-LICENSE-MPL2.txt
cp "$here/PCG32-LICENSE-APACHE2.txt" .
cd "$here"
python3 prepare.py
make -j"${JOBS:-4}" all
