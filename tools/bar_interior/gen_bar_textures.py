"""Genera la textura del mural del Bar (damero blanco/negro + logo "KARTING MONTECALO - PURE RACE EXPERIENCE").

Uso: py -I gen_bar_textures.py [--out <carpeta>]

- Escribe mc_img_bar_mural_c.tif (1024x512, RGB 8 bits sin comprimir) en <BO3>\\texture_assets\\zm_montecalo\\
  (o en --out). Solo necesita numpy; el texto se dibuja con una fuente de pixeles propia para no depender de PIL.
- El material mc_mat_bar_mural (GDT, usage "interior wall") lo usa la cara interior de la pared este del Bar
  (gen_bar_interior.py). tools/build_and_deploy.ps1 regenera el .tif si falta antes de enlazar.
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


def make_mural():
    import numpy as np
    y, x = np.mgrid[0:H, 0:W].astype('float32')
    # Damero inclinado como el del bar real (casillas de 128 px giradas ~12 grados)
    a = np.radians(12.0)
    u = x * np.cos(a) + y * np.sin(a)
    v = -x * np.sin(a) + y * np.cos(a)
    cell = 128.0
    checker = ((np.floor(u / cell) + np.floor(v / cell)) % 2).astype(bool)
    img = np.empty((H, W, 3), 'uint8')
    img[:] = WHITE
    img[checker] = BLACK
    # Panel central negro con el logo
    px0, px1, py0, py1 = 300, 724, 120, 392
    img[py0:py1, px0:px1] = BLACK
    # Trazado estilizado del circuito (anillo blanco) a la izquierda del texto
    cxr, cyr = 360, 256
    r = np.hypot((x - cxr) / 1.0, (y - cyr) / 1.6)
    ring = (r > 34) & (r < 44)
    img[ring] = WHITE
    # Textos
    stamp(np, img, text_mask(np, "KARTING", 7), 560, 200, WHITE)
    img[232:282, 420:700] = RED
    stamp(np, img, text_mask(np, "MONTECALO", 4), 560, 257, WHITE)
    stamp(np, img, text_mask(np, "PURE RACE EXPERIENCE", 2), 560, 312, WHITE)
    # Ruido suave para que no quede plano
    rs = np.random.RandomState(11)
    noise = rs.randint(-6, 7, size=(H, W, 1))
    return np.clip(img.astype('int16') + noise, 0, 255).astype('uint8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=TEX_DIR, help='carpeta de salida (por defecto <BO3>\\texture_assets\\zm_montecalo)')
    args = ap.parse_args()
    from gen_fence_wood import write_tif
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, NAME + '.tif')
    write_tif(path, make_mural())
    print('[TEX] %s' % path)


if __name__ == '__main__':
    main()
