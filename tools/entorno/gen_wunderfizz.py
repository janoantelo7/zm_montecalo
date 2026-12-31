"""
gen_wunderfizz.py - maquina de bebidas aleatorias (Der Wunderfizz) de Montecalo. Solo necesita numpy.

Las Mod Tools traen el script de la Wunderfizz, pero no su modelo ni su prefab, asi que esta es propia: mueble de
chapa turquesa oxidada, laton, dos bobinas y una bola de cristal encima. El frente mira a -Y, como las perks de
serie (yaw = frente + 90). La mueve scripts/zm/_zm_montecalo_wunderfizz.gsc.

  mc_prop_wunderfizz_off   apagada (sin corriente)
  mc_prop_wunderfizz_on    bola, rotulo y hueco de la botella encendidos (materiales emisivos)

  python tools\\entorno\\gen_wunderfizz.py                    modelos (repo y raiz de BO3), GDT y texturas
  python tools\\entorno\\gen_wunderfizz.py --only-textures    solo los .tif (lo usa build_and_deploy.ps1)
  --out CARPETA    texturas en otra carpeta
El rotulo sale de wunderfizz_mascaras.npz (fuente Anton, licencia OFL).
"""
import argparse
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'tools', 'blender'))
import circuit_paint as P                                   # noqa: E402
from cartel_meta_texturas import write_tif                  # noqa: E402
from xbin_write import write_xmodel_bin                     # noqa: E402

PI2 = 2 * math.pi
S = 2048
PPU = 16.0
# franjas del atlas (fila inicial, alto en px); la fila 0 es la de abajo
TEAL, BRASS, DARK, SIGN, MISC = (0, 1024), (1024, 256), (1280, 256), (1536, 256), (1792, 256)
BODY_H = 80.0                                               # u. de alto que cubre la franja turquesa
ORB_Z, ORB_R = 103.0, 12.5
ORB_HDR, SIGN_HDR = 3.0, 2.0                                # brillo (scaleRGB): si quema, bajar
MAT, ORB_ON, SIGN_ON = 'mc_mat_wfizz', 'mc_mat_wfizz_orb_on', 'mc_mat_wfizz_sign_on'
MODELS = ('mc_prop_wunderfizz_off', 'mc_prop_wunderfizz_on')


# --- texturas --------------------------------------------------------------
def cyl(h):
    """Coordenadas de ruido que casan en los bordes de U."""
    v, u = np.mgrid[0:h, 0:S].astype(np.float32)
    a = u / S * PI2
    r = S / PPU / PI2
    return u / PPU, v / PPU, np.stack([r * np.cos(a), r * np.sin(a), v / PPU], -1)


def aged(h, c1, c2, seed, thr, gloss, streak=.35):
    """Pintura o laton envejecido con oxido y churretes."""
    _, _, p = cyl(h)
    n1, n2, n3 = P.fbm(p, .09, seed, 5), P.fbm(p, .5, seed + 9, 4), P.fbm(p, 2.4, seed + 20, 3)
    st = P.fbm(p, 1.1, seed + 30, 4, (1, 1, .08))
    m = n1 * (.7 - streak) + n2 * .3 + st * streak
    r = P.smoothstep(thr, thr + .05, m)
    col = P.mix(P.lin(c1), P.lin(c2), n2) * (.85 + .25 * n3[..., None])
    col = P.mix(col, P.rust_col(p, seed + 40), r)
    return col, n3 * .5 - r * (.8 - n3 * .8), gloss - (gloss - .12) * r + (n3 - .5) * .08


