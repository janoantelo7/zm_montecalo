"""
create_piston_cup.py - Copas Piston de Montecalo (sustituyen a los cristales de Eter).

Trofeo de 46 u.: peana lacada con placa, corona de kart, biela y un piston abierto como copa con dos asas.
Tres modelos con la misma malla: mc_prop_copa_piston_oro / _plata / _bronce. El frente (placa) mira a +X.

  blender -b --factory-startup --python tools/blender/create_piston_cup.py -- --out <carpeta> [--quick]   # imagenes
  python tools/blender/gen_piston_cup.py                                                                  # exportar

--export escribe los XMODEL_BIN en el repo y en la raiz de BO3, las texturas en texture_assets/zm_montecalo/ y los
bloques del GDT. Si el repo no cuelga de la raiz de BO3 (un worktree), solo escribe el repo y deja las texturas en --out.
"""
import math
import os
import re
import shutil
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import circuit_paint as P  # noqa: E402
import circuit_export as X  # noqa: E402  (bloques del GDT y escritor de XMODEL_BIN)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[argv.index("--out") + 1]) if "--out" in argv else os.path.join(tempfile.gettempdir(), "mc_copa")
QUICK = "--quick" in argv
EXPORT = "--export" in argv
PI2 = 2 * math.pi
METAL, BASE = 0, 1
TILE = 32.0                                          # u. por repeticion del metal
CUPS = {"oro": ("d9a02c", "1", "PRIMERO"), "plata": ("c3c8cc", "2", "SEGUNDO"), "bronce": ("b06a38", "3", "TERCERO")}
# atlas de la peana (1024): laca abajo y las tres placas arriba (oro, plata, bronce)
LACQ_V, PLATE0, PLATE_H = (.02, .36), .4, .2


