"""gen_castillo.py - Castillo de Vimianzo (Torres do Martelo) como decorado. Se ejecuta DENTRO de Blender:

  blender -b --factory-startup --python tools/entorno/gen_castillo.py -- --out castillo.blend [--png vista.png]

Metros reales, x = este, y = norte, z = 0 en el patio, origen en ETRS89/UTM 29N (497441, 4773159).
Planta, alturas y relieve medidos en el PNOA-LiDAR 2024 (hoja 497-4774); huecos y detalles, de fotos.
Del puente, el LiDAR da trazado y cota y las fotos la forma; el arco de abajo es supuesto.
Solo modela: a BO3 lo lleva gen_decorado.py.
"""
import argparse
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--png')
ap.add_argument('--solo', default='', help='texto que debe llevar el nombre de la camara')
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])

bpy.ops.wm.read_factory_settings(use_empty=True)
rng = np.random.default_rng(1129)


# ------------------------------------------------------------------ texturas propias (tileables)
def noise(n, cells):
    g = rng.random((cells, cells))
    t = np.arange(n) * cells / n
    i = t.astype(int)
    f = t - i
    f = f * f * (3 - 2 * f)
    j = (i + 1) % cells
    a = g[np.ix_(i, i)] * (1 - f)[None] + g[np.ix_(i, j)] * f[None]
    b = g[np.ix_(j, i)] * (1 - f)[None] + g[np.ix_(j, j)] * f[None]
    return a * (1 - f)[:, None] + b * f[:, None]


def fbm(n, c0=4, octs=6):
    s = sum(noise(n, c0 * 2 ** o) * .5 ** o for o in range(octs))
    return (s - s.min()) / (s.max() - s.min())


def tex_ashlar(n=1024, rows=10, base=(126, 118, 104)):
    """Silleria de granito: 4 x 4 m, hiladas de 40 cm, con liquen claro."""
    img = np.zeros((n, n, 3))
    yy, xx = np.mgrid[0:n, 0:n]
    r = yy * rows // n
    d = np.full((n, n), 99.)
    tone = np.zeros((n, n))
    h = n / rows
    for k in range(rows):
        w = rng.uniform(.6, 1.4, 6)
        e = np.r_[0, np.cumsum(w / w.sum())] * n
        off = rng.uniform(0, n)
        x = (np.arange(n) + off) % n
        c = np.searchsorted(e, x, 'right') - 1
        dx = np.minimum(x - e[c], e[c + 1] - x)
        sel = r == k
        dy = np.minimum(yy - k * h, (k + 1) * h - yy)
        d[sel] = np.minimum(np.broadcast_to(dx, (n, n)), dy)[sel]
        tone[sel] = np.broadcast_to(rng.uniform(-1, 1, 6)[c], (n, n))[sel]
    f, g = fbm(n), fbm(n, 16, 4)
    v = 1 + tone * .12 + (g - .5) * .35 + (f - .5) * .16
    img[:] = np.array(base) * v[..., None]
    lich = np.clip((fbm(n, 6) - .56) * 3.5, 0, 1)[..., None] * .4
    img = img * (1 - lich) + np.array([172, 172, 160]) * lich
    joint = np.clip(1 - (d - 1.5 + (g - .5) * 4) / 3, 0, 1)[..., None] * .62
    return img * (1 - joint) + np.array([38, 36, 32]) * joint


def tex_rubble(n=1024, base=(98, 94, 84), m=170, sq=1.6, soft=0.0):
    p = rng.random((m, 2)) * n
    p = np.concatenate([p + np.array([i, j]) * n for i in (-1, 0, 1) for j in (-1, 0, 1)])
    ids = np.tile(np.arange(m), 9)
    yy, xx = np.mgrid[0:n, 0:n]
    d1 = np.full((n, n), 1e9)
    d2 = d1.copy()
    who = np.zeros((n, n), int)
    for (x, y), i in zip(p, ids):
        if not (-150 < x < n + 150 and -150 < y < n + 150):
            continue
        d = np.hypot(xx - x, (yy - y) * sq)
        c = d < d1
        d2 = np.where(c, d1, np.minimum(d2, d))
        who = np.where(c, i, who)
        d1 = np.where(c, d, d1)
    t = rng.uniform(.78 - soft, 1.2 + soft, m)[who] + (fbm(n, 12, 4) - .5) * .4
    j = np.clip(1 - (d2 - d1 - 3) / 7, 0, 1)[..., None] * .7
    return np.array(base) * t[..., None] * (1 - j) + np.array([36, 38, 28]) * j


def tex_tiles(n=1024):
    """Teja curva: 2 x 2 m; v = pendiente."""
    yy, xx = np.mgrid[0:n, 0:n]
    cols, rows = 10, 6
    u = xx * cols / n
    v = yy * rows / n
    s = np.abs(np.sin(u * math.pi))
    tone = rng.uniform(.75, 1.15, (rows, cols))[v.astype(int) % rows, u.astype(int) % cols]
    img = np.array([158, 78, 50]) * ((.38 + .62 * s) * tone * (1 - .45 * np.clip(1 - (v % 1) / .1, 0, 1)))[..., None]
    m = np.clip((fbm(n, 5) - .55) * 5, 0, 1)[..., None] * .45
    return img * (1 - m) + np.array([72, 66, 52]) * m


def tex_flat(rgb, amp=.35, n=512):
    return np.array(rgb) * (1 + (fbm(n, 6) - .5) * amp)[..., None]


def material(name, arr):
    n = arr.shape[0]
    im = bpy.data.images.new(name, n, n)
    px = np.ones((n, n, 4), np.float32)
    px[..., :3] = np.clip(arr, 0, 255) / 255
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = .92
    t = m.node_tree.nodes.new('ShaderNodeTexImage')
    t.image = im
    m.node_tree.links.new(t.outputs[0], b.inputs['Base Color'])
    m.node_tree.nodes.active = t
    return m


