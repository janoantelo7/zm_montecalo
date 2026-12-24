"""
gen_paddock_tents.py  (Entorno - boxes del Paddock: 4 carpas de lona vieja y remendada)
========================================================================================
Genera sin Blender (Python + numpy + xbin_write.py) `mc_bldg_box_west`, `mc_bldg_box_east` y
`mc_env_box_crates`. Diseno aprobado por Alvaro el 24-dic-2026 sobre una imagen de referencia:
lona blanca sucia con oxido y barro, costuras abiertas con hilos, rajas cosidas a mano, parches
de saco, postes dobles oxidados atados con cuerda y cajas viejas en el extremo oeste.

Se conservan de la version del 23-dic: origen en mundo (los misc_model no se mueven), 4 modulos de
191.25 x 208 u. (S 0..765, T -94..+114), alero a 130 u. del suelo y extremos oeste/este abiertos.
Cambia la cumbrera: 66 u. sobre el alero (antes 98).

Reglas de este modelo:
  - Carpa este (modulos 2 y 3): paredes SIN agujeros, solo parches y cosidos, para que no se vea la
    trasera de `power_switch` ni de Double Tap 2.
  - Hueco de Double Tap 2 (S 618..702, T -90..-33): nada por debajo de z 306. Se comprueba al generar.
  - Paredes, techo y faldones llevan malla por las dos caras con `cullFace Back` (sin z-fighting).

Texturas en `<BO3_ROOT>\\texture_assets\\zm_montecalo\\` (no van en Git: hay que generarlas en cada PC):
  mc_img_box_roof / _wall_n / _wall_s (2048x2048), _valance (2048x512), _frame (1024x1024); sufijos _c y _n
  (normal DirectX, verde hacia abajo).

Uso (tarda unos dos minutos y medio):
  uv run --offline --with numpy python tools\\entorno\\gen_paddock_tents.py [--only-textures] [--dry-run] [--no-bo3]
Las cajas y sus clips se colocan en el .map con `place_box_crates.py`.
"""
import argparse
import math
import os
import re
import struct
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from xbin_write import write_xmodel_bin  # noqa: E402
from place_kerbs import terrain_grid, ground_z  # noqa: E402

FOLDER = '02_edificios'
GDT = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
TEX_DIR = os.path.join(BO3, 'texture_assets', 'zm_montecalo')
MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')

SHEETS = ['roof', 'wall_n', 'wall_s', 'valance', 'frame']
MATS = ['mc_mat_box_' + n for n in SHEETS]
MAT_CRATE = 'mc_mat_box_crate'
M_ROOF, M_WALL_N, M_WALL_S, M_VAL, M_FRAME = range(5)
OLD_ASSETS = {'mc_%s_tent_%s' % (k, n) + ('_c' if k == 'img' else '') for k in ('img', 'mat')
              for n in ('roof', 'wall', 'wall_torn', 'valance', 'frame')}

ORIGIN = (105.20, -972.25)
YAW_DEG = -11.443
BL = 191.25                  # largo de cada modulo (4 = 765 u.)
TS, TN = -94.0, 114.0        # paredes sur y norte
EAVE = 130.0
DT_BOX = (618.0, 702.0, -90.0, -33.0, 180.13, 306.0)   # S0, S1, T0, T1, suelo, techo minimo libre

_raw = open(MAP_REPO, encoding='utf-8', newline='').read().replace('\r\n', '\n')
XS, YS, GR = terrain_grid(_raw)
del _raw


def st_to_xy(s, t):
    a = math.radians(YAW_DEG)
    c, n = math.cos(a), math.sin(a)
    return ORIGIN[0] + s * c - t * n, ORIGIN[1] + s * n + t * c


def ground(s, t):
    return float(ground_z(XS, YS, GR, *st_to_xy(s, t)))


def eave(s):
    return ground(s, 10.0) + EAVE


# --------------------------------------------------------------------------- pintura de la lona
LONA, PARCHE, HILO = (.80, .775, .715), (.52, .45, .34), (.05, .038, .028)
TOP, DR = 128.0, TN - TS
RISE = 66.0                                          # cumbrera mas baja que la actual (98), como en la referencia
OXIDO, BARRO = (.27, .135, .055), (.19, .135, .085)


