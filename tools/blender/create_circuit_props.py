"""
create_circuit_props.py - modelos del kartodromo de zm_montecalo (reparto de Alvaro).

  mc_env_floodlight_tower / _off   torre de focos encendida / rota y apagada (+X = hacia donde alumbra)
  mc_mech_watchtower               torre de vigilancia (+X = lado del foco)
  mc_mech_watchtower_lamp / _on    su foco giratorio, apagado / encendido (origen en el eje de giro)
  mc_sign_ad_banner_01..06         lonas de publicidad        (cara a +X, base en z = 0)
  mc_sign_zone_<zona>              carteles de zona con flecha (cara a +X)
  mc_sign_chevron_yellow / _red    flechas de curva            (cara a +X)

1 unidad de Blender = 1 unidad de Radiant. Origen en la base, centrado. Los pies bajan hasta z = -24
para que no floten en cuesta.
Uso: blender.exe -b --factory-startup --python create_circuit_props.py -- --out <carpeta> [--quick] [--shots 12]
     ... -- --export     escribe los XMODEL_BIN, las texturas y el GDT (lo normal: tools/blender/gen_circuit_props.py)
"""
import math
import os
import random
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import circuit_paint as P  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(n, d=None):
    return argv[argv.index(n) + 1] if n in argv else d


P.QUICK = "--quick" in argv
EXPORT = "--export" in argv
OUT = os.path.abspath(opt("--out", os.path.join(tempfile.gettempdir(), "mc_circuit_props")))
TRIM, ON, OFF, SIGN = "mc_mat_circuit_trim", "mc_mat_flood_lens_on", "mc_mat_flood_lens_off", "mc_mat_circuit_signs"
V = Vector


