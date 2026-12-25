import struct, sys

def lz4_block(src, usize):
    dst = bytearray(); i = 0; n = len(src)
    while i < n:
        tok = src[i]; i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1; lit += b
                if b != 255: break
        dst += src[i:i+lit]; i += lit
        if i >= n: break
        off = src[i] | (src[i+1] << 8); i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]; i += 1; ml += b
                if b != 255: break
        ml += 4
        s = len(dst) - off
        if off >= ml: dst += dst[s:s+ml]
        else: dst += (bytes(dst[s:]) * (ml // off + 1))[:ml]  # copia solapada
    return bytes(dst)

def load(path):
    b = open(path, 'rb').read()
    assert b[:5] == b'*LZ4*'
    usize = struct.unpack_from('<I', b, 5)[0]
    return lz4_block(b[9:], usize)

if __name__ == '__main__':
    d = load(sys.argv[1])
    open(sys.argv[2], 'wb').write(d)
    print(len(d))
    print(d[:256].hex(' '))