class Lona:
    """Pintor de lona vieja en unidades de juego: color, alfa (rotos), relieve y desplazamiento."""
    P = 8
    def __init__(s, w, h, seed):
        s.w, s.h = w, h; s.W, s.H = int(w * s.P), int(h * s.P); s.R = np.random.RandomState(seed)
        s.Y, s.X = np.mgrid[0:s.H, 0:s.W].astype(np.float32) / s.P
        s.a = np.ones((s.H, s.W), np.float32); s.hgt = np.zeros_like(s.a); s.disp = np.zeros_like(s.a)
        n, f = s.fbm(55), s.fbm(7); s.c = np.array(LONA, np.float32)[None, None] * (.86 + .22 * n + .07 * f)[..., None]
        s.mix(np.clip((s.fbm(34) - .47) * 3.2, 0, 1) * .26, (.44, .36, .25))
        s.mix(np.clip((s.fbm(15) - .56) * 5, 0, 1) * .22, (.30, .23, .15))
        g = s.fbm(1.1); s.mix(np.clip((g - .60) * 7, 0, 1) * np.clip((s.fbm(28) - .54) * 6, 0, 1) * .38, (.17, .12, .075))
        # arrugas: crestas estiradas
        for sx, sy, am in ((16, 42, 2.6), (30, 11, 1.7), (7, 20, 1.0)):
            q = 1 - np.abs(2 * s.noise(sx, sy) * .7 + 2 * s.noise(sx / 2, sy / 2) * .3 - 1); s.hgt += am * q ** 3; s.mix(np.clip((q - .9) * 6, 0, 1) * .10, (.25, .19, .12))
        s.hgt += .25 * f
    def noise(s, sx, sy=None):
        sy = sy or sx
        g = s.R.rand(int(s.h / sy) + 3, int(s.w / sx) + 3).astype(np.float32)
        x, y = s.X / sx, s.Y / sy; i, j = y.astype(int), x.astype(int); fy, fx = y - i, x - j
        fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
        return (g[i, j] * (1 - fx) + g[i, j + 1] * fx) * (1 - fy) + (g[i + 1, j] * (1 - fx) + g[i + 1, j + 1] * fx) * fy
    def fbm(s, sc):
        return sum(.5 ** k * s.noise(sc / 2 ** k) for k in range(5)) / 1.9375
    def mix(s, m, col):
        m = np.clip(m, 0, 1)[..., None]; s.c = s.c * (1 - m) + np.array(col, np.float32) * m
    def seam(s, p0, p1, opens=(), thread=(.10, .08, .06), curl=1.0):
        p0, p1 = np.array(p0, float), np.array(p1, float); L = np.hypot(*(p1 - p0)); e = (p1 - p0) / L
        l = (s.X - p0[0]) * e[0] + (s.Y - p0[1]) * e[1]; d = -(s.X - p0[0]) * e[1] + (s.Y - p0[1]) * e[0]
        d = d + (s.noise(25) - .5) * 1.2
        on = (l > 0) & (l < L)
        s.hgt += on * 1.4 * np.exp(-(d / 1.5) ** 2); s.mix(on * np.exp(-(d / .35) ** 2) * .75, (.12, .09, .06))
        s.mix(on * np.exp(-(d / 3) ** 2) * .30, (.2, .15, .09))
        for k in (-1.3, 1.3):
            m = on & (np.abs(d - k) < .20) & ((l % 2.4) < 1.5); s.mix(m * .9, thread); s.hgt += m * .8
        for l0, l1, wd in opens:
            x = np.clip((l - l0) / (l1 - l0), 0, 1); r = on & (l > l0) & (l < l1)
            w = wd * np.sin(math.pi * x) ** .75 * (.8 + .4 * s.noise(7)) * .5 + (s.noise(.45) - .5) * .9 * (x * (1 - x) * 4)
            hole = r & (np.abs(d) < w)
            s.mix(r * np.exp(-np.clip(np.abs(d) - w, 0, 99) / 1.2) * .75, (.13, .09, .055))
            dots = r & (np.abs(np.abs(d) - w - 1.0) < .32) & ((l % 2.4) < .7); s.mix(dots, (.02, .02, .02))
            s.a[hole] = 0
            q = l0 + 3
            while q < l1 - 2:                        # hilos que aun aguantan o cuelgan
                sl = s.R.uniform(-.7, .7); keep = s.R.rand() < .62
                m = (np.abs(l - q - sl * d - .6 * np.sin(d)) < .17) & (np.abs(d) < w + 1.2) & r
                if not keep: m &= d > s.R.uniform(-.3, .5) * w
                s.a[m] = 1; s.mix(m, thread); q += s.R.uniform(2.2, 6.5)
            s.disp += curl * r * np.sin(math.pi * x) * np.exp(-np.clip(np.abs(d) - w, 0, 99) / 6) * wd * .7 * np.where(d > 0, 1, .45)
    def tear(s, pts, wd, curl=1.0):
        tot = sum(math.dist(a, b) for a, b in zip(pts, pts[1:])); acc = 0
        D = np.full_like(s.X, 99); T = np.zeros_like(s.X)
        jx, jy = (s.noise(6) - .5) * 5, (s.noise(6) - .5) * 5
        for a, b in zip(pts, pts[1:]):
            L = math.dist(a, b); ex, ey = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            l = np.clip((s.X + jx - a[0]) * ex + (s.Y + jy - a[1]) * ey, 0, L)
            d = np.hypot(s.X + jx - a[0] - l * ex, s.Y + jy - a[1] - l * ey); m = d < D
            D[m] = d[m]; T[m] = ((acc + l) / tot)[m]; acc += L
        w = wd * .5 * np.sin(math.pi * np.clip(T, .01, .99)) ** .8 + (s.noise(.5) - .5) * .9
        s.mix(np.exp(-np.clip(D - w, 0, 99) / 1.1) * .65, (.16, .11, .07)); s.a[(D < w)] = 0
        s.disp += curl * wd * .6 * np.exp(-np.clip(D - w, 0, 99) / 5)
    def patch(s, cx, cy, w, h, ang, col, thread=(.05, .04, .03), kind='', loose=False):
        c, n = math.cos(math.radians(ang)), math.sin(math.radians(ang)); x, y = s.X - cx, s.Y - cy
        wob = (s.noise(9) - .5) * 2.4; q = x * c + y * n; r = -x * n + y * c
        ex, ey = w / 2 - np.abs(q) + wob, h / 2 - np.abs(r) + wob; e = np.minimum(ex, ey); m = e > 0
        s.mix(((e <= 0) & (e > -2.5)) * .6 * np.exp(e / 1.1), (.05, .04, .03))
        n1 = .72 + .4 * s.fbm(18) + .16 * s.fbm(2); old = s.c.copy(); lum = old.mean(-1, keepdims=True) / .5
        pc = np.array(col, np.float32)[None, None] * n1[..., None] * np.clip(.55 + .45 * lum, .3, 1.2)
        if kind == 'cuadros':
            pc = pc * np.where((q % 7 < 3.5) ^ (r % 7 < 3.5), .55, 1.1)[..., None]
        if kind == 'saco': pc = pc * (1 + .30 * np.sin(q * 5) * np.sin(r * 5))[..., None]
        if kind == 'rayas': pc = pc * np.where(q % 12 < 6, .55, 1.15)[..., None]
        s.c[m] = pc[m]; s.a[m] = 1; s.hgt += np.clip(e * 1.5, 0, 1) * 1.6
        along = np.where(ex < ey, r, q); jit = s.R.uniform(.15, .45)
        big = (np.abs((along + jit * e) % 4.6 - 2.3) < .34) & (e > -1.9) & (e < 2.3)
        if loose: big &= ~((q > w * .12) & (r > 0)); s.disp += loose * m * np.clip(q / w + r / h, 0, 1) ** 1.5 * 9
        s.mix(big, thread); s.hgt += big * 1.5
        hol = (np.abs((along + jit * e) % 4.6 - 2.3) < .5) & (np.abs(e - 2.5) < .35); s.mix(hol * .9, (.02, .02, .02))
    def chorro(s, y0, k=.6, largo=45, col=OXIDO):    # goteo que baja desde una linea
        n = s.noise(2.6, 400) * .55 + s.noise(.9, 400) * .45; L = largo * (.25 + s.noise(5, 400))
        d = s.Y - y0; s.mix(np.clip((n - .50) * 5, 0, 1) * (d > 0) * np.exp(-np.clip(d, 0, 999) / L) * k, col)
        s.mix((d > -1) * np.exp(-np.clip(d, 0, 999) / 5) * k * .45 * (.4 + s.fbm(9)), col)
    def barro(s, k=.8, alto=.30):
        y = s.Y / s.h; s.mix(np.clip((y - 1 + alto) / alto + (s.fbm(20) - .5) * 1.1, 0, 1) ** 1.5 * k, BARRO)
        s.mix(np.clip((s.fbm(5) - .5) * 6, 0, 1) * np.clip((y - .86) / .14, 0, 1) * .45, (.10, .07, .04))
    def borde(s, k=.5, an=9):                        # mugre pegada a los postes
        e = np.minimum(s.X, s.w - s.X); s.mix(np.exp(-e / an) * k * (.35 + s.fbm(12)), (.33, .21, .11))
    def cosido(s, p0, p1, n):                        # raja vieja cerrada a mano con puntadas gordas
        p0, p1 = np.array(p0, float), np.array(p1, float); L = np.hypot(*(p1 - p0)); e = (p1 - p0) / L
        l = (s.X - p0[0]) * e[0] + (s.Y - p0[1]) * e[1]; d = -(s.X - p0[0]) * e[1] + (s.Y - p0[1]) * e[0] + (s.noise(6) - .5) * 2.4
        on = (l > 0) & (l < L); s.mix(on * np.exp(-(d / .45) ** 2), (.03, .022, .015)); s.mix(on * np.exp(-(d / 3.5) ** 2) * .4, (.2, .14, .08)); s.hgt -= on * 1.2 * np.exp(-(d / 1.4) ** 2)
        for i in range(n):
            q = (i + .5) / n * L + s.R.uniform(-.6, .6); sl = s.R.uniform(-.35, .35); m = (np.abs(l - q - sl * d) < .36) & (np.abs(d) < s.R.uniform(2.2, 3.6)); s.mix(m, HILO); s.hgt += m * 1.8
    def roto(s, cx, cy, r, curl=1.0):                # agujero pequeno en estrella con jirones
        gi = s.R.uniform(.9, 2.0); X, Y = s.X - cx + (s.noise(5) - .5) * r * .5, s.Y - cy + (s.noise(5) - .5) * r * .5
        X, Y = (X * math.cos(gi) + Y * math.sin(gi)) / 1.45, (-X * math.sin(gi) + Y * math.cos(gi)) / .62
        D = np.hypot(X, Y); an = (np.arctan2(Y, X) + math.pi) / (2 * math.pi); n = 13; v = .45 + .75 * s.R.rand(n) ** 2.2; v = np.append(v, v[0])
        lim = r * np.interp(an * n, range(n + 1), v) + (s.noise(.7) - .5) * 1.4 + (s.noise(2.5) - .5) * r * .4
        e = D - lim; s.mix(np.exp(-np.clip(e, 0, 99) / 2.0) * .7, (.15, .10, .06)); s.a[e < 0] = 0
        s.disp += curl * r * .45 * np.exp(-np.clip(e, 0, 99) / 4)
        for _ in range(5):
            t = s.R.uniform(0, math.pi); m = (np.abs((s.X - cx) * math.sin(t) - (s.Y - cy) * math.cos(t) - s.R.uniform(-.4, .4) * r + .5 * np.sin(s.Y)) < .16) & (e < 0) & (s.X > cx + s.R.uniform(-1, .2) * r); s.a[m] = 1; s.mix(m, (.30, .24, .16))
    def parche(s, cx, cy, w, h, ang, tono=1.0):
        s.patch(cx, cy, w, h, ang, tuple(c * tono for c in PARCHE), HILO, 'saco')


