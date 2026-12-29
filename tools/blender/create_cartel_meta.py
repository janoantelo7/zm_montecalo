"""
create_cartel_meta.py - portico de meta oxidado: letrero FINISH y videomarcador.

  mc_env_cartel_meta           columnas, viga, focos, cables (con LOD)
  mc_env_cartel_meta_paneles   letrero y pantalla apagados
  mc_env_cartel_meta_foco      el letrero alumbrado por el foco central (se ensena y se esconde por script)
  mc_env_cartel_meta_leds      la pantalla encendida, sin cifras
  mc_env_cartel_cifra_s0..9    cifras pequenas; _g0..9, las grandes de la ronda

Ejes del modelo: +X = hacia los karts que llegan, Y = a lo largo del portico, z = 0 en el asfalto. 1 u. = 1 u. de Radiant.
Las columnas caen en y = +-139 y miden 13 u., dentro de los clips de siempre. Paso libre: 112 u.

Uso (Blender 5.x o `pip install bpy`):
  blender -b --factory-startup --python create_cartel_meta.py -- --tex CARPETA --font Anton-Regular.ttf [--out CARPETA] [--shots 123] [--export]
  --tex     texturas ya generadas con tools/entorno/cartel_meta_texturas.py
  --export  escribe los XMODEL_BIN, los bloques del GDT y tools/entorno/cartel_meta_piezas.json
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "entorno")]
import cartel_meta_texturas as T  # noqa: E402
import create_circuit_props as C  # noqa: E402

C.P.STRIPS = T.STRIPS
V, opt = Vector, C.opt
C.TRIM = TRIM = "mc_mat_meta_trim"
PANEL, SCREEN, LENS = "mc_mat_meta_panel", "mc_mat_meta_screen", C.OFF
PANEL_ON, LENS_ON = "mc_mat_meta_panel_on", C.ON
NAME, BOARDS = "mc_env_cartel_meta", "mc_env_cartel_meta_paneles"
GLOW, LEDS, DIGIT = "mc_env_cartel_meta_foco", "mc_env_cartel_meta_leds", "mc_env_cartel_cifra"
LAMPS = (-92, 0, 112)
HALF = 139.0
SIGN_Z, SIGN_X = 190.0, 12.0          # base del letrero y plano de la chapa
SCR_Z, SCR_X = 119.0, 17.0            # base de la matriz LED y plano de los puntos
SCR_W, SCR_H = 200.0, 60.0
LED = SCR_W / T.LW                    # paso de la matriz: 1,25 u.
WIDE = 1.32                            # las letras de Anton, ensanchadas
LETTERS = [("F", 46.01), ("I", 78.71), ("N", 102.41), ("I", 140.28), ("S", 163.99), ("H", 199.95)]


class Build(C.Build):
    def __init__(self, seed):
        super().__init__(seed)

    def face(self, pts, uvs, mat=None):
        super().face(pts, uvs, mat or TRIM)


def wob(p, k, s=.045):
    return noise.noise(V(p) * s + V((3.1, 7.7, 1.3))) * k


def column(b, y, z1):
    """Torre de celosia de 13x13 u. sobre zapata de hormigon."""
    h = 5.6
    b.box((0, y, -9), (19, 19, 30), "plate", bevel=1.2)
    b.box((0, y, 6.7), (17, 17, 1.4), "rust", bevel=.25)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.tube([(sx * h, y + sy * h, 6), (sx * h, y + sy * h, z1)], 1.15, "steel" if sx * sy > 0 else "rust", 8)
            b.bolt((sx * 7.3, y + sy * 7.3, 7.4), (0, 0, 1), .8)
            b.box((sx * h, y + sy * h, 9.5), (3.6, .6, 5), "rust", bevel=.1)
    z, k, step = 12, 0, 16.0
    while z < z1 - 4:
        zz = min(z + step, z1 - 2)
        for s in (-1, 1):
            a = s if k % 2 else -s
            if b.rnd.random() > .06:
                b.tube([(s * h, y - a * h, z), (s * h, y + a * h, zz)], .6, "rust", 6, False)
            b.tube([(-a * h, y + s * h, z), (a * h, y + s * h, zz)], .6, "steel", 6, False)
            b.tube([(s * h, y - h, z), (s * h, y + h, z)], .6, "steel", 6, False)
            b.tube([(-h, y + s * h, z), (h, y + s * h, z)], .6, "rust", 6, False)
        z, k = zz, k + 1
    b.box((0, y, z1 + .5), (14.5, 14.5, 1.2), "rust", bevel=.2)


def beam(b, z, y0, y1, h=6.0, step=15.0, r=1.1):
    """Viga cajon de celosia entre columnas."""
    n = int(round((y1 - y0) / step))
    dy = (y1 - y0) / n
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.tube([(sx * h, y0 + (y1 - y0) * i / 6, z + sz * h - 1.2 * math.sin(math.pi * i / 6)) for i in range(7)], r,
                   "steel" if sz > 0 else "rust", 8)
    for i in range(n + 1):
        y = y0 + dy * i
        sag = -1.2 * math.sin(math.pi * i / n)
        for s in (-1, 1):
            b.tube([(s * h, y, z - h + sag), (s * h, y, z + h + sag)], .55, "rust", 6, False)
            b.tube([(-h, y, z + s * h + sag), (h, y, z + s * h + sag)], .55, "steel", 6, False)
            if i < n:
                a = 1 if i % 2 else -1
                b.tube([(s * h, y, z - a * h + sag), (s * h, y + dy, z + a * h + sag)], .55, "rust", 6, False)
        if i < n and i % 2:
            b.tube([(-h, y, z + h + sag), (h, y + dy, z + h + sag)], .55, "steel", 6, False)


def rect_uv(k, u, v):
    x, y, w, h = T.RECTS[k]
    return (x + u * T.PPU) / T.PW, (y + v * T.PPU) / T.PH


def sign_board(b):
    """Chapa del letrero en cuatro planchas abolladas, con una esquina arrancada y doblada."""
    W, H = T.SIGN_W, T.SIGN_H
    nz = 6

    def surf(u, v, j):
        x = SIGN_X + wob((u, v, 5), 1.5) + (.35 if j % 2 else 0)
        pull = max(0, (u - 246) / 26 + (10 - v) / 34)                    # esquina inferior: se despega y se enrolla
        if u > 238 and pull > 0:
            k = min(1.4, pull)
            x += 9 * k * k
            return V((x, u - W / 2 - 4.2 * k * k, SIGN_Z + v + 5.5 * k * k))
        x += 2.2 * max(0, 1 - math.hypot(u - 60, v - 38) / 17)           # golpes
        x -= 2.6 * max(0, 1 - math.hypot(u - 214, v - 27) / 19)
        return V((x, u - W / 2, SIGN_Z + v))
    for j in range(4):
        u0, u1 = W * j / 4 + .12, W * (j + 1) / 4 - .12
        nu = 9
        P = [[surf(u0 + (u1 - u0) * i / nu, H * k / nz, j) for k in range(nz + 1)] for i in range(nu + 1)]
        U = [[(u0 + (u1 - u0) * i / nu, H * k / nz) for k in range(nz + 1)] for i in range(nu + 1)]
        off = V((-.45, 0, 0))
        for i in range(nu):
            for k in range(nz):
                c = [(i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)]
                q = [P[a][e] for a, e in c]
                b.two(q, [rect_uv("front", *U[a][e]) for a, e in c], [p + off for p in q],
                      [rect_uv("back", W - U[a][e][0], U[a][e][1]) for a, e in c], PANEL)
        b.box((SIGN_X - 1.6, u0 - W / 2 + 1.2, SIGN_Z + H / 2), (2, 2.4, H - 2), "rust", bevel=.2)       # montante de la junta
    # marco de angular
    for z in (SIGN_Z - .3, SIGN_Z + H + .3):
        e = W / 2 - (24 if z < SIGN_Z + 5 else 0)
        b.bar((SIGN_X, -W / 2 - .8, z), (SIGN_X, e, z), 3.2, 1.3, "rust", bevel=.2)
    b.bar((SIGN_X + 5, W / 2 - 24, SIGN_Z - 1), (SIGN_X + 9, W / 2 - 3, SIGN_Z - 9), 3.0, 1.2, "rust", bevel=.2)     # trozo de marco doblado
    b.bar((SIGN_X, -W / 2 - .3, SIGN_Z), (SIGN_X, -W / 2 - .3, SIGN_Z + H), 3.2, 1.3, "rust", up=(0, 1, 0), bevel=.2)
    b.bar((SIGN_X, W / 2 + .3, SIGN_Z + 14), (SIGN_X, W / 2 + .3, SIGN_Z + H), 3.2, 1.3, "rust", up=(0, 1, 0), bevel=.2)
    # travesanos y tornapuntas por detras
    for z in (SIGN_Z + 12, SIGN_Z + 35):
        b.bar((SIGN_X - 3.4, -W / 2 + 3, z), (SIGN_X - 3.4, W / 2 - 5, z), 1.6, 3, "steel", bevel=.2)
    for y in (-118, -72, -24, 24, 72, 118):
        b.bar((4.8, y, SIGN_Z - 6), (4.8, y, SIGN_Z + H - 3), 2.4, 2.4, "steel" if y % 48 else "rust", up=(0, 1, 0), bevel=.25)
        b.tube([(-6, y, SIGN_Z - 5), (4.6, y, SIGN_Z + 34)], .8, "rust", 6)
        for z in (SIGN_Z + 12, SIGN_Z + 35):
            b.box((6.8, y, z), (3, 3.4, 3.4), "rust", bevel=.2)
    for u in range(4, 268, 22):
        for v in (2.4, H - 2.4):
            if b.rnd.random() > .15 and not (u > 238 and v < 10):
                p = surf(u, v, int(u // 68))
                b.bolt(p, (1, 0, 0), .75)


def bulbs(b):
    """Tiras de bombillas de feria encima y debajo del letrero; faltan muchas."""
    for z, up in ((SIGN_Z + T.SIGN_H + 2.6, 1), (SIGN_Z - 2.6, -1)):
        y = -130.0
        while y < (131 if up > 0 else 108):
            r = b.rnd.random()
            b.lathe([(1.25, 0), (1.25, 1.4), (.9, 1.5)], (SIGN_X + 1.2, y, z - up * 1.4), (.5, 0, up), 7, "dark", (False, True))
            if r > .38:
                q = V((.5, 0, up)).normalized()
                b.lathe([(.8, 0), (1.45, 1.0), (1.5, 1.8), (.9, 2.8), (.2, 3.1)], V((SIGN_X + 1.2, y, z - up * 1.4)) + q * 1.5, q, 7, "white", (False, True))
            y += 13.0


def glyph(ch):
    """Caras (triangulos) y contornos de una letra de Anton con 34 u. de alto; origen abajo a la izquierda."""
    cu = bpy.data.curves.new("g", "FONT")
    cu.font = FONT
    cu.body, cu.size, cu.resolution_u = ch, 1, 3
    ob = bpy.data.objects.new("g", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    vs = [v.co.copy() for v in me.vertices]
    fs = [tuple(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(ob)
    # soldar
    ids, new = {}, []
    remap = []
    for v in vs:
        k = (round(v.x, 5), round(v.y, 5))
        if k not in ids:
            ids[k] = len(new)
            new.append(v)
        remap.append(ids[k])
    fs = [tuple(remap[i] for i in f) for f in fs]
    if sum((new[f[1]] - new[f[0]]).cross(new[f[2]] - new[f[0]]).z for f in fs) < 0:
        fs = [f[::-1] for f in fs]
    ed = {}
    for f in fs:
        for i in range(len(f)):
            ed[(f[i], f[(i + 1) % len(f)])] = 1
    return new, fs, [e for e in ed if (e[1], e[0]) not in ed]


def letters(b):
    """Letras corporeas de chapa con separadores. La S se ha soltado y cuelga de un tornillo."""
    vH = glyph("H")[0]
    lo, hi = min(v.y for v in vH), max(v.y for v in vH)
    k = 34 / (hi - lo)
    v0, vh, hu = b.band("red")
    for n, (ch, x0) in enumerate(LETTERS):
        vs, fs, ed = glyph(ch)
        st = len(b.v)
        pts = [(x0 + v.x * k * WIDE, 6 + (v.y - lo) * k) for v in vs]
        cx, cy = sum(p[0] for p in pts) / len(pts), 23.0
        dep = 4.2
        xb = SIGN_X + 2.0

        def P(i, x, s=1.0):
            u, v = pts[i]
            return V((x + wob((u, v, 9 + n), .9, .08), u - T.SIGN_W / 2, SIGN_Z + v))
        for f in fs:
            b.face([P(i, xb + dep) for i in f], [rect_uv("letters", pts[i][0], pts[i][1] - 5) for i in f], PANEL)
            b.face([P(i, xb) for i in f[::-1]], [rect_uv("letters", pts[i][0], pts[i][1] - 5) for i in f[::-1]], PANEL)
        for i, j in ed:
            L = math.dist(pts[i], pts[j])
            s = (pts[i][0] + pts[i][1]) / 128
            b.face([P(i, xb), P(j, xb), P(j, xb + dep), P(i, xb + dep)],
                   [(s, v0 + vh * .1), (s + L / 128, v0 + vh * .1), (s + L / 128, v0 + vh * .5), (s, v0 + vh * .5)])
        if ch == "S":
            piv = V((SIGN_X + 3, cx - 9 - T.SIGN_W / 2, SIGN_Z + 37))
            R = Matrix.Translation(piv + V((1.5, 0, -3))) @ Matrix.Rotation(math.radians(-7), 4, "Y") @ Matrix.Rotation(math.radians(-17), 4, "X") @ Matrix.Translation(-piv)
            b.xform(lambda p: R @ p, st)
            b.bolt(piv + V((3.6, 0, -2)), (1, 0, 0), 1.1)
        else:
            for u, v in ((cx - 3, 12), (cx + 3, 34)):
                b.box((SIGN_X + 1, u - T.SIGN_W / 2, SIGN_Z + v), (2.4, 1.2, 1.2), "rust", bevel=0)
            if n == 1:                                                   # la primera I, algo torcida
                R = Matrix.Translation((0, cx - T.SIGN_W / 2, SIGN_Z + 40)) @ Matrix.Rotation(math.radians(3.5), 4, "X") @ Matrix.Translation((0, -cx + T.SIGN_W / 2, -SIGN_Z - 40))
                b.xform(lambda p: R @ p, st)


def glow_front(b):
    """Letrero alumbrado: copia de la chapa y de las letras 0,35 u. por delante, con la luz del foco pintada."""
    d = V((.35, 0, 0))
    W, H = T.SIGN_W, T.SIGN_H
    s = Build(35)
    sign_board(s)
    letters(s)
    x0, y0, w, h = T.RECTS["back"]
    k = s.mats.index(PANEL)
    for f, uv, m in zip(s.f, s.uv, s.m):
        if m != k or any(y0 / T.PH <= q[1] <= (y0 + h) / T.PH for q in uv):          # fuera el reverso y el marco
            continue
        p = [s.v[i] for i in f]
        if (p[1] - p[0]).cross(p[2] - p[0]).x < 0:                                   # y la cara trasera de las letras
            continue
        b.face([q + d for q in p], uv, PANEL_ON)


def digit(b, n, size):
    """Cifra suelta: origen en el centro, mira a +X."""
    x, y, w, h = T.digit_rect(n, size)
    hw, hh = w / T.LP * LED / 2, h / T.LP * LED / 2
    b.face([(0, -hw, -hh), (0, hw, -hh), (0, hw, hh), (0, -hw, hh)],
           [scr_uv(x, y), scr_uv(x + w, y), scr_uv(x + w, y + h), scr_uv(x, y + h)], SCREEN)


def digit_pos(field, i):
    """Centro de la cifra i (0 = unidades) de un campo de T.FIELDS, en ejes del modelo."""
    x, y, n, s, _ = T.FIELDS[field]
    return V((SCR_X + 1.1, -SCR_W / 2 + (x + 6 * s * (n - 1 - i) + 3 * s) * LED, SCR_Z + SCR_H - (y + (7 * s + 1) / 2) * LED))


def scr_uv(x, y):
    return x / T.SW, y / T.SH


def module(b, c, r, dead=False, M=None, on=False):
    """Modulo LED de 40x30 u.; c = columna 0..4 de izquierda a derecha, r = fila 0..1 desde arriba."""
    st = len(b.v)
    w, h = SCR_W / 5, SCR_H / 2
    y0, z0 = -SCR_W / 2 + c * w, SCR_Z + (1 - r) * h
    x, y, _, _ = T.SCREEN
    px, py = (x + c * 32 * T.LP, y + (1 - r) * 24 * T.LP) if on else (T.DEAD if dead else T.OFF)[:2]
    g = .3
    pw, ph = 32 * T.LP, 24 * T.LP
    q = [(SCR_X, y0 + g, z0 + g), (SCR_X, y0 + w - g, z0 + g), (SCR_X, y0 + w - g, z0 + h - g), (SCR_X, y0 + g, z0 + h - g)]
    e = 2
    b.face(q, [scr_uv(px + e, py + e), scr_uv(px + pw - e, py + e), scr_uv(px + pw - e, py + ph - e), scr_uv(px + e, py + ph - e)], SCREEN)
    if on:                                                              # solo la cara encendida, por delante de la apagada
        b.xform(lambda p: p + V((.35, 0, 0)), st)
        return
    b.box((SCR_X - 1.85, y0 + w / 2, z0 + h / 2), (3.6, w - g, h - g), "dark", bevel=.15)
    # caja trasera con aletas y asas
    b.box((SCR_X - 6.2, y0 + w / 2, z0 + h / 2), (5.2, w - 5, h - 5), "steel" if (c + r) % 3 else "rust", bevel=.6)
    for i in range(5):
        b.box((SCR_X - 9.1, y0 + w / 2 - 5, z0 + h / 2 - 7 + i * 3.4), (.8, w * .48, .9), "dark", bevel=0)
    b.tube([(SCR_X - 8.6, y0 + w - 8, z0 + 8), (SCR_X - 11, y0 + w - 8, z0 + 10), (SCR_X - 11, y0 + w - 8, z0 + 19), (SCR_X - 8.6, y0 + w - 8, z0 + 21)], .45, "rust", 6)
    if M:
        b.xform(lambda p: M @ p, st)


def cable(b, a, c, sag, r=.45, n=8, strip="dark"):
    a, c = V(a), V(c)
    b.tube([a.lerp(c, i / n) + V((b.rnd.uniform(-.5, .5), 0, -sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)], r, strip, 6)


def screen(b):
    w, h = SCR_W / 5, SCR_H / 2
    for c in range(5):
        for r in range(2):
            if (c, r) == (3, 1):                                        # hueco: modulo arrancado
                continue
            M = None
            if (c, r) == (4, 1):                                        # colgando de la esquina superior izquierda
                p = V((SCR_X, SCR_W / 2 - w + 2, SCR_Z + h - 2))
                M = Matrix.Translation(p + V((1.6, 0, -.6))) @ Matrix.Rotation(math.radians(-6), 4, "Y") @ Matrix.Rotation(math.radians(-6.5), 4, "X") @ Matrix.Translation(-p)
            module(b, c, r, (c, r) == (4, 1), M)
    # interior del hueco: fondo, placa, fuente y cables sueltos
    y0, z0 = -SCR_W / 2 + 3 * w, SCR_Z
    b.box((SCR_X - 9, y0 + w / 2, z0 + h / 2), (.8, w, h), "rust", bevel=0)
    for z in (z0 + 1, z0 + h - 1):
        b.box((SCR_X - 5, y0 + w / 2, z), (8, w, 1.4), "rust", bevel=.1)
    b.box((SCR_X - 7.6, y0 + 12, z0 + 17), (2, 15, 11), "plate", bevel=.2)
    b.box((SCR_X - 7.0, y0 + 29, z0 + 18), (3.2, 9, 14), "dark", bevel=.3)
    for i in range(4):
        b.box((SCR_X - 5.3, y0 + 29, z0 + 13.5 + i * 3), (.4, 6.5, 1), "white", bevel=0)
    for i, (dy, ln, strip) in enumerate(((7, 13, "red"), (11, 17, "dark"), (14, 9, "white"), (25, 15, "dark"), (33, 11, "red"))):
        x = SCR_X - 5.5
        b.tube([(x, y0 + dy, z0 + 13), (x + 3, y0 + dy + 1, z0 + 10), (x + 5.8, y0 + dy + b.rnd.uniform(-2, 2), z0 + 5),
                (x + 6.6, y0 + dy + b.rnd.uniform(-3, 3), z0 + 11 - ln)], .38, strip, 6)
    # marco y visera
    X = SCR_X - 1.4
    a, t = SCR_W / 2 + 1.7, SCR_Z + SCR_H + 1.6
    b.bar((X, -a, t), (X, a, t), 6.5, 3, "rust", bevel=.3)
    b.bar((X, -a, SCR_Z - 1.6), (X, a, SCR_Z - 1.6), 6.5, 3, "rust", bevel=.3)
    for s in (-1, 1):
        b.bar((X, s * a, SCR_Z - 3), (X, s * a, t + 1.4), 6.5, 3, "rust", up=(0, 1, 0), bevel=.3)
    n = 10                                                             # visera de chapa ondulada por los golpes
    for i in range(n):
        q, uv = [], []
        v0, vh, _ = b.band("steel")
        for k, d in ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1)):
            y = -a - 1 + (2 * a + 2) * k / n
            q.append((X + 2 + 10 * d, y, t + 2 - 3.2 * d + d * wob((y, 3, 1), 3.4, .03) - (d * 6 if k == n else 0)))
            uv.append((y / 128, v0 + vh * (.2 + .33 * d)))
        b.two(q[::-1], uv[::-1], [V(p) + V((0, 0, .35)) for p in q[::-1]], uv[::-1], TRIM)
    # soportes a la viga y a las columnas
    for y in (-88, -44, 0, 44, 88):
        b.bar((SCR_X - 11, y, SCR_Z + 2), (SCR_X - 11, y, SCR_Z + SCR_H + 5), 2.4, 2.4, "rust", up=(0, 1, 0), bevel=.2)
        b.tube([(-6, y, SCR_Z + SCR_H + 1), (SCR_X - 11, y, SCR_Z + 22)], .8, "steel", 6)
    for z in (SCR_Z + 8, SCR_Z + 50):
        for s in (-1, 1):
            b.bar((SCR_X - 11, s * 86, z), (4, s * 134, z), 2.2, 2.2, "rust", bevel=.2)


def horn(b, c, yaw, pitch):
    """Altavoz de bocina."""
    st = len(b.v)
    b.lathe([(3, -9), (3.4, -8), (3.4, -4), (1.6, -3), (2, 0), (3.6, 4), (6.4, 8), (6.8, 8.2), (6.2, 7.6), (3, 3.4), (1.4, 0)], (0, 0, 0), (1, 0, 0), 14, "white", (True, True))
    b.bar((-4, 0, 0), (-4, 0, -8), 1.2, 2.4, "rust", up=(1, 0, 0), bevel=.1)
    M = Matrix.Translation(V(c)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(pitch), 4, "Y")
    b.xform(lambda p: M @ p, st)


def leds(b):
    for c in range(5):
        for r in range(2):
            if (c, r) not in ((3, 1), (4, 1)):
                module(b, c, r, on=True)


def extras(b):
    top = SIGN_Z + T.SIGN_H
    # focos muertos que alumbraban el letrero
    for y in LAMPS:
        if y < 100:
            b.tube([(-4, y, top - 6), (2, y, top + 9), (16, y, top + 15), (31, y, top + 13)], 1.0, "rust", 8)
            C.lamp(b, (33, y, top + 9), 48, 180, 5.6, LENS)
        else:                                                           # brazo vencido
            b.tube([(-4, y, top - 6), (3, y, top + 6), (17, y, top + 5), (26, y + 3, top - 7)], 1.0, "rust", 8)
            C.lamp(b, (28, y + 4, top - 15), 78, 200, 5.6, LENS)
    horn(b, (9, -112, 172), -16, 14)
    horn(b, (9, 113, 171), 12, 32)
    # escalera trasera, con peldanos perdidos
    x, y0 = -13.5, -HALF
    for s in (-1, 1):
        b.bar((x, y0 + s * 6.5, 10), (x, y0 + s * 6.5, top - 8), .9, 2.0, "rust", up=(1, 0, 0), bevel=.15)
    z, i = 18, 0
    while z < top - 12:
        if i not in (3, 8, 9, 15):
            b.tube([(x, y0 - 6.5, z), (x, y0 + 6.5, z)], .5, "steel", 6, False)
        elif i == 8:
            b.tube([(x, y0 - 6.5, z), (x - .5, y0 + 3, z - 8)], .5, "rust", 6)
        z, i = z + 11, i + 1
    for z in (30, 95, 160, 215):
        for s in (-1, 1):
            b.bar((x, y0 + s * 6.5, z), (-5.6, y0 + s * 5.6, z), 1.4, 1.4, "rust", bevel=.1)
    # cuadro electrico con la puerta abierta en la otra columna
    y1 = HALF
    b.box((-9.5, y1, 58), (6, 12, 18), "steel", bevel=.4)
    b.box((-12.55, y1, 58), (.3, 10.4, 16), "dark", bevel=0)
    for i in range(3):
        b.box((-13, y1 - 3 + i * 3, 61), (.9, 2, 4), "white", bevel=.1)
    b.bar((-12.6, y1 + 6, 58), (-22, y1 + 10.5, 58), 17, .5, "steel", up=(0, 0, 1), bevel=0)
    b.tube([(-9.5, y1, 67), (-9.5, y1, 110), (-9, y1 - 2, 128), (-7.5, y1 - 14, 136), (-2, 100, 138)], .9, "dark", 8)
    for a, c, s in (((-13, y1 - 3, 58), (-15, y1 - 6, 42), -3), ((-13, y1 + 1, 58), (-16, y1, 38), -4)):
        cable(b, a, c, s, .35, 5, "red" if s == -3 else "dark")
    # cables
    cable(b, (-7, -130, 178), (3, -60, 176), 15)
    cable(b, (3, -60, 176), (4, 30, 176), 12)
    cable(b, (-7, 132, 184), (2, 40, 178), 20, .55)
    cable(b, (6, 132, 205), (SCR_X - 8, 60, 165), 9, .4)
    b.tube([(6, -124, 184), (10, -121, 170), (13, -119, 150), (12, -120, 132), (14, -121, 121)], .5, "dark", 6)       # cable partido
    for d in (-1, 0, 1):
        b.tube([(14, -121, 121.5), (14.6 + d * .5, -121 + d * 1.2, 118)], .16, "red", 5)
    # barra de la visera suelta y chapa parche soldada por detras
    b.box((SIGN_X - 1.6, 43, SIGN_Z + 21), (.6, 30, 17), "plate", Matrix.Rotation(math.radians(8), 3, "X"), bevel=.1)


def frame(b):
    """Estructura: lo unico que puede perder detalle de lejos."""
    for y in (-HALF, HALF):
        column(b, y, SIGN_Z + T.SIGN_H - 2)
    beam(b, SIGN_Z - 6, -HALF + 6.5, HALF - 6.5)
    b.tube([(-5.6, -HALF, SIGN_Z + 42), (-5.6, HALF, SIGN_Z + 42)], 1.1, "rust", 8)
    bulbs(b)
    extras(b)


def boards(b):
    """Letrero y pantalla apagados. Sin LOD: las piezas encendidas van a 0,35 u. y tienen que casar siempre."""
    sign_board(b)
    letters(b)
    screen(b)


# --- vista previa -----------------------------------------------------------------
def mat(name, tex, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]

    name = name.replace("_on", "")

    def im(s, color):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(tex, name.replace("mc_mat_", "mc_img_") + s + ".tif"))
        n.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        return n.outputs[0]
    c = im("_c", True)
    nt.links.new(c, bs.inputs["Base Color"])
    if emit:
        bs.inputs["Roughness"].default_value = .45
        nt.links.new(im("_e", True), bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emit
        return m
    nm, sp, cb, inv, ig = (nt.nodes.new(k) for k in ("ShaderNodeNormalMap", "ShaderNodeSeparateColor", "ShaderNodeCombineColor", "ShaderNodeInvert", "ShaderNodeInvert"))
    nt.links.new(im("_n", False), sp.inputs[0])
    nt.links.new(sp.outputs[1], ig.inputs["Color"])
    nt.links.new(sp.outputs[0], cb.inputs[0])
    nt.links.new(ig.outputs[0], cb.inputs[1])
    nt.links.new(sp.outputs[2], cb.inputs[2])
    nt.links.new(cb.outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], bs.inputs["Normal"])
    nt.links.new(im("_g", False), inv.inputs["Color"])
    nt.links.new(inv.outputs[0], bs.inputs["Roughness"])
    return m


SHOTS = {
    "1_frente": ((520, -120, 66), (0, 0, 150), 34, "dia"),
    "2_noche": ((430, 150, 62), (0, 0, 140), 31, "noche"),
    "3_detras": ((-430, -170, 66), (0, 0, 150), 30, "dia"),
    "4_letrero": ((205, 95, 205), (0, 38, 212), 32, "dia"),
    "5_videomarcador": ((235, 60, 100), (0, 12, 152), 33, "noche"),
}


def lamp(col, kind, loc, tgt, e, color, **k):
    d = bpy.data.lights.new(kind, kind)
    d.energy, d.color = e, color
    for a, v in k.items():
        setattr(d, a, v)
    o = bpy.data.objects.new(kind, d)
    o.location = loc
    C.aim(o, tgt)
    col.objects.link(o)
    return o


def render(col, out, only, quick):
    sc = bpy.context.scene
    C.stage(col)
    C.TRIM = 'mc_mat_circuit_trim'                                      # la silueta usa el constructor original
    C.dummy(col, (70, -60, 0))
    C.TRIM = TRIM
    dia = [o for o in col.objects if o.type == "LIGHT"]
    for o in dia:
        o.data.energy = 2.6
        o.location = (700, -500, 800)
        C.aim(o, (0, 0, 100))
    dia.append(lamp(col, "SUN", (-700, 500, 600), (0, 0, 100), 1.6, (.8, .88, 1), angle=.3))
    warm = (1, .72, .42)
    noche = [lamp(col, "SPOT", (250, -260, 330), (0, -40, 130), 9e5, warm, spot_size=1.5, spot_blend=.6, shadow_soft_size=6),
             lamp(col, "SPOT", (-220, 230, 330), (0, 40, 130), 9e5, warm, spot_size=1.5, spot_blend=.6, shadow_soft_size=6),
             lamp(col, "SUN", (500, 700, 900), (0, 0, 100), .5, (.55, .7, 1), angle=.05)]
    bg = sc.world.node_tree.nodes["Background"]
    sc.render.engine = "CYCLES"
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1200
    sc.render.resolution_percentage = 40 if quick else 100
    sc.cycles.samples = 24 if quick else 40
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    for n, (loc, tgt, lens, mode) in SHOTS.items():
        if n[0] not in only:
            continue
        for o in dia:
            o.hide_render = mode != "dia"
        for o in noche:
            o.hide_render = mode != "noche"
        bg.inputs[1].default_value = 2.6 if mode == "dia" else .22
        sc.view_settings.exposure = .5 if mode == "dia" else .3
        cd = bpy.data.cameras.new(n)
        cd.lens, cd.clip_end = lens, 20000
        co = bpy.data.objects.new(n, cd)
        co.location = loc
        C.aim(co, tgt)
        col.objects.link(co)
        sc.camera = co
        sc.render.filepath = os.path.join(out, n + ".png")
        bpy.ops.render.render(write_still=True)
        print("[RENDER]", sc.render.filepath)


def main():
    global FONT
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    FONT = bpy.data.fonts.load(opt("--font"))
    tex = os.path.abspath(opt("--tex"))
    cols = {}
    for n in ("cartel", "previa"):
        cols[n] = bpy.data.collections.new(n)
        sc.collection.children.link(cols[n])
    lens = bpy.data.materials.new(LENS)
    lens.use_nodes = True
    lens.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.12, .12, .10, 1)
    lens.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .2
    lens_on = bpy.data.materials.new(LENS_ON)
    lens_on.use_nodes = True
    bs = lens_on.node_tree.nodes["Principled BSDF"]
    bs.inputs["Emission Color"].default_value, bs.inputs["Emission Strength"].default_value = (1, .8, .52, 1), 12
    mats = {TRIM: mat(TRIM, tex), PANEL: mat(PANEL, tex), SCREEN: mat(SCREEN, tex, 3.0), LENS: lens, LENS_ON: lens_on,
            PANEL_ON: mat(PANEL_ON, tex, 2.0)}

    def make(name, fn, *a, at=(0, 0, 0)):
        b = Build(35)
        fn(b, *a)
        b.xform(lambda p: p - V(at))
        return b.done(name, cols["cartel"], mats)

    def foco(b):
        glow_front(b)
        lx, ly, lz = 33, 0, SIGN_Z + T.SIGN_H + 9
        C.lamp(b, (lx, ly, lz), 48, 180, 5.6, LENS_ON)
        keep = [i for i, m in enumerate(b.m) if b.mats[m] != TRIM]                   # del foco, solo el cristal
        ax = Matrix.Rotation(math.pi, 3, "Z") @ Matrix.Rotation(math.radians(48), 3, "Y") @ V((1, 0, 0))
        for i in keep:
            if b.mats[b.m[i]] == LENS_ON:
                for v in b.f[i]:
                    b.v[v] = b.v[v] + ax * .35
        b.f, b.uv = [b.f[i] for i in keep], [b.uv[i] for i in keep]
        names = [b.mats[b.m[i]] for i in keep]
        b.mats = sorted(set(names))
        b.m = [b.mats.index(n) for n in names]
    at = {GLOW: (SIGN_X, 0, SIGN_Z + 23), LEDS: (SCR_X, 0, SCR_Z + 30)}               # origen de cada pieza encendida
    objs = [make(NAME, frame), make(BOARDS, boards), make(GLOW, foco, at=at[GLOW]), make(LEDS, leds, at=at[LEDS])]
    digits = {(n, s): make("%s_%s%d" % (DIGIT, "sg"[s - 1], n), digit, n, s) for s in (1, 2) for n in range(10)}
    if "--export" in C.argv:
        import cartel_meta_export
        cells = [dict(campo=f.split("_")[0], fila=int(f.split("_")[1]) if "_" in f else 0, orden=i, modelo=DIGIT + "_" + "sg"[t[3] - 1],
                      pos=[round(c, 3) for c in digit_pos(f, i)]) for f, t in T.FIELDS.items() for i in range(t[2])]
        cartel_meta_export.export(objs, list(digits.values()), at, cells)
    objs[2].location, objs[3].location = at[GLOW], at[LEDS]
    demo = {"ronda": 12, "bajas_0": 214, "headshots_0": 61, "caidas_0": 1, "bajas_1": 187, "headshots_1": 35, "caidas_1": 4,
            "bajas_2": 302, "headshots_2": 118, "caidas_2": 0, "bajas_3": 1095, "headshots_3": 22, "caidas_3": 17}
    for f, v in demo.items():
        for i, ch in enumerate(reversed(str(v))):
            o = bpy.data.objects.new("previa", digits[int(ch), T.FIELDS[f][3]].data)
            o.location = digit_pos(f, i)
            cols["previa"].objects.link(o)
    for o in digits.values():
        o.hide_render = True
    only = opt("--shots", "")
    if only:
        out = os.path.abspath(opt("--out", "."))
        os.makedirs(out, exist_ok=True)
        render(cols["previa"], out, only, "--quick" in C.argv)


if __name__ == "__main__":
    main()
