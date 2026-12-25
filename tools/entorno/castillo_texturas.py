"""castillo_texturas.py - texturas propias (tileables) del castillo de Vimianzo: color, normal y brillo. Solo numpy.

Solo lo que no traen las Mod Tools (NATIVOS lista lo que si). La silleria es un ATLAS: 4 x 4 m con una piedra por celda. castillo_sillares.py viste cada piedra modelada con una celda, asi que
la pared no repite dibujo. Los cuatro acabados (limpio, liquen, negro y musgo) comparten celdas, normales y brillo.
Para ver los PNG sueltos: uv run --offline --with numpy python tools/entorno/castillo_texturas.py carpeta
"""
import os

import numpy as np

N = int(os.environ.get('CASTILLO_TEX', 2048))                                 # 512 para pruebas rapidas
rng = np.random.default_rng(1129)
NATIVOS = {                                                                # material de las Mod Tools: metros que cubre
    't7_rock_wall_loose': 3.0, 't7_rock_cobblestone_round': 2.3, 't7_ceramic_roof_tiles': 3.4, 't7_wood_planks_weathered_teak': 1.6,
    't7_grass_lawn_medium_wild_green': 3.5, 't7_stone_sandstone_block_med_01_grey': 3.6,
}
_F = np.hypot(np.fft.fftfreq(N)[:, None] * N, np.fft.rfftfreq(N)[None] * N)


def ruido(lo, hi, beta=1.0, ax=1.0, ay=1.0):
    """Ruido tileable con media 0 y desviacion 1, entre lo y hi ciclos por textura; ax/ay lo estiran."""
    f = _F if ax == ay == 1 else np.hypot(np.fft.fftfreq(N)[:, None] * N * ay, np.fft.rfftfreq(N)[None] * N * ax)
    s = np.fft.rfft2(rng.standard_normal((N, N)).astype(np.float32))
    a = np.fft.irfft2(s * ((f >= lo) & (f <= hi)) / np.maximum(f, 1) ** beta, (N, N)).astype(np.float32)
    return (a - a.mean()) / a.std()