class Mesh:
    def __init__(self):
        self.v, self.f, self.uv, self.m = [], [], [], []

    def face(self, pts, uv, mat=METAL):
        i = len(self.v)
        self.v += [V(p) for p in pts]
        self.f.append(tuple(range(i, i + len(pts))))
        self.uv.append(uv)
        self.m.append(mat)

    def lathe(self, prof, seg=40, mat=METAL, at=Matrix(), caps=(False, False), rad=None, dark=()):
        """prof [(r, z)] de abajo a arriba por fuera; rad(k, r) deforma el radio (dientes)."""
        rad = rad or (lambda k, r: r)
        g = [[at @ V((rad(k, r) * math.cos(PI2 * k / seg), rad(k, r) * math.sin(PI2 * k / seg), z)) for k in range(seg)] for r, z in prof]
        L = [0]
        for a, b in zip(prof, prof[1:]):
            L.append(L[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        U = max(1, round(PI2 * max(r for r, _ in prof) / TILE))

        def vv(i):
            return LACQ_V[0] + (LACQ_V[1] - LACQ_V[0]) * L[i] / L[-1] if mat == BASE else L[i] / TILE
        for i in range(len(prof) - 1):
            if i in dark:                                                    # ranura de segmento: laca negra
                for k in range(seg):
                    n = (k + 1) % seg
                    self.face([g[i][k], g[i][n], g[i + 1][n], g[i + 1][k]],
                              [(k / seg, .1), ((k + 1) / seg, .1), ((k + 1) / seg, .13), (k / seg, .13)], BASE)
                continue
            for k in range(seg):
                n = (k + 1) % seg
                a, b = U * k / seg, U * (k + 1) / seg
                self.face([g[i][k], g[i][n], g[i + 1][n], g[i + 1][k]], [(a, vv(i)), (b, vv(i)), (b, vv(i + 1)), (a, vv(i + 1))], mat)
        for use, ring, inv in ((caps[0], 0, True), (caps[1], -1, False)):
            if use:
                r = prof[ring][0]
                s = (.32 / 21) if mat == BASE else 1 / TILE
                uv = [(.5 + r * math.cos(PI2 * k / seg) * s, (.19 if mat == BASE else .5) + r * math.sin(PI2 * k / seg) * s) for k in range(seg)]
                p = g[ring]
                self.face(p[::-1] if inv else p, uv[::-1] if inv else uv, mat)

    def tube(self, pts, r, seg=12):
        pts = [V(p) for p in pts]
        rr = r if isinstance(r, list) else [r] * len(pts)
        g, t, L = [], 0, []
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = V((1, 0, 0)); b = d.cross(a).normalized()        # todas las asas estan en el plano YZ
            g.append([p + (a * math.cos(PI2 * k / seg) + b * math.sin(PI2 * k / seg)) * rr[i] for k in range(seg)])
            t += (p - pts[i - 1]).length if i else 0
            L.append(t / TILE)
        for i in range(len(pts) - 1):
            for k in range(seg):
                n = (k + 1) % seg
                q = [g[i][k], g[i][n], g[i + 1][n], g[i + 1][k]]
                self.face(q, [(k / seg * .25, L[i]), ((k + 1) / seg * .25, L[i]), ((k + 1) / seg * .25, L[i + 1]), (k / seg * .25, L[i + 1])])

    def prism(self, poly, x0, x1, ch=.25):
        """poligono (y, z) antihorario visto desde +X, extruido en X con bisel."""
        c = sum((V((0, y, z)) for y, z in poly), V()) / len(poly)

        def ring(x, inset):
            out = []
            for y, z in poly:
                p = V((0, y, z)); d = (c - p)
                out.append(V((x, 0, 0)) + p + d.normalized() * inset)
            return out
        rs = [ring(x0, ch), ring(x0 + ch, 0), ring(x1 - ch, 0), ring(x1, ch)]
        n = len(poly)

        def uv(p):
            return ((p.y + p.x) / TILE, p.z / TILE)
        for a, b in zip(rs, rs[1:]):
            for k in range(n):
                q = [a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]]
                self.face(q, [uv(p) for p in q])
        self.face(rs[0][::-1], [uv(p) for p in rs[0][::-1]])
        self.face(rs[3], [uv(p) for p in rs[3]])


def ring_x(m, z, ro, ri, hw, seg=32):
    """anillo de biela con eje X (hueco pasante)."""
    at = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    c = .3
    m.lathe([(ri, -hw + c), (ri + c, -hw), (ro - c, -hw), (ro, -hw + c), (ro, hw - c), (ro - c, hw), (ri + c, hw), (ri, hw - c), (ri, -hw + c)], seg, at=at)


def cup(row):
    m = Mesh()
    v0, v1 = PLATE0 + PLATE_H * row, PLATE0 + PLATE_H * (row + 1)
    # peana lacada en dos escalones
    m.lathe([(10.2, 0), (10.6, .4), (10.6, 1.0), (10, 1.5), (10, 6.0), (9.6, 6.5), (3, 6.5)], 48, BASE, caps=(True, True))
    # placa curva
    n, a0 = 12, math.radians(34)
    for k in range(n):
        a, b = -a0 + 2 * a0 * k / n, -a0 + 2 * a0 * (k + 1) / n
        r = 10.14
        q = [V((r * math.cos(t), r * math.sin(t), z)) for t, z in ((a, 1.8), (b, 1.8), (b, 5.7), (a, 5.7))]
        u0, u1 = k / n, (k + 1) / n
        m.face(q, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], BASE)
    # corona de kart (dientes) y cubo
    z = 6.5
    teeth = lambda k, r: r - (.95 if k % 4 in (2, 3) and r > 8 else 0)      # noqa: E731
    m.lathe([(5, z), (8.9, z), (8.9, z + .9), (5.2, z + .9)], 96, rad=teeth)
    m.lathe([(5.6, z + .8), (5.6, z + 1.4), (5.2, z + 1.8), (2, z + 1.8)], 32, caps=(False, True))
    for k in range(6):
        t = PI2 * (k + .5) / 6
        m.lathe([(.7, z + .9), (.7, z + 1.5), (.5, z + 1.7)], 6, at=Matrix.Translation((7 * math.cos(t), 7 * math.sin(t), 0)), caps=(False, True))
    # biela: cabeza, tornillos, cuerpo en I y pie
    zc = 13.2
    ring_x(m, zc, 5.4, 3.5, 1.9)
    for s in (-1, 1):
        at = Matrix.Translation((0, s * 5.5, 0))
        m.lathe([(1.0, 10.0), (1.35, 10.3), (1.35, 12.9), (1.1, 13.1), (1.1, 13.3), (1.35, 13.5), (1.35, 16), (1.0, 16.4)], 14, at=at, caps=(True, True))
        m.lathe([(.8, 9.0), (1, 9.2), (1, 10.1)], 6, at=at, caps=(True, False))
        m.lathe([(.85, 16.3), (.85, 17.1), (.6, 17.4)], 6, at=at, caps=(False, True))
    top = 29.5
    for s in (-1, 1):                                                        # alas de la I
        q = [(s * 4.2, 17.0), (s * 2.5, top), (s * 1.5, top), (s * 2.9, 17.0)]
        m.prism(q if s > 0 else q[::-1], -1.5, 1.5)
    m.prism([(-3.1, 16.8), (3.1, 16.8), (1.7, top), (-1.7, top)], -.6, .6, .05)      # alma
    m.prism([(-4.2, 16.4), (4.2, 16.4), (3.9, 18.8), (0, 20.2), (-3.9, 18.8)], -1.5, 1.5)
    # piston abierto como copa: falda, segmentos, labio y cuenco
    R = 8.0
    p = [(2, 27.2), (7.0, 27.2), (7.0, 25.2), (7.2, 25.0), (7.8, 25.0), (R, 25.2), (R, 34.4)]
    for k in range(3):
        g = 34.4 + k * 1.35
        p += [(R, g), (R - .55, g + .06), (R - .55, g + .7), (R, g + .76)]
    p += [(R, 38.6), (R + .15, 40.5), (R + .75, 42.8), (R + 1.6, 44.8), (R + 1.95, 45.3), (R + 1.95, 45.8), (R + 1.6, 46.1), (R + 1.1, 45.9),
          (R + .2, 43.6), (R - .6, 41), (R - 1.6, 38.8), (R - 3.6, 37.4), (2.2, 36.9)]
    q = [p[0]]
    for x in p[1:]:
        if x != q[-1]:
            q.append(x)
    dark = [i for i in range(len(q) - 1) if min(q[i][0], q[i + 1][0]) == R - .55 and 34 < q[i][1] < 38.5]
    m.lathe(q, 48, caps=(True, True), dark=dark)
    # bulon a la vista por los dos lados (eje X, como la biela)
    for s in (-1, 1):
        at = Matrix.Translation((0, 0, 30)) @ Matrix.Rotation(s * math.pi / 2, 4, "Y")
        m.lathe([(3.2, 6.6), (3.2, 8.1), (2.9, 8.4), (2.2, 8.4), (2.1, 8.2), (2.1, 7.4)], 28, at=at, caps=(False, True))
    # asas
    for s in (-1, 1):
        c = [(8.6, 42.0), (11.2, 43.0), (13.9, 42.3), (15.2, 39.6), (14.6, 36.4), (12.6, 33.6), (10.4, 31.6), (8.9, 29.8), (7.6, 28.6)]
        pts = []
        for i in range(len(c) - 1):                                          # Catmull-Rom
            a, b, d, e = (np.array(c[max(0, min(len(c) - 1, i + j))]) for j in (-1, 0, 1, 2))
            for t in (0, .25, .5, .75):
                pts.append(.5 * (2 * b + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t ** 2 + (3 * b - a - 3 * d + e) * t ** 3))
        pts.append(np.array(c[-1]))
        r = [.62 + .38 * math.sin(math.pi * i / (len(pts) - 1)) for i in range(len(pts))]
        m.tube([(0, s * y, z) for y, z in pts], r)
    return m