def atlas():
    masks = np.load(os.path.join(HERE, 'wunderfizz_mascaras.npz'))
    parts = [aged(TEAL[1], '1f6a66', '2f8680', 3, .565, .55),
             aged(BRASS[1], '8d6a2c', 'b58d42', 103, .60, .62, .1),
             aged(DARK[1], '23262a', '34383c', 203, .60, .40, .1),
             aged(SIGN[1], '3a1713', '54211a', 303, .60, .45, .2),
             aged(MISC[1], '23262a', '34383c', 403, .66, .40, .1)]
    col = np.concatenate([a[0] for a in parts]); h = np.concatenate([a[1] for a in parts]); g = np.concatenate([a[2] for a in parts])
    # rotulo apagado: letras crema sobre granate
    k = sign_mask(masks)
    y0 = SIGN[0]
    wear = P.smoothstep(.62, .5, P.fbm(cyl(SIGN[1])[2], .8, 320, 4))
    col[y0:y0 + 256, :1024] = P.mix(col[y0:y0 + 256, :1024], P.lin('d9c79a') * .8, k * wear[:, :1024])
    h[y0:y0 + 256, :1024] += k * 1.5
    # MISC: 0..255 cristal de la bola apagada, 256..511 reloj, 512..767 chapa del precio
    y0 = MISC[0]
    v, u = np.mgrid[0:256, 0:256].astype(np.float32) / 255 * 2 - 1
    sw = P.fbm(np.stack([u * 3, v * 3, u * 0], -1), 1.0, 500, 4)
    col[y0:, :256] = P.mix(P.lin('10262e'), P.lin('3c6672'), sw)
    h[y0:, :256] = 0
    g[y0:, :256] = .85
    r = np.hypot(u, v)
    dial = np.repeat(P.lin('cfc4a2')[None, None], 256, 0).repeat(256, 1) * (.8 + .3 * sw[..., None])
    ang = np.arctan2(v, u)
    tick = (r > .62) & (r < .82) & (np.abs(((ang / PI2 * 24) % 1) - .5) > .42)
    needle = (np.abs(u * .6 - v * .8) < .035) & (u * .8 + v * .6 > -.15) & (r < .7)
    dial[tick | needle | (r < .09)] = P.lin('1c1512')
    dial[(r > .62) & (r < .82) & (ang > -.6) & (ang < .5) & ~tick] = P.lin('8e2a1c')
    col[y0:, 256:512] = np.where((r < .9)[..., None], dial, col[y0:, 256:512])
    q = np.zeros((256, 256), np.float32)
    q[96:160] = masks['chapa'] / 255.0
    col[y0:, 512:768] = P.mix(P.lin('d9c79a')[None, None] * (.75 + .3 * sw[..., None]), P.lin('3a1713'), q)
    return np.clip(col, 0, 1), h, np.clip(g, 0, 1)


def sign_mask(masks):
    k = np.zeros((256, 1024), np.float32)
    k[40:216] = masks['rotulo'] / 255.0
    return k


def orb_on():
    """Rayos sobre azul electrico; repite en U."""
    n = 512
    v, u = np.mgrid[0:n, 0:n].astype(np.float32) / n
    a = u * PI2
    p = np.stack([np.cos(a) * 1.3, np.sin(a) * 1.3, v * 3], -1)
    glow = P.fbm(p, 1.0, 700, 4)
    col = P.mix(P.lin('06203a'), P.lin('1d6fb0'), P.smoothstep(.3, .75, glow))
    for s in range(3):
        d = np.abs(P.fbm(p, 1.6, 720 + 11 * s, 5) - .5)
        col = col + P.lin('6fd0ff') * np.exp(-d * 60)[..., None] * .55 + np.exp(-d * 220)[..., None] * .8
    return np.clip(col, 0, 1)


def sign_on():
    k = sign_mask(np.load(os.path.join(HERE, 'wunderfizz_mascaras.npz')))
    halo = k
    for _ in range(3):
        for ax in (0, 1):
            halo = sum(np.roll(halo, i, ax) for i in range(-9, 10, 3)) / 7
    return np.clip(P.lin('230b08') + halo[..., None] * P.lin('b04a18') * .7 + k[..., None] * P.lin('ffd890'), 0, 1)


def textures(out):
    os.makedirs(out, exist_ok=True)
    c, h, g = atlas()
    n = P.normal(h, 2.0)
    n[..., 1] = 1 - n[..., 1]                                # BO3 usa DirectX: verde hacia abajo
    for name, a in (('mc_img_wfizz_c', c), ('mc_img_wfizz_n', n), ('mc_img_wfizz_g', g), ('mc_img_wfizz_orb_on_c', orb_on()),
                    ('mc_img_wfizz_sign_on_c', sign_on())):
        write_tif(os.path.join(out, name + '.tif'), np.clip(a, 0, 1))
        print('[TEXTURA]', name + '.tif', a.shape[1], 'x', a.shape[0])


