"""
kart_boss_mesh.py - geometria del mini-jefe "El Piloto" (la usa create_kart_pilot_boss.py).

Kart de 4 ruedas, piloto sentado (cuerpo de zombi de las Mod Tools posado por skinning)
y casco abierto. Unidades: pulgadas de BO3. X delante, Y izquierda, Z arriba.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from xbin_import import read_model  # noqa: E402

# Puntos clave
HIP = Vector((-13.0, 0.0, 10.2))
ANKLE = Vector((14.5, 9.2, 6.6))
WHEEL_C = Vector((2.0, 0.0, 23.2))      # centro del volante
WHEEL_R = 5.6
WHEEL_TILT = math.radians(22)           # inclinacion de la columna respecto al suelo
AX_R, AX_F = -25.0, 22.0                # ejes trasero y delantero
EXHAUST_TIP = Vector((0, 0, 0))         # lo rellena build_engine
THUMB = (6, 14, 18)                      # grados que se cierra el pulgar
JAW = 6                                 # grados que abre la mandibula
HELMET_C = Vector((0.15, 0, 67.0))      # centro del casco en el reposo de la cabeza

PARTS = {"body": [], "mech": [], "wheel": [], "helm": []}
WHEELS = []
# identificadores de pieza (para pintar cada una distinto)
PAINT, TUBE, SEAT, ENGINE, EXHAUST, STEER, BOLT, FLOOR, TANK, FILTER, RUBBER, RIM = range(1, 13)


# ---------------------------------------------------------------------------
# Utilidades de malla
# ---------------------------------------------------------------------------
def to_obj(bm, group, pid, smooth=True, angle=35):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for e in bm.edges:                                     # costuras UV en aristas vivas (uniones de chapa)
        if len(e.link_faces) != 2 or e.calc_face_angle(0) > math.radians(48):
            e.seam = True
    me = bpy.data.meshes.new("p")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    a = me.attributes.new("pid", "FLOAT", "FACE")
    a.data.foreach_set("value", [float(pid)] * len(me.polygons))
    ob = bpy.data.objects.new("p", me)
    bpy.context.scene.collection.objects.link(ob)
    if smooth:
        me.set_sharp_from_angle(angle=math.radians(angle))
    PARTS[group].append(ob)
    return ob


def loft(rings, closed=True, caps=True, loop=False):
    """Superficie por anillos de puntos."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    pairs = list(zip(vs[:-1], vs[1:])) + ([(vs[-1], vs[0])] if loop else [])
    for a, b in pairs:
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.edges.get((a[0], b[0])).seam = True             # costura a lo largo, en el lado oculto
    if caps and closed and not loop:
        bm.faces.new(vs[0])
        bm.faces.new(vs[-1])
    return bm


def smooth_path(pts, k=6):
    pts = [Vector(p) for p in pts]
    if len(pts) < 3:
        return pts
    out = []
    e = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    for i in range(1, len(e) - 2):
        p0, p1, p2, p3 = e[i - 1:i + 3]
        for s in range(k):
            t = s / k
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    return out + [pts[-1]]


def tube(pts, r, group="mech", pid=TUBE, seg=10, k=5, curve=True, loop=False):
    """Tubo a lo largo de un camino; r puede ser un numero o una lista por punto."""
    path = smooth_path(pts, k) if curve and not loop else [Vector(p) for p in pts]
    n = len(path)
    rad = r if isinstance(r, (list, tuple)) else [r] * len(pts)
    rs = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(rad)), rad)
    rings, nrm = [], None
    for i, p in enumerate(path):
        if loop:
            t = (path[(i + 1) % n] - path[i - 1]).normalized()
        else:
            t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        if nrm is None:
            nrm = t.orthogonal().normalized()
        nrm = (nrm - t * nrm.dot(t)).normalized()
        b = t.cross(nrm)
        rings.append([p + (nrm * math.cos(a) + b * math.sin(a)) * rs[i]
                      for a in np.linspace(0, 2 * math.pi, seg, endpoint=False)])
    return to_obj(loft(rings, loop=loop), group, pid, angle=50)


