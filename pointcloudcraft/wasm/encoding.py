"""Preserve linker padding so that QuadriFlow's DWARF addresses stay valid.

wat2wasm canonically encodes every operand. The WASI linker reserves bytes in
some LEB128 operands for relocation. Record only their offsets and padding
widths/signs once, then regenerate all code and lengths from assembled WAT.
"""
import hashlib
import json


def read(data, pos):
    n = shift = 0
    while True:
        b = data[pos]
        pos += 1
        n |= (b & 127) << shift
        if b < 128:
            return n, pos
        shift += 7


def encode(n):
    buf = bytearray()
    while n >= 128:
        buf.append(128 | (n & 127))
        n >>= 7
    buf.append(n)
    return buf


def split(data):
    pos = 8
    while pos < len(data):
        section = data[pos]
        size, start = read(data, pos+1)
        if section == 10:
            count, ptr = read(data, start)
            bodies = []
            for _ in range(count):
                length, ptr = read(data, ptr)
                bodies.append(data[ptr:ptr+length])
                ptr += length
            if ptr != start + size:
                raise ValueError("Unexpected code section size")
            return data[:pos+1], bodies, data[ptr:]
        pos = start + size
    raise ValueError("No code section")


def alignment(body, linked):
    # The first difference must be the continuation bit of a final LEB byte.
    pads = []
    j = 0
    for i, b in enumerate(body):
        if b != linked[j]:
            if b >= 128 or (b | 128) != linked[j]:
                raise ValueError("Non-padding change in code")
            start = j
            while linked[j] >= 128:
                j += 1
            sign = linked[j]
            if sign not in (0,127) or linked[start+1:j] != bytes([sign|128])*(j-start-1):
                raise ValueError("Unexpected extension bytes")
            pads.append([i, (j-start) * (-1 if sign else 1)])
        j += 1
    if j != len(linked):
        raise ValueError("Unexpected bytes after function")
    return pads


def restore(binary, reference, sidecar):
    digest = hashlib.sha256(binary).hexdigest()
    prefix, bodies, suffix = split(binary)
    if sidecar.exists():
        meta = json.loads(sidecar.read_text())
        if digest != meta['canonical']:
            return binary # Edited WAT, no longer safe to assume the shipped offsets.
    else:
        orig = reference.read_bytes()
        head, old, tail = split(orig)
        if prefix != head or suffix != tail or len(bodies) != len(old):
            raise ValueError("Incompatible WebAssembly structure")
        meta = dict(canonical=digest, original=hashlib.sha256(orig).hexdigest(),
                    pads=[alignment(x,y) for x,y in zip(bodies,old)])
    code = encode(len(bodies))
    for raw, pads in zip(bodies,meta['pads']):
        buf = bytearray()
        start = 0
        for i,n in pads:
            end = 127 if n < 0 else 0
            buf += raw[start:i]
            buf.append(raw[i]|128)
            buf += bytes([128|end])*(abs(n)-1)
            buf.append(end)
            start = i+1
        buf += raw[start:]
        code += encode(len(buf)) + buf
    result = prefix + encode(len(code)) + code + suffix
    if hashlib.sha256(result).hexdigest() != meta['original']:
        raise ValueError("Encoding did not reproduce the linked object")
    if not sidecar.exists():
        sidecar.write_text(json.dumps(meta,separators=(',',':'))+'\n')
    return result
