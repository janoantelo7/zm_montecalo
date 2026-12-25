"""gen_nacional.py - Carretera nacional AC-432 junto al circuito, version detallada en bruto. DENTRO de Blender:

  blender -b --factory-startup --python tools/entorno/gen_nacional.py -- --out nacional.blend

Metros del mapa (x = norte, y = oeste). Usa el mismo eje y cotas que `mc_env_vista_road` (gen_vista.py) y, encima, lo que
se ve en la ortofoto PNOA: mediana cebreada frente al circuito, flecha de giro, bionda del lado del circuito, hitos de
arista y senales (textos y sitio de las senales, supuestos). Solo modela: a BO3 la lleva gen_decorado.py, en lugar de
`mc_env_vista_road`.
"""
import argparse
import json
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import gen_vista as G  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
V = G.Vista(open(G.MAP_REPO, encoding='utf-8').read())
P = V.road
T = np.gradient(P, axis=0)
T /= np.linalg.norm(T, axis=1)[:, None]
N = np.stack([-T[:, 1], T[:, 0]], 1)                                       # hacia el circuito (oeste real)
Z = V.road_z()
S = np.arange(len(P)) * 2.0
HALF = G.CFG['nacional']['ancho_m'] / 2
BUS = json.load(open(os.path.join(HERE, 'autobus_config.json'), encoding='utf-8'))   # parada junto al circuito
rng = np.random.default_rng(432)


def s_at(x):
    """Abscisa de la carretera a la altura x del mapa."""
    return float(np.interp(x, P[:, 0], S))


def pt(s, o, dz=0.0):
    p = np.array([np.interp(s, S, P[:, 0]), np.interp(s, S, P[:, 1])])
    n = np.array([np.interp(s, S, N[:, 0]), np.interp(s, S, N[:, 1])])
    q = p + n * o
    z = float(np.interp(s, S, Z))
    if float(V.edge(q[0], q[1])[0]) < 6:
        z = max(z, float(V.z(q[:1], q[1:2])[0]))                           # misma regla que build_road
    return (q[0], q[1], z + .12 + dz)


def noise(n, c):
    g = rng.random((c, c))
    t = np.arange(n) * c / n
    i = t.astype(int)
    f = t - i
    j = (i + 1) % c
    a = g[np.ix_(i, i)] * (1 - f)[None] + g[np.ix_(i, j)] * f[None]
    b = g[np.ix_(j, i)] * (1 - f)[None] + g[np.ix_(j, j)] * f[None]
    return a * (1 - f)[:, None] + b * f[:, None]


