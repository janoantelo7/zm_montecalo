"""Quita triangulos de un XMODEL_BIN (pv_blender_cod) y lo vuelve a guardar.
Uso: py -I remove_tris.py entrada.XMODEL_BIN salida.XMODEL_BIN idx1 idx2 ...
"""
import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xbin_dump import load, lz4_block

src, dst = sys.argv[1], sys.argv[2]
drop = set(int(a) for a in sys.argv[3:])
d = bytearray(load(src))
# chunk de numero de caras: tag 0xBE92 + uint32
cnt_off = None; tris = []
i = 0
while i < len(d) - 8:
    t, p = struct.unpack_from('<HH', d, i)
    if t == 0xBE92 and p == 0 and cnt_off is None:
        cnt_off = i + 4
    if t == 0x562F and struct.unpack_from('<H', d, i + 4)[0] == 0x8F03:
        tris.append(i); i += 100; continue
    i += 4
n = struct.unpack_from('<I', d, cnt_off)[0]
assert n == len(tris), (n, len(tris))
for k in sorted(drop, reverse=True):
    off = tris[k]
    del d[off:off + 100]
struct.pack_into('<I', d, cnt_off, n - len(drop))

def lz4_literals(data):
    out = bytearray(); L = len(data)
    if L >= 15:
        out.append(0xF0); r = L - 15
        while r >= 255: out.append(255); r -= 255
        out.append(r)
    else:
        out.append(L << 4)
    out += data
    return bytes(out)

blk = lz4_literals(bytes(d))
assert lz4_block(blk, len(d)) == bytes(d)
open(dst, 'wb').write(b'*LZ4*' + struct.pack('<I', len(d)) + blk)
print('caras', n, '->', n - len(drop), 'bytes', len(d))
