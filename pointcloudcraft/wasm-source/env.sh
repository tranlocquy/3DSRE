# Shared in-project dependencies. Allow a separately configured SDK via PATH.
scripts=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
local_root=$(cd "$scripts/.." && pwd)/.local
if [[ -f "$local_root/emsdk/emsdk_env.sh" ]]; then
    source "$local_root/emsdk/emsdk_env.sh" >/dev/null 2>&1
fi
export PATH="$local_root/tools/bin:$PATH"
for tool in emcmake em++ cmake ninja node python3; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
mkdir -p "$local_root/wasm-source"
cd "$local_root/wasm-source"