def build(name, mesh, mats, col):
    me = bpy.data.meshes.new(name)
    me.from_pydata(mesh.v, [], mesh.f)
    me.uv_layers.new(name="uv").data.foreach_set("uv", [c for f in mesh.uv for p in f for c in p])
    for x in mats:
        me.materials.append(x)
    me.polygons.foreach_set("material_index", mesh.m)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.002)
    bmesh.ops.dissolve_degenerate(bm, dist=.001, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    plate = [f for f in bm.faces if f.material_index == BASE and f.normal.dot(V((f.calc_center_median().x, f.calc_center_median().y, 0))) < -1]
    bmesh.ops.reverse_faces(bm, faces=plate)                                  # la placa es una lamina abierta: siempre hacia fuera
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-4], context="FACES")
    bmesh.ops.delete(bm, geom=[x for x in bm.verts if not x.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(35))
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    w = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
    w.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier="wn")
    me.calc_loop_triangles()
    print("[MODELO]", name, len(me.loop_triangles), "tris", len(me.vertices), "verts", tuple(round(x, 1) for x in ob.dimensions))
    return ob


# --- texturas ----------------------------------------------------------------
def tile_noise(S, freq, seed, octv=4):
    """Ruido que repite en U y V (funde cuatro copias desplazadas)."""
    y, x = np.mgrid[0:S, 0:S] / S
    out, w = 0, 0
    for dx in (0, 1):
        for dy in (0, 1):
            k = (x if dx else 1 - x) * (y if dy else 1 - y)
            out = out + k * (P.fbm(np.stack([x - dx, y - dy, 0 * x], -1), freq, seed, octv) - .5)
            w = w + k * k
    return (out / np.sqrt(w) + .5).astype(np.float32)


