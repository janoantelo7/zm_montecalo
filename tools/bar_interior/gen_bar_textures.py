"""Genera las texturas del Bar:
- mc_img_bar_mural_c.tif (1024x512): damero blanco/negro + logo "KARTING MONTECALO - PURE RACE EXPERIENCE".
- mc_img_bar_checker_c.tif (512x512): damero inclinado sin costuras (tileable) para el resto de paredes del Bar.

Uso: py -I gen_bar_textures.py [--out <carpeta>]

- Escribe los .tif (RGB 8 bits sin comprimir) en <BO3>\\texture_assets\\zm_montecalo\\ (o en --out).
- Los materiales mc_mat_bar_mural y mc_mat_bar_checker (GDT, usage "interior wall") se usan en las paredes
  interiores de la habitacion principal del Bar (gen_bar_interior.py).
  tools/build_and_deploy.ps1 regenera los .tif si faltan antes de enlazar.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
TEX_DIR = os.path.join(BO3, 'texture_assets', 'zm_montecalo')
sys.path.insert(0, os.path.join(REPO, 'tools', 'entorno'))

W, H = 1024, 512
NAME = 'mc_img_bar_mural_c'
NAME_CHECKER = 'mc_img_bar_checker_c'
CHECKER_SIZE = 512
LOGO = os.path.join(HERE, 'assets', 'logo_karting_montecalo.png')

# Fuente de pixeles 5x7 (solo las letras que hacen falta)
FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'C': ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'G': ["01111", "10000", "10000", "10011", "10001", "10001", "01111"],
    'I': ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'X': ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    '-': ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ' ': ["00000"] * 7,
}

WHITE = (235, 235, 232)
BLACK = (18, 18, 20)
RED = (200, 22, 26)


def text_mask(np, text, px):
    """Mascara booleana del texto con pixeles de px x px."""
    cols = []
    for ch in text:
        g = FONT[ch]
        cols.append(np.array([[c == '1' for c in row] for row in g], bool))
        cols.append(np.zeros((7, 1), bool))
    m = np.concatenate(cols[:-1], axis=1)
    return np.kron(m, np.ones((px, px), bool))


def stamp(np, img, mask, cx, cy, color):
    h, w = mask.shape
    y0, x0 = int(cy - h / 2), int(cx - w / 2)
    img[y0:y0 + h, x0:x0 + w][mask] = color


def read_png_rgba(np, path):
    """Lector minimo de PNG RGBA 8 bits sin entrelazar (sin PIL)."""
    import struct
    import zlib
    b = open(path, 'rb').read()
    assert b[:8] == b'\x89PNG\r\n\x1a\n', 'no es un PNG'
    i, idat, w = 8, b'', 0
    while i < len(b):
        ln, typ = struct.unpack('>I4s', b[i:i + 8])
        data = b[i + 8:i + 8 + ln]
        if typ == b'IHDR':
            w, h, depth, ctype, _, _, inter = struct.unpack('>IIBBBBB', data)
            assert depth == 8 and ctype == 6 and inter == 0, 'solo PNG RGBA 8 bits sin entrelazar'
        elif typ == b'IDAT':
            idat += data
        i += 12 + ln
    raw = np.frombuffer(zlib.decompress(idat), 'uint8').reshape(h, 1 + w * 4)
    out = np.zeros((h, w * 4), 'int32')
    bpp = 4
    for y in range(h):
        f, line = raw[y, 0], raw[y, 1:].astype('int32')
        prev = out[y - 1] if y else np.zeros(w * 4, 'int32')
        if f == 0:
            cur = line
        elif f == 2:
            cur = (line + prev) & 255
        else:
            cur = np.zeros(w * 4, 'int32')
            for x in range(w * 4):
                a = cur[x - bpp] if x >= bpp else 0
                c = prev[x - bpp] if x >= bpp else 0
                if f == 1:
                    p = a
                elif f == 3:
                    p = (a + prev[x]) >> 1
                else:  # Paeth
                    pa, pb, pc = abs(prev[x] - c), abs(a - c), abs(a + prev[x] - 2 * c)
                    p = a if (pa <= pb and pa <= pc) else (prev[x] if pb <= pc else c)
                cur[x] = (line[x] + p) & 255
        out[y] = cur
    return out.reshape(h, w, 4).astype('uint8')


def make_mural():
    import numpy as np
    y, x = np.mgrid[0:H, 0:W].astype('float32')
    # Damero inclinado como el del bar real (casillas de 128 px giradas ~12 grados)
    a = np.radians(12.0)
    u = x * np.cos(a) + y * np.sin(a)
    v = -x * np.sin(a) + y * np.cos(a)
    cell = 128.0
    checker = ((np.floor(u / cell) + np.floor(v / cell)) % 2).astype(bool)
    img = np.empty((H, W, 3), 'float32')
    img[:] = WHITE
    img[checker] = BLACK
    # Panel central negro con el logotipo oficial (reducido x3 por media de bloques, alfa premultiplicado)
    logo = read_png_rgba(np, LOGO).astype('float32')
    k = 3
    lh, lw = (logo.shape[0] // k) * k, (logo.shape[1] // k) * k
    logo = logo[:lh, :lw]
    al = logo[..., 3:4] / 255.0
    pre = np.concatenate([logo[..., :3] * al, al], axis=2)
    pre = pre.reshape(lh // k, k, lw // k, k, 4).mean(axis=(1, 3))
    sh, sw = pre.shape[:2]
    pw, ph = sw + 60, sh + 110
    px0, py0 = (W - pw) // 2, (H - ph) // 2
    img[py0:py0 + ph, px0:px0 + pw] = BLACK
    ox, oy = (W - sw) // 2, py0 + 30
    region = img[oy:oy + sh, ox:ox + sw]
    region[:] = pre[..., :3] + region * (1.0 - pre[..., 3:4])
    img = np.clip(img, 0, 255).astype('uint8')
    stamp(np, img, text_mask(np, "PURE RACE EXPERIENCE", 3), W // 2, py0 + ph - 38, WHITE)
    # Ruido suave para que no quede plano
    rs = np.random.RandomState(11)
    noise = rs.randint(-6, 7, size=(H, W, 1))
    return np.clip(img.astype('int16') + noise, 0, 255).astype('uint8')


def make_checker():
    """Damero inclinado (atan(1/5) = 11.31 grados) 100% tileable sin costuras en 512x512.

    Al usar vector entero (p=5, q=1) con ambos impares, desplazar x o y en CHECKER_SIZE suma
    (p-q)=4 o (p+q)=6 (pares) a floor(u)+floor(v), garantizando continuidad exacta en los bordes.
    Supermuestreo 2x para bordes diagonales suaves + ruido sutil de yeso.
    """
    import numpy as np
    n = CHECKER_SIZE
    ss = 2
    ns = n * ss
    y, x = np.mgrid[0:ns, 0:ns].astype('float32')
    p, q = 5.0, 1.0
    u = (p * x + q * y) / ns
    v = (-q * x + p * y) / ns
    checker = ((np.floor(u) + np.floor(v)) % 2).astype(bool)
    hi = np.empty((ns, ns, 3), 'float32')
    hi[:] = WHITE
    hi[checker] = BLACK
    img = hi.reshape(n, ss, n, ss, 3).mean(axis=(1, 3))
    rs = np.random.RandomState(23)
    noise = rs.randint(-6, 7, size=(n, n, 1))
    return np.clip(img + noise, 0, 255).astype('uint8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=TEX_DIR, help='carpeta de salida (por defecto <BO3>\\texture_assets\\zm_montecalo)')
    args = ap.parse_args()
    from gen_fence_wood import write_tif
    os.makedirs(args.out, exist_ok=True)
    path_mural = os.path.join(args.out, NAME + '.tif')
    write_tif(path_mural, make_mural())
    print('[TEX] %s' % path_mural)
    path_chk = os.path.join(args.out, NAME_CHECKER + '.tif')
    write_tif(path_chk, make_checker())
    print('[TEX] %s' % path_chk)


if __name__ == '__main__':
    main()