MATS = {
    'sillar': (material('mc_castillo_sillar', tex_ashlar()), 4),
    'mampuesto': (material('mc_castillo_mampuesto', tex_rubble()), 5),
    'teja': (material('mc_castillo_teja', tex_tiles()), 2),
    'canto': (material('mc_castillo_empedrado', tex_rubble(base=(104, 98, 86))), 2.5),
    'cantos': (material('mc_castillo_cantos', tex_rubble(512, (138, 124, 104), 420, 1.0, .15)), 2.2),
    'hierro': (material('mc_castillo_hierro', tex_flat((58, 60, 62))), 2),
    'hierba': (material('mc_castillo_hierba', tex_flat((70, 88, 42), .8)), 9),
    'hueco': (material('mc_castillo_hueco', tex_flat((12, 11, 10))), 2),
    'losas': (material('mc_castillo_losas', tex_rubble(base=(122, 118, 110))), 6),
    'madera': (material('mc_castillo_madera', tex_flat((124, 108, 84), .6)), 1.5),
    'palma': (material('mc_castillo_palma', tex_flat((72, 92, 40), .7)), 2),
    'verde': (material('mc_castillo_carpinteria', tex_flat((52, 98, 78))), 2),
}
COL = bpy.data.collections.new('CASTILLO_VIMIANZO')
bpy.context.scene.collection.children.link(COL)


class Part:
    """Acumula solidos cerrados y crea un objeto con UV en metros (proyeccion por cara)."""

    def __init__(self, name):
        self.name, self.bm, self.mats = name, bmesh.new(), []

    def solid(self, verts, faces, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        vs = [self.bm.verts.new(v) for v in verts]
        fs = []
        for f in faces:
            fc = self.bm.faces.new([vs[i] for i in f])
            fc.material_index = self.mats.index(mat)
            fs.append(fc)
        bmesh.ops.recalc_face_normals(self.bm, faces=fs)
        return fs

    def prism(self, poly, z0, z1, mat, top=None):
        n = len(poly)
        top = top or poly
        v = [(*p, z0) for p in poly] + [(*p, z1) for p in top]
        f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
        f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        return self.solid(v, f, mat)

    def box(self, c, ax, lx, ly, z0, z1, mat):
        """Caja centrada en c, con el lado lx a lo largo de la direccion ax."""
        a = Vector(ax).normalized()
        b = Vector((-a.y, a.x))
        c = Vector(c)
        p = [c + a * sx * lx / 2 + b * sy * ly / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return self.prism([tuple(q) for q in p], z0, z1, mat)

    def merlon(self, c, ax, z, w=.62, t=.42, h=1.05):
        """Almena puntiaguda, el rasgo mas reconocible del castillo."""
        a = Vector(ax).normalized()
        b = Vector((-a.y, a.x))
        c = Vector(c)
        prof = [(-w / 2, 0), (w / 2, 0), (w / 2, h * .55), (0, h), (-w / 2, h * .55)]
        v = [(*(c + a * u + b * s * t / 2), z + q) for s in (-1, 1) for u, q in prof]
        f = [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5)] + [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)]
        self.solid(v, f, 'sillar')

    def done(self):
        me = bpy.data.meshes.new(self.name)
        bm = self.bm
        bm.normal_update()
        uv = bm.loops.layers.uv.new('UVMap')
        for f in bm.faces:
            n = f.normal
            if abs(n.z) > .97:
                u, v = Vector((1, 0, 0)), Vector((0, 1, 0))
            else:
                u = Vector((-n.y, n.x, 0)).normalized()
                v = n.cross(u)
            s = MATS[self.mats[f.material_index]][1]
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.dot(u) / s, lp.vert.co.dot(v) / s)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(MATS[m][0])
        o = bpy.data.objects.new(self.name, me)
        COL.objects.link(o)
        return o


def inset(poly, d):
    """Encoge (d > 0) un poligono convexo antihorario."""
    n, out = len(poly), []
    for i in range(n):
        p0, p1, p2 = (Vector(poly[(i + k) % n]) for k in (-1, 0, 1))
        a, b = (p1 - p0).normalized(), (p2 - p1).normalized()
        na, nb = Vector((-a.y, a.x)), Vector((-b.y, b.x))
        out.append(tuple(p1 + (na + nb) * (d / (1 + na.dot(nb)))))
    return out


def offset_line(pts, d):
    """Paralela a la izquierda de una polilinea."""
    p = [Vector(q) for q in pts]
    out = []
    for i in range(len(p)):
        a = (p[i] - p[i - 1]).normalized() if i else (p[1] - p[0]).normalized()
        b = (p[i + 1] - p[i]).normalized() if i < len(p) - 1 else a
        na, nb = Vector((-a.y, a.x)), Vector((-b.y, b.x))
        out.append(tuple(p[i] + (na + nb) * (d / (1 + na.dot(nb)))))
    return out


def smooth(pts, k=2):
    for _ in range(k):
        q = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            a, b = Vector(a), Vector(b)
            q += [tuple(a.lerp(b, .25)), tuple(a.lerp(b, .75))]
        pts = q + [pts[-1]]
    return pts


def run(pts, step, margin=.45):
    """Puntos equiespaciados a lo largo de una polilinea: (posicion, direccion)."""
    p = [Vector(q) for q in pts]
    seg = [(b - a).length for a, b in zip(p, p[1:])]
    total = sum(seg)
    n = max(int(round((total - 2 * margin) / step)), 1)
    for i in range(n + 1):
        s = margin + (total - 2 * margin) * i / n
        for a, b, l in zip(p, p[1:], seg):
            if s <= l + 1e-6:
                yield a.lerp(b, s / l), (b - a) / l
                break
            s -= l


def strip(part, outer, inner, z0, z1, mat):
    for i in range(len(outer) - 1):
        part.prism([outer[i], outer[i + 1], inner[i + 1], inner[i]], z0, z1, mat)