def scratches(S, n, seed, lmin=.03, lmax=.2):
    r = np.random.RandomState(seed)
    out = np.zeros((S, S), np.float32)
    for _ in range(n):
        x, y, a, L, w = r.rand() * S, r.rand() * S, r.rand() * PI2, r.uniform(lmin, lmax) * S, r.uniform(.25, 1)
        t = np.arange(0, L, .6)
        xi, yi = (x + np.cos(a) * t).astype(int) % S, (y + np.sin(a) * t).astype(int) % S
        out[yi, xi] = np.maximum(out[yi, xi], w * np.sin(np.pi * t / L))
    return out


def paint_metal(hexa, S, seed):
    big, fine, spots = tile_noise(S, 3, seed), tile_noise(S, 40, seed + 9), tile_noise(S, 7, seed + 20, 6)
    sc = scratches(S, 150, seed)
    c = np.broadcast_to(P.lin(hexa), (S, S, 3)) * (.86 + .28 * big)[..., None]
    grime = P.smoothstep(.56, .82, spots)
    c = P.mix(c, P.lin("2a1d10"), grime * .6)                               # grasa seca
    c = P.mix(c, np.clip(P.lin(hexa) * 1.25, 0, 1), sc * .3)
    h = fine * .35 - grime * .25 - sc * .5
    g = .84 - .16 * big - .38 * grime - .10 * sc + .05 * fine
    return np.clip(c, 0, 1), P.normal(h, 2.2), np.clip(g, .1, 1), 1 - grime * .5


def paint_base(S):
    y, x = np.mgrid[0:S, 0:S] / S
    q = np.stack([np.cos(x * PI2), np.sin(x * PI2), y * 6], -1)
    n1, n2 = P.fbm(q, 1.6, 50), P.fbm(q, 6, 61)
    sc = scratches(S, 120, 70)
    c = np.broadcast_to(P.lin("0d0c0c"), (S, S, 3)) * (.8 + .5 * n1)[..., None]
    dust = P.smoothstep(.5, .75, n2) * .35
    c = np.array(P.mix(P.mix(c, P.lin("6b5c48"), dust), P.lin("4a4642"), sc * .7))
    g = .78 - .5 * dust - .3 * sc
    h = -sc * 1.0
    metal = np.zeros((S, S), np.float32)
    b, gr = P.fbm(q, 2.0, 90), P.smoothstep(.58, .78, P.fbm(q, 3.5, 95))
    for row, (hexa, num, word) in enumerate(CUPS.values()):                  # placas grabadas, 12 x 3.9 u.
        a0, a1 = round(S * (PLATE0 + PLATE_H * row)), round(S * (PLATE0 + PLATE_H * (row + 1)))
        H, z = a1 - a0, slice(a0, a1)
        T = round(S * 3.9 / 12)                                              # rotulo en su proporcion real; luego se encoge a la franja
        yy, xx = np.mgrid[0:T, 0:S] / np.array([T, S]).reshape(2, 1, 1)
        d = np.minimum(np.minimum(xx, 1 - xx) * 12, np.minimum(yy, 1 - yy) * 3.9)
        t = np.maximum(P.text_mask(S, T, [("COPA PISTÓN", P.IMP, .5, .70, .27, .80, 0)]),
                       P.text_mask(S, T, [("GRAN PREMIO MONTECALO", P.ARN, .5, .43, .15, .84, 0), (num + "º  " + word, P.ARB, .5, .19, .15, .6, 0)]))
        ink = np.maximum(t, ((d > .16) & (d < .24)).astype(np.float32))
        f = np.linspace(0, T, H + 1)
        ink = np.stack([ink[int(f[k]):max(int(f[k]) + 1, int(np.ceil(f[k + 1])))].mean(0) for k in range(H)])
        pc = np.broadcast_to(P.lin(hexa), (H, S, 3)) * (.8 + .35 * b[z])[..., None]
        c[z] = P.mix(P.mix(pc, P.lin("2a1d10"), gr[z] * .45), P.lin("120c07"), ink * .92)
        g[z] = .72 - .3 * gr[z] - .4 * ink
        h[z] = -ink * 2.5 - sc[z] * .6
        metal[z] = (1 - ink) * (1 - gr[z] * .6)
    return np.clip(c, 0, 1), P.normal(h, 2.0), np.clip(g, .1, 1), metal


