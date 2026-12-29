"""Verify staged library provenance and ensure no original CAD helper was loaded."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

base = Path(__file__).resolve().parent/'.local'
variant = sys.argv[1] if len(sys.argv)>1 else 'rebuilt'
if variant not in ('source','rebuilt'):
    sys.exit('Choose source or rebuilt')
folder = base/variant
report = json.loads((folder/'build.json').read_text())
kern = folder/'kern'
wasm = {p.name:p for p in (folder/'app').rglob('*.wasm')}
libs = {p.name:p for p in kern.glob('*.dylib')}
assert len(wasm)==6 and len(libs)==15
all_outputs = {**wasm, **libs, '3dsre-kern':kern/'3dsre-kern'}
if variant=='source':
    for name in report:
        if name.endswith('.js'):
            candidates = list((folder/'app/web/vendor').rglob(name))
            assert len(candidates) == 1, name
            all_outputs[name] = candidates[0]
for name, path in all_outputs.items():
    rec = report[name]
    src = base/rec['source']
    assert hashlib.sha256(src.read_bytes()).hexdigest()==rec['sha256']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==rec['sha256']
    if name in libs:
        built = base/'occt-build/mac64/clang/lib'/name
        assert hashlib.sha256(built.read_bytes()).hexdigest()==rec['sha256']
    if name in wasm:
        if variant=='source':
            assert not rec['source'].startswith('wasm/'), rec
        else:
            assert rec['source'].startswith('wasm/'), rec
        print(f"{name:24} {rec['source']}")

proc = subprocess.run([kern/'3dsre-kern','selftest'], check=True, capture_output=True, text=True,
                      env={**os.environ, 'DYLD_PRINT_LIBRARIES':'1'})
events = [line for line in proc.stderr.splitlines() if 'libTK' in line and '.dylib' in line]
assert len(events)==len(libs),events
for path in libs.values():
    assert any(line.endswith(str(path)) for line in events), path
print(proc.stdout.strip())
print('Verified 6 WebAssembly files, native helper and 15 source-built OCCT libraries.')