# Dibujo por modulo b y lado (+1 norte, -1 sur). Modulos 2 y 3 (carpa este): sin agujeros.
def wall_paint(sd, b):
    k = Lona(BL, TOP, 40 + 10 * (sd > 0) + b); m = BL / 2
    op = {(1, 0): [(96, 122, 5)], (-1, 1): [(20, 58, 6)], (-1, 0): [(74, 104, 5)]}.get((sd, b), [])
    k.seam((m, 0), (m, TOP), op, HILO); k.seam((0, TOP - 7), (BL, TOP - 7), [], HILO)
    k.chorro(9, .60, 26); k.barro(.62, .24); k.borde(.65)
    if sd > 0:
        if b == 0: k.cosido((62, 28), (59, 58), 6); k.roto(28, 108, 7); k.parche(138, 44, 25, 21, 5, .92); k.roto(166, 96, 5)
        if b == 1: k.parche(48, 58, 26, 32, 3, 1.05); k.parche(146, 60, 22, 26, -6, .85); k.roto(20, 104, 10); k.tear([(22, 92), (27, 76), (24, 66)], 5); k.tear([(120, 20), (128, 34)], 3)
        if b == 2: k.cosido((30, 24), (54, 30), 6); k.parche(140, 92, 24, 20, 7, .9); k.cosido((66, 84), (60, 108), 5)
        if b == 3: k.cosido((42, 30), (38, 62), 7); k.parche(150, 76, 26, 24, -5, 1.0); k.cosido((104, 96), (128, 101), 5)
    else:
        if b == 0: k.parche(50, 66, 28, 24, -4, 1.0); k.roto(158, 104, 8); k.cosido((132, 26), (136, 56), 6)
        if b == 1: k.roto(44, 98, 10); k.tear([(44, 90), (38, 72), (41, 62)], 5); k.parche(150, 50, 24, 30, 6, .88); k.roto(128, 28, 4)
        if b == 2: k.parche(58, 80, 30, 26, 4, .95); k.cosido((140, 34), (146, 66), 7)
        if b == 3: k.cosido((52, 40), (76, 46), 5); k.parche(132, 62, 22, 28, -7, 1.05)
    lim = TOP - 1.2 - 2.2 * k.noise(9) - 1.2 * k.noise(.8); k.a[k.Y > lim] = 0
    return k