# ---------------------------------------------------------------------------
# Constructor de malla con UV directas sobre el trim
# ---------------------------------------------------------------------------
class Build:
    def __init__(self, seed=1):
        self.v, self.f, self.uv, self.m, self.mats = [], [], [], [], []
        self.rnd = random.Random(seed)

    def face(self, pts, uvs, mat=TRIM):
        i = len(self.v)
        self.v += [V(p) for p in pts]
        self.f.append(tuple(range(i, i + len(pts))))
        self.uv.append(uvs)
        if mat not in self.mats:
            self.mats.append(mat)
        self.m.append(self.mats.index(mat))

    def two(self, q, uq, r, ur, mat):
        """Cara y reverso con la misma diagonal: si no, en las zonas curvas una cara asoma por la otra."""
        for a, b, c in ((0, 1, 2), (0, 2, 3)):
            self.face([q[a], q[b], q[c]], [uq[a], uq[b], uq[c]], mat)
            self.face([r[c], r[b], r[a]], [ur[c], ur[b], ur[a]], mat)

    def band(self, strip):
        a, h = P.STRIPS[strip]
        return (a + 6) / P.S, (h - 12) / P.S, (h - 12) / P.PPU      # v0, alto en v, alto en unidades

    def tube(self, pts, r, strip="steel", seg=8, caps=True):
        """Tubo por puntos; r numero o lista. Los anillos comparten posicion para suavizar al soldar."""
        pts = [V(p) for p in pts]
        rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
        v0, vh, hu = self.band(strip)
        off, L, nrm, rings, us = self.rnd.random(), 0, None, [], []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            if nrm is None:
                nrm = t.orthogonal().normalized()
            nrm = (nrm - t * nrm.dot(t)).normalized()
            b = t.cross(nrm)
            if i:
                L += (p - pts[i - 1]).length
            us.append(off + L / 128)
            rings.append([p + (nrm * math.cos(a) + b * math.sin(a)) * rs[i]
                          for a in (2 * math.pi * k / seg for k in range(seg))])
        k = min(1, 2 * math.pi * max(rs) / hu) * vh
        s = v0 + self.rnd.random() * (vh - k)
        for i in range(len(pts) - 1):
            for j in range(seg):
                q = (j + 1) % seg
                a, c = s + k * j / seg, s + k * (j + 1) / seg
                self.face([rings[i][j], rings[i][q], rings[i + 1][q], rings[i + 1][j]],
                          [(us[i], a), (us[i], c), (us[i + 1], c), (us[i + 1], a)])
        if caps:
            for ring, rev, rr in ((rings[0], True, rs[0]), (rings[-1], False, rs[-1])):
                w = min(rr * 2, hu)
                uv = [(off + math.cos(2 * math.pi * j / seg) * w / 256, v0 + vh * w / hu * (.5 + .5 * math.sin(2 * math.pi * j / seg)))
                      for j in range(seg)]
                self.face(ring[::-1] if rev else ring, uv[::-1] if rev else uv)

    def box(self, c, size, strip="steel", rot=None, bevel=.35, plank=None):
        """Caja biselada; U sigue el lado largo. plank = usa una sola tabla (0..3) de la franja de madera."""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts:
            v.co = V((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        if bevel:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * .3), segments=1, affect="EDGES")
        bm.normal_update()
        v0, vh, hu = self.band(strip)
        if plank is not None:
            v0, vh, hu = v0 + vh * (plank % 4) / 4 + .002, vh / 4 - .004, hu / 4
        R = rot.to_3x3() if rot else Matrix.Identity(3)
        order = sorted(range(3), key=lambda a: -size[a])
        off = [self.rnd.random() for _ in range(6)]
        for f in bm.faces:
            n = max(range(3), key=lambda a: abs(f.normal[a]))
            la, sa = [a for a in order if a != n]
            w = min(size[sa], hu)
            s = off[n + (3 if f.normal[n] > 0 else 0)]
            s0 = v0 + (vh - vh * w / hu) * s
            uv = [(s + v.co[la] / 128, s0 + vh * w / hu * min(1, max(0, v.co[sa] / size[sa] + .5))) for v in f.verts]
            self.face([R @ v.co + V(c) for v in f.verts], uv)
        bm.free()

    def bar(self, a, b, w, h, strip="steel", up=(0, 0, 1), **k):
        """Perfil rectangular de a a b (w a lo ancho, h segun `up`)."""
        a, b = V(a), V(b)
        x = (b - a).normalized()
        y = V(up).cross(x)
        y = (y if y.length > 1e-3 else V((0, 1, 0)).cross(x)).normalized()
        self.box((a + b) / 2, ((b - a).length, w, h), strip, Matrix((x, y, x.cross(y))).transposed(), **k)

    def lathe(self, prof, c, axis, seg, strip="dark", caps=(True, True)):
        """prof: [(radio, desplazamiento)]"""
        q = V((0, 0, 1)).rotation_difference(V(axis).normalized())
        v0, vh, hu = self.band(strip)
        rg = [[V(c) + q @ V((r * math.cos(a), r * math.sin(a), h)) for a in (2 * math.pi * k / seg for k in range(seg))]
              for r, h in prof]
        cir = max(r for r, _ in prof) * 2 * math.pi / 128
        s, t = self.rnd.random(), [0]
        for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
            t.append(t[-1] + math.hypot(r1 - r0, h1 - h0))
        k = min(1, hu / max(t[-1], .01)) / hu * vh
        for i in range(len(prof) - 1):
            for j in range(seg):
                n = (j + 1) % seg
                a, b = s + cir * j / seg, s + cir * (j + 1) / seg
                self.face([rg[i][j], rg[i][n], rg[i + 1][n], rg[i + 1][j]],
                          [(a, v0 + t[i] * k), (b, v0 + t[i] * k), (b, v0 + t[i + 1] * k), (a, v0 + t[i + 1] * k)])
        for ring, use, rev in ((rg[0], caps[0], True), (rg[-1], caps[1], False)):
            if use:
                uv = [(s + math.cos(2 * math.pi * j / seg) * .04, v0 + vh * (.5 + .4 * math.sin(2 * math.pi * j / seg))) for j in range(seg)]
                self.face(ring[::-1] if rev else ring, uv[::-1] if rev else uv)

    def disc(self, c, axis, r, mat, seg):
        q = V((0, 0, 1)).rotation_difference(V(axis).normalized())
        a = [2 * math.pi * k / seg for k in range(seg)]
        self.face([V(c) + q @ V((r * math.cos(t), r * math.sin(t), 0)) for t in a],
                  [(.5 + .49 * math.cos(t), .5 + .49 * math.sin(t)) for t in a], mat)

    def bolt(self, c, axis, r=.9):
        self.lathe([(r, 0), (r, r * .8), (r * .6, r * 1.1)], c, axis, 6, "steel", (False, True))

    def sheet(self, o, du, dv, strip, n=5, amp=.7, bend=0.0):
        """Chapa ondulada de dos caras: o esquina, du = a lo largo de la onda (U), dv = a traves."""
        o, du, dv = V(o), V(du), V(dv)
        nn = du.cross(dv).normalized()
        v0, vh, hu = self.band(strip)
        s, L = self.rnd.random(), du.length / 128
        m = n * 4
        pt = []
        for i in range(m + 1):
            t = i / m
            d = nn * (amp * math.sin(t * n * 2 * math.pi))
            pt.append([o + dv * t + d, o + dv * t + du * .5 + d + nn * bend, o + dv * t + du + d])
        for i in range(m):
            a, b = v0 + vh * i / m, v0 + vh * (i + 1) / m
            for k in (0, 1):
                q = [pt[i][k], pt[i][k + 1], pt[i + 1][k + 1], pt[i + 1][k]]
                uv = [(s + L * k / 2, a), (s + L * (k + 1) / 2, a), (s + L * (k + 1) / 2, b), (s + L * k / 2, b)]
                self.face(q, uv)
                self.face([p - nn * .25 for p in q[::-1]], uv[::-1])

    def xform(self, fn, start=0):
        for i in range(start, len(self.v)):
            self.v[i] = V(fn(self.v[i]))

    def done(self, name, col, mats, angle=38):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        uv = me.uv_layers.new(name="uv")
        uv.data.foreach_set("uv", [c for f in self.uv for p in f for c in p])
        for m in self.mats:
            me.materials.append(mats[m])
        me.polygons.foreach_set("material_index", self.m)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.002)
        bmesh.ops.dissolve_degenerate(bm, dist=.001, edges=bm.edges)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-4], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(angle))
        ob = bpy.data.objects.new(name, me)
        col.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        w = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
        w.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier="wn")
        me.calc_loop_triangles()
        d = ob.dimensions
        zmin = min(v.co.z for v in me.vertices)
        print("[MODELO] %-30s %6d tris %6d verts  %s u. (z %.0f..%.0f) materiales %s" % (
            name, len(me.loop_triangles), len(me.vertices), "x".join("%.0f" % c for c in d), zmin, zmin + d.z, [m.name for m in me.materials]))
        return ob