def game_maps(maps):
    """BO3 no tiene 'metallic': el metal va con difuso oscuro y su color en el mapa especular."""
    c, n, g, m = maps
    m = m[..., None]
    s = np.clip(.22 * (1 - m) + c * m, 0, 1)
    n = np.array(n)
    n[..., 1] = 1 - n[..., 1]                                                 # verde hacia abajo (DirectX)
    return {"c": c * (1 - .8 * m), "n": n, "g": g, "s": s}


def save(name, a, srgb):
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, -1)
    h, w = a.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(a, 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw, im.file_format = os.path.join(OUT, "tex", name + ".tif"), "TIFF"
    im.save()
    im.pack()
    return im


TEX, MATS = set(), {}


def material(name, maps, shared=None):
    """shared: nombre de las texturas _n y _g comunes."""
    m = bpy.data.materials.new("mc_mat_" + name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]

    def tex(s, a):                                                            # solo para las imagenes de Blender
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = save("mc_img_%s_%s" % (name, s), a, s == "c")
        return t.outputs[0]
    if EXPORT:
        for k, a in game_maps(maps).items():
            own = shared if shared and k in "ng" else name
            if (own, k) not in TEX:
                TEX.add((own, k))
                save("mc_img_%s_%s" % (own, k), a, k in "cs")
        MATS[m.name] = {"colorMap": "mc_img_%s_c" % name, "specColorMap": "mc_img_%s_s" % name,
                        "normalMap": "mc_img_%s_n" % (shared or name), "cosinePowerMap": "mc_img_%s_g" % (shared or name)}
        return m
    nn, inv = nt.nodes.new("ShaderNodeNormalMap"), nt.nodes.new("ShaderNodeInvert")
    nt.links.new(tex("c", maps[0]), bs.inputs["Base Color"])
    nt.links.new(tex("n", maps[1]), nn.inputs["Color"])
    nt.links.new(nn.outputs[0], bs.inputs["Normal"])
    nt.links.new(tex("g", maps[2]), inv.inputs["Color"])
    nt.links.new(inv.outputs[0], bs.inputs["Roughness"])
    nt.links.new(tex("m", maps[3]), bs.inputs["Metallic"])
    return m


# --- presentacion ------------------------------------------------------------
def aim(o, t):
    o.rotation_euler = (V(t) - o.location).to_track_quat("-Z", "Y").to_euler()


def flat(name, c, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def render(col):
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=4000)
    bpy.context.object.data.materials.append(flat("suelo", (.045, .045, .047), .55))
    # silueta de jugador (72 u.)
    man = flat("jugador", (.30, .32, .34), .8)
    for r, d, z in ((7, 38, 19), (9.5, 24, 49), (4.8, 10, 67)):
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, location=(-22, 74, z), vertices=32)
        bpy.context.object.data.materials.append(man)
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.10, .12, .16, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 1.2
    for loc, e, s, c in (((120, -90, 130), 420000, 70, (1, .86, .66)), ((-90, 110, 110), 260000, 60, (.55, .7, 1)),
                         ((150, 60, 40), 160000, 90, (1, .95, .9))):
        ld = bpy.data.lights.new("l", "AREA")
        ld.energy, ld.size, ld.color = e, s, c
        lo = bpy.data.objects.new("l", ld)
        lo.location = loc
        col.objects.link(lo)
        aim(lo, (0, 0, 25))
    sc.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP"):
            try:
                pr.compute_device_type = kind
            except TypeError:
                continue
            pr.get_devices()
            if any(d.type == kind for d in pr.devices):
                for d in pr.devices:
                    d.use = d.type == kind
                sc.cycles.device = "GPU"
                break
    except Exception as e:  # noqa: BLE001
        print("[CYCLES] CPU", e)
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.render.resolution_percentage = 60 if QUICK else 100
    sc.cycles.samples = 48 if QUICK else 160
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    for n, loc, t, lens in (("copas_conjunto", (175, -18, 50), (0, 12, 31), 40), ("copa_detalle", (98, -26, 40), (0, 0, 23.5), 44)):
        cd = bpy.data.cameras.new(n)
        cd.lens = lens
        co = bpy.data.objects.new(n, cd)
        co.location = loc
        col.objects.link(co)
        aim(co, t)
        sc.camera = co
        sc.render.filepath = os.path.join(OUT, n + ".png")
        bpy.ops.render.render(write_still=True)
        print("[RENDER]", sc.render.filepath)