def lathe(profile, center, axis, seg, group, pid, angle=35, caps=True):
    """Revoluciona un perfil [(radio, desplazamiento)] alrededor de `axis`."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    rings = [[Vector(center) + q @ Vector((r * math.cos(a), r * math.sin(a), h))
              for a in np.linspace(0, 2 * math.pi, seg, endpoint=False)] for r, h in profile]
    return to_obj(loft(rings, caps=caps), group, pid, angle=angle)


def box(center, size, group, pid, bevel=0.35):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", profile=0.5)
    bm.normal_update()
    for e in bm.edges:                                     # una isla por cara de la caja
        ax = {max(range(3), key=lambda k: abs(f.normal[k]) + k * .001) for f in e.link_faces}
        e.seam = len(ax) > 1
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    return to_obj(bm, group, pid, angle=40)


def bolt(p, axis, r=0.42, group="body"):
    lathe([(r * 1.5, 0), (r * 1.5, 0.08), (r, 0.1), (r, 0.36), (r * 0.7, 0.45)], p, axis, 6, group, BOLT, angle=30)


def on_surface(ob, p):
    """Punto de la pieza mas cercano a p (para apoyar los tornillos tras abollarla)."""
    return ob.closest_point_on_mesh(Vector(p))[1]


def skin(ob, bone):
    """Pega la pieza entera a un hueso (grupo de vertices), salvo que ya tenga uno. Sobrevive a join()."""
    if not ob.vertex_groups:
        ob.vertex_groups.new(name=bone).add(range(len(ob.data.vertices)), 1.0, "REPLACE")


def join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    return o


# --- ruido 3D (value noise) para abollar y pintar por posicion --------------
def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 1440662683 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1103515245) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF).astype(np.float32) / 16777215.0


def vnoise(p, seed):
    f = np.floor(p)
    i = f.astype(np.int64)
    w = (p - f).astype(np.float32)
    w = w * w * (3 - 2 * w)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                k = (w[..., 0] if dx else 1 - w[..., 0]) * (w[..., 1] if dy else 1 - w[..., 1]) \
                    * (w[..., 2] if dz else 1 - w[..., 2])
                out = out + k * _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return out


def fbm(p, freq, seed, octv=4, stretch=(1, 1, 1)):
    p = np.asarray(p, dtype=np.float64) * np.array(stretch) * freq
    s, a, t = 0, 0.5, 0
    for o in range(octv):
        s = s + a * vnoise(p * 2 ** o + 17.3 * o, seed + o)
        t += a
        a *= 0.5
    return s / t


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def dent(ob, amount, freq=0.16, seed=3, hits=()):
    """Abolladuras: ruido de baja frecuencia + golpes locales (centro, radio, vector)."""
    me = ob.data
    co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    new = co + np.stack([fbm(co, freq, seed + 7 * k, 3) - 0.5 for k in range(3)], -1) * 2 * amount
    for c, r, vec in hits:
        w = np.clip(1 - np.linalg.norm(co - np.array(c), axis=1) / r, 0, 1) ** 1.4
        new += w[:, None] * np.array(vec)
    me.vertices.foreach_set("co", new.astype(np.float32).ravel())
    me.update()


# ---------------------------------------------------------------------------
# KART
# ---------------------------------------------------------------------------
def build_kart():
    # Morro ancho: perfil XZ barrido a lo ancho, con las puntas levantadas y vueltas atras
    rings = []
    for y in np.linspace(-25.5, 25.5, 45):
        a = abs(y) / 25.5
        front = 38.0 - 8.5 * a ** 2.6
        depth = 11.5 - 3.6 * a ** 3
        back = front - depth
        top = 7.6 + 1.9 * math.exp(-((a - 0.80) / 0.20) ** 2) - 1.3 * max(0, a - 0.92) / 0.08 \
            + 1.3 * math.exp(-(a / 0.22) ** 2)
        low = 1.7 + 1.0 * a ** 6
        rings.append([Vector((x, y, z)) for x, z in (
            (back, low + 1.0), (back + 0.1, top - 1.2), (back + 0.7, top - 0.1), (back + depth * .35, top + .12),
            (back + depth * .62, top - 0.55), (front - 2.0, top - 1.7), (front - 0.75, max(top - 2.7, low + 2.3)),
            (front - 0.45, max(top - 3.4, low + 1.9)), (front - 0.05, max(top - 3.9, low + 1.5)), (front, low + 1.2), (front - 0.6, low + 0.15),
            (front - 2.2, low), (back + 2.5, low + 0.25))])
    nose = to_obj(loft(rings), "body", PAINT, angle=24)
    dent(nose, 0.35, 0.16, 5, hits=[((36, 9, 5), 7, (-2.2, 0, .3)), ((31, -20, 8), 7, (-1.2, .8, -1.2)),
                                    ((35, -8, 6), 5, (-1.1, 0, -.6))])
    # Panel frontal inclinado, convexo
    rings = []
    for s in np.linspace(0, 1, 15):
        x = 26.5 - 13.5 * s - 1.2 * math.sin(s * math.pi)
        z = 7.4 + 15.6 * s
        hw = 8.0 - 1.9 * s + 0.9 * math.sin(s * math.pi) - (1.9 * max(0, s - 0.86) / 0.14)
        f = [Vector((x - 2.6 * abs(t) ** 2.2, t * hw, z - .5 * abs(t) ** 2.2)) for t in np.linspace(-1, 1, 13)]
        rings.append(f + [p + Vector((-0.55, 0, -0.35)) for p in reversed(f)])
    pan = to_obj(loft(rings), "body", PAINT, angle=45)
    dent(pan, 0.35, 0.2, 21, hits=[((20, 4, 17), 5.5, (-1.7, -.2, -.8)), ((24, -5, 10), 5, (-1.2, 0, -.4))])
    # Pontones laterales
    for sd in (1, -1):
        rings = []
        for s in np.linspace(0, 1, 23):
            x = -15.5 + 29.5 * s
            e = min(1.0, 0.55 + 0.45 * math.sqrt(max(0.0, 1 - (max(0, s - 0.80) / 0.20) ** 2)),
                    0.75 + 0.25 * min(1, s / 0.05))
            yo = 24.0 - 1.6 * (s - 0.35) ** 2 - (1 - e) * 5.5
            zt = 2.6 + 7.4 * e
            yi = 13.8
            sec = [(yi, 2.4), (yi, zt - .5), (yi + .5, zt), (yi + (yo - yi) * .45, zt + .18), (yo - 1.9, zt - .1),
                   (yo - .7, zt - .8), (yo - .25, zt - 1.9), (yo - .55, zt - 2.6), (yo - .5, 3.7), (yo - .1, 3.2),
                   (yo - .3, 2.1), (yo - 1.4, 1.9)]
            rings.append([Vector((x, sd * yy, z)) for yy, z in sec])
        pod = to_obj(loft(rings), "body", PAINT, angle=26)
        dent(pod, 0.26, 0.2, 30 + sd, hits=[((-4, sd * 23, 7), 7, (0, -sd * 2.0, -.3)),
                                             ((9, sd * 21, 9), 5, (-.6, -sd * .6, -1.2)),
                                             ((-13, sd * 22, 9), 5, (.4, -sd * .9, -.8))])
        for x in (-11, 0, 8):
            bolt(on_surface(pod, (x, sd * 16.0, 9.6)), (0, 0, 1))
        bolt(on_surface(pan, (17.5, sd * 4.6, 20)), (.75, 0, .66), .5)
        bolt(on_surface(nose, (28.5, sd * 13, 8.6)), (0, 0, 1), .5)
        bolt(on_surface(nose, (28.0, sd * 5, 9)), (0, 0, 1), .5)
    # Defensa trasera
    tube([(-22, 17, 5), (-33, 17, 5.2), (-35.5, 13, 5.4), (-36, 0, 5.8), (-35.5, -13, 5.4), (-33, -17, 5.2),
          (-22, -17, 5)], 0.75)
    tube([(-32.5, 10, 4.4), (-34.3, 11.5, 9.6), (-34.6, 0, 10.2), (-34.3, -11.5, 9.6), (-32.5, -10, 4.4)], 0.55)
    # Chasis tubular
    for sd in (1, -1):
        tube([(-34, sd * 10, 4.2), (-20, sd * 10.5, 3.6), (-6, sd * 12.5, 2.8), (10, sd * 12, 2.8), (20, sd * 9, 3.4),
              (30, sd * 7, 3.8)], 0.72)
        tube([(16, sd * 10, 3.0), (20.5, sd * 13.5, 4.4), (AX_F, sd * 16.5, 5.2)], 0.65)
        tube([(-16, sd * 12, 3), (-16, sd * 20, 3), (10, sd * 20, 3), (10, sd * 12, 3)], 0.5, k=4)
        lathe([(.9, -2.2), (.9, 2.2)], (AX_F, sd * 16.8, 5.6), (0.12, 0, 1), 10, "mech", TUBE)      # mangueta
        tube([(19.5, sd * 1.2, 5.4), (19.5, sd * 15.6, 5.6)], 0.32, seg=8, curve=False)             # direccion
        tube([(18.5, sd * 9.4, 3.2), (20.6, sd * 9.4, 9.8), (20.4, sd * 6.8, 9.9)], 0.32, seg=8)    # pedal
        box((AX_R, sd * 11.5, 5.4), (4.2, 1.4, 4.6), "mech", TUBE)                                  # cojinete
    tube([(AX_R, -21, 6.2), (AX_R, 21, 6.2)], 0.72, seg=12, curve=False)
    tube([(20, -9, 3.4), (20, 9, 3.4)], 0.65, curve=False)
    tube([(-18, -11, 3.6), (-18, 11, 3.6)], 0.65, curve=False)
    box((6, 0, 2.2), (32, 23.5, 0.3), "mech", FLOOR, bevel=0.08)
    box((8.5, 0, 5.4), (7.5, 7, 5.6), "mech", TANK, bevel=1.0)                                      # deposito
    lathe([(1.2, 0), (1.2, .9), (.9, 1.0)], (8.5, 1.4, 8.1), (0, 0, 1), 12, "mech", TUBE)
    build_seat()
    build_steering()
    build_engine()
    build_wheels()


def build_seat():
    """Baquet: carcasa abierta en U que sube por la espalda."""
    # linea central (x, z), semiancho y altura de los laterales
    spine = [(-2.5, 5.6, 7.6, 1.0), (-6, 4.6, 8.2, 2.4), (-11, 4.0, 8.6, 4.6), (-16, 4.5, 8.7, 6.6),
             (-20, 7.4, 8.8, 6.6), (-22.6, 12.0, 8.9, 5.2), (-24.4, 17.0, 8.7, 3.8), (-25.6, 21.5, 7.6, 2.2)]
    path = smooth_path([Vector(p[:3]) for p in spine], 8)
    ts = np.linspace(0, len(spine) - 1, 22)
    sm = [path[int(round(t * 8))] for t in ts]
    side = np.interp(ts, range(len(spine)), [p[3] for p in spine])
    rings = []
    for i in range(len(ts)):
        c = Vector((sm[i][0], 0, sm[i][1]))
        a, b = sm[max(i - 1, 0)], sm[min(i + 1, len(ts) - 1)]
        tan = Vector((b[0] - a[0], 0, b[1] - a[1])).normalized()       # recorre el asiento hacia atras y arriba
        up = Vector((tan.z, 0, -tan.x))                                # lado del piloto
        ro, ri = [], []
        for u in np.linspace(-1, 1, 15):
            s = 1 if u > 0 else -1
            h = side[i] * max(0, (abs(u) - 0.45) / 0.55) ** 1.8
            p = c + Vector((0, sm[i][2] * math.sin(min(1, abs(u) * 1.12) * math.pi / 2) * s, 0)) + up * h
            ri.append(p)
            ro.append(p - up * 0.35 + Vector((0, .3 * s * abs(u) ** 3, 0)))
        rings.append(ri + ro[::-1])
    ob = to_obj(loft(rings), "mech", SEAT, angle=50)
    dent(ob, 0.18, 0.25, 77)
    for sd in (1, -1):
        tube([(-18, sd * 11, 3.6), (-22, sd * 9.4, 12)], 0.4, seg=8, curve=False)


def steer_frame():
    n = Vector((-math.cos(WHEEL_TILT), 0, math.sin(WHEEL_TILT)))      # normal hacia el piloto
    up = Vector((math.sin(WHEEL_TILT), 0, math.cos(WHEEL_TILT)))
    return n, up, Vector((0, 1, 0))


def build_steering():
    n, up, lf = steer_frame()
    first = len(PARTS["mech"])
    ring = [WHEEL_C + (up * math.sin(a) * 0.93 + lf * math.cos(a)) * WHEEL_R
            for a in np.linspace(0, 2 * math.pi, 36, endpoint=False)]
    tube(ring, 0.58, pid=STEER, seg=10, loop=True)
    lathe([(1.7, -.35), (1.7, .2), (1.2, .45)], WHEEL_C - n * .5, n, 16, "mech", TUBE)
    for a in (math.radians(-30), math.radians(210), math.radians(90)):
        d = up * math.sin(a) * .93 + lf * math.cos(a)
        tube([WHEEL_C - n * .4 + d * 1.2, WHEEL_C - n * .1 + d * WHEEL_R], [0.5, 0.36], seg=8, curve=False)
    for ob in PARTS["mech"][first:]:                       # aro, buje y radios giran; la columna no
        skin(ob, "j_steer_wheel")
    tube([WHEEL_C - n * .5, WHEEL_C - n * 13 + Vector((0, 0, -4)), Vector((19.5, 0, 5))], 0.5, curve=False)


def build_engine():
    """Motor de 4 tiempos a la derecha del asiento, con filtro y escape hacia atras."""
    c = Vector((-19.0, -16.0, 0))
    box(c + Vector((0, 0, 10.2)), (10, 7.6, 1.0), "mech", TUBE, bevel=.2)
    box(c + Vector((0, 0, 13.6)), (8.6, 7.0, 6.2), "mech", ENGINE, bevel=.9)
    for i in range(7):                                    # aletas del cilindro
        box(c + Vector((.6, .1, 17.2 + i * .72)), (6.6 - .12 * i, 6.4 - .1 * i, .3), "mech", ENGINE, bevel=.09)
    box(c + Vector((.6, .1, 19.2)), (5.2, 5.0, 5.4), "mech", ENGINE, bevel=.4)
    box(c + Vector((.6, .1, 22.6)), (6.2, 6.0, 1.3), "mech", ENGINE, bevel=.4)
    # tapa de arranque (lado visible)
    lathe([(3.5, 0), (3.5, .9), (3.0, 1.5), (1.4, 1.7), (1.3, 2.3), (.5, 2.4)], c + Vector((-.3, -3.4, 14.0)),
          (0, -1, 0), 24, "mech", ENGINE)
    for a in np.linspace(0, 2 * math.pi, 6, endpoint=False):
        bolt(c + Vector((-.3 + 3.1 * math.cos(a), -4.6, 14.0 + 3.1 * math.sin(a))), (0, -1, 0), .28, "mech")
    # filtro de aire
    lathe([(2.6, 0), (3.1, .3), (3.1, 2.5), (3.3, 2.6), (3.3, 3.2), (2.7, 3.6), (.6, 3.7)],
          c + Vector((4.6, .4, 21.8)), (0, 0, 1), 24, "mech", FILTER)
    tube([c + Vector((3.2, .4, 17.5)), c + Vector((4.4, .4, 19.5)), c + Vector((4.6, .4, 22))], 1.1, seg=12)
    # bujia y cable
    tube([c + Vector((.6, -.4, 23.1)), c + Vector((.6, -1.2, 25.2)), c + Vector((-1.6, -3.6, 23)),
          c + Vector((-2.4, -3.9, 16.5))], 0.22, pid=STEER, seg=6)
    # escape: codo, silenciador y boca quemada
    tube([c + Vector((-2.4, -1, 19)), c + Vector((-5.2, -2.2, 19.4)), c + Vector((-7.0, -3.2, 18.2)),
          c + Vector((-9.4, -3.8, 18.6))], 1.05, pid=EXHAUST, seg=12)
    ax = Vector((-.86, -.12, .5)).normalized()
    p = c + Vector((-8.8, -3.7, 18.3))
    lathe([(1.1, 0), (2.3, .9), (2.5, 1.2), (2.5, 6.6), (2.3, 6.9), (1.5, 7.8), (1.5, 9.6), (1.75, 9.7), (1.75, 10.6),
           (1.3, 10.6), (1.25, 7.4), (.02, 7.35)], p, ax, 20, "mech", EXHAUST, caps=False)
    EXHAUST_TIP[:] = p + ax * 10.6
    # corona y cubrecadenas junto al eje
    lathe([(3.6, -.12), (3.6, .12)], (AX_R, -12.9, 6.2), (0, 1, 0), 28, "mech", TUBE)
    box((-21.5, -13.0, 9.0), (8.0, 1.0, 5.2), "mech", TUBE, bevel=.3)


def wheel_parts(r, w):
    """Una rueda centrada en el origen con eje Y; +Y mira hacia fuera."""
    h = w / 2
    rim = r * 0.56
    y = (0, 1, 0)
    o = (0, 0, 0)
    lathe([(rim, -h * .86), (rim + .35, -h * .97), (r * .80, -h * 1.02), (r * .93, -h * .93), (r * .985, -h * .74),
           (r, -h * .4), (r, 0), (r, h * .4), (r * .985, h * .74), (r * .93, h * .93), (r * .80, h * 1.02),
           (rim + .35, h * .97), (rim, h * .86)], o, y, 40, "wheel", RUBBER, caps=False, angle=50)
    lathe([(rim - .25, -h * .84), (rim + .22, -h * .92), (rim + .22, -h * .80), (rim - .3, -h * .7), (rim - .9, -h * .2),
           (rim - .9, h * .25), (rim - .3, h * .7), (rim + .22, h * .80), (rim + .22, h * .92), (rim - .25, h * .84),
           (rim - .5, h * .7), (rim - 1.1, h * .3), (rim - 1.1, -h * .2)], o, y, 32, "wheel", RIM, caps=False)
    lathe([(rim - .95, h * .02), (rim - .95, h * .16), (1.7, h * .36), (1.5, h * .62), (1.0, h * .66)],
          o, y, 32, "wheel", RIM)
    for a in np.linspace(0, 2 * math.pi, 5, endpoint=False):
        bolt((math.cos(a) * 2.0, h * .30, math.sin(a) * 2.0), y, .3, "wheel")
    obs = PARTS["wheel"][:]
    PARTS["wheel"].clear()
    return obs


def build_wheels():
    """WHEELS = [(malla, centro, lado, hueso)]. Rectas: el giro de direccion lo pone la animacion."""
    for x, y, r, w, e in ((AX_R, 20.6, 6.3, 8.6, "b"), (AX_F, 20.0, 5.5, 5.6, "f")):
        ob = join(wheel_parts(r, w), "w")
        for sd in (1, -1):
            WHEELS.append((ob, Vector((x, sd * y, r)), sd, "j_wheel_" + e + ("l" if sd > 0 else "r")))


# ---------------------------------------------------------------------------
# PILOTO: importar y posar
# ---------------------------------------------------------------------------
TURN = Matrix.Rotation(math.radians(90), 3, "Z")          # los modelos de BO3 miran a -Y


def aim(a, b):
    return a.normalized().rotation_difference(b.normalized())


def frame(f, s):
    """Base ortonormal a partir de un eje delantero y uno lateral aproximado."""
    f = f.normalized()
    s = (s - f * s.dot(f)).normalized()
    return Matrix((f, s, f.cross(s))).transposed()


def ik(root, target, l1, l2, pole):
    d = target - root
    dist = min(d.length, (l1 + l2) * .995)
    d = d.normalized()
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(0, l1 * l1 - a * a))
    pole = (pole - d * pole.dot(d)).normalized()
    return root + d * a + pole * h, root + d * dist


class Pose:
    """Skinning por transformaciones globales: cada hueso hereda del padre salvo que se fije."""

    def __init__(self, bones):
        self.b = bones
        self.idx = {x["name"]: i for i, x in enumerate(bones)}
        self.rest = [TURN @ Vector(x["co"]) for x in bones]
        self.rot, self.fix, self.M = {}, {}, None

    def r(self, name):
        return self.rest[self.idx[name]]

    def solve(self):
        M = [None] * len(self.b)

        def get(i):
            if M[i] is None:
                p = self.b[i]["parent"]
                pq, pm = get(p) if p >= 0 else (Quaternion(), Matrix())
                n = self.b[i]["name"]
                q = self.rot[n](pq) if n in self.rot else pq
                pos = self.fix.get(n, pm @ self.rest[i])
                M[i] = (q, Matrix.Translation(pos) @ q.to_matrix().to_4x4() @ Matrix.Translation(-self.rest[i]))
            return M[i]
        for i in range(len(self.b)):
            get(i)
        self.M = M

    def mat(self, name):
        return self.M[self.idx[name]][1]

    def pos(self, name):
        return self.mat(name) @ self.r(name)


def pose_pilot(bones):
    P = Pose(bones)
    Y = Vector((0, 1, 0))

    def pitch(deg):                                        # + = inclinar hacia delante
        return Quaternion(Y, math.radians(deg))

    def put(name, q):
        P.rot[name] = lambda pq: q

    def curl(name, axis, deg):
        P.rot[name] = lambda pq: Quaternion(axis, math.radians(deg)) @ pq

    P.fix["J_MainRoot"] = HIP
    for n, a in (("J_MainRoot", -24), ("J_SpineLower", -17), ("J_SpineUpper", -7), ("J_Spine4", 5), ("J_Neck", 12),
                 ("J_Neck2", 9), ("J_Head", 4)):
        put(n, pitch(a))
    P.solve()
    n, up, lf = steer_frame()
    for S, sd in (("LE", 1), ("RI", -1)):
        # piernas
        hip, kn, an = (P.r("J_%s_%s" % (k, S)) for k in ("Hip", "Knee", "Ankle"))
        h2 = P.pos("J_Hip_" + S)
        tgt = Vector((ANKLE.x, sd * ANKLE.y, ANKLE.z))
        k2, a2 = ik(h2, tgt, (kn - hip).length, (an - kn).length, Vector((.35, sd * .38, 1)))
        put("J_Hip_" + S, aim(kn - hip, k2 - h2))
        put("J_Knee_" + S, aim(an - kn, a2 - k2))
        put("J_Ankle_" + S, Quaternion((0, 0, 1), math.radians(sd * 9)) @ pitch(-38))
        # brazos: la mano agarra el aro casi a las "tres menos cuarto"
        ang = math.radians(4)
        rimdir = up * math.sin(ang) * .93 + lf * sd * math.cos(ang)
        grip = WHEEL_C + rimdir * WHEEL_R
        tangent = (up * math.cos(ang) * .93 - lf * sd * math.sin(ang)).normalized()     # hacia arriba por el aro
        sh, el, wr = (P.r("J_%s_%s" % (k, S)) for k in ("Shoulder", "Elbow", "Wrist"))
        m1, i1, p1 = P.r("J_Mid_%s_1" % S), P.r("J_Index_%s_1" % S), P.r("J_PinkyBase_" + S)
        qcl = Quaternion((0, 0, 1), math.radians(-sd * 6)) @ pitch(3)
        put("J_Clavicle_" + S, qcl)
        P.solve()
        s2 = P.pos("J_Shoulder_" + S)
        # antebrazo y mano son UN solo tramo recto (muneca alineada): del codo a los nudillos.
        # Los nudillos dependen de la direccion del antebrazo, asi que se itera hasta que cuadra.
        l1, l2, lh = (el - sh).length, (wr - el).length, (m1 - wr).length
        f = -n
        for _ in range(12):
            back = (tangent.cross(f) * sd).normalized()                # dorso de la mano
            kn_t = grip + f * .55 + back * 1.0
            e2, kn2 = ik(s2, kn_t, l1, l2 + lh, Vector((-.25, sd * .85, -.38)))
            f = (kn2 - e2).normalized()
        w3 = e2 + f * l2
        qhand = (frame(f, tangent) @ frame(m1 - wr, i1 - p1).transposed()).to_quaternion()
        qs, qe = aim(el - sh, e2 - s2), aim(wr - el, f)
        flex = 180 - math.degrees((e2 - s2).angle(w3 - e2))
        wrist = math.degrees((w3 - e2).angle(qhand @ (m1 - wr)))
        print("  brazo", S, "codo %.0f grados, muneca desviada %.1f, falta %.2f" % (flex, wrist, (kn2 - kn_t).length),
              "codo en", tuple(round(c, 1) for c in e2))
        put("J_Shoulder_" + S, qs)
        put("J_ShoulderTwist_" + S, qcl.slerp(qs, .6))
        put("J_Elbow_" + S, qe)
        put("J_WristTwist_" + S, qe.slerp(qhand, .5))
        put("J_Wrist_" + S, qhand)
        # cerrar los dedos alrededor del aro (eje = lateral de la mano, no el aro: el agarre es algo oblicuo)
        lat = (tangent - f * tangent.dot(f)).normalized()
        print("  agarre: angulo mano-aro %.0f" % math.degrees(f.angle(tangent)))
        for fg, js in (("Index", (40, 58, 38)), ("Mid", (42, 60, 38)), ("Ring", (44, 60, 38)), ("Pinky", (46, 60, 38))):
            for k, a in enumerate(js):
                curl("J_%s_%s_%d" % (fg, S, k + 1), lat, -sd * a)
        for k, a in enumerate(THUMB):
            curl("J_Thumb_%s_%d" % (S, k + 1), lat, sd * a)
    P.solve()
    return P


def import_mesh(path, name, pose, keep, mats, bone_map):
    """Importa un XMODEL_BIN ya deformado a la pose. keep(tri, modelo, reposo) filtra triangulos.
    bone_map pasa los pesos a los huesos del piloto; los huesos que no estan en el siguen a su padre."""
    d = read_model(path)
    if pose is None:
        pose = pose_pilot(d["bones"])
    M = [pose.mat(b["name"]) if b["name"] in pose.idx else None for b in d["bones"]]
    for i, b in enumerate(d["bones"]):                     # huesos faciales: siguen a la cabeza
        if M[i] is None:
            M[i] = (M[b["parent"]] if b["parent"] >= 0 else None) or pose.mat("J_Head")
        if b["name"] == "J_Chin_Jaw":                      # boca abierta: girar por la bisagra de la mandibula
            h = Matrix.Translation(Vector((0.4, 0, 65.0)))
            M[i] = pose.mat("J_Head") @ h @ Matrix.Rotation(math.radians(JAW), 4, "Y") @ h.inverted()
    rest, co = [], []
    for p, ws in d["verts"]:
        v = TURN @ Vector(p)
        acc = Vector((0, 0, 0))
        tot = sum(w for _, w in ws)
        for bi, w in ws:
            acc += (M[bi] @ v) * (w / tot)
        rest.append(v)
        co.append(acc)
    tris = [t for t in d["tris"] if keep(t, d, rest)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], [[l[0] for l in t[2]] for t in tris])
    uv = me.uv_layers.new(name="uv")
    for m in mats:
        me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
    for p, t in zip(me.polygons, tris):
        p.material_index = t[1] if len(mats) > t[1] else 0
        p.use_smooth = True
        for li, l in zip(p.loop_indices, t[2]):
            uv.data[li].uv = (l[2][0], 1 - l[2][1])
    target = []
    for i, b in enumerate(d["bones"]):                     # la cabeza trae su propia cadena desde el cuello
        t = bone_map.get(b["name"]) or (target[b["parent"]] if 0 <= b["parent"] < i else None)
        target.append(t or ("j_hips" if b["name"] in pose.idx else "j_head"))
    skin_w = []
    for _, ws in d["verts"]:
        acc = {}
        for bi, w in ws:
            acc[target[bi]] = acc.get(target[bi], 0) + w
        skin_w.append(acc)
    a = me.attributes.new("pid", "FLOAT", "FACE")
    a.data.foreach_set("value", [float(t[1] + 1) for t in tris])
    r = me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    r.data.foreach_set("vector", [c for v in rest for c in v])
    r = me.attributes.new("src", "INT", "POINT")
    r.data.foreach_set("value", range(len(rest)))
    bm = bmesh.new()                                       # soldar costuras para que el sombreado sea continuo
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    src = np.zeros(len(me.vertices), dtype=np.int32)       # a que vertice del original corresponde cada uno
    me.attributes["src"].data.foreach_get("value", src)
    for bone in sorted({b for w in skin_w for b in w}):
        vg = ob.vertex_groups.new(name=bone)
        for i, j in enumerate(src):
            if bone in skin_w[j]:
                vg.add([i], skin_w[j][bone], "REPLACE")
    return ob, pose


def build_helmet(head_m):
    """Casco abierto en el espacio de reposo de la cabeza; head_m lo lleva a la pose."""
    c = HELMET_C
    rx, ry, rz = 6.15, 5.35, 5.9
    N, K = 72, 18
    bm = bmesh.new()
    top_o, top_i = bm.verts.new(c + Vector((0, 0, rz))), bm.verts.new(c + Vector((0, 0, rz * .925)))
    VO, VI, rim = [], [], []
    for i in range(N):
        ph = 2 * math.pi * i / N
        a = abs((ph + math.pi) % (2 * math.pi) - math.pi)          # 0 = delante
        t = float(smoothstep(math.radians(47), math.radians(66), a))
        back = float(smoothstep(math.radians(110), math.radians(165), a))
        th = math.radians(64 + (131 - 64) * t - 12 * back)
        ro, ri = [], []
        for k in range(1, K + 1):
            q = th * k / K
            bulge = 1 + .05 * max(0, math.sin(q) * -math.cos(ph))
            p = Vector((math.sin(q) * math.cos(ph) * rx * bulge, math.sin(q) * math.sin(ph) * ry, math.cos(q) * rz))
            ro.append(bm.verts.new(c + p))
            ri.append(bm.verts.new(c + p * .925))
        VO.append(ro)
        VI.append(ri)
        rim.append((ro[-1].co + ri[-1].co) / 2)
    for i in range(N):
        j = (i + 1) % N
        bm.faces.new((top_o, VO[i][0], VO[j][0]))
        bm.faces.new((top_i, VI[j][0], VI[i][0]))
        for k in range(K - 1):
            bm.faces.new((VO[i][k], VO[i][k + 1], VO[j][k + 1], VO[j][k]))
            bm.faces.new((VI[i][k], VI[j][k], VI[j][k + 1], VI[i][k + 1]))
        bm.faces.new((VO[i][-1], VI[i][-1], VI[j][-1], VO[j][-1]))
    for V in (VO, VI):                                     # costura por la nuca del casco
        for k in range(5, K - 1):
            bm.edges.get((V[N // 2][k], V[N // 2][k + 1])).seam = True
    ob = to_obj(bm, "helm", 1, angle=50)
    dent(ob, .16, .35, 90, hits=[((2.5, -3.8, 71), 2.6, (-.3, .55, -.45)), ((-3, 4.6, 69), 2.4, (.1, -.45, 0))])
    tube(rim, .33, "helm", 2, seg=8, loop=True)
    for sd in (1, -1):                                             # botones laterales
        lathe([(.8, 0), (.8, .18), (.5, .3)], c + Vector((1.1, sd * 5.25, -.6)), (0, sd, 0), 14, "helm", 3)
    for y in (-2.4, 0, 2.4):                                       # botones de la frente
        lathe([(.42, 0), (.42, .15), (.25, .22)], c + Vector((4.95 - abs(y) * .16, y, 3.35)), (.8, y * .1, .6), 10,
              "helm", 3)
    st = []                                                        # correa suelta
    for s in np.linspace(0, 1, 9):
        p = c + Vector((.9 + .5 * s, 4.9 - .5 * s, -3.4 - 3.4 * s + .3 * math.sin(s * 9)))
        st.append([p + Vector((x, y, 0)) for x, y in ((-.42, -.07), (.42, -.07), (.42, .07), (-.42, .07))])
    to_obj(loft(st), "helm", 4, angle=30)
    ob = join(PARTS["helm"], "helmet")
    ob.data.transform(head_m)
    return ob