# ---------------------------------------------------------------------------
# Piezas
# ---------------------------------------------------------------------------
def lamp(b, c, pitch, yaw=0.0, r=13.0, mat=ON, yoke=True):
    """Foco redondo de proyector. c = centro del cristal, mira a +X con pitch hacia abajo (grados)."""
    st = len(b.v)
    b.lathe([(3.5, -17), (6.5, -16), (8, -11), (r * .93, -4), (r, -1.5), (r + 1.1, -1.2), (r + 1.1, 1.2), (r - .2, 1.2), (r - .7, 0)],
            (0, 0, 0), (1, 0, 0), 20, "dark", (True, False))
    b.disc((.05, 0, 0), (1, 0, 0), r - .6, mat, 20)
    b.box((-20, 0, 0), (7, 8, 9), "dark", bevel=.8)                         # caja del equipo
    for k in (-1.5, 1.5):                                                   # aletas
        b.box((-20, 0, k * 2), (7.8, 9, .8), "dark", bevel=.15)
    for k in (-5, 5):                                                       # rejilla
        w = math.sqrt((r - .5) ** 2 - k * k)
        b.box((1.0, k, 0), (.5, .5, w * 2), "steel", bevel=0)
        b.box((1.3, 0, k), (.5, w * 2, .5), "steel", bevel=0)
    if yoke:
        for s in (-1, 1):
            b.bar((-5, s * (r + 1.9), 0), (-5, s * (r + 1.9), -r - 4), 1.0, 3, up=(1, 0, 0), bevel=.2)
            b.bolt((-5, s * (r + 2.4), 0), (0, s, 0), 1.3)
        b.bar((-5, -r - 2.4, -r - 4), (-5, r + 2.4, -r - 4), 3, 1.0, bevel=.2)
    M = Matrix.Translation(V(c)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(pitch), 4, "Y")
    b.xform(lambda p: M @ p, st)


def ladder(b, x, y, z0, z1, w=15, axis="y", out=0.0, step=12):
    d = V((0, 1, 0)) if axis == "y" else V((1, 0, 0))
    o = V((x, y, 0))
    for s in (-1, 1):
        q = o + d * (s * w / 2)
        b.bar(q + V((0, 0, z0)), q + V((0, 0, z1)), .9, 2.2, up=(1, 0, 0) if axis == "y" else (0, 1, 0), bevel=.2)
    z = z0 + 8
    while z < z1 - 4:
        b.tube([o - d * (w / 2) + V((0, 0, z)), o + d * (w / 2) + V((0, 0, z))], .55, seg=6, caps=False)
        z += step