def roof_paint(b):
    k = Lona(BL, DR, 300 + b); cx, cy = BL / 2, DR / 2; HL = math.hypot(cx, cy)
    x, y = (k.X - cx) / cx, (k.Y - cy) / cy; rr = np.maximum(np.abs(x), np.abs(y)); an = np.arctan2(y, x)
    ang = lambda n, sd: np.interp((an + math.pi) / (2 * math.pi) * n, range(n + 1), (lambda q: np.append(q, q[0]))(np.random.RandomState(sd).rand(n)))
    st = np.clip((ang(260, b) * .5 + ang(90, b + 9) * .5 - .48) * 4, 0, 1)
    k.mix(st * np.clip((rr - .15) * 1.3, 0, 1) * .24, (.36, .25, .14)); k.mix(np.clip((rr - .80) / .2 + (k.fbm(18) - .5) * .9, 0, 1) * .38, (.36, .235, .12))
    k.mix(np.exp(-np.hypot(x, y) / .06) * .6, (.26, .16, .08))
    for ex, ey in ((0, 0), (BL, 0), (BL, DR), (0, DR)): k.seam((cx, cy), (ex, ey), [], HILO)
    # y=0 norte
    if b == 0: k.parche(40, 104, 24, 40, 4, .85); k.cosido((118, 30), (140, 38), 5)
    if b == 1: k.parche(104, 42, 44, 24, -4, 1.0); k.parche(70, DR - 40, 26, 22, 8, .85)
    if b == 2: k.cosido((70, 30), (96, 40), 6); k.parche(120, DR - 36, 38, 24, 5, .95)
    if b == 3: k.parche(152, 116, 24, 34, -5, .95); k.parche(66, 34, 24, 20, 7, .8); k.cosido((80, DR - 34), (108, DR - 26), 6)
    return k


def lerp_tab(tab, u, v):
    n = tab.shape[0] - 1; i, j = min(int(v * n), n - 1), min(int(u * n), n - 1); a, c = v * n - i, u * n - j
    return (tab[i, j] * (1 - c) + tab[i, j + 1] * c) * (1 - a) + (tab[i + 1, j] * (1 - c) + tab[i + 1, j + 1] * c) * a


def valance_paint(b):
    k = Lona(BL, 18, 700 + b * 9); k.chorro(1, .5, 9); k.seam((0, 14.6), (BL, 14.6), [], HILO)
    k.mix(np.clip((k.Y - 12.5) / 4, 0, 1) * .55 * (.3 + k.fbm(8)), (.30, .19, .10)); k.borde(.5, 6)
    k.a[k.Y > 17.4 - 1.1 * k.noise(14) - .7 * k.noise(.8)] = 0
    for _ in range(2):
        x = k.R.uniform(14, BL - 14); k.tear([(x, 9), (x + k.R.uniform(-2, 2), 18.5)], k.R.uniform(1.2, 2.6))
    return k


def frame_paint():
    """Hoja comun: tubo oxidado (u 0-.25), cuerda (.25-.375), madera (.375-.6875), madera verde (.6875-1)."""
    k = Lona(128, 128, 901); f = k.fbm(10); g = k.fbm(2.2); c = np.empty_like(k.c); h = np.zeros_like(k.a); u = k.X / 128
    rust = np.clip((k.fbm(14) - .47) * 7, 0, 1)[..., None]
    c[:] = np.array((.52, .49, .43)) * (.7 + .5 * f)[..., None]; c = c * (1 - rust) + np.array((.44, .245, .125)) * (.6 + .8 * g)[..., None] * rust; h += rust[..., 0] * 1.5 + g
    r = (u >= .25) & (u < .375); tw = np.sin((k.X + k.Y) * 2.4); c[r] = (np.array((.44, .36, .25)) * (.75 + .25 * tw + .3 * (g - .5))[..., None])[r]; h[r] = (tw * 2)[r]
    grain = k.noise(.9, 30) * .6 + k.noise(2.4, 60) * .4
    for lo, hi, col in ((.375, .6875, (.50, .42, .31)), (.6875, 1.01, (.315, .335, .245))):
        m = (u >= lo) & (u < hi); chip = np.clip((k.fbm(5) - .60) * 9, 0, 1) if hi > 1 else np.zeros_like(u)
        w = np.array(col) * (.55 + .7 * grain + .25 * (f - .5))[..., None]; w = w * (1 - chip[..., None]) + np.array((.46, .39, .29)) * chip[..., None]; c[m] = w[m]; h[m] = (grain * 3 - chip)[m]
    k.c = c.astype(np.float32); k.hgt = h; k.a[:] = 1; return k


