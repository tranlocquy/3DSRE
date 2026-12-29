"""Reconstruct an editable workspace from a local 3DSRE installation."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / ".local"
SRC = LOCAL / "src"
APP = LOCAL / "app"
RES = Path("/Applications/3DSRE.app/Contents/Resources")
PRETTIER = LOCAL / "prettier/bin/prettier.cjs"
MARK = b'<!-- RENDERER_ENTRY -->'
SCRIPTS = ['main.js','preload.js','web/sw.js','mcp/3dsre-mcp.js','web/renderer.mjs']

def files(raw):
    end = 8 + int.from_bytes(raw[4:8], 'little')
    size = int.from_bytes(raw[12:16], 'little')
    if end > len(raw) or 16 + size > end:
        raise ValueError('Invalid ASAR header')
    def visit(tree, base=''):
        for name, entry in tree['files'].items():
            if name in ('', '.', '..') or '/' in name or '\\' in name or 'link' in entry or entry.get('unpacked'):
                raise ValueError('Unsupported archive entry: ' + name)
            if 'files' in entry:
                yield from visit(entry, base+name+'/')
                continue
            start = end + int(entry['offset'])
            stop = start + entry['size']
            if not end <= start <= stop <= len(raw):
                raise ValueError('Invalid offset for '+name)
            data = raw[start:stop]
            integrity = entry.get('integrity', {})
            if integrity.get('algorithm') == 'SHA256' and hashlib.sha256(data).hexdigest() != integrity['hash']:
                raise ValueError('Invalid digest: '+name)
            yield base + name, data
    yield from visit(json.loads(raw[16:16+size]))

def recover():
    if SRC.exists():
        raise SystemExit('Source tree already exists. Use build to preserve edits.')
    with tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
        src = Path(tmp)/'src'
        manifest = {}
        for name, data in files((RES/'app.asar').read_bytes()):
            manifest[name] = hashlib.sha256(data).hexdigest()
            path = src/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
        page = src/'web/index.html'
        html = page.read_bytes()
        # Extract the inline module without executing the application.
        module = max(re.finditer(rb'<script type="module">(.*?)</script>',html,re.S),key=lambda m:len(m[1]))
        if MARK in html or len(module[1]) < 100000:
            raise ValueError("Unexpected HTML layout")
        page.write_bytes(html[:module.start()]+MARK+html[module.end():])
        (src/'web/renderer.mjs').write_bytes(module[1])
        for name in SCRIPTS:
            target = src/name
            result = subprocess.check_output(['node','--max-old-space-size=6144',str(PRETTIER),'--ignore-path','/dev/null','--no-config','--no-editorconfig',str(target)])
            if name == 'web/renderer.mjs' and result.count(b'\n') < 10000:
                raise ValueError('Renderer formatting did not run')
            target.write_bytes(result)
            subprocess.run(['node','--check',str(target)],check=True)
        subprocess.run(['node','--max-old-space-size=6000',str(ROOT/'split.cjs'),str(src/'web')],check=True)
        (LOCAL/'archive-digests.json').write_text(json.dumps(manifest,indent=2))
        src.rename(SRC)
        print('Recovered',len(manifest),'entries into',SRC)

def sections():
    folder = SRC/'web/renderer'
    names = json.loads((folder/'order.json').read_text())
    if len(names)!=len(set(names)) or set(names)!={x.name for x in folder.glob('*.js')}:
        raise ValueError('Renderer files must be listed exactly once in order.json')
    return [folder/name for name in names]

def assemble(stage, omit_wasm=False):
    for name in SCRIPTS[:-1]:
        subprocess.run(['node','--check',str(SRC/name)],check=True)
    html = (SRC/'web/index.html').read_bytes()
    if html.count(MARK)!=1:
        raise ValueError('Expected one renderer entry marker')
    # Assemble the original inline entry, leaving worker/asset URL resolution intact.
    script = b''.join(p.read_bytes() for p in sections())
    subprocess.run(['node','--input-type=module','--check'],input=script,check=True)
    if b'</script' in script.lower():
        raise ValueError('Unescaped script closing tag')
    page = html.replace(MARK,b'<script type="module">'+script+b'</script>')
    def ignore(folder, names):
        skip = ['renderer'] if Path(folder)==SRC/'web' else []
        return skip + [n for n in names if omit_wasm and n.endswith('.wasm')]
    shutil.copytree(SRC,stage,ignore=ignore)
    (stage/'web/index.html').write_bytes(page)

def build():
    with tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
        stage = Path(tmp)/'app'
        assemble(stage)
        if APP.exists():
            APP.rename(Path(tmp)/'previous')
        stage.rename(APP)
    for item in ('kern','3DSRE.mcpb'):
        p=LOCAL/item
        if not p.exists():
            if item=='kern':
                shutil.copytree(RES/item,p,symlinks=True)
            else:
                shutil.copy2(RES/item,p)
    print('Built',APP)

if __name__=='__main__':
    LOCAL.mkdir(exist_ok=True)
    if sys.argv[1:]==['recover']:
        recover()
    elif sys.argv[1:]==['build']:
        build()
    else:
        sys.exit('Usage: python3 recover.py recover|build')