def paso(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def normal(h, tam):
    """h en metros, tam = metros que cubre la textura. Convenio OpenGL en la imagen de Blender (v hacia arriba)."""
    k = N / tam / 2
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return (n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5) * 255


def mezcla(a, b, m):
    return a + (np.asarray(b, np.float32) - a) * m[..., None]


# ------------------------------------------------------------------ atlas de silleria
ALTOS = np.array([.30, .34, .38, .40, .42, .46, .50, .56, .64])            # hiladas, suman 4 m


def celdas():
    """Rectangulos (u0, v0, u1, v1) de cada piedra del atlas, en fraccion de textura."""
    r = np.random.default_rng(7)
    out, v = [], 0.
    for h in ALTOS / ALTOS.sum():
        w = r.uniform(.55, 1.35, 5)
        u = np.r_[0, np.cumsum(w / w.sum())]
        out += [(u[i], v, u[i + 1], v + h) for i in range(5)]
        v += h
    return out


def grano():
    """Grano de granito: cuarzo claro, feldespato rosado y mica negra."""
    a, b = ruido(150, 700, .3), ruido(120, 500, .3)
    return a, paso(b, 1.5, 2.3), paso(a, 1.5, 2.2)


def silleria():
    cel = celdas()
    H, D, T, W = (np.zeros((N, N), np.float32) for _ in range(4))
    calido = np.zeros((N, N), np.float32)
    onda = ruido(8, 60, 1.2) * .006
    for k, (u0, v0, u1, v1) in enumerate(cel):
        a, b, c, d = (int(round(q * N)) for q in (u0, u1, v0, v1))
        y, x = np.mgrid[c:d, a:b].astype(np.float32)
        e = np.minimum(np.minimum(x - a, b - 1 - x), np.minimum(y - c, d - 1 - y)) / N * 4
        D[c:d, a:b] = e
        T[c:d, a:b] = rng.uniform(-1, 1)
        calido[c:d, a:b] = rng.uniform(0, 1)
        W[c:d, a:b] = rng.uniform(-.004, .004) * (x - (a + b) / 2) / (b - a) + rng.uniform(-.004, .004) * (y - (c + d) / 2) / (d - c)
    g, mica, cuarzo = grano()
    medio, basto = ruido(12, 120, 1.0), ruido(3, 16, 1.0)
    pic = paso(ruido(60, 200, .5), 1.7, 2.6)                               # picaduras de la labra
    e = D + onda
    H = paso(e, -.004, .05) * .016 + medio * .0016 + g * .00035 - pic * .004 + W
    borde = 1 - paso(e, .0, .045)
    gris, rosa, ocre = (np.array(c, np.float32) for c in ((150, 144, 133), (158, 140, 127), (156, 144, 123)))
    c = mezcla(np.broadcast_to(gris, (N, N, 3)).copy(), rosa, paso(calido, .55, .95) * .8)
    c = mezcla(c, ocre, paso(1 - calido, .7, 1.) * .7)
    c *= (1 + T * .09 + medio * .05 + basto * .04 + g * .075)[..., None]
    c = mezcla(c, (48, 45, 43), mica * .6)
    c = mezcla(c, (196, 191, 180), cuarzo * .45)
    c = mezcla(c, (74, 68, 58), np.clip(borde * .55 + pic * .4, 0, 1))
    manchas = [ruido(4, 50, 1.1) for _ in range(5)]
    puntos = ruido(40, 220, .6)
    liq = np.array((184, 182, 172), np.float32)

    def liquen(base, umbral, m, f=.78):
        """Costras claras en corros, rotas por dentro, como en las fotos."""
        a = paso(m + puntos * .45, umbral, umbral + .35) * f
        return mezcla(base, liq * (1 + g[..., None] * .06), a), a

    limpio = mezcla(c, (92, 80, 66), paso(manchas[0], .6, 1.8) * .35)
    limpio, _ = liquen(limpio, 1.8, manchas[1])
    osc = mezcla(c * .80, (70, 64, 58), paso(manchas[2] + basto * .4, -.3, 1.3) * .6)
    liquenado, _ = liquen(osc, .75, manchas[1])
    negro = mezcla(c * .70, (52, 47, 42), paso(manchas[2] + basto * .5, -.7, 1.0) * .62)
    negro, _ = liquen(negro, 1.25, manchas[3], .75)
    musgo = mezcla(c * .72, (62, 66, 36), np.clip(paso(manchas[4] + borde * .9, .2, 1.3) * .8, 0, 1))
    musgo = mezcla(musgo, (156, 108, 48), paso(manchas[0] + puntos * .4, 1.3, 1.8) * .7)   # liquen naranja del pie de la torre
    musgo, _ = liquen(musgo, 1.3, manchas[1], .7)
    brillo = 62 + medio * 6 + mica * 45 - borde * 16
    return {'sillar': limpio, 'sillar_liquen': liquenado, 'sillar_negro': negro, 'sillar_musgo': musgo}, normal(H, 4), brillo


def mortero():
    a, g = ruido(6, 90, 1.0), ruido(90, 700, .4)
    c = np.broadcast_to(np.array((72, 66, 56), np.float32), (N, N, 3)) * (1 + a * .16 + g * .12)[..., None]
    c = mezcla(c, (58, 62, 34), paso(ruido(4, 60, 1.0), .4, 1.4) * .6)
    return c, normal(a * .003 + g * .0008, 2), 45 + a * 5


def madera(rgb, tam=1.5, veta=.0012):
    """Veta a lo largo de u."""
    v, f, n = ruido(1, 260, .8, ax=16), ruido(40, 900, .4, ax=22), ruido(2, 20, 1.0)
    gr = paso(f, 1.1, 2.0)
    c = np.broadcast_to(np.array(rgb, np.float32), (N, N, 3)) * (1 + v * .13 + f * .07 + n * .06)[..., None]
    c = mezcla(c, (48, 42, 36), gr * .65)
    c = mezcla(c, (96, 104, 74), paso(n, .8, 2.) * .35)
    return c, normal(v * veta + f * veta * .4 - gr * veta * 1.6, tam), 55 + v * 7


def metal(rgb, oxido, tam=1.0):
    m, g = ruido(4, 90, 1.0), ruido(90, 600, .5)
    o = paso(m + g * .3, .5, 1.1)
    c = np.broadcast_to(np.array(rgb, np.float32), (N, N, 3)) * (1 + g * .06)[..., None]
    return mezcla(c, np.array(oxido, np.float32), o * .75), normal(o * .0008 + g * .0002, tam), 105 - o * 60 + g * 4


def liso(rgb, var=.12, tam=1.0):
    a = ruido(3, 200, 1.0)
    return np.broadcast_to(np.array(rgb, np.float32), (N, N, 3)) * (1 + a * var)[..., None], normal(a * .0006, tam), 50 + a * 5


def todas():
    """{material: (color, normal, brillo, metros que cubre)}; los acabados de la silleria comparten normal y brillo."""
    col, n, g = silleria()
    out = {k: (c, n, g, 4.) for k, c in col.items()}
    out['mortero'] = (*mortero(), 2.)
    out['tronco'] = (*madera((92, 74, 54), 1.5, .004), 1.5)
    out['hierro'] = (*metal((62, 63, 64), (96, 62, 42)), 1.)
    out['carpinteria'] = (*metal((46, 92, 72), (112, 104, 84)), 1.)
    out['palma'] = (*liso((84, 98, 44), .2), 1.)
    out['hueco'] = (*liso((14, 12, 11)), 1.)
    return {k: tuple(np.clip(q, 0, 255) if isinstance(q, np.ndarray) else q for q in v) for k, v in out.items()}


if __name__ == '__main__':

    import struct
    import sys
    import zlib
    os.makedirs(sys.argv[1], exist_ok=True)

    def png(ruta, a):
        a = np.asarray(a, np.uint8)[::-1]
        a = np.repeat(a[..., None], 3, 2) if a.ndim == 2 else a
        ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
        open(ruta, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', a.shape[1], a.shape[0], 8, 2, 0, 0, 0))
                               + ch(b'IDAT', zlib.compress(b''.join(b'\0' + r.tobytes() for r in a), 1)) + ch(b'IEND', b''))
    # hoja de contacto: color de cada material a media resolucion
    T = todas()
    m = [v[0][::3, ::3] for v in T.values()]
    m += [np.zeros_like(m[0])] * (-len(m) % 4)
    png(os.path.join(sys.argv[1], 'hoja.png'), np.concatenate([np.concatenate(m[i:i + 4], 1) for i in range(0, len(m), 4)][::-1], 0))
    png(os.path.join(sys.argv[1], 'sillar_n.png'), T['sillar'][1][::2, ::2])
    print(list(T))