def crown(part, line, z, out=.42, h=1.0, step_c=.78, step_m=1.35, mh=1.05, mw=.62, point=True):
    """Matacan: canecillos escalonados, pretil volado y almenas, por la derecha (fuera) de `line`."""
    for c, a in run(line, step_c, .2):
        n = Vector((a.y, -a.x))
        for k, l in enumerate((.18, .32, out)):
            part.box(c + n * (l / 2 - .05), n, l + .1, .26, z - .72 + k * .24, z - .48 + k * .24, 'sillar')
    o, i = offset_line(line, -out), offset_line(line, -out + .45)
    strip(part, o, i, z, z + h, 'sillar')
    for c, a in run(offset_line(line, -out + .22), step_m):
        if point:
            part.merlon(c, a, z + h, mw, .42, mh)
        else:
            part.box(c, a, mw, .42, z + h, z + h + mh, 'sillar')


def panel(part, a, b, t, z, w, h, mat='hueco', arch=False, d=.06, frame=False):
    """Hueco pintado sobre el muro a->b (fuera a la derecha): vale para verlo de lejos."""
    a, b = Vector(a), Vector(b)
    u = (b - a).normalized()
    n = Vector((u.y, -u.x))
    c = a.lerp(b, t)
    prof = [(-w / 2, 0), (w / 2, 0), (w / 2, h)]
    if arch:
        prof += [(w / 2 * math.cos(q), h + w / 2 * math.sin(q)) for q in np.linspace(0, math.pi, 9)[1:-1]]
    prof.append((-w / 2, h))
    m = len(prof)
    v = [(*(c + u * p + n * s), z + q) for s in (-.05, d) for p, q in prof]
    part.solid(v, [tuple(range(m)), tuple(range(m, 2 * m))]
               + [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)], mat)
    if frame:
        for p in (-w / 4, w / 4):
            part.box(c + u * p + n * (d + .02), u, w * .36, .04, z + h * .08, z + h * .92, 'verde')


def hip_roof(part, poly, z, h, over=.35):
    q = inset(poly, -over)
    c = tuple(sum(p[i] for p in q) / 4 for i in (0, 1))
    part.solid([(*p, z) for p in q] + [(*p, z + .12) for p in q] + [(*c, z + h)],
               [(3, 2, 1, 0)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)]
               + [(4 + i, 4 + (i + 1) % 4, 8) for i in range(4)], 'teja')
    return c


def beam(part, p, q, w, h, mat='madera'):
    """Viga recta de p a q (x, y, z), tambien inclinada."""
    p, q = Vector(p), Vector(q)
    side = (q - p).cross(Vector((0, 0, 1))).normalized() * w / 2
    up = side.cross(q - p).normalized() * h / 2
    part.solid([tuple(e + side * i + up * j) for e in (p, q) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
               [(0, 1, 2, 3), (7, 6, 5, 4)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)], mat)


# ------------------------------------------------------------------ planta y alturas del LiDAR (m)
KEEP = [(0.1, -14.8), (8.1, -14.0), (7.3, -7.3), (-0.8, -8.1)]            # perimetro del pretil
NE = inset([(16.7, 2.1), (26.3, 6.0), (23.7, 13.8), (14.3, 11.3)], .35)
NW = inset([(-6.9, 14.0), (.6, 14.3), (.75, 20.2), (-6.7, 20.2)], .35)
W = inset([(-17.5, -4.6), (-10.7, -4.0), (-10.8, 3.3), (-18.2, 3.2)], .35)
MOAT = [(-6.5, 20.5), (-15, 15.9), (-20.8, 10), (-22.9, 4), (-22, -3.4), (-15, -10), (-7, -14.2), (-1, -17.2), (6.5, -16.9),
        (13.6, -14.2), (17.8, -10.8), (21.8, -6.6), (28.4, 2.5), (28.9, 9), (25, 15.6), (17.5, 19.4), (6.7, 21.2), (0, 22)]
# cota de la berma entre muralla y foso segun el rumbo (grados desde el este, antihorario)
BERM = ([0, 20, 40, 60, 80, 100, 120, 140, 160, 180, 200, 220, 240, 260, 280, 300, 320, 340, 360],
        [-.8, -1.4, -1.8, -2.3, -2.7, -3.1, -3.1, -2.1, -1.6, -1.1, -.9, -.8, -.6, -.5, -.6, -.8, -.6, -.5, -.8])
BASE = -3.4


def berm(p):
    return float(np.interp(math.degrees(math.atan2(p[1] - 2, p[0] - 3)) % 360, *BERM))


def poly_roof(part, poly, ridge, z, over=.3):
    """Edificio de planta libre con tejado hacia una cumbrera de 1 o 2 puntos (x, y, z)."""
    part.prism(poly, BASE + 2.6, z, 'sillar')
    q = inset(poly, -over)
    n = len(q)
    near = [min(range(len(ridge)), key=lambda k: math.dist(p, ridge[k][:2])) for p in q]
    v = [(*p, z) for p in q] + [(*p, z + .1) for p in q] + list(ridge)
    f = [tuple(range(n))[::-1]] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        f.append((n + i, n + j, 2 * n + near[i]))
        if near[i] != near[j]:
            f.append((n + j, 2 * n + near[j], 2 * n + near[i]))
    part.solid(v, f, 'teja')


# torre del homenaje: adarve a 10,5 m, almenas a 12,2 m
Z_KEEP = 10.5
t = Part('torre_homenaje')
s = inset(KEEP, .42)
t.prism(s, BASE, Z_KEEP, 'sillar')
for i in range(4):
    crown(t, [s[i], s[(i + 1) % 4]], Z_KEEP, h=.9, step_m=1.3, mh=.9)
t.prism(inset(s, 1.1), Z_KEEP, 11.45, 'sillar')
panel(t, s[2], s[3], .5, 4.4, 1.0, 1.3, arch=True)                        # cara al patio
for k in (.42, .58):
    panel(t, s[2], s[3], k, 8.0, .36, .75, arch=True)
panel(t, s[0], s[1], .5, 7.6, .16, 1.1)
panel(t, s[1], s[2], .5, 7.6, .16, 1.1)
t.done()

# torre este, la grande que se ve de frente en casi todas las fotos
t = Part('torre_este')
t.prism(NE, BASE, 7.6, 'sillar')
for k in range(3):
    t.prism(inset(NE, -.36 + k * .12), BASE, -1.1 + .32 * (k + 1), 'sillar')
