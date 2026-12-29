#!/bin/bash
set -eu
cd "$(dirname "$0")"
if ! command -v node >/dev/null && [[ -x /Applications/ChatGPT.app/Contents/Resources/node ]]; then
    export PATH="/Applications/ChatGPT.app/Contents/Resources:$PATH"
fi
if [[ ! -e .local/src/web/renderer/order.json ]]; then
    make recover
fi
make source-run
