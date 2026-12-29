"""Browse or edit individual functions in the very large generated WAT modules."""
import argparse
import mmap
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

BASE = Path(__file__).resolve().parents[1]/'.local/wasm'


def spans(raw):
    # WABT prints each top-level declaration on a line beginning with two spaces.
    pos = raw.find(b'\n  (')
    index = 0
    while pos >= 0:
        end = raw.find(b'\n  (',pos+4)
        stop = end+1 if end >= 0 else len(raw)
        header = raw[pos+1:min(pos+1025,stop)].split(b'\n',1)[0]
        if header.startswith(b'  (import ') and b'(func ' in header:
            index += 1
        if header.startswith(b'  (func '):
            symbol = header.split()[1].decode()
            if symbol.startswith('(;') and symbol != f'(;{index};)':
                raise ValueError('Nonsequential WAT function IDs')
            yield index,symbol,pos+1,stop,header
            index += 1
        pos = end


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('module',choices=sorted(p.stem for p in BASE.glob('*.wat')))
    parser.add_argument('function',nargs='?',help='function number, WAT name or export')
    parser.add_argument('--exports',action='store_true',help='list exported functions')
    parser.add_argument('--replace',type=Path,help='substitute one function body using a WAT snippet')
    args = parser.parse_args()
    src = BASE/(args.module+'.wat')
    if args.replace and not args.function:
        parser.error('Choose the function to replace')
    with src.open('rb') as handle, mmap.mmap(handle.fileno(),0,access=mmap.ACCESS_READ) as raw:
        exports = {}
        pos = raw.find(b'\n  (export ')
        if pos >= 0:
            end = raw.find(b'\n  (',pos+12)
            while end>=0 and raw[end:end+11] == b'\n  (export ':
                end = raw.find(b'\n  (',end+11)
            for key,ident in re.findall(rb'\(export "([^"]+)" \(func ([^)]*)\)\)',raw[pos:end]):
                exports[key.decode()] = ident.decode()
        if args.exports:
            for key,target in exports.items():
                print(f'{key}\t{target}')
            return
        query = exports.get(args.function,args.function)
        for idx,name,start,stop,header in spans(raw):
            if query is None:
                print(f'{idx}\t{start}\t{header.decode().strip()}')
                continue
            if query not in (str(idx),name,name.lstrip('$')):
                continue
            if not args.replace:
                sys.stdout.buffer.write(raw[start:stop])
                return
            text = args.replace.read_bytes().rstrip()+b'\n'
            if text.split(maxsplit=2)[:2] != [b'(func',name.encode()] or b'\n  (func ' in text:
                parser.error('Keep the same function identifier and exactly one declaration')
            if not text.startswith(b'  (func '):
                parser.error('Preserve the two spaces before the function declaration')
            if text == raw[start:stop]:
                return
            with tempfile.TemporaryDirectory(dir=BASE) as tmp:
                output = Path(tmp)/src.name
                with output.open('wb') as dest:
                    for off in range(0,start,1024**2):
                        dest.write(raw[off:min(start,off+1024**2)])
                    dest.write(text)
                    handle.seek(stop)
                    shutil.copyfileobj(handle,dest,1024**2)
                from roundtrip import wabt
                wabt('wat2wasm',output,'-o',output.with_suffix('.wasm'))
                os.replace(output,src)
            print('WAT validated. Run make engine-build to reassemble.')
            return
        if query is not None:
            parser.error('No matching defined function. Imported functions have no body.')


if __name__=='__main__':
    try:
        run()
    except BrokenPipeError:
        os._exit(0)
