"""Test the native helper, optionally checking the local vendor binary too."""
import json
import math
from pathlib import Path
import re
import struct
import subprocess as sp
import tempfile
import sys

LOCAL = Path(__file__).resolve().parents[1]/'.local'
NEW = LOCAL/'native/3dsre-kern'
OLD = LOCAL/'kern/3dsre-kern'
COMPARE = '--compare' in sys.argv[1:]
LOG = {}


def run(exe, *args, data=None):
    proc = sp.run([exe,*args], cwd=folder, text=True, input=data, capture_output=True, timeout=30)
    if proc.returncode or not proc.stdout.startswith('OK '):
        raise RuntimeError(f'{exe.name} {args}: {proc.stdout} {proc.stderr}')
    return re.sub(r'ms=\d+ ', '', proc.stdout.strip())


def unpack_mesh(path):
    data = path.read_bytes()
    nfaces, = struct.unpack_from('<I',data)
    cursor = 4
    pts = []
    total = 0
    for _ in range(nfaces):
        nv,nt = struct.unpack_from('<II',data,cursor)
        cursor += 8
        assert nv >= 3 and nt > 0
        verts = list(struct.iter_unpack('<3f',data[cursor:cursor+nv*12]))
        cursor += nv*12
        for normal in struct.iter_unpack('<3f',data[cursor:cursor+nv*12]):
            assert abs(math.hypot(*normal)-1) < 1e-4
        cursor += nv*12
        for tri in struct.iter_unpack('<3I', data[cursor:cursor+nt*12]):
            assert max(tri)<nv and len(set(tri))==3
        cursor += nt*12
        total += nt
        pts.extend(verts)
    assert cursor == len(data)
    return [nfaces,total, [[round(min(v),5),round(max(v),5)] for v in zip(*pts)]]


def test(label, *args, mass=None, extension=False, surface=False):
    results = []
    for exe in ([NEW, OLD] if COMPARE and not extension else [NEW]):
        out = folder/('result.brep' if label=='ascii' else 'result.bin')
        out.unlink(missing_ok=True)
        response = run(exe, *[out if a=='$' else a for a in args])
        result = {'response':re.sub(r'ms=\d+$','ms=*', response)}
        if '$' in args:
            assert out.stat().st_size > 0
            if args[0]=='mesh':
                result['mesh'] = unpack_mesh(out)
            else:
                vol = run(NEW, 'vol', out)
                info = dict(re.findall(r'(\w+)=(\S+)',vol))
                assert info['valid']=='1', (label,info)
                if not surface:
                    assert info['solids']=='1' and info['free']=='0', (label,info)
                if mass is not None:
                    assert abs(float(info['vol'])-mass)<1e-5, (label,info,mass)
                result['shape'] = info
        results.append(result)
    assert results[0]==results[-1], (label,results)
    LOG[label]=results[0]
    print(label, results[0]['response'])


with tempfile.TemporaryDirectory(prefix='CAD test ',dir=LOCAL) as tmp:
    folder = Path(tmp)
    sp.run([NEW.parent/'fixtures'],cwd=folder,check=True)
    test('ping','ping')
    test('selftest','selftest')
    assert LOG['selftest']['response']=='OK selftest vol=874336.294'
    for op,mass in [('union',1500),('cut',500),('int',500)]:
        test(op,'bool',op,'$','0','block.bin','tool.bin',mass=mass)
    test('ascii','bool','cut','$','0.0001','block.brep','bore.bin',mass=1000-20*math.pi)
    test('multi','bool','cut','$','0','block.bin','tool.bin','bore.bin',mass=500-20*math.pi)
    for spec in ['F 10 0 0 1','C 10 0 0 1','V 10 0 0 1 2','L 10 0 0 3 0 1 0.5 1.5 1 1']:
        (folder/'spec.txt').write_text(spec+'\n')
        for mode in ['poly','rational']:
            test(spec[0]+'-'+mode,'fillet','block.bin','$','spec.txt',mode)
    for mode in ['in','out','both']:
        test('thick-'+mode,'thick','plane.bin','$','1',mode,mass=200)
    test('offset','offset','plane.bin','$','1',surface=True)
    test('mesh-block','mesh','block.bin','$','0.1','0.3')
    test('mesh-cylinder','mesh','bore.bin','$','0.1','0.3')
    assert LOG['mesh-block']['mesh']==[6,12,[[0,20],[0,10],[0,5]]]
    test('loft','loft','profiles.bin','$','1','0',mass=1000,extension=True)
    commands='ping\nunknown\nbool\tcut\tcut.bin\t0\tblock.bin\ttool.bin\nping\nquit\n'
    reply=run(NEW,'serve',data=commands)
    lines=reply.splitlines()
    assert len(lines)==5 and lines[0]=='OK ready' and lines[2].startswith('ERR ')
    assert lines[1]==lines[-1] and 'vol=500.' in lines[3]
    if COMPARE:
        assert reply==run(OLD,'serve',data=commands)
    LOG['serve']=lines
    report=dict(compared=COMPARE,tests=LOG)
    (LOCAL/'kernel-tests.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(LOG),'tests passed, vendor comparison:',COMPARE)