# --- malla -----------------------------------------------------------------
class Mesh:
    """Caras antihorarias vistas desde fuera; UV con la V hacia arriba (se invierten al exportar)."""

    def __init__(self):
        self.v, self.t = [], []

    def face(self, pts, uvs, mat=MAT, nrm=None):
        i = len(self.v)
        self.v += [tuple(p) for p in pts]
        if nrm is None:
            a, b, c = (np.array(pts[k], float) for k in range(3))
            n = np.cross(b - a, c - a)
            nrm = [n / np.linalg.norm(n)] * len(pts)
        for k in range(1, len(pts) - 1):
            self.t.append((mat, [(i + q, tuple(nrm[q]), tuple(uvs[q])) for q in (0, k, k + 1)]))

    def flat(self, pts, strip, mat=MAT):
        """Proyeccion plana sobre una franja del atlas."""
        q = np.array(pts, float)
        n = np.cross(q[1] - q[0], q[2] - q[0]); n /= np.linalg.norm(n)
        up = np.array([0, 0, 1.0]) if abs(n[2]) < .9 else np.array([0, 1.0, 0])
        right = np.cross(up, n); right /= np.linalg.norm(right); up = np.cross(n, right)
        a, b = q @ right, q @ up
        y0, h = strip
        if strip is TEAL and abs(n[2]) < .9:
            vv = y0 + 6 + b / BODY_H * (h - 12)
        else:
            span = max(b.max() - b.min(), 1e-3); k = min(PPU, (h - 16) / span)
            vv = y0 + 8 + (b - b.min()) * k
        self.face(pts, list(zip(a * PPU / S, vv / S)), mat)

    def prism(self, poly, z0, z1, strip, bevel=0.0, top=True):
        """poligono (x, y) antihorario extruido en Z, con bisel arriba."""
        n = len(poly)
        c = np.mean(poly, 0)

        def ring(z, d):
            return [(x - d * np.sign(x - c[0]), y - d * np.sign(y - c[1]), z) for x, y in poly]
        rs = [ring(z0, 0), ring(z1 - bevel, 0)] + ([ring(z1, bevel)] if bevel else [])
        for a, b in zip(rs, rs[1:]):
            for k in range(n):
                self.flat([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]], strip)
        if top:
            self.flat(rs[-1], strip)

    def box(self, x0, x1, y0, y1, z0, z1, strip, bevel=0.0):
        self.prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, strip, bevel)
        self.flat([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], strip)

    def lathe(self, cx, cy, prof, strip, seg=20, uvbox=None, mat=MAT):
        """prof [(r, z)] de abajo a arriba. uvbox (u0, u1, v0, v1) en 0..1 sustituye a la franja."""
        L = [0.0]
        for a, b in zip(prof, prof[1:]):
            L.append(L[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        if uvbox is None:
            y0, h = strip
            rm = max(r for r, _ in prof)
            uvbox = (0, max(1, round(PI2 * rm * PPU / S * 8)) / 8, (y0 + 8) / S, (y0 + 8 + min(h - 16, L[-1] * PPU)) / S)
        u0, u1, v0, v1 = uvbox
        # normales suaves por punto del perfil, partidas en las aristas vivas
        segs = [((b[1] - a[1]), -(b[0] - a[0])) for a, b in zip(prof, prof[1:])]
        segs = [(x / math.hypot(x, z), z / math.hypot(x, z)) for x, z in segs]

        def nr(i, j):
            o = j - 1 if i == j else j + 1
            if 0 <= o < len(segs) and segs[j][0] * segs[o][0] + segs[j][1] * segs[o][1] > .75:
                x, z = segs[j][0] + segs[o][0], segs[j][1] + segs[o][1]
                m = math.hypot(x, z)
                return x / m, z / m
            return segs[j]
        for j in range(len(prof) - 1):
            (r0, z0), (r1, z1) = prof[j], prof[j + 1]
            n0, n1 = nr(j, j), nr(j + 1, j)
            for k in range(seg):
                a, b = PI2 * k / seg, PI2 * (k + 1) / seg
                ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
                ua, ub = u0 + (u1 - u0) * k / seg, u0 + (u1 - u0) * (k + 1) / seg
                va, vb = v0 + (v1 - v0) * L[j] / L[-1], v0 + (v1 - v0) * L[j + 1] / L[-1]
                q = [((cx + r0 * ca, cy + r0 * sa, z0), (ua, va), (n0[0] * ca, n0[0] * sa, n0[1])),
                     ((cx + r0 * cb, cy + r0 * sb, z0), (ub, va), (n0[0] * cb, n0[0] * sb, n0[1])),
                     ((cx + r1 * cb, cy + r1 * sb, z1), (ub, vb), (n1[0] * cb, n1[0] * sb, n1[1])),
                     ((cx + r1 * ca, cy + r1 * sa, z1), (ua, vb), (n1[0] * ca, n1[0] * sa, n1[1]))]
                if r0 < 1e-3:
                    q.pop(1)
                elif r1 < 1e-3:
                    q.pop(2)
                self.face([x[0] for x in q], [x[1] for x in q], mat, [x[2] for x in q])

    def tube(self, pts, r, strip, seg=8):
        pts = [np.array(p, float) for p in pts]
        rings = []
        for i, p in enumerate(pts):
            d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; d /= np.linalg.norm(d)
            ref = np.array([1.0, 0, 0]) if abs(d[0]) < .8 else np.array([0, 1.0, 0])
            a = np.cross(d, ref); a /= np.linalg.norm(a); b = np.cross(d, a)
            rings.append([(p + (a * math.cos(PI2 * k / seg) + b * math.sin(PI2 * k / seg)) * r, a * math.cos(PI2 * k / seg) + b * math.sin(PI2 * k / seg))
                          for k in range(seg)])
        y0 = strip[0] + 12
        t = 0.0
        for i in range(len(pts) - 1):
            t1 = t + np.linalg.norm(pts[i + 1] - pts[i]) * PPU / S
            for k in range(seg):
                n = (k + 1) % seg
                q = [rings[i][k], rings[i][n], rings[i + 1][n], rings[i + 1][k]]
                va, vb = (y0 + k * 12) / S, (y0 + (k + 1) * 12) / S
                self.face([x[0] for x in q], [(t, va), (t, vb), (t1, vb), (t1, va)], MAT, [x[1] for x in q])
            t = t1

    def disc(self, x, z, y, r, uv, seg=20, depth=1.2):
        """Reloj en el frente (mira a -Y) con aro de laton."""
        ring = [(x + r * math.cos(PI2 * k / seg), z + r * math.sin(PI2 * k / seg)) for k in range(seg)]
        cu, cv, ru = uv
        self.face([(px, y - depth, pz) for px, pz in ring], [(cu + ru * (px - x) / r, cv + ru * (pz - z) / r) for px, pz in ring])
        for k in range(seg):
            a, b = ring[k], ring[(k + 1) % seg]
            o = [(x + (p[0] - x) * 1.18, z + (p[1] - z) * 1.18) for p in (a, b)]
            self.flat([(o[0][0], y - depth - .4, o[0][1]), (o[1][0], y - depth - .4, o[1][1]), (b[0], y - depth, b[1]), (a[0], y - depth, a[1])], BRASS)
            self.flat([(o[0][0], y, o[0][1]), (o[1][0], y, o[1][1]), (o[1][0], y - depth - .4, o[1][1]), (o[0][0], y - depth - .4, o[0][1])], BRASS)


def octagon(hx, y0, y1, c):
    return [(-hx + c, y0), (hx - c, y0), (hx, y0 + c), (hx, y1), (-hx, y1), (-hx, y0 + c)]


def build(on):
    m = Mesh()
    orb_mat = ORB_ON if on else MAT
    # zocalo y mueble
    m.prism(octagon(30, -22, 18, 5), 0, 5, DARK, 1)
    m.prism(octagon(28, -20, 18, 5), 5, 8, BRASS, .6)
    m.prism(octagon(25, -13, 17, 4), 8, 80, TEAL)
    # pilastras y marco del hueco de la botella
    for s in (-1, 1):
        x0, x1 = sorted((s * 13, s * 23))
        m.box(x0, x1, -18, -12, 8, 70, TEAL, .8)
        x0, x1 = sorted((s * 11.5, s * 13))
        m.box(x0, x1, -18.6, -12.5, 32, 68, BRASS, .3)
        for k in range(3):                                   # estrias
            x = s * (15.5 + 2.5 * k)
            m.box(x - .5, x + .5, -18.8, -17.8, 14, 64, BRASS)
    m.box(-13, 13, -18, -12, 8, 32, TEAL)
    m.box(-14, 14, -20.5, -12, 31, 33, BRASS, .5)
    m.box(-13, 13, -18, -12, 66, 70, TEAL)
    # fondo del hueco: luz azul con aro
    if on:
        m.face([(-11.5, -13.2, 33), (11.5, -13.2, 33), (11.5, -13.2, 66), (-11.5, -13.2, 66)], [(0, 0), (.6, 0), (.6, 1), (0, 1)], ORB_ON)
    else:
        m.flat([(-11.5, -13.2, 33), (11.5, -13.2, 33), (11.5, -13.2, 66), (-11.5, -13.2, 66)], DARK)
    # relojes y chapa del precio
    c = (MISC[0] + 128) / S
    m.disc(-6.5, 23, -18, 4.2, (384 / S, c, 115 / S))
    m.disc(6.5, 23, -18, 4.2, (384 / S, c, 115 / S))
    u0, u1, v0, v1 = 514 / S, 766 / S, (MISC[0] + 92) / S, (MISC[0] + 164) / S
    m.box(-7.4, 7.4, -18.8, -17.5, 11.4, 16.6, BRASS, .3)
    m.face([(-6.8, -18.9, 12), (6.8, -18.9, 12), (6.8, -18.9, 16), (-6.8, -18.9, 16)], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    # rotulo
    m.box(-27, 27, -20.5, -12, 69.5, 81.5, BRASS, .8)
    q = [(-25.8, -20.7, 70.6), (25.8, -20.7, 70.6), (25.8, -20.7, 80.4), (-25.8, -20.7, 80.4)]
    if on:
        m.face(q, [(0, .02), (1, .02), (1, .98), (0, .98)], SIGN_ON)
    else:
        m.face(q, [(0, (SIGN[0] + 6) / S), (.5, (SIGN[0] + 6) / S), (.5, (SIGN[0] + 250) / S), (0, (SIGN[0] + 250) / S)])
    # cornisa y pedestal de la bola
    m.prism(octagon(27, -16, 18, 5), 80, 83, BRASS, .6)
    m.prism(octagon(22, -11, 14, 5), 83, 86, DARK, .8)
    m.lathe(0, 1, [(13, 86), (13, 87), (10, 88.5), (8.5, 91), (10, 93), (10.4, 94), (7, 94.4)], BRASS, 24)
    n = 14
    prof = [(ORB_R * math.sin(math.pi * k / n), ORB_Z - ORB_R * math.cos(math.pi * k / n)) for k in range(n + 1)]
    prof[0] = (0.0, prof[0][1]); prof[-1] = (0.0, prof[-1][1])
    glass = (0, 2, 0, 1) if on else (4 / S, 252 / S, (MISC[0] + 4) / S, (MISC[0] + 252) / S)
    m.lathe(0, 1, prof, None, 24, glass, orb_mat)
    r = ORB_R + .7                                           # garras y corona
    for k in range(4):
        a = PI2 * (k + .5) / 4
        m.tube([(r * math.sin(t) * math.cos(a), 1 + r * math.sin(t) * math.sin(a), ORB_Z - r * math.cos(t)) for t in np.linspace(.75, 2.95, 9)], .7, BRASS, 6)
    m.lathe(0, 1, [(3.2, ORB_Z + 12.2), (3.2, ORB_Z + 13.4), (1.2, ORB_Z + 14.4), (.8, ORB_Z + 17), (0, ORB_Z + 17.6)], BRASS, 12)
    # bobinas de los hombros, con su cable a la bola
    for s in (-1, 1):
        x = s * 20
        prof = [(4.6, 83), (4.6, 85), (2.0, 85.6)]
        for k in range(5):
            z = 86.5 + 2.6 * k
            prof += [(2.0, z), (3.6, z + .5), (3.6, z + 1.3), (2.0, z + 1.8)]
        m.lathe(x, 0, prof + [(1.2, 100.5)], DARK, 14)
        ball = [(2.8 * math.sin(math.pi * k / 7), 102.6 - 2.8 * math.cos(math.pi * k / 7)) for k in range(8)]
        ball[0] = (0.0, ball[0][1]); ball[-1] = (0.0, ball[-1][1])
        m.lathe(x, 0, ball, BRASS, 14)
        m.tube([(s * 25, 5, 20), (s * 28, 5, 24), (s * 28.4, 5, 50), (s * 28.4, 5, 74), (s * 26.5, 5, 81)], 1.1, BRASS)
        m.tube([(s * 25, -4, 34), (s * 27.4, -4, 37), (s * 27.4, -4, 60), (s * 25, -4, 63)], .8, DARK)
    return m


def write_model(m, name):
    mats = sorted({t[0] for t in m.t})
    tris = [(mats.index(mat), [(i, n, (u, 1 - v)) for i, n, (u, v) in (f[0], f[2], f[1])]) for mat, f in m.t]   # BO3: horario
    rel = os.path.join('model_export', 'zm_montecalo', '04_props', name + '.XMODEL_BIN')
    for root in {REPO} | ({BO3} if os.path.isdir(os.path.join(BO3, 'model_export')) else set()):
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        write_xmodel_bin(os.path.join(root, rel), m.v, tris, mats, name)
    a = np.array(m.v)
    print('[MODELO]', name, len(m.v), 'verts', len(tris), 'tris', a.min(0).round(1), a.max(0).round(1), mats)
    return mats


# --- GDT -------------------------------------------------------------------
def block(name, gdf, kv):
    return '\t"%s" ( "%s" )\n\t{\n%s\t}\n' % (name, gdf, ''.join('\t\t"%s" "%s"\n' % x for x in sorted(kv.items())))


def clone(text, src, dst):
    """Copia un bloque de imagen del GDT con otro nombre."""
    b = re.search(r'\t"%s" \( "image.gdf" \)\n\t\{\n.*?\n\t\}\n' % re.escape(src), text, re.S).group(0)
    return b.replace(src, dst)


def gdt(mats_of):
    path = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
    with open(path, encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    s = raw.replace('\r\n', '\n')
    new = {'mc_img_wfizz_' + k: clone(s, 'mc_img_meta_trim_' + k, 'mc_img_wfizz_' + k) for k in 'cng'}
    for i in ('mc_img_wfizz_orb_on_c', 'mc_img_wfizz_sign_on_c'):
        new[i] = clone(s, 'mc_img_meta_trim_c', i)
    base = {'glossSurfaceType': '<custom>', 'materialCategory': 'Geometry', 'template': 'material.template', 'usage': '<not in editor>'}
    new[MAT] = block(MAT, 'material.gdf', dict(base, colorMap='mc_img_wfizz_c', normalMap='mc_img_wfizz_n', cosinePowerMap='mc_img_wfizz_g',
                                              materialType='lit', surfaceType='metal'))
    for n, i, hdr in ((ORB_ON, 'mc_img_wfizz_orb_on_c', ORB_HDR), (SIGN_ON, 'mc_img_wfizz_sign_on_c', SIGN_HDR)):
        new[n] = block(n, 'material.gdf', dict(base, colorMap=i, colorMap00=i, emissiveFalloff='0', materialType='lit_emissive',
                                              scaleRGB=str(hdr), surfaceType='glass', waterRoughness='0'))
    for n, mats in mats_of.items():
        new[n] = block(n, 'xmodel.gdf', {
            'BulletCollisionLOD': 'High', 'ShadowLOD': 'Auto', 'dropLOD': 'Auto', 'filename': 'zm_montecalo\\\\04_props\\\\%s.XMODEL_BIN' % n,
            'highLodDist': '0', 'lodPresets': 'custom', 'numLods': '4', 'autogenMediumLod': '1', 'autogenMediumLodPercent': '50',
            'autogenLowLod': '1', 'autogenLowLodPercent': '25', 'autogenLowestLod': '1', 'autogenLowestLodPercent': '10',
            'materials': ''.join(x + '\\r\\n' for x in mats), 'noCastShadow': '0', 'scale': '1', 'type': 'rigid'})
    pos = re.search(r'\t"mc_prop_copa_piston_plata" \( "xmodel.gdf" \)\n\t\{\n.*?\n\t\}\n', s, re.S).end()
    for n, b in new.items():
        old = re.search(r'\t"%s" \( "[^"]+" \)\n\t\{\n.*?\n\t\}\n' % re.escape(n), s, re.S)
        if old:
            s = s[:old.start()] + b + s[old.end():]
            pos = old.start() + len(b)
        else:
            s = s[:pos] + b + s[pos:]
            pos += len(b)
    if s.replace('\n', nl) != raw:
        with open(path, 'w', encoding='utf-8', newline='') as fh:
            fh.write(s.replace('\n', nl))
        print('[GDT] actualizado')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only-textures', action='store_true')
    ap.add_argument('--out', default=os.path.join(BO3, 'texture_assets', 'zm_montecalo'))
    a = ap.parse_args()
    if not a.only_textures:
        gdt({n: write_model(build(n.endswith('_on')), n) for n in MODELS})
    textures(a.out)


if __name__ == '__main__':
    main()