def shrink(a, h, w):
    """Reduccion por areas (H, W[, C]) -> (h, w[, C])."""
    def ax(m, n):
        L = m.shape[0]; e = np.linspace(0, L, n + 1); C = np.concatenate([np.zeros((1,) + m.shape[1:]), np.cumsum(m, 0, dtype=np.float64)])
        i = np.minimum(e.astype(int), L - 1); fr = (e - i).reshape((-1,) + (1,) * (m.ndim - 1)); q = C[i] * (1 - fr) + C[i + 1] * fr
        return np.diff(q, axis=0) / (L / n)
    return ax(ax(a, h).swapaxes(0, 1), w).swapaxes(0, 1)


CELLS = {  # hoja: (ancho, alto, columnas, filas)
    'roof': (2048, 2048, 2, 2), 'wall_n': (2048, 2048, 2, 2), 'wall_s': (2048, 2048, 2, 2),
    'valance': (2048, 512, 1, 4), 'frame': (1024, 1024, 1, 1)}


def paint_cell(job):
    sheet, b = job
    k = {'roof': lambda: roof_paint(b), 'wall_n': lambda: wall_paint(1, b), 'wall_s': lambda: wall_paint(-1, b),
         'valance': lambda: valance_paint(b), 'frame': frame_paint}[sheet]()
    W, H, C, R = CELLS[sheet]; w, h = W // C, H // R
    # el color de los agujeros se rellena con el del borde para que no salga halo en los mipmaps
    col = shrink(k.c * k.a[..., None], h, w); al = shrink(k.a, h, w); full = shrink(k.c, h, w)
    col = np.where(al[..., None] > .02, col / np.maximum(al, .02)[..., None], full * .5)
    z = shrink(k.hgt, h, w); gy, gx = np.gradient(z); gx *= w / k.w; gy *= h / k.h; q = .30
    n = np.stack([-gx * q, -gy * q, np.ones_like(z)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return sheet, b, np.clip(col, 0, 1) * 255, al * 255, (n * .5 + .5) * 255, k.disp[::4, ::4].copy(), (k.w, k.h)


def generate_textures(dry):
    jobs = [(s, b) for s, (_, _, c, r) in CELLS.items() for b in range(c * r)]
    with Pool(min(6, os.cpu_count() or 2)) as p:
        res = p.map(paint_cell, jobs, chunksize=1)
    disp = {}
    for s, (W, H, C, R) in CELLS.items():
        rgba = np.zeros((H, W, 4)); nm = np.zeros((H, W, 3)); w, h = W // C, H // R
        for sh, b, c, a, n, d, sz in res:
            if sh == s:
                y, x = b // C * h, b % C * w; rgba[y:y + h, x:x + w, :3] = c; rgba[y:y + h, x:x + w, 3] = a; nm[y:y + h, x:x + w] = n; disp[s, b] = (d, sz)
        if not dry:
            os.makedirs(TEX_DIR, exist_ok=True); base = os.path.join(TEX_DIR, 'mc_img_box_' + s)
            write_tif(base + '_n.tif', nm); write_tif(base + '_c.tif', rgba if s in ('wall_n', 'wall_s', 'valance') else rgba[..., :3])
    return disp


# --------------------------------------------------------------------------- malla
class Mesh:
    """Acumula en ejes locales (s, t, z de mundo) y pasa a mundo al anadir cada vertice."""
    def __init__(self):
        self.verts, self.tris, self.st = [], [], []

    def vert(self, p):
        x, y = st_to_xy(p[0], p[1]); self.verts.append((x, y, float(p[2]))); self.st.append(tuple(map(float, p))); return len(self.verts) - 1

    def grid(self, P, UV, mi, both=True, hips=False):
        """P (R, C, 3), UV (R, C, 2). La cara A mira hacia d/dc x d/dr; both anade la contraria.
        hips: la diagonal de cada cuadro sigue las cuatro aristas del techo (si no, salen en sierra)."""
        P = np.asarray(P, float); R, C = P.shape[:2]
        n = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
        a = math.radians(YAW_DEG); c, s = math.cos(a), math.sin(a); N = np.stack([n[..., 0] * c - n[..., 1] * s, n[..., 0] * s + n[..., 1] * c, n[..., 2]], -1)
        ix = [[self.vert(P[r, q]) for q in range(C)] for r in range(R)]
        k = lambda r, q, g: (ix[r][q], tuple(g * N[r, q]), tuple(UV[r][q]))
        for r in range(R - 1):
            for q in range(C - 1):
                A, B, D, E = (r, q), (r, q + 1), (r + 1, q + 1), (r + 1, q)     # A,B,D,E = antihorario visto desde +n
                alt = hips and (r < (R - 1) / 2) != (q < (C - 1) / 2)
                for tri in (((A, B, E), (B, D, E)) if alt else ((A, B, D), (A, D, E))):
                    if len({tuple(np.round(P[i], 3)) for i in tri}) < 3: continue
                    self.tris.append((mi, [k(*tri[0], 1), k(*tri[2], 1), k(*tri[1], 1)]))          # horario = convencion xbin
                    if both: self.tris.append((mi, [k(*tri[0], -1), k(*tri[1], -1), k(*tri[2], -1)]))

    def tube(self, pts, r, mi, u0, u1, sides=6, closed=False):
        pts = np.array(pts, float); d = np.gradient(pts, axis=0)
        if closed: d[0] = d[-1] = pts[1] - pts[-2]
        d /= np.linalg.norm(d, axis=1, keepdims=True); up = np.array((0, 0, 1.)) if abs(d[len(d) // 2][2]) < .9 else np.array((1., 0, 0))
        P, UV, L = [], [], 0.0
        for i, p in enumerate(pts):
            if i: L += np.linalg.norm(p - pts[i - 1])
            x = np.cross(up, d[i]); x /= np.linalg.norm(x); y = np.cross(d[i], x)
            P.append([p + r * (math.cos(q) * x + math.sin(q) * y) for q in np.linspace(0, 2 * math.pi, sides + 1)]); UV.append([(u0 + (u1 - u0) * j / sides, L / 64) for j in range(sides + 1)])
        self.grid(P, UV, mi, both=False)

    def box(self, c, size, a, mi, u0, u1, rnd):
        """Tabla: caja girada en planta, con la veta a lo largo del lado mayor."""
        ca, sa = math.cos(a), math.sin(a); hx = [q / 2 for q in size]; off = rnd.uniform(0, 1); long = int(np.argmax(size)); ut = rnd.uniform(0, .5)
        for ax in range(3):
            for sg in (-1, 1):
                i, j = (ax + 1) % 3, (ax + 2) % 3
                if sg < 0: i, j = j, i
                q = []
                for si, sj in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    o = [0, 0, 0]; o[ax] = sg * hx[ax]; o[i] = si * hx[i]; o[j] = sj * hx[j]; q.append(o)
                g = long if ax != long else i; w = ({0, 1, 2} - {ax, g}).pop()
                uv = [(u0 + (u1 - u0) * min(.98, max(.02, ut + (o[w] + hx[w]) / 40)), off + o[g] / 64) for o in q]
                P = [(c[0] + o[0] * ca - o[1] * sa, c[1] + o[0] * sa + o[1] * ca, c[2] + o[2]) for o in q]
                self.grid([[P[0], P[1]], [P[3], P[2]]], [[uv[0], uv[1]], [uv[3], uv[2]]], mi, both=False)


STEEL, ROPE, WOOD, GREEN = (.01, .24), (.26, .37), (.385, .68), (.695, .99)


def cell_uv(sheet, b, u, v):
    W, H, C, R = CELLS[sheet]; mu, mv = 3.0 * C / W, 3.0 * R / H
    return (b % C + mu + (1 - 2 * mu) * u) / C, (b // C + mv + (1 - 2 * mv) * v) / R


def sample(disp, key, x, y):
    d, (w, h) = disp[key]; return float(d[min(d.shape[0] - 1, max(0, int(y / h * d.shape[0]))), min(d.shape[1] - 1, max(0, int(x / w * d.shape[1])))])


def build_half(bays, disp):
    m = Mesh(); tc = 10.0; DRH = (TN - TS) / 2
    for i in sorted({b + d for b in bays for d in (0, 1)}):      # postes dobles atados con cuerda
        if i == 2 and bays[0] == 2: continue                     # el poste comun va en la mitad oeste
        s = i * BL; ez = eave(s); rnd = np.random.RandomState(60 + i); rx = 4.6 if 0 < i < 4 else 2.4
        for t, sd in ((TS, -1), (TN, 1)):
            g0 = ground(s, t)
            for dx in ((-2.2, 2.2) if 0 < i < 4 else (0,)):
                b0 = rnd.uniform(-.7, .7); m.tube([(s + dx + b0 * math.sin(math.pi * q), t + sd * 1.6, g0 - 12 + q * (ez - g0 + 12)) for q in np.linspace(0, 1, 5)], 1.75, M_FRAME, *STEEL, sides=8)
            for z in (14, 44, 76, 104):
                m.tube([(s + rx * math.cos(q), t + sd * 1.6 + 2.6 * math.sin(q), g0 + z + rnd.uniform(-.4, .4) * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 11)], .8, M_FRAME, *ROPE, sides=4, closed=True)
        m.tube([(s, TS, ez - 1.5), (s, TN, ez - 1.5)], 1.5, M_FRAME, *STEEL)
    for b in bays:
        rnd = np.random.RandomState(11 + b); s0, s1 = b * BL, (b + 1) * BL; e0, e1 = eave(s0), eave(s1); sc = (s0 + s1) / 2; ec = (e0 + e1) / 2
        for t in (TS, TN): m.tube([(s0, t, e0 - 1.5), (s1, t, e1 - 1.5)], 1.5, M_FRAME, *STEEL)
        m.tube([(sc, tc, ec + 14), (sc, tc, ec + RISE - 1)], 1.4, M_FRAME, *STEEL)
        for s, e in ((s0, e0), (s1, e1)):
            for t in (TS, TN): m.tube([(s, t, e), (sc, tc, ec + 16)], .9, M_FRAME, *STEEL, sides=5)
        # techo a cuatro aguas
        n = 24; lump = rnd.uniform(-1, 1, (10, 10)); P, UV = [], []
        for r in range(n + 1):
            row, ur = [], []
            for c in range(n + 1):
                u, v = c / n, r / n; x, y = 2 * u - 1, 2 * v - 1; rr = max(abs(x), abs(y)); a = min(abs(x), abs(y)) / rr if rr > 1e-6 else 1
                S = sc + x * (BL / 2 + (1.5 if (b == 0 and x < 0) or (b == 3 and x > 0) else .4)); T = tc + y * (DRH + 4.5)
                z = RISE * (.80 * (1 - rr) + .20 * (1 - rr) ** 2.6) - 5.5 * math.sin(math.pi * rr) * (1 - a ** 2) + lerp_tab(lump, u, v) * 1.5 * math.sin(math.pi * rr)
                row.append((S, T, e0 + (S - s0) / BL * (e1 - e0) + 2 + z)); ur.append(cell_uv('roof', b, u, 1 - v))   # fila 0 de la textura = norte
            P.append(row); UV.append(ur)
        m.grid(P, UV, M_ROOF, hips=True)
        for t, sd in ((TS, -1), (TN, 1)):                        # paredes: dos panos por modulo
            sh = 'wall_n' if sd > 0 else 'wall_s'; nc, nr = 32, 12; P, UV = [], []; q1, q2 = rnd.uniform(0, 6, 2), rnd.uniform(.7, 1.2, 2); sw = sd > 0 and b == 2
            for r in range(nr + 1):
                fv = r / nr; row, ur = [], []
                for c in range(nc + 1):
                    f = c / nc; h = min(int(f * 2), 1); g = f * 2 - h; x = s0 + 1 + f * (BL - 2); g0 = ground(x, t); et = e0 + (x - s0) / BL * (e1 - e0) - 2; env = max(0, math.sin(math.pi * g)) ** .7
                    off = 3.6 * env * math.sin(math.pi * min(1, fv * .9 + .12)) * q2[h] + env * (1.5 * math.sin(2 * math.pi * (1.3 * g + fv) + q1[h]) + 1.1 * math.sin(2 * math.pi * (2.2 * g - 1.5 * fv) + 2 * q1[h])) * (.35 + .65 * fv)
                    if sw: off = max(off, 0)
                    lift = 3.2 * env * (.5 + .5 * math.sin(3 * g + q1[h])); row.append((x, t + sd * (max(off, -2.5) + min(6, sample(disp, (sh, b), f * BL, fv * TOP))), et - fv * (et - g0 - 1 - lift))); ur.append(cell_uv(sh, b, f, fv))
                P.append(row); UV.append(ur)
            m.grid(P, UV, M_WALL_N if sd > 0 else M_WALL_S)
        edges = [((s0, TS), (s1, TS), -1, b), ((s0, TN), (s1, TN), 1, (b + 2) % 4)] + ([((0, TS), (0, TN), -1, 1)] if b == 0 else []) + ([((4 * BL, TS), (4 * BL, TN), 1, 2)] if b == 3 else [])
        for ei, (p, q, sd, cell) in enumerate(edges):            # faldon recto con dobladillo
            P, UV = [], []; nc, nr = 24, 3; hp = rnd.uniform(0, 6)
            for r in range(nr + 1):
                row, ur = [], []; fr = r / nr
                for c in range(nc + 1):
                    f = c / nc; x = p[0] + f * (q[0] - p[0]); y = p[1] + f * (q[1] - p[1]); w = fr * (1.1 * math.sin(f * 23 + hp) + .3 * math.sin(f * 41 + hp)) + math.sin(math.pi * fr); dip = -1.6 * math.sin(math.pi * f) * fr
                    if ei < 2: ez = e0 + f * (e1 - e0); xx, yy = x, tc + sd * (DRH + 4.5 + w)
                    else: ez = e0 if b == 0 else e1; xx = x + sd * (1.5 + w); yy = tc + (y - tc) * (DRH + 4.5) / DRH
                    row.append((xx, yy, ez + 2 - 17 * fr + dip)); ur.append(cell_uv('valance', cell, f, fr))
                P.append(row); UV.append(ur)
            m.grid(P, UV, M_VAL)
    return m


# Cajas viejas del extremo oeste: (S, T, z sobre el suelo, ancho, fondo, alto, giro en ejes de carpa, madera).
# Fuera del pad del teletransporte (S 149..237) y dejando libre el paso T -94..+43.
CRATES = [(44, 74, 0, 40, 30, 30, .08, GREEN), (46, 75, 31, 30, 24, 17, -.12, WOOD), (17, 60, 0, 26, 22, 15, .3, WOOD),
          (84, 78, 0, 34, 28, 20, -.06, GREEN), (78, 53, 0, 28, 18, 14, .25, WOOD)]


def build_crates():
    m = Mesh(); rnd = np.random.RandomState(5)
    for s, t, z, w, d, h, a, uv in CRATES:
        g0 = min(ground(s + i * w / 2, t + j * d / 2) for i in (-1, 1) for j in (-1, 1)) + z - (1 if z == 0 else 0); ca, sa = math.cos(a), math.sin(a)
        def pl(x, y, zz, size): m.box((s + x * ca - y * sa, t + x * sa + y * ca, g0 + zz), size, a, 0, *uv, rnd)
        pl(0, 0, h / 2, (w - 2, d - 2, h - 1)); nb = max(2, round(h / 7))
        for i in range(nb):
            zz = (i + .5) * h / nb
            for q in (-1, 1): pl(0, q * d / 2, zz, (w, 1.2, h / nb - .8)); pl(q * w / 2, 0, zz, (1.2, d, h / nb - .8))
        for i in range(4): pl(0, (i - 1.5) * d / 4, h, (w + 1, d / 4 - .7, 1.2))
        for qx in (-1, 1):
            for qy in (-1, 1): pl(qx * (w / 2 - 2), qy * (d / 2 + .9), h / 2, (4, 1.2, h)); pl(qx * (w / 2 + .9), qy * (d / 2 - 2), h / 2, (1.2, 4, h))
    return m


def check_double_tap(m):
    """Altura mas baja de la malla sobre la huella de la maquina (rayos verticales cada 3 u.)."""
    s0, s1, t0, t1, zf, zmin = DT_BOX; V = np.array(m.st); I = np.array([[k[0] for k in f] for _, f in m.tris]); A, B, C = V[I[:, 0]], V[I[:, 1]], V[I[:, 2]]
    det = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); ok = np.abs(det) > 1e-6; A, B, C, det = A[ok], B[ok], C[ok], det[ok]; low = 1e9
    for s in np.arange(s0, s1 + .1, 3):
        for t in np.arange(t0, t1 + .1, 3):
            u = ((s - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (t - A[:, 1])) / det; v = ((B[:, 0] - A[:, 0]) * (t - A[:, 1]) - (s - A[:, 0]) * (B[:, 1] - A[:, 1])) / det
            k = (u >= 0) & (v >= 0) & (u + v <= 1); z = (A[:, 2] + u * (B[:, 2] - A[:, 2]) + v * (C[:, 2] - A[:, 2]))[k]; z = z[z > zf]; low = min(low, z.min() if len(z) else 1e9)
    if low < zmin: raise SystemExit('[ERROR] Double Tap 2: hay malla a z %.1f (minimo %.0f)' % (low, zmin))
    return low


# --------------------------------------------------------------------------- TIFF y GDT
def write_tif(path, arr):
    """TIFF sin comprimir de 8 bits, RGB o RGBA (alfa no premultiplicado)."""
    h, w, n = arr.shape; raw = np.clip(np.rint(arr), 0, 255).astype(np.uint8).tobytes(); ne = 9 + (n == 4); off = 8 + 2 + 12 * ne + 4
    e = [(256, 4, 1, w), (257, 4, 1, h), (258, 3, n, off), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, off + 2 * n), (277, 3, 1, n), (278, 4, 1, h), (279, 4, 1, len(raw))] + ([(338, 3, 1, 2)] if n == 4 else [])
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<2sHI', b'II', 42, 8) + struct.pack('<H', ne) + b''.join(struct.pack('<HHII', *x) for x in e) + struct.pack('<I', 0) + struct.pack('<%dH' % n, *[8] * n) + raw)


IMG_BLOCK = '''\t"{name}" ( "image.gdf" )
\t{{
\t\t"arabicUnsafe" "0"
\t\t"baseImage" "texture_assets\\\\zm_montecalo\\\\{name}.tif"
\t\t"clampU" "0"
\t\t"clampV" "0"
\t\t"colorSRGB" "0"
\t\t"compressionMethod" "{comp}"
\t\t"coreSemantic" "{core}"
\t\t"doNotResize" "0"
\t\t"forceStreaming" "0"
\t\t"fromAlpha" "0"
\t\t"germanUnsafe" "0"
\t\t"glossVarianceScale" "1"
\t\t"himipStreaming" "0"
\t\t"imageType" "Texture"
\t\t"japaneseUnsafe" "0"
\t\t"legallyApproved" "0"
\t\t"matureContent" "0"
\t\t"mipBase" "1/1"
\t\t"mipMask" ""
\t\t"mipMode" "Average"
\t\t"mipNorm" "0"
\t\t"noMipMaps" "0"
\t\t"noPicMip" "0"
\t\t"premulAlpha" "0"
\t\t"semantic" "{sem}"
\t\t"streamable" "1"
\t\t"textureAtlasColumnCount" "1"
\t\t"textureAtlasRowCount" "1"
\t\t"type" "image"
\t}}'''

MAT_BLOCK = '''\t"{name}" ( "material.gdf" )
\t{{
{alpha}\t\t"colorMap" "mc_img_box_{img}_c"
\t\t"cullFace" "Back"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "{typ}"
\t\t"normalMap" "mc_img_box_{img}_n"
\t\t"surfaceType" "{surf}"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''

XM_BLOCK = '''\t"{name}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "None"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\{folder}\\\\{name}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats}"
\t\t"noCastShadow" "0"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''


def update_gdt():
    raw = open(GDT, encoding='utf-8', newline='').read(); nl = '\r\n' if '\r\n' in raw else '\n'
    blocks = [(m.group(2), m.group(1)) for m in re.finditer(r'(\t"([^"]+)"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\})', raw.replace('\r\n', '\n'), re.S)]
    new = {}
    for s in SHEETS:
        al = s in ('wall_n', 'wall_s', 'valance')
        new['mc_img_box_%s_c' % s] = IMG_BLOCK.format(name='mc_img_box_%s_c' % s, comp='compressed high color' if al else 'compressed no alpha', core='sRGB3chAlpha', sem='diffuseMap')
        new['mc_img_box_%s_n' % s] = IMG_BLOCK.format(name='mc_img_box_%s_n' % s, comp='compressed', core='Normal', sem='normalMap')
        new['mc_mat_box_' + s] = MAT_BLOCK.format(name='mc_mat_box_' + s, img=s, alpha='\t\t"alphaTest" "GE128"\n' if al else '', typ='lit_alphatest' if al else 'lit', surf='metal' if s == 'frame' else 'cloth')
    new[MAT_CRATE] = MAT_BLOCK.format(name=MAT_CRATE, img='frame', alpha='', typ='lit', surf='wood')
    for n, ms in (('mc_bldg_box_west', MATS), ('mc_bldg_box_east', MATS), ('mc_env_box_crates', [MAT_CRATE])):
        new[n] = XM_BLOCK.format(name=n, folder=FOLDER, mats='\\r\\n'.join(ms) + '\\r\\n')
    seen = {n for n, _ in blocks}
    out = [new.get(n, b) for n, b in blocks if n not in OLD_ASSETS] + [b for n, b in new.items() if n not in seen]
    with open(GDT, 'w', encoding='utf-8', newline=nl) as fh:
        fh.write('{\n' + '\n'.join(out) + '\n}\n')
    return len(out)


def main():
    ap = argparse.ArgumentParser(description='Genera los boxes viejos del Paddock.')
    for o in ('--only-textures', '--dry-run', '--no-bo3'): ap.add_argument(o, action='store_true')
    a = ap.parse_args()
    disp = generate_textures(a.dry_run); print('[TEXTURAS] %d hojas (_c y _n) en %s' % (len(CELLS), TEX_DIR))
    if a.only_textures: return
    for name, m, mats in (('mc_bldg_box_west', build_half((0, 1), disp), MATS), ('mc_bldg_box_east', build_half((2, 3), disp), MATS), ('mc_env_box_crates', build_crates(), [MAT_CRATE])):
        z = [v[2] for v in m.verts]; print('[MODELO]   %s: %d verts, %d tris, Z=[%.1f, %.1f]' % (name, len(m.verts), len(m.tris), min(z), max(z)))
        if name.endswith('east'): print('[DT2]      hueco libre hasta z %.1f' % check_double_tap(m))
        if not a.dry_run:
            for root in ([REPO] if a.no_bo3 else [REPO, BO3]):
                dst = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER, name + '.XMODEL_BIN'); os.makedirs(os.path.dirname(dst), exist_ok=True); write_xmodel_bin(dst, m.verts, m.tris, mats, name)
    print('--dry-run: no se escriben archivos' if a.dry_run else '[GDT]      %d assets' % update_gdt())


if __name__ == '__main__':
    main()
