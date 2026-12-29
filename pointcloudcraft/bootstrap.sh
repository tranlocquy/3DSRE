#!/bin/bash
# Download only the two pinned development tools, never the proprietary application.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .local
cd .local
if [[ "$(uname -sm)" != "Darwin arm64" ]]; then
  echo "This target uses the Apple Silicon build of 3DSRE." >&2
  exit 1
fi
fetch() {
  if [[ ! -f "$1" ]]; then
    curl --proto '=https' --proto-redir '=https' --retry 2 -fsSL "$2" -o "$1.partial"
    echo "$3  $1.partial" | shasum -a 256 -c -
    mv "$1.partial" "$1"
  fi
  echo "$3  $1" | shasum -a 256 -c -
}
fetch electron.zip https://github.com/electron/electron/releases/download/v45.2.3/electron-v45.2.3-darwin-arm64.zip 4d7c429064087a47b855d9bd06c76ead4819b7f02b385de232d4a5c37ecef55f
fetch prettier.tgz https://registry.npmjs.org/prettier/-/prettier-3.5.3.tgz 14841de7b71a93123d22997db22d088debb13976778d869e3622199108e85b4b
[[ -x runtime/Electron.app/Contents/MacOS/Electron ]] || ditto -x -k electron.zip runtime
mkdir -p prettier
tar xzf prettier.tgz --strip-components 1 -C prettier