def floodlight(b, on=True):
    # zapata y placa de anclaje
    b.box((0, 0, -8), (32, 32, 32), "white", bevel=1.2)
    b.box((0, 0, 9), (24, 24, 2), "steel", bevel=.3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.bolt((sx * 9.5, sy * 9.5, 10), (0, 0, 1), 1.3)
    for a in range(4):                                                      # cartelas
        d = V((math.cos(a * math.pi / 2), math.sin(a * math.pi / 2), 0))
        t = d.cross(V((0, 0, 1))) * .4
        q = [d * 5 + V((0, 0, 10)), d * 11 + V((0, 0, 10)), d * 5.2 + V((0, 0, 24))]
        for s in (1, -1):
            pts = [p + t * s for p in q]
            uv = [(.1, .02), (.15, .02), (.1, .12)]
            b.face(pts if s < 0 else pts[::-1], uv if s < 0 else uv[::-1])
    zs = [10, 52, 94, 136, 200, 260, 285, 300, 315, 340, 400, 470]
    rad = lambda z: 6.4 - 2.6 * (z / 500)                                   # noqa: E731
    for i, s in enumerate(("blue", "white", "blue")):                       # franjas del circuito
        z = [10 + 42 * i, 10 + 42 * (i + 1)]
        b.tube([(0, 0, q) for q in z], [rad(q) for q in z], s, 14, caps=False)
    b.tube([(0, 0, z) for z in zs[3:]], [rad(z) for z in zs[3:]], "steel", 14)
    for z in (136, 300, 440):                                               # bridas
        b.lathe([(rad(z) + .1, -2.2), (rad(z) + 1.8, -2), (rad(z) + 1.8, 2), (rad(z) + .1, 2.2)], (0, 0, z), (0, 0, 1), 14, "steel", (False, False))
    # cuadro electrico y manguera
    b.box((-9, 0, 62), (7, 13, 20), "dark", bevel=.6)
    b.box((-12.8, 0, 62), (.8, 11, 17), "dark", bevel=.25)
    b.box((-13.5, 3.8, 62), (.8, 1, 4), "steel", bevel=.2)
    b.tube([(-8, 4.5, 52), (-9, 5, 40), (-7.5, 5.5, 26), (-10, 7, 12), (-14, 9, 8)], .9, "dark", 6)
    b.tube([(-7.6, -3.5, 72), (-7, -3.5, 120), (-6.8, -3.5, 270), (-6.6, -3.5, 285), (-6.4, -3.5, 300), (-6.3, -3.5, 315), (-6, -3.5, 468)], .8, "dark", 6)
    # escalera de gato por detras, con anillos de seguridad
    ladder(b, -16, 0, 84, 300, 14)
    ladder(b, -16, 0, 300, 506, 14)
    for z in range(100, 470, 60):
        for s in (-1, 1):
            b.bar((-16, s * 6.8, z), (-rad(z) * .6, s * 3.0, z), 1, 1.4, bevel=.15)
    rs = [V((-16 - 15 * math.sin(a), -9 * math.cos(a), 0)) for a in np.linspace(0, math.pi, 7)]
    zr = list(range(168, 470, 50))
    for z in zr:
        for p, q in zip(rs, rs[1:]):
            b.bar(p + V((0, 0, z)), q + V((0, 0, z)), .5, 1.8, bevel=0)
    for k in (1, 3, 5):
        for a, c in zip(zr, zr[1:]):
            b.bar(rs[k] + V((0, 0, a)), rs[k] + V((0, 0, c)), 1.6, .4, up=(rs[k].x + 16, rs[k].y, 0), bevel=0)
    # cesta
    H = 462
    b.box((-2, 0, H), (30, 108, 1.4), "plate", bevel=.2)
    for y in (-52, -18, 18, 52):
        b.bar((-17, y, H - 2.5), (13, y, H - 2.5), 2, 3.6, bevel=.3)
    for x in (-16, 12):
        b.bar((x, -54, H - 2.5), (x, 54, H - 2.5), 2, 3.6, bevel=.3)
    for s in (-1, 1):                                                       # tornapuntas
        b.bar((0, s * 3, H - 36), (0, s * 40, H - 4), 2, 2, up=(1, 0, 0), bevel=.2)
    P_ = [(-16, -54), (-16, -9), (-16, 9), (-16, 54), (12, -54), (12, 54), (12, 0)]
    for x, y in P_:
        b.tube([(x, y, H), (x, y, H + 40)], .95, seg=6)
    for z in (20, 40):
        for p, q in (((-16, -54), (-16, -9)), ((-16, 9), (-16, 54)), ((12, -54), (12, 54)), ((-16, -54), (12, -54)), ((-16, 54), (12, 54))):
            b.tube([(*p, H + z), (*q, H + z)], .85, seg=6)
    # bastidor de focos: 2 filas de 3
    for y in (-50, 0, 50):
        b.tube([(15, y, H - 4), (15, y, H + 66)], 1.6, seg=8)
        b.bar((12, y, H), (15, y, H), 2, 3, bevel=.2)
    for z in (H + 4, H + 40):
        b.bar((15, -54, z), (15, 54, z), 2.6, 3.4, bevel=.35)
    miss = () if on else ((0, 1), (1, 0))
    for r, z in enumerate((H + 20, H + 56)):
        for k, y in enumerate((-36, 0, 36)):
            if (r, k) in miss:
                b.bar((17, y - 15, z - 15.5), (17, y + 12, z - 15.5), 3, 1, bevel=.2)
                b.tube([(17, y, z - 14), (22, y + 2, z - 20), (23, y + 1, z - 34)], .6, "dark", 6)
                continue
            br = not on and (r, k) == (0, 2)
            lamp(b, (22, y, z + 1.5), 62 if br else 24 + 4 * r, (k - 1) * 9 + (18 if br else 0), 13, ON if on else OFF)
    if on:
        return
    # rota: el mastil se dobla por la brida central
    z0, z1, ang = 285.0, 315.0, math.radians(27)
    ax = V((-.55, .84, 0)).normalized()

    def fold(p):
        t = min(1, max(0, (p.z - z0) / (z1 - z0)))
        if t <= 0:
            return p
        piv = V((0, 0, z0 + (z1 - z0) * .5))
        return piv + Matrix.Rotation(ang * t, 3, ax) @ (p - piv)
    b.xform(fold)


def watchtower(b):
    H, hf, top = 256, 46, 346
    R = b.rnd
    # patas de tubo hasta el techo
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((sx * hf, sy * hf, -11), (16, 16, 26), "white", bevel=1)
            b.box((sx * hf, sy * hf, 2.6), (11, 11, 1.2), "steel", bevel=.2)
            for q in ((4, 4), (-4, -4), (4, -4), (-4, 4)):
                b.bolt((sx * hf + q[0], sy * hf + q[1], 3.2), (0, 0, 1), .8)
            b.tube([(sx * hf, sy * hf, z) for z in (3, 60, 126)], 3.2, "blue" if sx > 0 else "steel", 10, caps=False)
            b.tube([(sx * hf, sy * hf, z) for z in (126, 200, top)], 3.2, "steel", 10)
            b.lathe([(3.3, -2), (4.6, -1.8), (4.6, 1.8), (3.3, 2)], (sx * hf, sy * hf, 126), (0, 0, 1), 10, "steel", (False, False))
    for z in (126, 240):
        for s in (-1, 1):
            b.tube([(-hf, s * hf, z), (hf, s * hf, z)], 2, seg=8, caps=False)
            b.tube([(s * hf, -hf, z), (s * hf, hf, z)], 2, seg=8, caps=False)
    for z0, z1 in ((14, 122), (130, 236)):                                  # cruces de San Andres
        for s in (-1, 1):
            for a, c in ((-1, 1), (1, -1)):
                e = .9 if a > 0 else -.9
                b.tube([(a * hf, s * (hf + e), z0), (c * hf, s * (hf + e), z1)], 1.25, seg=6, caps=False)
                if s > 0 or z0 > 100:                                       # detras, abajo, queda la escalera libre
                    b.tube([(s * (hf + e), a * hf, z0), (s * (hf + e), c * hf, z1)], 1.25, seg=6, caps=False)
            b.box((0, s * hf, (z0 + z1) / 2), (7, 3.2, 7), "steel", bevel=.3)
            if s > 0 or z0 > 100:
                b.box((s * hf, 0, (z0 + z1) / 2), (3.2, 7, 7), "steel", bevel=.3)
    # suelo de tablones
    for x in (-46, -23, 0, 23, 46):
        b.bar((x, -52, 247), (x, 52, 247), 3, 6, "wood", plank=1, bevel=.3)
    y = -51.5
    k = 0
    while y < 47:
        w = 8.2
        a, c = 54 + R.uniform(-3, 2.5), 54 + R.uniform(-3, 2.5)
        b.box(((c - a) / 2, y + w / 2, 252.6 + R.uniform(-.25, .3)), (a + c, w - .5, 2.6), "wood",
              Matrix.Rotation(math.radians(R.uniform(-.5, .5)), 4, "Z"), plank=k, bevel=.35)
        y += w + .15
        k += 1
    F = 254
    # barandilla (hueco de la escalera detras, -X)
    for z in (F + 24, F + 42):
        for s in (-1, 1):
            b.tube([(-hf, s * hf, z), (hf, s * hf, z)], 1.4, seg=8, caps=False)
        b.tube([(hf, -hf, z), (hf, hf, z)], 1.4, seg=8, caps=False)
        for s in (-1, 1):
            b.tube([(-hf, s * hf, z), (-hf, s * 12, z)], 1.4, seg=8)
    for s in (-1, 1):
        b.tube([(-hf, s * 12, F), (-hf, s * 12, F + 42)], 1.4, seg=8)
    # parapeto improvisado: chapa ondulada y tablas clavadas
    for i, y in enumerate((-45, -15, 15)):
        b.sheet((hf + 2.6, y, F + 1 + R.uniform(-3, 2)), (0, 0, 36 + R.uniform(-2, 4)), (0, 29.5, 0), ("blue", "steel", "blue")[i], 5, .8)
    for i, x in enumerate((-44, -14.5, 15)):
        b.sheet((x + 29.5, hf + 2.6, F + 1 + R.uniform(-3, 2)), (0, 0, 35 + R.uniform(-2, 4)), (-29.5, 0, 0), ("steel", "white", "blue")[i], 5, .8)
    for i in range(4):
        z = F + 6 + i * 9.2
        dz = R.uniform(-1.6, 1.6)
        L = R.uniform(-5, 3)
        b.bar((-49 + L * .5, -hf - 2.8, z), (50 + L, -hf - 2.8, z + dz), 1.4, 7.6, "wood", plank=i + 1, bevel=.3)
        for x in (-40, 0, 40):
            b.bolt((x, -hf - 3.6, z + dz * (x + 49) / 99), (0, -1, 0), .5)
    for x in (-38, 38):
        b.bar((x, -hf - 1.0, F + 1), (x, -hf - 1.0, F + 41), 3.2, 1.8, "wood", up=(0, 1, 0), plank=2, bevel=.25)
    # techo a un agua de chapa ondulada
    zr = lambda x: top + 12 + x * .16                                       # noqa: E731
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.tube([(sx * hf, sy * hf, top), (sx * hf, sy * hf, zr(sx * hf) - 4)], 2.4, seg=8, caps=False)
    for x in (-hf, 0, hf):
        b.bar((x, -56, zr(x) - 3.2), (x, 56, zr(x) - 3.2), 3.4, 4, "wood", plank=3, bevel=.3)
    for s in (-1, 1):
        b.bar((-hf, s * hf, zr(-hf) - 6.6), (hf, s * hf, zr(hf) - 6.6), 3, 3.4, "wood", plank=0, bevel=.3)
        b.tube([(hf, s * hf, F + 60), (hf - 24, s * hf, zr(22) - 8)], 1.1, seg=6, caps=False)
    for i, y in enumerate((-59, -29.5, 0, 29.5)):
        a, c = -60 + R.uniform(-3, 3), 62 + R.uniform(-3, 4)
        lift = .35 * (i % 2)
        b.sheet((a, y - .8, zr(a) + lift), (c - a, 0, zr(c) - zr(a)), (0, 31, 0), ("blue", "steel", "blue", "blue")[i], 5, .8, -.3)
        for x in (-hf, 0, hf):
            for d in (6.6, 25):
                b.bolt((x, y + d, zr(x) + lift + .7), (0, 0, 1), .6)
    # escalera de gato por detras
    ladder(b, -hf - 7, 0, -10, F + 44, 17)
    for z in (60, 126, 190, 246):
        for s in (-1, 1):
            b.bar((-hf - 7, s * 8.3, z), (-hf, s * 8.3, z), 1, 1.6, bevel=.15)
    b.bar((-hf, -9, 60), (-hf, 9, 60), 1.6, 2, bevel=.2)
    for s in (-1, 1):
        b.tube([(-hf, s * hf, 60), (-hf, s * 8, 60)], 1.4, seg=6, caps=False)
    # peana del foco, por encima de la barandilla
    b.tube([(hf - 12, 0, F), (hf - 12, 0, F + 46)], 2.2, seg=10)
    b.lathe([(6.5, 0), (6.5, 1.2), (2.4, 2.4)], (hf - 12, 0, F), (0, 0, 1), 10, "steel", (False, False))
    b.lathe([(3, 0), (6, .6), (6, 2.2), (2, 2.6)], (hf - 12, 0, F + 45), (0, 0, 1), 12, "dark")
    # megafonia y cable
    st = len(b.v)
    b.lathe([(1.6, -9), (2.2, -4), (2.6, 0), (4.4, 5), (8.6, 11), (8.8, 11.6), (8.2, 11.4), (4, 5), (1.2, 1)], (0, 0, 0), (1, 0, 0), 14, "white", (True, True))
    M = Matrix.Translation((30, hf + 11, top - 12)) @ Matrix.Rotation(math.radians(35), 4, "Z") @ Matrix.Rotation(math.radians(12), 4, "Y")
    b.xform(lambda p: M @ p, st)
    b.bar((30, hf, top - 6.5), (30, hf + 11, top - 9), 1.6, 1.6, bevel=.2)
    b.bar((30, hf, top - 6.5), (hf, hf, top - 6.5), 1.6, 1.6, bevel=.2)
    b.tube([(24, hf + 7, top - 11), (34, hf + 5, top - 34), (hf + 3.6, hf + 3.6, top - 60), (hf + 3.7, hf + 3.7, 200), (hf + 3.7, hf + 3.7, 40), (hf + 6, hf + 6, 4), (hf + 16, hf + 14, -4)], .7, "dark", 6)


# --- carteles ----------------------------------------------------------------
def rect_uv(key, s, t):
    x, y, w, h = P.SIGN_RECTS[key]
    return ((x + 3 + (w - 6) * s) / P.S, (y + 3 + (h - 6) * t) / P.S)


def banner(b, i):
    W, H, nx, nz = 128, 40, 20, 7
    R = b.rnd
    ph = [R.uniform(0, 6.28) for _ in range(4)]
    torn = (None, (1, 1), None, (0, 1), (1, 0), None)[i]                    # esquina suelta (lado, arriba)

    def pt(s, t):
        """s 0..1 de izquierda a derecha visto desde +X (= Y creciente), t 0..1 de abajo arriba."""
        y, z = (s - .5) * W, 3 + t * H
        x = .9 * math.sin(s * 9 + ph[0] + t * 1.3) + .6 * math.sin(s * 17 + ph[1] - t * 2.2) + .4 * math.sin(t * 8 + ph[2] + s * 4)
        sag = math.sin((s * 4 % 1) * math.pi)
        z -= 1.1 * sag * (t - .2)
        z += .5 * sag * (1 - t)
        if torn:
            d = math.hypot((s - torn[0]) * W, (t - torn[1]) * H * 1.3)
            q = max(0, 1 - d / 30)
            x += 16 * q * q + 2 * q
            z -= 20 * q * q * (1 if torn[1] else -.25)
            y -= (8 if torn[0] else -8) * q * q
        return V((x + 1.6, y, z))
    g = [[pt(k / nx, j / nz) for k in range(nx + 1)] for j in range(nz + 1)]
    def nr(j, k):
        a = g[j][min(k + 1, nx)] - g[j][max(k - 1, 0)]
        return a.cross(g[min(j + 1, nz)][k] - g[max(j - 1, 0)][k]).normalized() * .15
    bk = [[g[j][k] - nr(j, k) for k in range(nx + 1)] for j in range(nz + 1)]
    for j in range(nz):
        for k in range(nx):
            r = [bk[j][k], bk[j][k + 1], bk[j + 1][k + 1], bk[j + 1][k]]
            q = [g[j][k], g[j][k + 1], g[j + 1][k + 1], g[j + 1][k]]
            st = [(k / nx, j / nz), ((k + 1) / nx, j / nz), ((k + 1) / nx, (j + 1) / nz), (k / nx, (j + 1) / nz)]
            b.two(q, [rect_uv("ad%d" % i, *p) for p in st], r, [rect_uv("cloth", 1 - p[0], p[1]) for p in st], SIGN)
    for k in range(5):                                                      # cuerdas y ollaos
        for t, zt in ((1, 7), (0, -4)):
            s = k / 4
            if torn and (round(s), t) == torn and s in (0, 1):
                continue
            p = pt(min(max(s, .012), .988), .95 if t else .05)
            b.lathe([(.9, 0), (.9, .25), (.4, .25)], p + V((.05, 0, 0)), (1, 0, 0), 8, "steel", (False, True))
            b.tube([p + V((.3, 0, 0)), p + V((-.6, 0, zt * .5)), p + V((-2.6, 0, zt))], .28, "white", 4, caps=False)


def plate_sign(b, key, c, w, h, tilt=0.0, flip=False):
    """Chapa con reborde doblado, cara a +X, centrada en c."""
    st = len(b.v)
    hw, hh, d = w / 2, h / 2, .9
    dent = b.rnd.uniform(-.8, .8)
    n = 6
    for j in range(2):
        for k in range(n):
            q, uv = [], []
            for a, e in ((k, j), (k + 1, j), (k + 1, j + 1), (k, j + 1)):
                s, t = a / n, e / 2
                bow = dent * math.sin(s * math.pi) * math.sin(t * math.pi)
                q.append(V((bow, (s - .5) * w, (t - .5) * h)))
                uv.append((1 - s if flip else s, t))
            b.two(q, [rect_uv(key, *p) for p in uv], [p - V((.25, 0, 0)) for p in q], [rect_uv("back", *p) for p in uv], SIGN)
    for y0, z0, y1, z1 in ((-hw, -hh, hw, -hh), (hw, -hh, hw, hh), (hw, hh, -hw, hh), (-hw, hh, -hw, -hh)):
        b.bar((-.7, y0, z0), (-.7, y1, z1), 1.0, 1.8, up=(1, 0, 0), bevel=.15)
    M = Matrix.Translation(V(c)) @ Matrix.Rotation(math.radians(tilt), 4, "X")
    b.xform(lambda p: M @ p, st)


def post(b, y, top, strip="steel", r=1.6):
    b.tube([(-3, y, -24), (-3, y, top)], r, strip, 8)
    b.lathe([(r + .1, 0), (r + .5, .2), (r * .5, 1.2)], (-3, y, top), (0, 0, 1), 8, "dark", (False, True))


def clamp(b, y, z):
    b.box((-1.7, y, z), (2.2, 4.4, 2), "steel", bevel=.2)
    b.bolt((.2, y, z), (1, 0, 0), .7)


def zone_sign(b, i, right):
    for s in (-1, 1):
        post(b, s * 36, 104)
        for z in (62, 94):
            clamp(b, s * 36, z)
        clamp(b, s * 36, 43)
    plate_sign(b, "zone%d" % i, (0, 0, 78), 96, 48, b.rnd.uniform(-1.5, 1.5))
    plate_sign(b, "arrow", (0, 0, 43), 96, 18, b.rnd.uniform(-2, 2), flip=right)


def chevron(b, i):
    for s in (-1, 1):
        post(b, s * 15, 84, "white" if i else "steel")
        for z in (54, 78):
            clamp(b, s * 15, z)
    plate_sign(b, "chev%d" % i, (0, 0, 66), 48, 40, b.rnd.uniform(-2, 2))


# ---------------------------------------------------------------------------
# Materiales
# ---------------------------------------------------------------------------
def img(name, a, srgb):
    d = os.path.join(OUT, "tex")
    os.makedirs(d, exist_ok=True)
    h, w = a.shape[:2]
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, -1)
    im = bpy.data.images.new(name, w, h, alpha=False)
    im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(a, 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = os.path.join(d, name + ".tif")
    im.file_format = "TIFF"
    im.save()
    im.pack()
    return im


def material(name, maps, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    base = name.replace("mc_mat_", "mc_img_")

    def tex(s, a):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img(base + s, a, s == "_c")
        return t.outputs[0]
    c = tex("_c", maps[0])
    nt.links.new(c, bs.inputs["Base Color"])
    if len(maps) > 1:
        nn, inv = nt.nodes.new("ShaderNodeNormalMap"), nt.nodes.new("ShaderNodeInvert")
        nt.links.new(tex("_n", maps[1]), nn.inputs["Color"])
        nt.links.new(nn.outputs[0], bs.inputs["Normal"])
        nt.links.new(tex("_g", maps[2]), inv.inputs["Color"])
        nt.links.new(inv.outputs[0], bs.inputs["Roughness"])
    else:
        bs.inputs["Roughness"].default_value = .15
    if emit:
        nt.links.new(c, bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emit
    return m


# ---------------------------------------------------------------------------
# Escena de presentacion
# ---------------------------------------------------------------------------
def aim(o, tgt):
    o.rotation_euler = (V(tgt) - o.location).to_track_quat("-Z", "Y").to_euler()


def stage(col):
    sc = bpy.context.scene
    me = bpy.data.meshes.new("suelo_previa")
    me.from_pydata([(-6000, -6000, 0), (6000, -6000, 0), (6000, 6000, 0), (-6000, 6000, 0)], [], [(0, 1, 2, 3)])
    fl = bpy.data.objects.new("suelo_previa", me)
    col.objects.link(fl)
    m = bpy.data.materials.new("suelo_previa")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    for sc_, lo, hi, out, d in ((.05, (.034, .035, .037, 1), (.060, .060, .059, 1), "Base Color", 15), (.03, (.68,) * 3 + (1,), (.88,) * 3 + (1,), "Roughness", 8)):
        nz, rp = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
        nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = sc_, d
        rp.color_ramp.elements[0].position, rp.color_ramp.elements[1].position = .35, .65
        rp.color_ramp.elements[0].color, rp.color_ramp.elements[1].color = lo, hi
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nt.links.new(nz.outputs[0], rp.inputs[0])
        nt.links.new(rp.outputs[0], bs.inputs[out])
    me.materials.append(m)
    w = bpy.data.worlds.new("cielo_previa")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    tc, sx, rp = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    e = rp.color_ramp.elements
    e[0].position, e[0].color = .0, (.20, .235, .27, 1)
    e[1].position, e[1].color = .5, (.055, .085, .13, 1)
    nt.links.new(tc.outputs["Generated"], sx.inputs[0])
    nt.links.new(sx.outputs[2], rp.inputs[0])
    nt.links.new(rp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 1.5
    ld = bpy.data.lights.new("sol_previa", "SUN")
    ld.energy, ld.angle, ld.color = 1.7, .12, (1, .90, .78)
    lo = bpy.data.objects.new("sol_previa", ld)
    lo.location = (900, -900, 900)
    aim(lo, (0, 200, 0))
    col.objects.link(lo)


def dummy(col, loc):
    """Silueta de 72 u. para ver la escala del jugador."""
    b = Build()
    b.tube([(0, 0, 0), (0, 0, 34)], [5, 6.5], "white", 12)
    b.tube([(0, 0, 34), (0, 0, 46), (0, 0, 58), (0, 0, 61)], [7, 7.6, 9, 4], "white", 12)
    b.lathe([(1, -5.5), (3.6, -4), (4.6, 0), (3.6, 4), (1, 5.5)], (0, 0, 66.5), (0, 0, 1), 12, "white")
    m = bpy.data.materials.new("jugador_previa")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.75, .22, .05, 1)
    o = b.done("previa_jugador_72u", col, {TRIM: m})
    o.location = loc


def beam(col, loc, tgt, e, ang):
    ld = bpy.data.lights.new("luz_foco_previa", "SPOT")
    ld.energy, ld.spot_size, ld.spot_blend, ld.color, ld.shadow_soft_size = e, math.radians(ang), .5, (1, .87, .66), 8
    lo = bpy.data.objects.new("luz_foco_previa", ld)
    lo.location = loc
    aim(lo, tgt)
    col.objects.link(lo)


SHOTS = {
    "1_conjunto": ((900, -420, 90), (0, -40, 235), 30),
    "2_torre_focos": ((560, -800, 95), (0, -330, 262), 30),
    "3_torre_focos_cesta": ((190, -520, 560), (2, -330, 486), 50),
    "4_torre_focos_rota": ((760, 760, 95), (20, 215, 262), 30),
    "5_torre_vigilancia": ((480, -390, 80), (0, 0, 196), 29),
    "6_torre_vigilancia_arriba": ((235, -190, 375), (0, 0, 300), 40),
    "7_lonas": ((1290, 0, 62), (900, 0, 58), 33),
    "8_carteles": ((1500, 752, 75), (900, 752, 66), 31),
}


def render(only):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "HIP"
        pr.get_devices()
        for d in pr.devices:
            d.use = d.type == "HIP"
        if any(d.type == "HIP" for d in pr.devices):
            sc.cycles.device = "GPU"
    except Exception as e:  # noqa: BLE001
        print("[CYCLES] CPU", e)
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.render.resolution_percentage = 60 if P.QUICK else 100
    sc.cycles.samples = 32 if P.QUICK else 128
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = .35
    for n, (loc, tgt, lens) in SHOTS.items():
        cd = bpy.data.cameras.new("cam_" + n)
        cd.lens, cd.clip_start, cd.clip_end = lens, 1, 20000
        co = bpy.data.objects.new("cam_" + n, cd)
        co.location = loc
        aim(co, tgt)
        bpy.data.collections["previa"].objects.link(co)
        sc.camera = co
        if n[0] in only:
            sc.render.filepath = os.path.join(OUT, n + ".png")
            bpy.ops.render.render(write_still=True)
            print("[RENDER]", sc.render.filepath)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "KARTODROMO_torres_y_carteles"
    cols = {}
    for n in ("torres", "carteles", "previa"):
        cols[n] = bpy.data.collections.new(n)
        sc.collection.children.link(cols[n])
    mats = {TRIM: material(TRIM, P.trim()), SIGN: material(SIGN, P.signs()),
            ON: material(ON, [P.lens(True)], 3.2), OFF: material(OFF, [P.lens(False)])}

    def make(name, fn, col, loc, seed, *a):
        b = Build(seed)
        fn(b, *a)
        o = b.done(name, cols[col], mats)
        o.location = loc
        return o
    make("mc_env_floodlight_tower", floodlight, "torres", (0, -330, 0), 3, True)
    make("mc_env_floodlight_tower_off", floodlight, "torres", (0, 260, 0), 4, False)
    make("mc_mech_watchtower", watchtower, "torres", (0, 0, 0), 5)
    for n, m, loc in (("", OFF, (0, -120, 319)), ("_on", ON, (34, 0, 319))):
        make("mc_mech_watchtower_lamp" + n, lamp, "torres", loc, 6, (5, 0, 0), 0, 0, 13, m).rotation_euler.y = math.radians(20)
    for i in range(6):
        make("mc_sign_ad_banner_%02d" % (i + 1), banner, "carteles", (900, (i % 3 - 1) * 140, 6 + 52 * (1 - i // 3)), 10 + i, i)
    for i, z in enumerate(P.ZONES):
        make("mc_sign_zone_" + z.lower(), zone_sign, "carteles", (900, 510 + i * 110, 0), 20 + i, i, P.ARROW_RIGHT[i])
    for i, k in enumerate(("yellow", "red")):
        make("mc_sign_chevron_" + k, chevron, "carteles", (900, 965 + i * 75, 0), 30 + i, i)
    if EXPORT:
        import circuit_export
        circuit_export.export_all([o for n in ("torres", "carteles") for o in cols[n].objects], os.path.join(OUT, "tex"))
        return
    stage(cols["previa"])
    dummy(cols["previa"], (120, -230, 0))
    dummy(cols["previa"], (-15, 22, 254))
    beam(cols["previa"], (30, -330, 505), (420, -330, 0), 9e6, 75)
    beam(cols["previa"], (45, 0, 318), (460, 40, 0), 4e6, 40)
    only = opt("--shots", "12345678")
    render(only)
    path = os.path.join(OUT, "kartodromo_quick.blend" if P.QUICK else "kartodromo_v1.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("[BLEND]", path)


if __name__ == "__main__":
    main()
