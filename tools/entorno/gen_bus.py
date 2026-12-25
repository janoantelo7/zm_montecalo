"""gen_bus.py - modelos del autobus al castillo: el autobus, la parada y una hoja del porton.

Escribe model_export/zm_montecalo/05_entorno/mc_env_{autobus,parada_bus,porton_hoja}.XMODEL_BIN y sus bloques del GDT.
Solo usa materiales que ya existen: no hay texturas nuevas. No necesita Blender.
  mc_env_autobus      origen en el suelo, en el centro; +X = morro, puerta a la derecha (-Y)
  mc_env_parada_bus   origen en el centro del porton, girado como la valla: x = a, y = -b (autobus_config.json)
  mc_env_porton_hoja  origen en la bisagra, hoja hacia +X
Uso: python tools/entorno/gen_bus.py [--no-bo3]   (despues, place_autobus.py)
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import gen_vista as G  # noqa: E402
from xbin_write import write_xmodel_bin  # noqa: E402

CFG = json.load(open(os.path.join(HERE, 'autobus_config.json'), encoding='utf-8'))
MODELS = ('mc_env_autobus', 'mc_env_parada_bus', 'mc_env_porton_hoja')
FONT = {'B': '110101110101110', 'U': '101101101101111', 'S': '111100111001111', 'V': '101101101101010', 'I': '111010010010111',
        'M': '101111111101101', 'A': '010101111101101', 'N': '110101101101101', 'Z': '111001010100111', 'O': '111101101101111'}


class Mesh:
    def __init__(self, tile=64.0):
        self.v, self.t, self.mats, self.tile = [], [], [], tile

    def quad(self, pts, mat, tile=None):
        """Cara plana (3 o 4 puntos), antihoraria vista desde fuera."""
        if mat not in self.mats:
            self.mats.append(mat)
        a, b, c = pts[0], pts[1], pts[2]
        u, w = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
        ln = math.sqrt(sum(k * k for k in n))
        if ln < 1e-6:
            return
        n = tuple(k / ln for k in n)
        ax = max(range(3), key=lambda k: abs(n[k]))
        uv = [tuple(p[k] / (tile or self.tile) for k in ((1, 2), (0, 2), (0, 1))[ax]) for p in pts]
        o = len(self.v)
        self.v += [tuple(p) for p in pts]
        for i in range(1, len(pts) - 1):
            self.t.append((self.mats.index(mat), [(o + k, n, uv[k]) for k in (0, i + 1, i)]))

    def hexa(self, p, mat, tile=None):
        """8 puntos: 4 abajo (antihorarios vistos desde arriba) y 4 arriba."""
        for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.quad([p[i] for i in f], mat, tile)

    def box(self, x0, x1, y0, y1, z0, z1, mat, tile=None):
        self.hexa([(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], mat, tile)

    def beam(self, p, q, w, h, mat):
        """Liston entre dos puntos: w en horizontal, h en vertical."""
        d = [q[i] - p[i] for i in range(3)]
        ln = math.sqrt(sum(k * k for k in d))
        d = [k / ln for k in d]
        s = (-d[1], d[0], 0) if abs(d[2]) < .95 else (0, 1, 0)
        k = math.sqrt(sum(c * c for c in s))
        s = [c / k for c in s]
        t = [d[1] * s[2] - d[2] * s[1], d[2] * s[0] - d[0] * s[2], d[0] * s[1] - d[1] * s[0]]
        c = [[e[i] + s[i] * a * w / 2 + t[i] * b * h / 2 for i in range(3)]
             for e in (p, q) for a, b in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
        self.hexa(c, mat)

    def disc(self, c, r, y0, y1, mat, n=14):
        """Cilindro con el eje en Y."""
        ring = [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        for i in range(n):
            a, b = ring[i], ring[(i + 1) % n]
            self.quad([(a[0], y1, a[1]), (b[0], y1, b[1]), (b[0], y0, b[1]), (a[0], y0, a[1])], mat)
            self.quad([(c[0], y0, c[1]), (a[0], y0, a[1]), (b[0], y0, b[1])], mat)
            self.quad([(c[0], y1, c[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], mat)

    def text(self, word, put, px, mat):
        """Letras de 3x5 cuadros; put(u, v0, v1...) dibuja el rectangulo (u0, u1, v0, v1) con u centrado."""
        w = (4 * len(word) - 1) * px
        for k, ch in enumerate(word):
            for j in range(5):
                i = 0
                while i < 3:
                    e = i
                    while e < 3 and FONT[ch][j * 3 + e] == '1':
                        e += 1
                    if e > i:
                        u = -w / 2 + (4 * k + i) * px
                        put(u, u + (e - i) * px, (4 - j) * px, (5 - j) * px, mat)
                    i = max(e, i + 1)


RED, RUST, CREAM, DARK, STEEL = ('mc_mat_bridge_rust', 'mc_mat_bridge_rust', 'mc_mat_nacional_pintura', 'mc_mat_nacional_negro', 'mc_mat_farola_steel')
CHAPA, WOOD, WDARK, WIRE = 'mc_mat_bar_chapa', 'mc_mat_fence_wood', 'mc_mat_fence_wood_dark', 'mc_mat_fence_wire'
AMBER, WHITE, YELLOW, TYRE = 'mc_mat_nacional_ambar', 'mc_mat_nacional_blanco', 'mc_mat_nacional_amarillo', 'mc_mat_kart_rubber'
GRAVEL, SLAB = 'mc_mat_nacional_arcen', 'mc_mat_nacional_acera'


def bus():
    m = Mesh()
    L, W, T = 205, 49, 2.5                                                 # semilargo, semiancho, grosor de chapa
    FLOOR, SKIRT, BELT, WTOP, EAVE = 32, 15, 64, 104, 112
    door, wheels = (132, 172), (108, -118)
    m.box(-L + 4, L - 4, -W + 3, W - 3, FLOOR - 4, FLOOR, 'mc_mat_bridge_deck')   # piso
    m.box(-L + 20, L - 20, -W + 12, W - 12, 17, FLOOR - 4, DARK)                  # bajos
    for sg in (-1, 1):
        y0, y1 = sorted((sg * W, sg * (W - T)))
        # faldon con los pasos de rueda y, a la derecha, el hueco de la puerta
        cuts = sorted([(w - 24, w + 24, 'r') for w in wheels] + ([(*door, 'd')] if sg < 0 else []))
        x = -L
        for a, b, k in cuts + [(L, L, '')]:
            m.box(x, a, y0, y1, SKIRT, BELT - 12, RED)
            m.box(x, a, y0 - .4 * (sg < 0), y1 + .4 * (sg > 0), BELT - 12, BELT - 7, CREAM)
            m.box(x, a, y0, y1, BELT - 7, BELT, RED)
            if k == 'r':
                m.box(a, b, y0, y1, 44, BELT - 12, RED)
                m.box(a, b, y0 - .4 * (sg < 0), y1 + .4 * (sg > 0), BELT - 12, BELT - 7, CREAM)
                m.box(a, b, y0, y1, BELT - 7, BELT, RED)
                m.box(a - 2, b + 2, y0 - 1.5 * (sg < 0), y1 + 1.5 * (sg > 0), 41.5, 44, DARK)
                m.box(a, b, *sorted((sg * (W - 24), sg * (W - 22))), SKIRT, 44, DARK)
            x = b
        m.box(-L, L, y0, y1, WTOP, EAVE, CREAM)                            # banda sobre las ventanas
        pil = [-L + 3, -158, -110, -62, -14, 34, 82, 130] + ([174] if sg < 0 else [176]) + [L - 3]
        for x in pil:
            m.box(x - 3, x + 3, y0, y1, BELT, WTOP, CREAM)
        for a, b in zip(pil, pil[1:]):
            if sg < 0 and a == 130:
                continue
            m.box(a, b, y0 + .5, y1 - .5, 88, 90, STEEL)                   # travesano de la ventana de corredera
        for w in wheels:
            m.disc((w, 19), 19, *sorted((sg * (W - 1), sg * (W - 14))), TYRE)
            m.disc((w, 19), 10, *sorted((sg * (W - .2), sg * (W - 3))), STEEL, 10)
    m.box(door[0], door[1], -W + 6, -W + 17, 19, 22, STEEL)                # estribo
    for x in (door[0] + 2, door[1] - 2):                                   # hojas plegadas de la puerta
        m.box(x - 1.2, x + 1.2, -W + 1, -W + 19, 20, 101, STEEL)
    # techo abombado, con caras por dentro y por fuera
    prof = [(-W, EAVE), (-W + 4, 119), (-W + 14, 123), (0, 125), (W - 14, 123), (W - 4, 119), (W, EAVE)]
    for (ya, za), (yb, zb) in zip(prof, prof[1:]):
        for a, b in ((-L, -70), (-70, 70), (70, L)):
            m.quad([(a, ya, za), (b, ya, za), (b, yb, zb), (a, yb, zb)], CREAM)
            m.quad([(a, yb, zb - 2), (b, yb, zb - 2), (b, ya, za - 2), (a, ya, za - 2)], CREAM)
    for x, sg in ((L, 1), (-L, -1)):                                       # morro y trasera
        x0, x1 = sorted((x, x - sg * T))
        m.box(x0, x1, -W, W, SKIRT, BELT - 4, RED)
        m.box(x0 - .4 * (sg < 0), x1 + .4 * (sg > 0), -W, W, BELT - 4, BELT + 1, CREAM)
        for y in (-W + 3, 0, W - 3):
            m.box(x0, x1, y - 2.5, y + 2.5, BELT, WTOP, CREAM)
        m.box(x0, x1, -W, W, WTOP, EAVE, CREAM)
        face = [(x, y, z) for y, z in prof]
        for i in range(1, 6):
            tri = [face[0], face[i], face[i + 1]]
            m.quad(tri[::-1] if sg > 0 else tri, CREAM)
            m.quad(tri if sg > 0 else tri[::-1], CREAM)
        b0, b1 = sorted((x, x + sg * 6))
        m.box(b0, b1, -W - 1, W + 1, 15, 24, STEEL)                        # parachoques
        for y in (-37, 37):
            m.box(*sorted((x, x + sg * 3)), y - 6, y + 6, 32, 43, 'mc_mat_farola_housing')
            m.box(*sorted((x, x + sg * 3.6)), y - 4.5, y + 4.5, 33.5, 41.5, WHITE if sg > 0 else 'mc_mat_nacional_naranja')
    for z in (28, 32, 36, 40, 44):                                         # rejilla del motor
        m.box(L, L + 1.6, -24, 24, z, z + 2, DARK)
    m.box(L, L + 1.6, -33, 33, 104.5, 118, DARK)                           # rotulo de destino
    m.text('VIMIANZO', lambda u0, u1, v0, v1, q: m.box(L + 1.6, L + 2.2, u0, u1, 106.5 + v0, 106.5 + v1, q), 1.95, AMBER)
    m.box(L - 34, L - 30, 8, 42, FLOOR, 60, DARK)                          # salpicadero, volante y asiento del conductor
    m.box(L - 44, L - 34, 20, 30, 58, 60, DARK)
    m.box(L - 70, L - 50, 14, 38, FLOOR, 48, DARK)
    m.box(L - 74, L - 70, 14, 38, 48, 78, DARK)
    for sg in (-1, 1):                                                     # asientos a los lados, pasillo de 34 u
        for i, x in enumerate(range(-180, 100, 40)):
            if sg < 0 and i == 4:
                continue                                                   # falta uno
            y0, y1 = sorted((sg * 17, sg * 44))
            m.box(x, x + 18, y0, y1, 44, 49, 'mc_mat_kart_hood')
            m.box(x + 2, x + 16, y0 + 8, y1 - 8, FLOOR, 44, STEEL)
            m.hexa([(x - 4, y0, 49), (x, y0, 49), (x, y1, 49), (x - 4, y1, 49),
                    (x - 8, y0, 76), (x - 5, y0, 76), (x - 5, y1, 76), (x - 8, y1, 76)], 'mc_mat_kart_hood')
    for x in (126, 30, -90):
        for y in (-15, 15):
            m.beam((x, y, FLOOR), (x, y, 121), 1.8, 1.8, YELLOW)
    for y in (-15, 15):
        m.beam((-170, y, 112), (150, y, 112), 1.6, 1.6, YELLOW)
    return m


def frame():
    p = CFG['porton']
    import numpy as np
    A = np.array(p['eje'], float)
    A /= np.hypot(*A)
    return np.array(p['centro'], float), A, np.array([A[1], -A[0]])


def ground(v):
    """Cota del suelo (u) en coordenadas (a, b) del porton."""
    import numpy as np
    c, A, B = frame()

    def g(a, b):
        q = (c + A * a + B * b) / G.M
        return float(v.z(np.array([q[0]]), np.array([q[1]]))[0]) * G.M
    return g


def base_z(v):
    return round(ground(v)(0, 0), 2)


def stop(v):
    """Camino, vallas, anden, marquesina, poste y farola. Coordenadas (a, b, z) -> (a, -b, z)."""
    m, r, g, z0 = Mesh(), random.Random(251225), ground(v), base_z(v)
    c, p, f = CFG['camino'], CFG['parada'], CFG['farola']

    def P(a, b, z):
        return (a, -b, z)

    def bx(a0, a1, b0, b1, z, z1, mat):
        m.box(a0, a1, -b1, -b0, z, z1, mat)

    h, (a0, a1), (b0, b1), top = c['ancho'] / 2, p['a'], p['b'], p['z'] - z0
    # camino de grava pegado al terreno
    bs = [c['b0'] + (b0 - c['b0']) * i / 16 for i in range(17)]
    edge = [[-h + 12 + r.uniform(-7, 5) for _ in bs], [h - 12 + r.uniform(-5, 7) for _ in bs]]
    lift = [.3 + .5 * (0 < i < 16) for i in range(17)]
    for i in range(16):
        for k in range(4):
            q = []
            for ii, kk in ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)):
                a = edge[0][ii] + (edge[1][ii] - edge[0][ii]) * kk / 4
                q.append(P(a, bs[ii], g(a, bs[ii]) - z0 + lift[ii] + .5 * (0 < kk < 4)))
            m.quad(q, GRAVEL, 79)
    bx(-40, 40, b0 - 13, b0, top - 14, top - 4, WDARK)                     # peldano al anden
    # anden: relleno, losas y bordillo
    bx(a0, a1, b0, b1, top - 30, top, SLAB)
    bx(a0, a1, b1 - 6, b1 + .5, top - 28, top + .6, WHITE)
    bx(a0, a1, b1 - 14, b1 - 9, top - 1, top + .4, YELLOW)

    def fence(p0, p1, tall):
        """Valla de tablones viejos entre dos puntos (a, b); tall = alto sobre el suelo."""
        ln = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        n = max(1, round(ln / 74))
        at = lambda t: (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t)
        zz = lambda q: max(g(*q) - z0, top if b0 - 1 <= q[1] <= b1 + 1 and a0 - 1 <= q[0] <= a1 + 1 else -99)
        for i in range(n + 1):
            q = at(i / n)
            z = zz(q)
            m.beam(P(*q, z - 16), P(q[0] + r.uniform(-1, 1), q[1] + r.uniform(-1, 1), z + tall + r.uniform(3, 10)), 5, 5, WDARK)
        for i in range(n):
            q0, q1 = at(i / n), at((i + 1) / n)
            z = 3.0
            while z < tall - 3:
                w = r.uniform(6.5, 9)
                if r.random() > .07:
                    d = r.uniform(-1.2, 1.2)
                    m.beam(P(*q0, zz(q0) + z + w / 2 + d), P(*q1, zz(q1) + z + w / 2 - d), 1.4, w, WDARK if r.random() < .35 else WOOD)
                z += w + r.uniform(.8, 2.2)

    t = c['alto_valla']
    for s in (-1, 1):
        fence((s * h, 8), (s * h, b0 + 4), t)
    fence((a0 + 3, b0 + 3), (-h, b0 + 3), t)
    fence((h, b0 + 3), (a1 - 3, b0 + 3), t)
    fence((a0 + 3, b0 + 3), (a0 + 3, b1 - 8), t)
    fence((a1 - 3, b0 + 3), (a1 - 3, b1 - 8), t)
    for x0, x1 in ((a0 + 3, p['puerta_a'][0]), (p['puerta_a'][1], a1 - 3)):   # barandilla del bordillo
        n = max(1, round((x1 - x0) / 60))
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            bx(x - 1.5, x + 1.5, b1 - 9.5, b1 - 6.5, top, top + 41, YELLOW)
        for z in (20, 39):
            bx(x0, x1, b1 - 9, b1 - 7, top + z, top + z + 3, YELLOW)
    # marquesina
    s0, s1, sb = 158, 312, b0 + 9
    for x in (s0, (s0 + s1) / 2, s1):
        bx(x - 2.5, x + 2.5, sb, sb + 5, top, top + 100, STEEL)
    for x in (s0, s1):
        bx(x - 2.5, x + 2.5, sb + 50, sb + 55, top, top + 92, STEEL)
    m.hexa([P(s0 - 10, sb + 68, top + 90), P(s1 + 10, sb + 68, top + 90), P(s1 + 10, sb - 4, top + 101), P(s0 - 10, sb - 4, top + 101),
            P(s0 - 10, sb + 68, top + 93), P(s1 + 10, sb + 68, top + 93), P(s1 + 10, sb - 4, top + 104), P(s0 - 10, sb - 4, top + 104)], CHAPA)
    z = top + 12
    while z < top + 84:
        w = r.uniform(7, 9.5)
        if r.random() > .12:
            m.beam(P(s0, sb + 6.5, z + w / 2 + r.uniform(-1, 1)), P(s1, sb + 6.5, z + w / 2 + r.uniform(-1, 1)), 1.4, w, r.choice((WOOD, WOOD, WDARK)))
        z += w + 1.2
    bx(s0 + 14, s1 - 14, sb + 13, sb + 30, top + 17, top + 20, WOOD)       # banco
    for x in (s0 + 26, s1 - 26):
        bx(x - 2, x + 2, sb + 14, sb + 29, top, top + 17, STEEL)
    # poste de la parada, con letras por las dos caras (se lee desde el camino y desde el autobus)
    pa, pb = -112, b1 - 26
    bx(pa - 1.5, pa + 1.5, pb - 1.5, pb + 1.5, top, top + 104, STEEL)
    bx(pa - 17, pa + 17, pb - .8, pb + .8, top + 78, top + 102, YELLOW)
    bx(pa - 15.5, pa + 15.5, pb - 1.1, pb + 1.1, top + 79.5, top + 100.5, WHITE)
    m.text('BUS', lambda u0, u1, v0, v1, q: bx(pa - u1, pa - u0, pb - 1.6, pb - 1.1, top + 84 + v0, top + 84 + v1, q), 2.4, DARK)
    m.text('BUS', lambda u0, u1, v0, v1, q: bx(pa + u0, pa + u1, pb + 1.1, pb + 1.6, top + 84 + v0, top + 84 + v1, q), 2.4, DARK)
    bx(pa - 8, pa + 8, pb - 2, pb + 2, top + 44, top + 66, WHITE)
    # farola vieja de madera
    fa, fb, fh = f['a'], f['b'], f['alto']
    m.beam(P(fa, fb, top - 4), P(fa + 2, fb, top + fh + 12), 6, 6, 'mc_mat_log_bark')
    m.beam(P(fa, fb, top + fh), P(fa, fb + 34, top + fh + 6), 2, 2, STEEL)
    m.beam(P(fa, fb, top + fh - 18), P(fa, fb + 18, top + fh + 2), 1.5, 1.5, STEEL)
    y = fb + 34
    m.hexa([P(fa - 9, y + 9, top + fh - 4), P(fa + 9, y + 9, top + fh - 4), P(fa + 9, y - 9, top + fh - 4), P(fa - 9, y - 9, top + fh - 4),
            P(fa - 3, y + 3, top + fh + 5), P(fa + 3, y + 3, top + fh + 5), P(fa + 3, y - 3, top + fh + 5), P(fa - 3, y - 3, top + fh + 5)], RUST)
    bx(fa - 3, fa + 3, y - 3, y + 3, top + fh - 8, top + fh - 4, 'mc_mat_farola_led_on')
    return m


def gate():
    """Hoja del porton: chapa ondulada remachada sobre tablones, con bastidor en Z."""
    m, r, p = Mesh(), random.Random(7), CFG['porton']
    w, h = p['ancho'] / 2 - 1.5, p['alto']
    x = 1.0
    while x < w - 3:
        d = min(r.uniform(7, 9.5), w - x)
        m.box(x, x + d - .6, -.8, .8, 3 + r.uniform(0, 3), h + r.uniform(-7, 5), WDARK if r.random() < .35 else WOOD)
        x += d
    for y0, y1 in ((-2.4, -.8), (.8, 2.4)):
        for z in (14, h - 20):
            m.box(1, w, y0, y1, z, z + 7, WDARK)
        y = (y0 + y1) / 2
        m.beam((4, y * 1.05, 21), (w - 4, y * 1.05, h - 20), 1.4, 6.5, WDARK)
        s = -1 if y < 0 else 1
        a, b = sorted((s * 2.4, s * 3.1))
        m.box(6, w - 5, a, b, 34, 74, CHAPA)                               # chapa clavada
        m.box(10, w - 16, *sorted((s * 3.1, s * 3.7)), 66, 84, RUST)
    for z in (17.5, h - 16.5):                                             # bisagras
        m.box(-2, 14, -3.4, 3.4, z - 2, z + 2, STEEL)
    m.box(w - 8, w - 3, -5, 5, 50, 55, STEEL)
    return m


def main():
    bo3 = '--no-bo3' not in sys.argv
    v = G.Vista(open(G.MAP_REPO, encoding='utf-8').read())
    new = {}
    for name, m in zip(MODELS, (bus(), stop(v), gate())):
        for root in ([G.REPO, G.BO3] if bo3 else [G.REPO]):
            d = os.path.join(root, 'model_export', 'zm_montecalo', G.FOLDER)
            os.makedirs(d, exist_ok=True)
            write_xmodel_bin(os.path.join(d, name + '.XMODEL_BIN'), m.v, m.t, m.mats, name, 'Generated by tools/entorno/gen_bus.py (zm_montecalo)')
        new[name] = G.XM_BLOCK.format(name=name, folder=G.FOLDER, mats=''.join(x + '\\r\\n' for x in m.mats))
        print('[MODELO] %s: %d verts, %d tris, %d materiales' % (name, len(m.v), len(m.t), len(m.mats)))
    G.put_gdt(new)


if __name__ == '__main__':
    main()