c = hip_roof(t, NE, 7.6, 2.05)
t.box(c, (1, 0), .36, .36, 9.5, 9.85, 'sillar')
t.solid([(c[0] + dx, c[1] + dy, 9.85) for dx, dy in ((-.16, -.16), (.16, -.16), (.16, .16), (-.16, .16))]
        + [(*c, 10.5)], [(3, 2, 1, 0), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], 'sillar')
panel(t, NE[1], NE[2], .3, 2.6, .18, 1.1)
panel(t, NE[0], NE[1], .5, 3.0, .18, 1.0)
t.done()

for name, P, z, h in (('torre_norte', NW, 7.95, 1.05), ('torre_oeste', W, 8.3, 1.05)):
    t = Part(name)
    t.prism(P, BASE, z, 'sillar')
    hip_roof(t, P, z, h)
    for i in range(4):
        panel(t, P[i], P[(i + 1) % 4], .5, z - 1.3, .8, .95, frame=True)
        panel(t, P[i], P[(i + 1) % 4], .42, z - 4.2, .3, .6, arch=True)
    t.done()

# lienzos: linea exterior, cota del adarve, alto del pretil, alto y ancho de almena, en punta o no, grosor
walls = {
    'muralla_sureste': ([(7.4, -10.7), (11.5, -7.1), (15.8, -3.2), (18.3, -.6), (18.2, 3.4)], 6.4, .75, .85, .62, True, 2.1),
    'muralla_noreste': ([(15.6, 11.0), (14.2, 12.8), (12.0, 14.0), (6.7, 15.1), (0, 16.1)], 5.95, .6, .8, .95, False, 1.9),
    'muralla_oeste': ([(-6.4, 14.9), (-13.9, 2.4)], 6.1, .6, 1.0, .7, True, 1.9),
    'muralla_suroeste': ([(-13.2, -3.6), (-4.2, -11.7), (.7, -12.5)], 5.4, .75, .9, .62, True, 1.9),
}
for name, (line, z, h, mh, mw, pt, th) in walls.items():
    t = Part(name)
    line = smooth(line, 1) if name in ('muralla_sureste', 'muralla_noreste') else line
    if name == 'muralla_suroeste':                                        # paso de verdad en la puerta exterior (autobus)
        q0, q1 = (Vector(line[1]).lerp(Vector(line[2]), k) for k in (.6 - .15, .6 + .15))
        for pts, lo, hi in ((line[:2] + [tuple(q0)], BASE, z), ([tuple(q0), tuple(q1)], 1.75, z), ([tuple(q1), line[2]], BASE, z),
                            ([tuple(q0), tuple(q1)], BASE, -.28)):          # abajo, umbral a media altura
            strip(t, pts, offset_line(pts, th), lo, hi, 'sillar')
    else:
        strip(t, line, offset_line(line, th), BASE, z, 'sillar')
    crown(t, line, z, h=h, mh=mh, mw=mw, point=pt)
    if name == 'muralla_noreste':                                         # ventana cuadrada, por dentro y por fuera
        k = offset_line(line, th)
        panel(t, k[3], k[2], .5, 2.95, 1.25, 1.05)
        panel(t, line[2], line[3], .5, 2.95, 1.0, .9)
    t.done()

