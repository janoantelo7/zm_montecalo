"""Genera las texturas del Bar:
- mc_img_bar_mural_c.tif (1024x512): damero blanco/negro + logo "KARTING MONTECALO - PURE RACE EXPERIENCE".
- mc_img_bar_checker_c.tif (512x512): damero inclinado sin costuras (tileable) para el resto de paredes del Bar.
- mc_img_bar_ceiling_c.tif (1024x1024): falso techo desmontable 4x4 placas acusticas envejecidas/apocalipticas (Bar).
- mc_img_bar_ceiling_bath_c.tif (1024x1024): variante mas humeda/mohosa y oxidada para el techo del Bano.
- mc_img_bar_ceiling_n.tif (1024x1024): normal map con relieve de perfileria T, picado acustico y grietas.

Uso: uv run --offline --with numpy python tools/bar_interior/gen_bar_textures.py [--out <carpeta>]

- Escribe los .tif (RGB 8 bits sin comprimir) en <BO3>\\texture_assets\\zm_montecalo\\ (o en --out).
- Los materiales mc_mat_bar_mural, mc_mat_bar_checker, mc_mat_bar_ceiling y mc_mat_bar_ceiling_bath (GDT)
  se usan en el interior del Bar y Bano (gen_bar_interior.py).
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
NAME_CEIL = 'mc_img_bar_ceiling_c'
NAME_CEIL_BATH = 'mc_img_bar_ceiling_bath_c'
NAME_CEIL_N = 'mc_img_bar_ceiling_n'
CHECKER_SIZE = 512
CEIL_SIZE = 1024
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
    # Envejecimiento y suciedad apocaliptica (moho/humo/goteras suaves sin tapar el logotipo)
    n_mac = _tileable_fbm(np, W, [(4, 0.5), (8, 0.3), (16, 0.2)], seed=711)[:H, :W]
    n_fin = _tileable_fbm(np, W, [(32, 0.5), (64, 0.35), (128, 0.15)], seed=712)[:H, :W]
    # Oscurecimiento hacia zocalo (abajo) y techo (arriba) + manchas de humo/suciedad
    y_norm = np.linspace(0.0, 1.0, H, dtype='float32')[:, None]
    edge_grime = np.clip((y_norm - 0.62) / 0.38, 0.0, 1.0) ** 1.6 * 0.45 + np.clip((0.18 - y_norm) / 0.18, 0.0, 1.0) ** 1.5 * 0.28
    # Proteger ligeramente el panel central del logotipo para mantener legibilidad
    logo_mask = np.zeros((H, W), dtype='float32')
    logo_mask[py0:py0 + ph, px0:px0 + pw] = 0.55
    grime = np.clip((n_mac * 0.65 + n_fin * 0.35 - 0.36) * 1.15 + edge_grime, 0.0, 0.72) * (1.0 - logo_mask)
    fimg = img.astype('float32')
    dirt_col = np.array([48.0, 44.0, 36.0], dtype='float32')
    fimg = fimg * (1.0 - grime[..., None]) + dirt_col * grime[..., None]
    rs = np.random.RandomState(11)
    noise = rs.randint(-7, 8, size=(H, W, 1))
    return np.clip(fimg + noise, 0, 255).astype('uint8')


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
    # Desgaste, suciedad y manchas de humedad/moho tileables (estilo bar abandonado)
    n_mac = _tileable_fbm(np, n, [(2, 0.45), (4, 0.35), (8, 0.20)], seed=821)
    n_med = _tileable_fbm(np, n, [(16, 0.45), (32, 0.35), (64, 0.20)], seed=822)
    n_fin = _tileable_fbm(np, n, [(64, 0.50), (128, 0.50)], seed=823)
    # Tono general envejecido/ahumado + manchas organicas de mugre/humedad
    grime = np.clip((n_mac * 0.55 + n_med * 0.30 + n_fin * 0.15 - 0.34) * 1.45, 0.0, 0.68)
    # Aranas/desconchones de yeso oscuro
    scuff = np.clip((0.30 - n_fin) / 0.14, 0.0, 1.0) * (n_med < 0.48) * 0.42
    tot = np.clip(grime + scuff, 0.0, 0.78)
    dirt_col = np.array([52.0, 48.0, 38.0], dtype='float32')
    img = img * 0.86 * (1.0 - tot[..., None]) + dirt_col * tot[..., None]
    rs = np.random.RandomState(23)
    noise = rs.randint(-8, 9, size=(n, n, 1))
    return np.clip(img + noise, 0, 255).astype('uint8')


def _tileable_fbm(np, size, octaves, seed):
    """Ruido FBM 100% tileable en [0, 1] mediante interpolacion bilineal de rejillas periodicas."""
    rs = np.random.RandomState(seed)
    acc = np.zeros((size, size), 'float32')
    amp_sum = 0.0
    yy = np.arange(size, dtype='float32')[:, None]
    xx = np.arange(size, dtype='float32')[None, :]
    for freq, amp in octaves:
        grid = rs.rand(freq, freq).astype('float32')
        gy = yy * (freq / float(size))
        gx = xx * (freq / float(size))
        y0 = np.floor(gy).astype('int32') % freq
        x0 = np.floor(gx).astype('int32') % freq
        y1 = (y0 + 1) % freq
        x1 = (x0 + 1) % freq
        fy = gy - np.floor(gy)
        fx = gx - np.floor(gx)
        # Smoothstep
        fy = fy * fy * (3.0 - 2.0 * fy)
        fx = fx * fx * (3.0 - 2.0 * fx)
        v00 = grid[y0, x0]
        v10 = grid[y0, x1]
        v01 = grid[y1, x0]
        v11 = grid[y1, x1]
        v = (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy
        acc += v * amp
        amp_sum += amp
    return acc / max(amp_sum, 1e-6)


def make_ceiling_textures():
    """Genera falso techo desmontable 4x4 placas acusticas (1024x1024) con toque apocaliptico:
    - color_bar  (mc_img_bar_ceiling_c): falso techo envejecido por humo/goteras/grietas/moho para el salon del Bar.
    - color_bath (mc_img_bar_ceiling_bath_c): variante mas humeda, fria y mohosa para el Bano.
    - normal_map (mc_img_bar_ceiling_n): relieve real de perfileria T, picado mineral y grietas.
    Cada placa ocupa 256x256 px (24x24 u. en el mapa -> 96x96 u. el bloque 4x4).
    """
    import numpy as np
    N = CEIL_SIZE
    CELL = N // 4  # 256 px por placa

    yy, xx = np.mgrid[0:N, 0:N].astype('float32')
    ly = yy % CELL
    lx = xx % CELL
    iy = (yy // CELL).astype('int32')
    ix = (xx // CELL).astype('int32')

    # Distancia al borde de la placa (0 en la junta de perfileria T, 128 en el centro)
    dx_edge = np.minimum(lx, CELL - 1.0 - lx)
    dy_edge = np.minimum(ly, CELL - 1.0 - ly)
    d_edge = np.minimum(dx_edge, dy_edge)

    # Perfileria T metalica: 0..7 px = alma metalica sobresaliendo; 7..11 px = rebaje/sombra de asiento
    t_bar = d_edge < 7.0
    t_bevel = (d_edge >= 7.0) & (d_edge < 11.0)
    t_center_seam = d_edge < 1.3  # finísima linea de union entre perfiles T

    # Ruidos tileables multi-escala
    n_macro = _tileable_fbm(np, N, [(4, 0.50), (8, 0.30), (16, 0.20)], seed=101)
    n_med = _tileable_fbm(np, N, [(16, 0.45), (32, 0.35), (64, 0.20)], seed=202)
    n_fine = _tileable_fbm(np, N, [(64, 0.45), (128, 0.35), (256, 0.20)], seed=303)
    n_micro = _tileable_fbm(np, N, [(128, 0.40), (256, 0.60)], seed=404)

    # Picado acustico tipico de placa mineral Armstrong (poros/fisuras alargadas + motas)
    rs = np.random.RandomState(505)
    # Pores: combinacion de micro-ruido con umbral bajo + trazos cortos aleatorios
    pores = np.clip((0.36 - n_micro) / 0.14, 0.0, 1.0) ** 1.6
    # Fisuras cortas horizontales/verticales tipicas de fibra mineral
    n_worm_x = _tileable_fbm(np, N, [(32, 0.3), (64, 0.4), (128, 0.3)], seed=606)
    n_worm_y = np.roll(n_worm_x, 3, axis=1)
    fissure = np.clip(1.0 - np.abs(n_worm_x - n_worm_y) * 28.0, 0.0, 1.0) * (n_fine < 0.40)
    fissure = np.clip(fissure * 0.85, 0.0, 1.0)
    acoustic_pit = np.clip(pores * 0.85 + fissure * 0.70, 0.0, 1.0)
    acoustic_pit[t_bar | t_bevel] = 0.0

    # Variacion por placa (16 placas distintas en el 4x4)
    tile_tone = np.array([
        [0.98, 0.92, 1.01, 0.89],
        [0.93, 1.00, 0.86, 0.96],
        [1.02, 0.88, 0.95, 0.91],
        [0.90, 0.97, 0.93, 0.99],
    ], dtype='float32')
    tile_warm = np.array([
        [0.02, 0.08, 0.00, 0.11],
        [0.06, 0.01, 0.13, 0.04],
        [0.00, 0.09, 0.05, 0.07],
        [0.10, 0.03, 0.06, 0.02],
    ], dtype='float32')

    # --- Cercos de goteras / humedad (anillo marron seco + interior manchado) ---
    # (cx_px, cy_px, rx, ry, intensidad_bar, intensidad_bath)
    stains = [
        (375.0, 130.0, 92.0, 74.0, 0.85, 1.00),
        (650.0, 390.0, 110.0, 88.0, 0.95, 1.00),
        (140.0, 620.0, 82.0, 95.0, 0.70, 0.95),
        (870.0, 820.0, 96.0, 80.0, 0.80, 1.00),
        (510.0, 890.0, 78.0, 68.0, 0.45, 0.90),
        (160.0, 175.0, 72.0, 64.0, 0.35, 0.85),
        (860.0, 190.0, 80.0, 72.0, 0.30, 0.90),
    ]
    stain_fill_bar = np.zeros((N, N), 'float32')
    stain_ring_bar = np.zeros((N, N), 'float32')
    stain_fill_bath = np.zeros((N, N), 'float32')
    stain_ring_bath = np.zeros((N, N), 'float32')

    for cx, cy, rx, ry, ibar, ibath in stains:
        # Distancia toroidal para tileado perfecto
        dx = ((xx - cx + N * 0.5) % N) - N * 0.5
        dy = ((yy - cy + N * 0.5) % N) - N * 0.5
        r = np.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
        # Borde organico ondulado con ruido
        r_warp = r + (n_med - 0.5) * 0.42 + (n_fine - 0.5) * 0.14
        fill = np.clip((1.0 - r_warp) / 0.55, 0.0, 1.0)
        ring = np.exp(-((r_warp - 0.92) / 0.11) ** 2) * (0.55 + 0.45 * n_fine)
        stain_fill_bar = np.maximum(stain_fill_bar, fill * ibar)
        stain_ring_bar = np.maximum(stain_ring_bar, ring * ibar)
        stain_fill_bath = np.maximum(stain_fill_bath, fill * ibath)
        stain_ring_bath = np.maximum(stain_ring_bath, ring * ibath)

    # --- Moho oscuro cerca de bordes/goteras ---
    edge_grime = np.clip((38.0 - d_edge) / 38.0, 0.0, 1.0) ** 1.7
    mold_bar = np.clip((stain_fill_bar * 0.85 + edge_grime * 0.55) * np.clip((n_med - 0.36) * 2.4, 0.0, 1.0), 0.0, 1.0)
    mold_bath = np.clip((stain_fill_bath * 1.05 + edge_grime * 0.85) * np.clip((n_med - 0.28) * 2.5, 0.0, 1.0), 0.0, 1.0)

    # --- Grietas finas y desconchones en 3 placas concretas ---
    cracks = np.zeros((N, N), 'float32')
    spall = np.zeros((N, N), 'float32')
    crack_specs = [
        # (tile_ix, tile_iy, p0x, p0y, p1x, p1y, width)
        (2, 1, 20.0, 18.0, 175.0, 140.0, 2.2),
        (2, 1, 96.0, 78.0, 130.0, 210.0, 1.6),
        (1, 2, 238.0, 34.0, 118.0, 162.0, 2.0),
        (3, 3, 24.0, 232.0, 145.0, 150.0, 1.8),
        (0, 3, 225.0, 230.0, 152.0, 125.0, 1.5),
    ]
    for tix, tiy, x0, y0, x1, y1, cw in crack_specs:
        m = (ix == tix) & (iy == tiy) & (~t_bar)
        vx, vy = x1 - x0, y1 - y0
        l2 = vx * vx + vy * vy
        t_proj = np.clip(((lx - x0) * vx + (ly - y0) * vy) / l2, 0.0, 1.0)
        px = x0 + t_proj * vx
        py = y0 + t_proj * vy
        # Zigzag natural con ruido
        dist = np.hypot(lx - px, ly - py)
        jitter = (n_fine - 0.5) * 9.0 + (n_med - 0.5) * 14.0
        d_eff = np.abs(dist + jitter * 0.35 * np.sin(t_proj * np.pi))
        c = np.clip(1.0 - d_eff / cw, 0.0, 1.0) * m
        cracks = np.maximum(cracks, c)

    # Pequeno desconchon en esquina de placa (2, 1) y (1, 2) dejando ver fibra oscura interior
    for tix, tiy, cx0, cy0, rad in [(2, 1, 32.0, 28.0, 34.0), (1, 2, 224.0, 36.0, 28.0)]:
        m = (ix == tix) & (iy == tiy) & (~t_bar)
        d = np.hypot(lx - cx0, ly - cy0) + (n_fine - 0.5) * 16.0
        sp = np.clip((rad - d) / 6.0, 0.0, 1.0) * m
        spall = np.maximum(spall, sp)

    # Oxido en la perfileria T (mas abundante en el bano)
    rust_bar = t_bar * np.clip((n_med * 0.65 + n_fine * 0.35 - 0.54) * 3.4, 0.0, 1.0)
    rust_bath = t_bar * np.clip((n_med * 0.65 + n_fine * 0.35 - 0.42) * 3.2, 0.0, 1.0)

    # --- Funcion para componer albedo Bar vs Bano ---
    def compose_albedo(base_rgb, stain_fill, stain_ring, mold, rust, grime_mul):
        img = np.empty((N, N, 3), 'float32')
        tt = tile_tone[iy, ix]
        tw = tile_warm[iy, ix]
        # Base de placa mineral con variacion por placa y manchas sutiles globales
        macro_var = 0.88 + 0.20 * n_macro + (n_fine - 0.5) * 0.08
        img[..., 0] = base_rgb[0] * tt * macro_var + tw * 18.0
        img[..., 1] = base_rgb[1] * tt * macro_var + tw * 9.0
        img[..., 2] = base_rgb[2] * tt * macro_var - tw * 14.0

        # Picado acustico oscuro (poros y fisuras minerales)
        pit_dark = 1.0 - acoustic_pit * 0.38
        img *= pit_dark[..., None]

        # Suciedad/polvo acumulado junto a los perfiles
        edge_dirty = edge_grime * (0.45 + 0.55 * n_med) * grime_mul
        img[..., 0] *= (1.0 - edge_dirty * 0.24)
        img[..., 1] *= (1.0 - edge_dirty * 0.27)
        img[..., 2] *= (1.0 - edge_dirty * 0.32)

        # Cercos de humedad / goteras (marron ocre-sepia)
        sf = stain_fill[..., None]
        sr = stain_ring[..., None]
        stain_col = np.array([112.0, 92.0, 62.0], 'float32')
        ring_col = np.array([68.0, 48.0, 28.0], 'float32')
        img = img * (1.0 - sf * 0.45) + stain_col * (sf * 0.45)
        img = img * (1.0 - sr * 0.68) + ring_col * (sr * 0.68)

        # Moho oscuro verdoso-negruzco
        mo = mold[..., None]
        mold_col = np.array([34.0, 39.0, 30.0], 'float32')
        img = img * (1.0 - mo * 0.72) + mold_col * (mo * 0.72)

        # Desconchon de fibra mineral oscura + grietas
        sp = spall[..., None]
        spall_col = np.array([56.0, 52.0, 46.0], 'float32') * (0.8 + 0.4 * n_micro[..., None])
        img = img * (1.0 - sp * 0.85) + spall_col * (sp * 0.85)
        cr = cracks[..., None]
        img = img * (1.0 - cr * 0.82) + np.array([22.0, 20.0, 18.0], 'float32') * (cr * 0.82)

        # Rebaje/AO alrededor del perfil T
        img[t_bevel] *= 0.56

        # Perfileria T metalica (blanco-gris metalizado sucio + oxido)
        metal_var = 0.84 + 0.24 * n_med
        t_col = np.empty((N, N, 3), 'float32')
        t_col[..., 0] = 176.0 * metal_var
        t_col[..., 1] = 174.0 * metal_var
        t_col[..., 2] = 169.0 * metal_var
        ru = rust[..., None]
        rust_col = np.array([92.0, 46.0, 24.0], 'float32') * (0.75 + 0.5 * n_fine[..., None])
        t_col = t_col * (1.0 - ru * 0.82) + rust_col * (ru * 0.82)
        img[t_bar] = t_col[t_bar]
        img[t_center_seam] *= 0.65

        # Grano sutil final
        grain = (rs.rand(N, N, 1).astype('float32') - 0.5) * 9.0
        return np.clip(img + grain, 12.0, 232.0).astype('uint8')

    # Salon del Bar: blanco-marfil envejecido calido (contrasta bien con vigas rojas y paredes damero)
    color_bar = compose_albedo(
        base_rgb=(190.0, 186.0, 175.0),
        stain_fill=stain_fill_bar,
        stain_ring=stain_ring_bar,
        mold=mold_bar,
        rust=rust_bar,
        grime_mul=0.85,
    )
    # Bano: tono mas frio, humedo y castigado por moho/goteras
    color_bath = compose_albedo(
        base_rgb=(172.0, 176.0, 168.0),
        stain_fill=stain_fill_bath,
        stain_ring=stain_ring_bath,
        mold=mold_bath,
        rust=rust_bath,
        grime_mul=1.20,
    )

    # --- Heightmap -> Normal Map tangente (100% tileable) ---
    # Perfil T sobresale hacia abajo (+1.0), rebaje cae (-0.35), placa acustica en 0.25 menos poros y grietas
    h = np.full((N, N), 0.30, 'float32')
    h -= acoustic_pit * 0.26
    h += (n_fine - 0.5) * 0.06
    h -= spall * 0.35
    h -= cracks * 0.55
    # Rebaje suave y perfil T elevado
    h[t_bevel] = 0.05
    h[t_bar] = 0.92
    h[t_center_seam] = 0.62

    # Suavizado ligero 3x3 periodico para biseles limpios en el normal map
    h_blur = (
        h * 0.40
        + (np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) * 0.11
        + (np.roll(np.roll(h, 1, 0), 1, 1) + np.roll(np.roll(h, 1, 0), -1, 1)
           + np.roll(np.roll(h, -1, 0), 1, 1) + np.roll(np.roll(h, -1, 0), -1, 1)) * 0.04
    )
    dh_dx = (np.roll(h_blur, -1, axis=1) - np.roll(h_blur, 1, axis=1)) * 3.8
    dh_dy = (np.roll(h_blur, -1, axis=0) - np.roll(h_blur, 1, axis=0)) * 3.8
    nx_n = -dh_dx
    ny_n = -dh_dy
    nz_n = np.ones_like(h_blur)
    inv_len = 1.0 / np.sqrt(nx_n * nx_n + ny_n * ny_n + nz_n * nz_n)
    normal_map = np.empty((N, N, 3), 'uint8')
    normal_map[..., 0] = np.clip((nx_n * inv_len * 0.5 + 0.5) * 255.0, 0, 255).astype('uint8')
    normal_map[..., 1] = np.clip((ny_n * inv_len * 0.5 + 0.5) * 255.0, 0, 255).astype('uint8')
    normal_map[..., 2] = np.clip((nz_n * inv_len * 0.5 + 0.5) * 255.0, 0, 255).astype('uint8')

    return color_bar, color_bath, normal_map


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
    ceil_bar, ceil_bath, ceil_n = make_ceiling_textures()
    for name, img in (
        (NAME_CEIL, ceil_bar),
        (NAME_CEIL_BATH, ceil_bath),
        (NAME_CEIL_N, ceil_n),
    ):
        p = os.path.join(args.out, name + '.tif')
        write_tif(p, img)
        print('[TEX] %s (mean=%.1f)' % (p, float(img.mean())))


if __name__ == '__main__':
    main()
