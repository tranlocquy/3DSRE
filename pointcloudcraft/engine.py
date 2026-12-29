"""Stage the C++ replacement helper and rebuilt WASM in a separate Electron app."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

from recover import LOCAL, RES, assemble


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(variant):
    dest = LOCAL/variant
    native = LOCAL/'native'
    wat = LOCAL/'wasm'
    sources = {
        'qf.wasm':LOCAL/'quadriflow',
        'qf_mt.wasm':LOCAL/'quadriflow',
        'occt-import-js.wasm':LOCAL/'wasm-source/build/MinSizeRel',
        'replicad_single.wasm':LOCAL/'wasm-source/build-replicad',
        'replicad_multi.wasm':LOCAL/'wasm-source/build-replicad-multi',
        'opencascade.full.wasm':LOCAL/'wasm-full/build',
    }
    inventory = json.loads((wat/'inventory.json').read_text()) if variant=='rebuilt' else {}
    files = json.loads((LOCAL/'archive-digests.json').read_text())
    expected = {f for f in files if f.startswith('web/vendor/') and f.endswith('.wasm')}
    if len(expected) != 6 or {Path(f).name for f in expected} != set(sources):
        raise ValueError("WebAssembly module inventory differs from the archive")
    with tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
        stage = Path(tmp)/'stage'
        app, kern = stage/'app', stage/'kern'
        kern.mkdir(parents=True)
        assemble(app,omit_wasm=True)
        report = {}
        for rel in sorted(expected):
            name = Path(rel).name
            path = (sources[name] if variant=='source' else wat)/name
            if variant=='rebuilt':
                entry = inventory[name]
                if 'web/vendor/'+entry['file'] != rel or entry['original'] != files[rel]:
                    raise ValueError('Mismatched input metadata for '+name)
                if digest(path)!=entry['assembled'] or digest(path.with_suffix('.wat'))!=entry['wat']:
                    raise ValueError('Run make wasm to assemble changes to '+name)
            shutil.copy2(path,app/rel)
            if variant=='source' and not name.startswith('qf'):
                for ext in (['.js','.worker.js'] if name=='replicad_multi.wasm' else ['.js']):
                    glue = path.with_suffix(ext)
                    shutil.copy2(glue,(app/rel).with_suffix(ext))
                    report[glue.name] = dict(source=str(glue.relative_to(LOCAL)),sha256=digest(glue))
            report[name] = dict(source=str(path.relative_to(LOCAL)), path=rel, sha256=digest(app/rel),
                                matches_archive=digest(app/rel)==files[rel])
        sp.run(['node','-e',"""for (const f of process.argv.slice(1)) {
          new WebAssembly.Module(require('node:fs').readFileSync(f));
        }""",*[app/f for f in sorted(expected)]],check=True)
        libs = sorted(native.glob('libTK*.7.8.dylib'))
        if len(libs) != 15:
            raise ValueError('Expected 15 source-built OCCT libraries')
        for src in [native/'3dsre-kern',*libs]:
            shutil.copy2(src,kern/src.name)
            report[src.name] = dict(source=str(src.relative_to(LOCAL)),sha256=digest(src))
        sp.run([kern/'3dsre-kern','selftest'],check=True)
        shutil.copy2((LOCAL if (LOCAL/'3DSRE.mcpb').exists() else RES)/'3DSRE.mcpb',stage)
        (stage/'build.json').write_text(json.dumps(report,indent=2)+'\n')
        previous = Path(tmp)/'previous'
        if dest.exists():
            dest.rename(previous)
        try:
            stage.rename(dest)
        except Exception:
            if previous.exists():
                previous.rename(dest)
            raise
    print('Built',dest)


if __name__=='__main__':
    if sys.argv[1:] not in (['rebuilt'],['source']):
        sys.exit('Usage: python3 engine.py rebuilt|source')
    build(sys.argv[1])