# ------------------------------------------------------------------ patio de armas: cotas del LiDAR, aspecto de las fotos
def frame3(a, b, t):
    """Base local de una pared a->b (fuera a la derecha): punto, direccion y normal."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    return a.lerp(b, t), d, Vector((d.y, -d.x))


def leaf(part, c, d, z, w, h, mat='verde', cols=2, rows=3):
    """Hoja de carpinteria acristalada, centrada en c a lo largo de d."""
    for i in range(cols + 1):
        part.box(c + d * w * (i / cols - .5), d, .07 if i in (0, cols) else .035, .05, z, z + h, mat)
    for i in range(rows + 1):
        q = z + (h - .07) * i / rows
        part.box(c, d, w, .045, q, q + (.07 if i in (0, rows) else .035), mat)


def shutters(part, a, b, t, z, w=.95, h=1.05):
    """Hueco con contraventanas verdes abiertas a los lados."""
    c, d, n = frame3(a, b, t)
    panel(part, a, b, t, z, w, h)
    for s_ in (-1, 1):
        leaf(part, c + d * s_ * w * .82 + n * .12, d, z, w * .55, h, cols=1)


def door(part, a, b, t, z, w=1.1, h=1.85, open_=True):
    """Puerta en arco con una hoja verde abierta hacia fuera."""
    c, d, n = frame3(a, b, t)
    panel(part, a, b, t, z, w, h - w * .4, arch=True)
    if open_:
        leaf(part, c - d * w * .27 + n * .1, d, z + .03, w * .46, h - .15, rows=5)


def rail(part, pts, h=1.0, step=1.6):
    """Barandilla metalica fina de postes y cables."""
    for p, q in zip(pts, pts[1:]):
        p, q = Vector(p), Vector(q)
        k = max(1, round((q - p).length / step))
        for i in range(k + 1):
            c = p.lerp(q, i / k)
            part.box(c.xy, (q - p).xy, .05, .05, c.z - .02, c.z + h, 'hierro')
        for z in (.3, .65, h):
            beam(part, p + Vector((0, 0, z)), q + Vector((0, 0, z)), .03, .03, 'hierro')


def flight(part, p, q, n_, w, solid=False, th=.2):
    """Tramo de peldanos de p a q (x, y, z); volados o macizos."""
    p, q = Vector(p), Vector(q)
    d = (q - p).xy.normalized()
    run_ = (q - p).xy.length / n_
    for k in range(n_):
        c = p.lerp(q, (k + .5) / n_)
        z = p.z + (q.z - p.z) * (k + 1) / n_ if q.z > p.z else p.z + (q.z - p.z) * k / n_
        part.box(c.xy, d, run_ + (.06 if not solid else .01), w, -.2 if solid else z - th, z, 'sillar')


t = Part('alas_residenciales')
A1 = [(-6.6, 1.9), (.1, 6.9), (-.2, 14.2), (-6.2, 14.2), (-12.6, 3.0)]
poly_roof(t, A1, [(-9.2, 4.6, 7.6), (-4.0, 10.6, 7.5)], 6.0)
shutters(t, A1[0], A1[1], .8, 3.5)
panel(t, A1[0], A1[1], .55, 4.0, .3, .35, arch=True)
door(t, A1[0], A1[1], .88, .55)
B1 = [(-6.2, 1.4), (-11.4, -1.6), (-4.6, -7.6), (-1.6, -4.4)]
poly_roof(t, B1, [(-8.6, -.4, 7.45), (-4.4, -4.6, 7.45)], 5.9)
shutters(t, B1[3], B1[0], .34, 3.6, .8, .75)
shutters(t, B1[3], B1[0], .72, 3.4, 1.05, 1.0)
panel(t, B1[3], B1[0], .2, 4.2, .45, .22)
panel(t, B1[3], B1[0], .32, 1.5, .2, .35)
panel(t, B1[3], B1[0], .70, .5, 1.05, 1.35, arch=True)
C1 = [(.2, 6.9), (6.6, 11.3), (6.9, 13.2), (-.2, 14.2)]                     # ala baja: un agua contra la muralla
t.prism(C1, -.5, 2.8, 'sillar')
q = inset(C1, -.25)
zr = (2.95, 2.95, 4.6, 4.9)
t.solid([(*p, 2.75) for p in q] + [(*p, z) for p, z in zip(q, zr)],
        [(3, 2, 1, 0)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)] + [(4, 5, 6), (4, 6, 7)], 'teja')
door(t, C1[0], C1[1], .5, .4, 1.35, 1.8)
t.done()

t = Part('patio_este')                                                   # muro bajo la torre este, con pasarela a 4,4 m
EW = [(16.2, 1.6), (13.5, 10.9)]
t.prism([EW[0], (17.6, 2.0), (15.0, 11.4), EW[1]], BASE, 4.4, 'sillar')
c, d, n = frame3(EW[1], EW[0], .66)
door(t, EW[1], EW[0], .66, 0, 1.2, 2.0)
panel(t, NE[3], NE[0], .52, 4.45, 1.25, 1.75)                              # hueco grande de la torre
rail(t, [(13.75, 10.2, 4.4), (16.05, 2.5, 4.4)])
flight(t, (13.9, 10.7, 4.4), (13.0, 12.6, 5.95), 7, .8, th=1.6)            # a la muralla noreste
flight(t, (16.5, 2.3, 4.4), (16.9, .2, 6.4), 8, .8, th=2.0)                # a la muralla sureste
# reja que cierra el paso a la muralla noreste: esa cara mira al borde del mapa
c, d = Vector((14.05, 10.35)), Vector((.96, .28))
for z in (4.4, 5.4, 6.55):
    t.box(c, d, 2.5, .06, z, z + .07, 'hierro')
for k in np.arange(-1.25, 1.26, .125):
    t.box(c + d * k, d, .03, .03, 4.4, 6.75, 'hierro')
t.done()

t = Part('patio_escaleras')
SE_ = smooth(walls['muralla_sureste'][0], 1)
# escalera jugable de la muralla sureste: 1,5 m de ancho, peldanos de 0,26 m (10 unidades), rellano arriba y hueco en la barandilla
SW_, SR_, SN_ = 1.5, .31, 25                                               # ancho, huella y numero de peldanos
SL_ = offset_line(SE_, 2.1)                                                # cara interior de la muralla
S0_ = 12.6                                                                 # arranque, medido a lo largo de esa cara


def along(s_, d=0.0):
    """Punto a s_ metros por la cara interior de la muralla y a d metros de ella hacia el patio."""
    p = [Vector(q) for q in SL_]
    for a, b in zip(p, p[1:]):
        l_ = (b - a).length
        if s_ <= l_ or b == p[-1]:
            u_ = (b - a) / l_
            return a + u_ * s_ + Vector((-u_.y, u_.x)) * d
        s_ -= l_


def tread(s0, s1, z0, z1):
    """Pieza entre dos cortes de la muralla: sigue la curva sin dejar rendijas."""
    t.prism([tuple(along(s_, d)) for s_, d in ((s0, -.05), (s1, -.05), (s1, SW_), (s0, SW_))], z0, z1, 'sillar')


for k in range(SN_ - 1):
    z = 6.4 * (k + 1) / SN_
    tread(S0_ - SR_ * (k + 1), S0_ - SR_ * k, max(z - .5, -.2), z)
S1_ = S0_ - SR_ * (SN_ - 1)                                                # borde del rellano, a la altura del adarve
S2_ = S1_ - 1.8
tread(S2_, S1_, 6.4 - .5, 6.4)
flight(t, (6.75, 10.75, 0), (9.0, 13.0, 2.9), 13, .85, th=.26)             # sin barandilla, hacia la ventana cuadrada
c = Vector((-4.9, 1.75))                                                   # cuerpo con reja y escalinata del rincon
ad = (Vector(A1[1]) - Vector(A1[0])).normalized()
an = Vector((ad.y, -ad.x))
t.box(c, ad, 2.1, 2.0, -.2, 2.5, 'sillar')
fa, fb = c + an * 1.0 - ad * 1.05, c + an * 1.0 + ad * 1.05
panel(t, fa, fb, .5, .05, 1.1, 1.75)
for k in range(8):
    t.box(fa.lerp(fb, .5) + an * .1 + ad * (-.5 + k * 1.0 / 7), ad, .04, .04, .05, 1.8, 'hierro')
st = c + ad * 1.05
flight(t, (*(st + ad * 2.1), .9), (*st, 2.5), 8, 1.3, solid=True)
for k, z in enumerate((.9, .68, .46, .24)):                                # base en piramide
    t.box(st + ad * (2.5 + .12 * k) + an * (.15 * k), ad, 1.7 + .62 * k, 1.5 + .62 * k, -.2, z, 'sillar')
t.box(Vector(C1[0]).lerp(Vector(C1[1]), .5) + Vector((.45, -.65)), Vector(C1[1]) - Vector(C1[0]), 5.0, 1.1, -.2, .2, 'sillar')
t.box(Vector(C1[0]).lerp(Vector(C1[1]), .5) + Vector((.3, -.42)), Vector(C1[1]) - Vector(C1[0]), 2.6, .7, -.2, .4, 'sillar')
t.done()

t = Part('patio_detalles')
pc_ = Vector((7.7, 6.7))                                                   # pila de piedra baja
pa = Vector((.93, .37))
pn = Vector((-pa.y, pa.x))
for s_ in (-1, 1):
    t.box(pc_ + pn * s_ * .92, pa, 2.4, .46, -.1, .46, 'sillar')
    t.box(pc_ + pa * s_ * .97, pn, 1.45, .46, -.1, .42, 'sillar')
t.box(pc_, pa, 1.6, 1.5, -.1, .08, 'canto')
for a, b, w_ in (((.2, -3.6), (4.4, -2.0), 1.2), ((4.2, -2.4), (8.6, 5.0), 1.7), ((14.4, 2.6), (11.4, 11.4), 1.6),
                 ((13.4, .6), (8.6, -4.2), 1.3), ((.8, 5.6), (6.0, 9.2), .9)):
    a, b = Vector(a), Vector(b)
    t.box((a + b) / 2, b - a, (b - a).length, w_, -.1, .035, 'losas')
t.box((4.9, 1.6), (4.4, 7.4), 5.5, .28, -.1, .16, 'sillar')                # bordillo
for c, a in [q for q in run(offset_line(SE_, 2.1 + .4), 2.9, .2) if 6.9 < q[0].x < 12.0]:   # bancos corridos bajo la muralla
    t.box(c, a, 2.2, .5, .42, .5, 'madera')
    for s_ in (-1, 1):
        t.box(c + a * s_ * .9, a, .08, .42, 0, .42, 'hierro')
rp = [Vector((-1.1, -3.4)), Vector((-4.3, .3))]                            # rampa con barandilla ante el ala oeste
rd = (rp[1] - rp[0]).normalized()
rn = Vector((rd.y, -rd.x))
v_ = [(*(p + rn * s_ * .6), z) for p, z in ((rp[0], .03), (rp[1], .5)) for s_ in (-1, 1)]
t.solid([(x, y, -.1) for x, y, _ in v_] + v_, [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)], 'losas')
rail(t, [(*(rp[0] + rn * .55), .03), (*(rp[1] + rn * .55), .5)], h=.95)
for a, b in ((.9, S2_), (S1_, 14.0)):                                      # barandilla del adarve, abierta en el rellano
    n_ = max(1, round((b - a) / 1.6))
    rail(t, [(*along(a + (b - a) * i / n_, -.1), 6.4) for i in range(n_ + 1)])
rail(t, [(11.8, 12.2, 5.9), (6.6, 13.3, 5.9), (.6, 14.2, 5.9)])
t.done()

# muro de la puerta del patio, con arco de verdad y un pasillo abierto detras
t = Part('entrada_y_garita')
ax = (.80, .60)
t.box((-3.5, -7.5), ax, 3.4, 2.5, BASE, 7.7, 'sillar')
t.box((-3.3, -7.3), ax, 2.6, 2.1, 7.7, 9.3, 'sillar')
for sx in (-1, 0, 1):
    for sy in (-1, 1):
        a = Vector(ax)
        b = Vector((-a.y, a.x))
        t.merlon(Vector((-3.3, -7.3)) + a * sx * 1.05 + b * sy * .84, ax, 9.3, .45, .4, .75)
g0, g1 = Vector((-2.3, -4.7)), Vector((1.5, -7.5))
gd, gl = (g1 - g0).normalized(), (g1 - g0).length
gn = Vector((-gd.y, gd.x))
c_, r_, sp = gl * .55, .85, 1.75
prof = [(0, -.2), (c_ - r_, -.2), (c_ - r_, sp)] + [(c_ - r_ * math.cos(q), sp + r_ * math.sin(q)) for q in np.linspace(0, math.pi, 11)[1:-1]]
prof += [(c_ + r_, sp), (c_ + r_, -.2), (gl, -.2), (gl, 4.25), (0, 4.25)]
m_ = len(prof)
t.solid([(*(g0 + gd * a + gn * s_), z) for s_ in (-.45, .45) for a, z in prof], [tuple(range(m_)), tuple(range(m_, 2 * m_))[::-1]]
        + [(i, (i + 1) % m_, m_ + (i + 1) % m_, m_ + i) for i in range(m_)], 'sillar')
t.box((g0 + g1) / 2, gd, gl, 1.15, 4.25, 4.4, 'sillar')
t.done()

t = Part('patio')
t.prism([(-1.2, -11.8), (6.3, -10.5), (12.4, -4.2), (15.5, -.6), (17.0, 6), (14.2, 12), (7, 14.4), (-1, 15), (-6, 13.6),
         (-12, 2.4), (-12, -3)], BASE, 0, 'cantos')
t.done()

# berma, contramuralla y foso
t = Part('foso_y_contramuralla')
ring = MOAT
if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
    ring = ring[::-1]
ring = smooth(ring + [ring[0]], 2)[:-1]
inn = inset(ring, .5)
n = len(ring)
GATE = Vector((13.9, -13.9))                                              # donde el puente llega a la berma
t.solid([(*p, -11) for p in ring] + [(*p, berm(p)) for p in ring] + [(3.0, 2.0, -3.6)],
        [tuple(range(n))[::-1]] + [(n + i, n + (i + 1) % n, 2 * n) for i in range(n)]
        + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], 'mampuesto')
for i in range(n):
    j = (i + 1) % n
    m_ = (Vector(ring[i]) + Vector(ring[j])) / 2
    near_gate = (m_ - GATE).length
    if near_gate < 1.7:
        continue
    up = 1.0 if near_gate < 11 and m_.x < GATE.x else .28                  # pretil alto a la izquierda de la verja
    q = [ring[i], ring[j], inn[j], inn[i]]
    z = [berm(p) for p in q]
    t.solid([(*p, k - .3) for p, k in zip(q, z)] + [(*p, k + up) for p, k in zip(q, z)],
            [(3, 2, 1, 0), (4, 5, 6, 7)] + [(a, (a + 1) % 4, 4 + (a + 1) % 4, 4 + a) for a in range(4)], 'mampuesto')
cen = (3.0, 2.0)
t.solid([(*p, berm(p) + .03) for p in inn] + [(*cen, -1.0), (*cen, -3.5)],
        [(i, (i + 1) % n, n) for i in range(n)] + [((i + 1) % n, i, n + 1) for i in range(n)], 'hierba')
t.done()

# puente de entrada: trazado y cota (-1,0 m) del LiDAR, forma segun fotos de Alvaro; el arco de abajo es supuesto
t = Part('puente_foso')
P0, P1, WID, ZB = Vector((13.2, -12.7)), Vector((18.0, -25.0)), 3.1, -.95
u = (P1 - P0).normalized()
nn = Vector((-u.y, u.x))                                                  # izquierda mirando hacia fuera (este)
L = (P1 - P0).length
G0, G1 = 1.5, L - 1.4                                                     # portada del castillo y verja exterior


def at(a, s_=0.0):
    return P0 + u * a + nn * s_


def railing(part, pts, h=1.0, step=2.0):
    """Barandilla de madera: postes y dos largueros."""
    for p, q in zip(pts, pts[1:]):
        p, q = Vector(p), Vector(q)
        k = max(1, round((q - p).length / step))
        for i in range(k + 1):
            c = p.lerp(q, i / k)
            part.box(c.xy, (q - p).xy, .12, .12, c.z - .25, c.z + h, 'madera')
        for z in (h - .05, h * .52):
            beam(part, p + Vector((0, 0, z)), q + Vector((0, 0, z)), .07, .13)


sa, sb, spring, crownz = 3.4, 8.0, -3.2, -1.6
prof = [(0, -5.2), (sa, -5.2), (sa, spring)]
mid, rad = (sa + sb) / 2, (sb - sa) / 2
prof += [(mid - rad * math.cos(q), spring + (crownz - spring) * math.sin(q)) for q in np.linspace(0, math.pi, 13)[1:-1]]
prof += [(sb, spring), (sb, -5.2), (L, -5.2), (L, ZB), (0, ZB)]
m_ = len(prof)
t.solid([(*at(a, s_ * WID / 2), z) for s_ in (-1, 1) for a, z in prof],
        [tuple(range(m_)), tuple(range(m_, 2 * m_))[::-1]]
        + [(i, (i + 1) % m_, m_ + (i + 1) % m_, m_ + i) for i in range(m_)], 'mampuesto')
t.box(at((L + 4) / 2), u, L + 4, WID, ZB - .02, ZB + .05, 'losas')
# portada adintelada con reja abierta y escudo
for s_ in (-1, 1):
    t.box(at(G0, s_ * 1.5), nn, 1.1, .95, ZB - 2.4, ZB + 2.45, 'sillar')
    t.box(at(G0 - .95, s_ * .93), u, 1.0, .05, ZB + .1, ZB + .16, 'hueco')
    t.box(at(G0 - .95, s_ * .93), u, 1.0, .05, ZB + 1.1, ZB + 1.16, 'hueco')
    t.box(at(G0 - .95, s_ * .93), u, 1.0, .05, ZB + 2.2, ZB + 2.26, 'hueco')
    for k in range(9):
        t.box(at(G0 - .47 - .12 * k, s_ * .93), u, .03, .03, ZB + .08, ZB + 2.35, 'hueco')
t.box(at(G0), nn, 4.1, .95, ZB + 2.45, ZB + 3.25, 'sillar')
t.box(at(G0 + .5), nn, .74, .12, ZB + 2.55, ZB + 3.15, 'sillar')
t.box(at(G0 + .57), nn, .58, .08, ZB + 2.62, ZB + 3.08, 'mampuesto')
# barandillas de la pasarela y escaleras de madera que bajan al foso por los dos lados
E_ = WID / 2 - .12
for s_ in (-1, 1):
    railing(t, [(*at(G0 + .75, s_ * E_), ZB), (*at(8.4, s_ * E_), ZB)])
    o_, w_ = WID / 2 + .68, 1.25
    t.box(at(9.2, s_ * o_), u, 1.5, w_, ZB - .1, ZB, 'madera')
    n_, a0, a1, zf = 15, 8.45, 4.6, -3.7
    for k in range(1, n_):
        z = ZB + (zf - ZB) * k / n_
        t.box(at(a0 + (a1 - a0) * (k - .5) / n_, s_ * o_), u, .3, w_, z - .06, z, 'madera')
    for e_ in (-1, 1):
        beam(t, (*at(a0, s_ * (o_ + e_ * w_ / 2)), ZB - .15), (*at(a1, s_ * (o_ + e_ * w_ / 2)), zf - .1), .07, .24)
    x_ = s_ * (o_ + w_ / 2)
    railing(t, [(*at(9.9, x_), ZB), (*at(a0, x_), ZB), (*at(a1, x_), zf)], step=1.6)
    # muro de contencion exterior del foso y muretes de la verja
    t.box(at(10.15, s_ * (WID / 2 + 4.5)), nn, 9.0, .5, -5, ZB - .1, 'mampuesto')
    t.box(at(G1, s_ * 3.35), nn, 4.0, .55, -3, ZB + 1.75, 'mampuesto')
    for k in range(10):
        t.box(at(G1 + .4 + .12 * k, s_ * 1.3), u, .03, .03, ZB + .08, ZB + 1.7, 'hueco')
    for z in (.12, .9, 1.62):
        t.box(at(G1 + .94, s_ * 1.3), u, 1.15, .05, ZB + z, ZB + z + .05, 'hueco')
t.prism([(-1.4, -13.2), (-.6, -15.8), (6.5, -16.2), (12.6, -13.9), (13.8, -11.4), (10.8, -8.2), (8.2, -10), (8, -14.2), (.2, -14.8)],
        BASE, -.5, 'canto')
t.box((9.9, -8.2), (.69, .73), 1.5, .45, -.6, 0, 'sillar')                # banco de piedra tras la portada
t.done()

# palmera junto a la entrada
t = Part('palmera')
pc = Vector((8.0, -27.0))
t.prism([(pc.x + .5 * math.cos(q), pc.y + .5 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 11)[:-1]], -4.2, 1.6, 'madera')
for k in range(44):
    az, el = k * 2.39996, .15 + 1.15 * (k % 11) / 10
    d_ = Vector((math.cos(az), math.sin(az)))
    sd = Vector((-d_.y, d_.x))
    ln = 4.2
    top, w0 = [], (.12, .5, .55, .42, .05)
    for i in range(5):
        f_ = i / 4
        r_ = ln * f_ * (math.cos(el) * .6 + .4)
        z = 1.5 + ln * f_ * math.sin(el) - 3.0 * f_ * f_
        top += [(*(pc + d_ * r_ + sd * w0[i]), z - .18), (*(pc + d_ * r_), z), (*(pc + d_ * r_ - sd * w0[i]), z - .18)]
    fs = []
    for i in range(4):
        for j in range(2):
            fs.append((3 * i + j, 3 * i + j + 1, 3 * i + j + 4, 3 * i + j + 3))
    t.solid(top, fs, 'palma')
t.done()

# relieve real de alrededor; bajo el castillo y el puente se rellena con la cota del foso
H = np.loadtxt(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lidar', 'castillo_relieve_2m.csv'), delimiter=',')
gx = np.arange(-110, 111, 2.0)
rv = [Vector(p) for p in ring]


def ring_dist(x, y):
    """Distancia a la contramuralla (negativa dentro)."""
    r, d, p = False, 1e9, Vector((x, y))
    for a, b in zip(rv, rv[1:] + rv[:1]):
        if (a.y > y) != (b.y > y) and x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x:
            r = not r
        k = max(0, min(1, (p - a).dot(b - a) / (b - a).length_squared))
        d = min(d, (p - a.lerp(b, k)).length)
    return -d if r else d


hole = np.zeros(H.shape, bool)
for i, y in enumerate(gx):
    for j, x in enumerate(gx):
        hole[i, j] = ring_dist(x, y) < 2.6
        a, b = (Vector((x, y)) - P0).dot(u), abs((Vector((x, y)) - P0).dot(nn))
        if 1 < a < 9.9 and b < 9:
            hole[i, j], H[i, j] = False, -3.75
        elif 9.9 <= a < L + 4 and b < 5:
            hole[i, j], H[i, j] = False, ZB - .08
H[hole] = -4.5
for _ in range(600):
    p = np.pad(H, 1, 'edge')
    H[hole] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[hole]
bmt = bmesh.new()
grid = [[bmt.verts.new((x, y, H[i, j])) for j, x in enumerate(gx)] for i, y in enumerate(gx)]
uvt = bmt.loops.layers.uv.new('UVMap')
for i in range(len(gx) - 1):
    for j in range(len(gx) - 1):
        f = bmt.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
        f.smooth = True
        for lp in f.loops:
            lp[uvt].uv = (lp.vert.co.x / 9, lp.vert.co.y / 9)
me = bpy.data.meshes.new('relieve_real')
bmt.to_mesh(me)
bmt.free()
me.materials.append(MATS['hierba'][0])
COL.objects.link(bpy.data.objects.new('relieve_real', me))

tris = sum(len(p.vertices) - 2 for ob in COL.objects for p in ob.data.polygons)
print('TRIS', tris, {ob.name: sum(len(p.vertices) - 2 for p in ob.data.polygons) for ob in COL.objects})

# ------------------------------------------------------------------ luz y camara para verlo
sc = bpy.context.scene
sun = bpy.data.objects.new('sol', bpy.data.lights.new('sol', 'SUN'))
sun.data.energy = 3.2
sun.data.angle = .03
sun.rotation_euler = (math.radians(52), 0, math.radians(35))
sc.collection.objects.link(sun)
w = bpy.data.worlds.new('cielo')
sc.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.42, .5, .6, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = .7


def camera(name, loc, look, lens):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    cam.location = loc
    cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    sc.collection.objects.link(cam)
    return cam


cams = [camera('cam_foto_este', (72, 16, 0), (6, 0, 2.5), 45), camera('cam_aerea', (44, -46, 36), (4, -1, 0), 40),
        camera('cam_patio', (8.2, 1.5, 1.7), (1.8, -6.5, 3.5), 17),
        camera('cam_patio_norte', (7.6, 1.6, 1.7), (.8, 9.5, 2.6), 17), camera('cam_patio_este', (4.5, 1.5, 1.7), (13.4, 5.6, 2.8), 17),
        camera('cam_patio_sur', (5.5, 4.5, 1.7), (13, -3.5, 3), 17), camera('cam_escalera', (3.2, -3.4, 9.6), (11.2, -4.0, 3.2), 20), camera('cam_rellano', (*along(S1_ - 3.6, -1.0), 8.0), (*along(S1_ + 1.5, .6), 6.0), 17),
        camera('cam_patio_alto', (-1, 1, 24), (7, 1.6, 0), 22), camera('cam_puente', (*at(8.6, -.2), .85), (8.6, -9, 2.1), 19),
        camera('cam_desde_puerta', (*at(2.6), .85), (*at(14), -.6), 19), camera('cam_foso', (29, -20, 2.5), (11, -14, .5), 28)]
sc.camera = cams[1]
sc.view_settings.view_transform = 'Standard'
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 960, 540
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A.out))
if A.png:
    for c in (c for c in cams if A.solo in c.name):
        sc.camera = c
        sc.render.filepath = os.path.abspath(A.png).replace('.png', '_' + c.name + '.png')
        bpy.ops.render.render(write_still=True)
