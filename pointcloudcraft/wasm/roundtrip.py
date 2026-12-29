"""Recover WebAssembly text once, then assemble from local source only."""
from pathlib import Path
import hashlib
import json
import os
import subprocess as sp

from encoding import restore

LOCAL = Path(__file__).resolve().parents[1]/'.local'
SRC = LOCAL/'src/web/vendor'
OUT = LOCAL/'wasm'
BIN = LOCAL/'wabt/bin'


def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024**2),b''):
            h.update(chunk)
    return h.hexdigest()


def wabt(name,*args):
    env = os.environ.copy()
    lib = Path('/Applications/Inkscape.app/Contents/Resources/lib')
    if not Path('/opt/homebrew/opt/openssl@3/lib/libcrypto.3.dylib').exists() and (lib/'libcrypto.3.dylib').exists():
        env.setdefault('DYLD_LIBRARY_PATH',str(lib))
    sp.run([str(BIN/name),'--enable-threads',*map(str,args)],check=True,env=env)


def assemble(p,original):
    dest = OUT/p.name
    wat = dest.with_suffix('.wat')
    padding = dest.with_suffix('.padding.json')
    qf = p.stem in ('qf','qf_mt')
    if not wat.exists() or (qf and not padding.exists()):
        if digest(p) != original:
            raise ValueError('Recover from an unmodified archive first')
    if not wat.exists():
        part = wat.with_suffix('.wat.partial')
        wabt('wasm2wat',p,'-o',part)
        part.rename(wat)
    temp = dest.with_suffix('.wasm.partial')
    wabt('wat2wasm',wat,'-o',temp)
    if qf:
        temp.write_bytes(restore(temp.read_bytes(), p, padding))
    wabt('wasm-validate',temp)
    temp.rename(dest)
    return {'file':str(p.relative_to(SRC)), 'original':original, 'assembled':digest(dest),
            'wat':digest(wat), 'bytes':dest.stat().st_size}


def main():
    OUT.mkdir(exist_ok=True)
    all_files = json.loads((LOCAL/'archive-digests.json').read_text())
    modules = {LOCAL/'src'/f:h for f,h in all_files.items()
               if f.startswith('web/vendor/') and f.endswith('.wasm')}
    if len({p.name for p in modules})!=6 or len(modules)!=6:
        raise ValueError('Expected six distinct modules')
    inventory = {}
    for p,original in modules.items():
        print('Building', p.name, flush=True)
        inventory[p.name] = d = assemble(p,original)
        print('Byte-identical:',original==d['assembled'],flush=True)
    manifest = OUT/'inventory.json'
    tmp = manifest.with_suffix('.partial')
    tmp.write_text(json.dumps(inventory,indent=2)+'\n')
    tmp.replace(manifest)


if __name__=='__main__':
    main()
