import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xbin_dump import load

def parse(path):
    d = load(path)
    verts = []; tris = []; mats = []
    i = 0; n = len(d)
    cur_vidx = None
    while i < n - 4:
        t, p = struct.unpack_from('<HH', d, i)
        if t == 0x9383 and p == 0:
            verts.append(struct.unpack_from('<3f', d, i + 4)); i += 16; continue
        if t == 0x562f and struct.unpack_from('<H', d, i + 4)[0] == 0x8f03:
            obj, mat = d[i+2], d[i+3]
            j = i + 4; idx = []
            for k in range(3):
                t2, v = struct.unpack_from('<HH', d, j)
                assert t2 == 0x8f03, hex(t2)
                idx.append(v)
                j += 32
            tris.append((idx, obj, mat)); i = j; continue
        if t == 0xa65b:  # material name? ignore
            pass
        i += 4
    # first offset is the bone
    return verts[1:], tris

if __name__ == '__main__':
    v, t = parse(sys.argv[1])
    print(len(v), len(t))
    import collections
    print(collections.Counter((o, m) for _, o, m in t))