# --- exportar ----------------------------------------------------------------
def export(objects):
    in_bo3 = os.path.exists(os.path.join(X.BO3, "bin", "linker_modtools.exe"))
    roots = [X.REPO] + ([X.BO3] if in_bo3 else [])
    new = {}
    for own, k in sorted(TEX):
        n = "mc_img_%s_%s" % (own, k)
        if k == "s":
            new[n] = X.image(n, "g").replace('"Linear1ch"', '"sRGB3ch"').replace('"glossMap"', '"specularMap"')
        else:
            new[n] = X.image(n, k)
    for n, maps in MATS.items():
        new[n] = X.block(n, "material.gdf", dict(maps, glossSurfaceType="<custom>", materialCategory="Geometry", materialType="lit",
                                                 surfaceType="metal", template="material.template", usage="<not in editor>"))
    for ob in objects:
        me = ob.data
        me.calc_loop_triangles()
        uv = me.uv_layers[0].data
        tris = []
        for t in me.loop_triangles:                                          # BO3 enrolla las caras en sentido horario
            tris.append((t.material_index, [(me.loops[i].vertex_index, tuple(me.corner_normals[i].vector), (uv[i].uv[0], 1 - uv[i].uv[1]))
                                            for i in (t.loops[0], t.loops[2], t.loops[1])]))
        mats = [x.name for x in me.materials]
        for root in roots:
            d = os.path.join(root, "model_export", "zm_montecalo", "04_props")
            os.makedirs(d, exist_ok=True)
            X.write_xmodel_bin(os.path.join(d, ob.name + ".XMODEL_BIN"), [tuple(v.co) for v in me.vertices], tris, mats, ob.name)
        # High: sin colision de bala no recibiria los disparos
        new[ob.name] = X.block(ob.name, "xmodel.gdf", {
            "BulletCollisionLOD": "High", "ShadowLOD": "Auto", "dropLOD": "Auto", "highLodDist": "0", "lodPresets": "custom",
            "filename": "zm_montecalo\\\\04_props\\\\%s.XMODEL_BIN" % ob.name, "numLods": "4",
            "autogenMediumLod": "1", "autogenMediumLodPercent": "50", "autogenLowLod": "1", "autogenLowLodPercent": "25",
            "autogenLowestLod": "1", "autogenLowestLodPercent": "10", "materials": "".join(x + "\\r\\n" for x in mats),
            "noCastShadow": "0", "scale": "1", "type": "rigid"})
    path = os.path.join(X.REPO, "source_data", "zm_montecalo_assets.gdt")
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")

    def find(n):
        return re.search(r'\t"%s" \( "[^"]+" \)\n\t\{\n.*?\n\t\}\n' % re.escape(n), s, re.S)
    pos = find("mc_prop_kart_overturned").end()
    for n, b in new.items():
        m = find(n)
        a, z = (m.start(), m.end()) if m else (pos, pos)
        s = s[:a] + b + "\n" + s[z:]
        pos = a + len(b) + 1
    if s.replace("\n", nl) != raw:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(s.replace("\n", nl))
    # las texturas al final: build_and_deploy.ps1 mira si faltan para saber si hay que regenerar
    if in_bo3:
        dst = os.path.join(X.BO3, "texture_assets", "zm_montecalo")
        os.makedirs(dst, exist_ok=True)
        for own, k in TEX:
            shutil.copy(os.path.join(OUT, "tex", "mc_img_%s_%s.tif" % (own, k)), dst)
    print("[EXPORT]", len(new), "bloques del GDT,", len(TEX), "texturas ->", "BO3" if in_bo3 else OUT)


def main():
    os.makedirs(os.path.join(OUT, "tex"), exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.context.scene.collection
    S = 512 if QUICK and not EXPORT else 1024
    base = material("copa_peana", paint_base(S))
    obs = []
    for i, (k, (hexa, _, _)) in enumerate(CUPS.items()):
        obs.append(build("mc_prop_copa_piston_" + k, cup(i), [material("copa_" + k, paint_metal(hexa, S, 11), "copa_metal"), base], col))
        obs[-1].location.y = (0, -38, 38)[i]
    if EXPORT:
        export(obs)
    else:
        render(col)


main()