def mat(name, rgb, amp=.0, rough=.85, metal=0.0, tex=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = rough, metal
    n = 512
    a = tex if tex is not None else np.array(rgb) * (1 + amp * (sum(noise(n, 2 ** k) for k in (3, 5, 7)) / 1.5 - 1))[..., None]
    im = bpy.data.images.new(name, a.shape[1], a.shape[0])
    px = np.ones((*a.shape[:2], 4), np.float32)
    px[..., :3] = np.clip(a, 0, 255) / 255
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    t = m.node_tree.nodes.new('ShaderNodeTexImage')
    t.image = im
    m.node_tree.links.new(t.outputs[0], b.inputs['Base Color'])
    return m


def asphalt():
    """u = ancho total de la calzada, v = 12 m: roderas claras, juntas y parches."""
    n = 1024
    u = (np.arange(n) + .5) / n * 2 * HALF - HALF
    wear = sum(np.exp(-((np.abs(u) - c) / .35) ** 2) for c in (2.2, 3.9))
    fine = rng.random((n, n))
    big = noise(n, 6) * .6 + noise(n, 24) * .4
    v = 62 + 9 * wear[None] + 14 * (fine - .5) + 16 * (big - .5)
    v -= 10 * (np.abs(u) > HALF - .5)[None]
    for _ in range(9):                                                     # grietas selladas
        x, y = rng.integers(0, n, 2)
        a = rng.uniform(0, 6.28)
        for _ in range(420):
            a += rng.normal() * .25
            x, y = (x + math.cos(a)) % n, (y + math.sin(a)) % n
            v[int(y) % n, int(x) % n] = v[int(y) % n, (int(x) + 1) % n] = 34
    return v[..., None] * np.array([1.0, 1.0, .97])


M = {'asfalto': mat('mc_nacional_asfalto', None, tex=asphalt()), 'pintura': mat('mc_nacional_pintura', (205, 205, 198), .25),
     'galva': mat('mc_nacional_bionda', (150, 154, 158), .3, .45, .6), 'arcen': mat('mc_nacional_arcen', (104, 98, 84), .5),
     'negro': mat('mc_nacional_negro', (18, 18, 18)), 'blanco': mat('mc_nacional_blanco', (225, 225, 220), .1),
     'amarillo': mat('mc_nacional_amarillo', (214, 168, 30), .25), 'losa': mat('mc_nacional_acera', (128, 124, 116), .35),
     'naranja': mat('mc_nacional_naranja', (222, 112, 22), .1), 'ambar': mat('mc_nacional_ambar', (240, 170, 30))}
COL = bpy.data.collections.new('NACIONAL_AC432')
bpy.context.scene.collection.children.link(COL)


class Part:
    def __init__(self, name):
        self.name, self.v, self.f, self.m, self.uv, self.mats = name, [], [], [], [], []

    def face(self, pts, m, uv=None):
        if m not in self.mats:
            self.mats.append(m)
        b = len(self.v)
        self.v += [tuple(p) for p in pts]
        self.f.append(tuple(range(b, b + len(pts))))
        self.m.append(self.mats.index(m))
        self.uv += uv or [(p[0] / 2, p[1] / 2 + p[2] / 2) for p in pts]

    def ribbon(self, s0, s1, o0, o1, m, dz0=.0, dz1=.0, step=2.0, asph=False):
        """Banda a lo largo de la carretera entre los desplazamientos o0 y o1 (numeros o funciones de s)."""
        ss = np.linspace(s0, s1, max(2, int(math.ceil((s1 - s0) / step)) + 1))
        fa, fb = (o if callable(o) else (lambda s, o=o: o) for o in (o0, o1))
        rows = [(pt(s, fa(s), dz0), pt(s, fb(s), dz1), s, fa(s), fb(s)) for s in ss]
        for a, b in zip(rows, rows[1:]):
            uv = [(q / (2 * HALF) + .5, r[2] / 12) for r, q in ((a, a[3]), (b, b[3]), (b, b[4]), (a, a[4]))] if asph else None
            self.face([a[0], b[0], b[1], a[1]], m, uv)

    def box(self, s, o, ls, lo, z0, z1, m):
        """Caja orientada con la carretera, centrada en (s, o); z sobre el asfalto."""
        c = [pt(s + i * ls / 2, o + j * lo / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        z = pt(s, o)[2]
        q = [(*p[:2], z + z0) for p in c] + [(*p[:2], z + z1) for p in c]
        for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.face([q[i] for i in f], m)

    def done(self):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(M[m])
        me.polygons.foreach_set('material_index', self.m)
        ul = me.uv_layers.new(name='UVMap')
        ul.data.foreach_set('uv', np.array(self.uv, np.float32).ravel())
        o = bpy.data.objects.new(self.name, me)
        COL.objects.link(o)
        return o


END = float(S[-1])
# mediana cebreada: de x = 30 a x = -103 (ortofoto), con cunas de 25 m en los extremos
H0, H1 = sorted((s_at(-103), s_at(30)))


def med(s):
    """Semiancho de la mediana pintada."""
    return max(0.0, min(1.0, (s - H0 + 25) / 25, (H1 + 25 - s) / 25)) * 1.0


t = Part('nacional_calzada')
for a, b in zip(np.linspace(-HALF, HALF, 9)[:-1], np.linspace(-HALF, HALF, 9)[1:]):
    t.ribbon(0, END, a, b, 'asfalto', asph=True)
t.ribbon(0, END, -HALF - 1.6, -HALF, 'arcen', -.75, 0)
t.ribbon(0, END, HALF, HALF + 1.6, 'arcen', 0, -.75)
t.done()

t = Part('nacional_marcas')
LIFT = .03
for o in (-HALF + .75, HALF - .75):
    t.ribbon(3 if V.sitio else 0, END, o - .075, o + .075, 'pintura', LIFT, LIFT)
for k in (-1, 1):
    t.ribbon(H0 - 25, H1 + 25, lambda s, k=k: k * med(s) - .05, lambda s, k=k: k * med(s) + .05, 'pintura', LIFT, LIFT)
s = 5.0 if V.sitio else 0.0
while s < END - 6:                                                         # eje discontinuo fuera de la mediana
    if s + 5.5 < H0 - 25 or s > H1 + 25:
        t.ribbon(s, s + 5.5, -.05, .05, 'pintura', LIFT, LIFT)
    s += 14.5
s = H0
while s < H1:                                                              # cebreado cada 5,6 m, inclinado
    t.face([pt(s, -.93, LIFT), pt(s + 1.5, -.93, LIFT), pt(s + 3.0, .93, LIFT), pt(s + 1.5, .93, LIFT)], 'pintura')
    s += 5.6
sa = s_at(6)                                                               # flecha de giro del carril este
for q in ([(0, -.08), (3.2, -.08), (3.2, .08), (0, .08)], [(3.2, -.35), (4.6, 0), (3.2, .35)],
          [(1.4, .08), (2.4, .8), (2.4, 1.0), (1.4, .28)], [(2.0, 1.25), (2.9, 1.15), (2.6, .55)]):
    t.face([pt(sa + a, -2.9 + b, LIFT) for a, b in q], 'pintura')
t.done()

# bionda: perfil de doble onda y postes cada 4 m, entre la nacional y el circuito
t = Part('nacional_bionda')
B0, B1, OB = s_at(-150), s_at(75), HALF + .55
prof = [(0, .44), (-.08, .48), (-.08, .54), (0, .58), (0, .62), (-.08, .66), (-.08, .72), (0, .76)]
for s0 in np.arange(B0, B1, 4.0):
    if BUS['bionda_libre_s'][0] - 4 < s0 < BUS['bionda_libre_s'][1]:          # sitio de la parada del autobus
        continue
    for (o0, z0), (o1, z1) in zip(prof, prof[1:]):
        t.face([pt(s0, OB + o0, z0), pt(s0 + 4, OB + o0, z0), pt(s0 + 4, OB + o1, z1), pt(s0, OB + o1, z1)], 'galva')
    t.box(s0, OB + .12, .10, .12, -.8, .74, 'galva')
    t.box(s0, OB - .1, .02, .02, .58, .64, 'ambar')
t.done()

t = Part('nacional_hitos_y_senales')
for i, s in enumerate(np.arange(20, END - 10, 50)):
    for o in (-HALF - .55, HALF + 1.0):
        t.box(s, o, .06, .12, -.5, .72, 'blanco')
        t.box(s, o, .064, .124, .72, .92, 'negro')
        t.box(s, o, .07, .05, .77, .87, 'ambar')
        t.box(s, o, .06, .12, .92, 1.02, 'blanco')


def text(body, s, o, z, size, m, face_s):
    cu = bpy.data.curves.new(body, 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, 'CENTER', 'CENTER'
    ob = bpy.data.objects.new('txt_' + body, cu)
    p = pt(s + face_s * .035, o)
    tx, ty = (np.interp(s, S, T[:, k]) * face_s for k in (0, 1))
    ob.location = (*p[:2], p[2] + z)
    ob.rotation_euler = (math.pi / 2, 0, math.atan2(ty, tx) + math.pi / 2)
    cu.materials.append(M[m])
    COL.objects.link(ob)


# quien va hacia Vimianzo (x decreciente) lleva las senales a su derecha, del lado del circuito
s = s_at(38)
for d in (-1.0, 1.0):
    t.box(s - .08, HALF + 2.6 + d, .09, .09, -1.2, 3.1, 'galva')
t.box(s, HALF + 2.6, .05, 3.1, 2.0, 3.1, 'negro')
t.box(s, HALF + 2.6, .054, 3.0, 2.05, 3.05, 'blanco')
text('Vimianzo  2', s, HALF + 2.6, 2.55, .52, 'negro', 1)
s = s_at(-35)
t.box(s - .07, HALF + 1.2, .07, .07, -1, 1.3, 'galva')
t.box(s, HALF + 1.2, .05, .95, 1.0, 1.5, 'blanco')
t.box(s, HALF + 1.2, .054, .88, 1.04, 1.46, 'naranja')
text('AC-432', s, HALF + 1.2, 1.25, .25, 'negro', 1)
t.done()

# raqueta de tierra al sur de la nacional, donde el autobus da la vuelta para volver a la parada del circuito
t = Part('nacional_raqueta')
sr, rr = BUS['raqueta']['s'], BUS['raqueta']['radio_m']
oc = -BUS['raqueta']['centro_o_m']
rows = []
for f in (0, .35, .7, .9, 1.0, 1.12):
    row = []
    for i in range(48):
        a = 2 * math.pi * i / 48
        w = f * rr * (1 + .025 * math.sin(3 * a + 1) + .02 * math.sin(7 * a)) if f >= .9 else f * rr
        row.append(pt(sr + w * math.cos(a), min(oc + w * math.sin(a), HALF - 1), -.05 if f <= 1 else -1.6))
    rows.append(row)
for a, b in zip(rows, rows[1:]):
    for i in range(48):
        j = (i + 1) % 48
        t.face([a[i], b[i], b[j], a[j]] if a is not rows[0] else [a[0], b[i], b[j]], 'arcen')
t.done()

# explanada del autobus delante del puente del castillo (castillo_sitio.py)
Q = V.sitio
if Q:
    t = Part('nacional_explanada')
    z0 = Q.pz + .13
    g = 2.0                                                                # malla de 2 m recortada al borde
    ring = Q.plaza
    rows = [Q.pc + (ring - Q.pc) * f for f in np.linspace(0, 1, 8)]
    for a, b in zip(rows, rows[1:]):
        for i in range(len(ring)):
            j = (i + 1) % len(ring)
            q = [a[i], b[i], b[j], a[j]] if np.hypot(*(a[i] - a[j])) > 1e-6 else [a[i], b[i], b[j]]
            t.face([(*p, z0) for p in q], 'asfalto', [(p[0] / (2 * HALF), p[1] / 12) for p in q])
    out = Q.pc + (ring - Q.pc) * (1 + 1.6 / np.hypot(*(ring - Q.pc).T))[:, None]
    for i in range(len(ring)):
        j = (i + 1) % len(ring)
        m = (ring[i] + ring[j]) / 2
        if np.hypot(*(P - m).T).min() < HALF + .5:                         # boca de la carretera
            continue
        t.face([(*ring[i], z0), (*out[i], z0 - .7), (*out[j], z0 - .7), (*ring[j], z0)], 'arcen')

    def q3(a, b, dz=0.0):
        '''a metros a lo largo de la parada, b metros desde la verja hacia fuera.'''
        return (*(Q.gate + Q.t * a + Q.u * b), z0 + dz)

    def slab(a0, a1, b0, b1, z1, m, lo=-.6):
        c = [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
        v = [q3(a, b, lo) for a, b in c] + [q3(a, b, z1) for a, b in c]
        for f in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            t.face([v[i] for i in f], m)

    w = float(G.CFG['castillo']['parada_m']) / 2
    slab(-w, w, .1, Q.acera, .07, 'losa')                                  # acera de la parada
    slab(-w, w, Q.acera - .15, Q.acera, .09, 'blanco')
    for a0, a1, b0, b1 in ((-6.5, 6.5, .35, .47), (-6.5, 6.5, 3.2, 3.32), (-6.5, -6.38, .35, 3.32), (6.38, 6.5, .35, 3.32)):
        t.face([q3(a, Q.acera + b, .02) for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))], 'amarillo')
    slab(4.0, 4.09, 3.2, 3.29, 2.7, 'galva', 0)                            # poste de parada
    slab(3.8, 4.29, 3.22, 3.27, 2.65, 'amarillo', 2.05)
    t.done()
    cu = bpy.data.curves.new('BUS', 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y = 'BUS', 2.0, 'CENTER', 'CENTER'
    ob = bpy.data.objects.new('txt_BUS', cu)
    ob.location = q3(0, Q.acera + 1.85, .02)
    ob.rotation_euler = (0, 0, math.atan2(Q.t[1], Q.t[0]) + math.pi)
    cu.materials.append(M['amarillo'])
    COL.objects.link(ob)

print('TRIS', {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in COL.objects if o.type == 'MESH'})
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A.out))
