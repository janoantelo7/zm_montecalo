"""
gen_bridge.py  (Entorno - puente peatonal oxidado estilo Karting Montecalo + compuerta por electricidad)
====================================================================================================
Genera desde cero (sin Blender, solo Python + numpy para las texturas `.tif`):
  1. 4 texturas `.tif` en `<BO3_ROOT>\\texture_assets\\zm_montecalo\\`:
       - `mc_img_bridge_rust_c.tif`  (512x512 RGB)  acero galvanizado/pintado muy oxidado con chorreones
       - `mc_img_bridge_deck_c.tif`  (512x512 RGB)  chapa lagrimada oxidada y desgastada por pisadas
       - `mc_img_bridge_mesh_c.tif`  (512x512 RGBA) malla metalica fina oxidada (`lit_alphatest`, `GE128`)
       - `mc_img_bridge_gate_c.tif`  (512x256 RGB)  franja industrial amarillo/negro descascarillada
  2. 2 modelos `.XMODEL_BIN` en `model_export\\zm_montecalo\\02_edificios\\` (y copia en BO3_ROOT):
       - `mc_bldg_bridge.XMODEL_BIN`     puente inclinado fiel a la foto real (mas alto en el Bar),
                                         escaleras de peldanos abiertos, pilar central + marco de cartel
                                         vacio oxidado, patas auxiliares, malla fina abombada y aberturas
                                         laterales en ambos extremos CON deformaciones de brote zombi
                                         (barrotes doblados, tirantes partidos y malla rasgada/curvada).
       - `mc_env_bridge_gate.XMODEL_BIN` barrera/verja metalica oxidada de bloqueo electrico (`power_on`).
  3. Actualiza las entradas en `source_data\\zm_montecalo_assets.gdt` (unico GDT del repo).
  4. Reemplaza la entidad `mc_bldg_bridge` en `000_Global/02_Edificios` posicionada en `BRIDGE_AXIS`.

Constantes compartidas (importadas por `gen_fase1_clips.py`, `gen_fase2.py` y `gen_lighting.py`):
  - `BRIDGE_AXIS = (1365.6, -1160.0, -5.08)`
  - `BRIDGE_HALF_W = 34.0`
  - `BRIDGE_DECK_U0 = -300.0`, `BRIDGE_DECK_U1 = 320.0`
  - `BRIDGE_WEST_U = -495.0`, `BRIDGE_WEST_GROUND_Z = 184.0`
  - `BRIDGE_EAST_U = 488.0`,  `BRIDGE_EAST_GROUND_Z = 219.0` (terraza blanca del Bar)
  - `BRIDGE_DECK_WEST_Z = 290.0` (bajo tablero 282.5 -> ~85.2 u. libres sobre gz=197.3)
  - `BRIDGE_DECK_EAST_Z = 312.0` (pendiente 22 u. / 2.03 deg como la foto real)
  - `BRIDGE_DECK_THICK = 7.5`

Uso:
  & "<blender>\\python\\bin\\python.exe" tools\\entorno\\gen_bridge.py [--only-textures] [--dry-run] [--no-bo3] [--map <ruta>]
"""
import argparse
import math
import os
import random
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from xbin_write import write_xmodel_bin  # noqa: E402

FOLDER = '02_edificios'
GDT = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
TEX_DIR = os.path.join(BO3, 'texture_assets', 'zm_montecalo')
DEFAULT_MAP = os.path.join(BO3, 'map_source', 'zm', 'zm_montecalo.map')

MAT_RUST = 'mc_mat_bridge_rust'
MAT_DECK = 'mc_mat_bridge_deck'
MAT_MESH = 'mc_mat_bridge_mesh'
MAT_GATE = 'mc_mat_bridge_gate'

BRIDGE_GUID = '{B2020005-F5B1-11F1-9084-50BBB5EE4073}'
BRIDGE_LAYER = '000_Global/02_Edificios'

# --------------------------------------------------------------------------- geometria compartida
BRIDGE_AXIS = (1365.6, -1160.0, -5.08)   # (cx, cy, yaw_deg): +u hacia el Bar (Este), +w hacia el Norte
BRIDGE_HALF_W = 34.0                     # semi-ancho transitable para clips (visual w = +-35.2)
BRIDGE_VIS_HW = 35.2
BRIDGE_DECK_U0 = -300.0
BRIDGE_DECK_U1 = 320.0
BRIDGE_WEST_U = -495.0
BRIDGE_EAST_U = 488.0
BRIDGE_WEST_GROUND_Z = 184.0
BRIDGE_EAST_GROUND_Z = 219.0             # cota TERRACE_Z de la terraza blanca del Bar
BRIDGE_DECK_WEST_Z = 290.0
BRIDGE_DECK_EAST_Z = 312.0
BRIDGE_DECK_THICK = 7.5
BRIDGE_RAIL_H = 44.0
BRIDGE_PILLAR_U = 14.0

# Perfil continuo (u0, z0, u1, z1, label) usado por clips, zonas, luces y compuertas
BRIDGE_PROFILE = [
    (BRIDGE_WEST_U, BRIDGE_WEST_GROUND_Z, BRIDGE_DECK_U0, BRIDGE_DECK_WEST_Z, 'puente_rampa_oeste'),
    (BRIDGE_DECK_U0, BRIDGE_DECK_WEST_Z, BRIDGE_DECK_U1, BRIDGE_DECK_EAST_Z, 'puente_tablero'),
    (BRIDGE_DECK_U1, BRIDGE_DECK_EAST_Z, BRIDGE_EAST_U, BRIDGE_EAST_GROUND_Z, 'puente_rampa_este'),
]


def deck_z(u):
    """Altura superior del tablero/rampa en coordenada local u del puente."""
    if u <= BRIDGE_DECK_U0:
        t = (u - BRIDGE_WEST_U) / (BRIDGE_DECK_U0 - BRIDGE_WEST_U)
        return BRIDGE_WEST_GROUND_Z + max(0.0, min(1.0, t)) * (BRIDGE_DECK_WEST_Z - BRIDGE_WEST_GROUND_Z)
    if u >= BRIDGE_DECK_U1:
        t = (u - BRIDGE_DECK_U1) / (BRIDGE_EAST_U - BRIDGE_DECK_U1)
        return BRIDGE_DECK_EAST_Z + max(0.0, min(1.0, t)) * (BRIDGE_EAST_GROUND_Z - BRIDGE_DECK_EAST_Z)
    t = (u - BRIDGE_DECK_U0) / (BRIDGE_DECK_U1 - BRIDGE_DECK_U0)
    return BRIDGE_DECK_WEST_Z + t * (BRIDGE_DECK_EAST_Z - BRIDGE_DECK_WEST_Z)


def bridge_world(u, w, z=0.0):
    cx, cy, ang = BRIDGE_AXIS
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return (cx + u * c - w * s, cy + u * s + w * c, z)


# --------------------------------------------------------------------------- utilidades vectoriales
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    L = math.sqrt(dot(a, a))
    return (a[0] / L, a[1] / L, a[2] / L) if L > 1e-9 else (0.0, 0.0, 1.0)


def lerp3(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def rot_y(p, pivot, angle_rad):
    dx, dz = p[0] - pivot[0], p[2] - pivot[2]
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return (pivot[0] + dx * c - dz * s, p[1], pivot[2] + dx * s + dz * c)


class Mesh:
    """Constructor ligero de mallas multi-material (convencion horaria pv_blender_cod)."""

    def __init__(self, uv_tile=36.0):
        self.verts = []
        self.tris = []
        self.uv_tile = float(uv_tile)

    def _add_quad(self, q, mi, uvs=None, outward_ref=None, uv_tile=None):
        n = norm(cross(sub(q[1], q[0]), sub(q[2], q[0])))
        if outward_ref is not None and dot(n, sub(q[0], outward_ref)) < 0:
            q = q[::-1]
            if uvs is not None:
                uvs = uvs[::-1]
            n = mul(n, -1.0)
        if uvs is None:
            tile = float(uv_tile if uv_tile is not None else self.uv_tile)
            a1 = norm(sub(q[1], q[0]))
            a2 = cross(n, a1)
            uvs = [(dot(p, a1) / tile, dot(p, a2) / tile) for p in q]
        base = len(self.verts)
        self.verts.extend(q)
        for (i0, i1, i2) in ((0, 1, 2), (0, 2, 3)):
            self.tris.append((mi, [(base + i0, n, uvs[i0]), (base + i2, n, uvs[i2]), (base + i1, n, uvs[i1])]))

    def box_local(self, center, ax, ay, az, sx, sy, sz, mi, uv_tile=None, face_mats=None):
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5

        def pt(ix, iy, iz):
            return add(add(add(center, mul(ax, ix * hx)), mul(ay, iy * hy)), mul(az, iz * hz))

        faces = [
            ('-z', [pt(-1, -1, -1), pt(-1,  1, -1), pt( 1,  1, -1), pt( 1, -1, -1)]),
            ('+z', [pt(-1, -1,  1), pt( 1, -1,  1), pt( 1,  1,  1), pt(-1,  1,  1)]),
            ('-x', [pt(-1, -1, -1), pt(-1, -1,  1), pt(-1,  1,  1), pt(-1,  1, -1)]),
            ('+x', [pt( 1, -1, -1), pt( 1,  1, -1), pt( 1,  1,  1), pt( 1, -1,  1)]),
            ('-y', [pt(-1, -1, -1), pt( 1, -1, -1), pt( 1, -1,  1), pt(-1, -1,  1)]),
            ('+y', [pt(-1,  1, -1), pt(-1,  1,  1), pt( 1,  1,  1), pt( 1,  1, -1)]),
        ]
        fm = face_mats or {}
        for key, q in faces:
            fmi, fit_uv = fm.get(key, (mi, False))
            uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)] if fit_uv else None
            self._add_quad(q, fmi, uvs=uvs, outward_ref=center, uv_tile=uv_tile)

    def box_aa(self, x0, x1, y0, y1, z0, z1, mi, uv_tile=None):
        c = ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5)
        self.box_local(c, (1, 0, 0), (0, 1, 0), (0, 0, 1), abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), mi, uv_tile=uv_tile)

    def beam(self, p0, p1, w, h, mi, uv_tile=None, up=(0.0, 0.0, 1.0)):
        """Viga rectangular entre p0 y p1 con ancho w (lateral) y canto h (vertical)."""
        d = sub(p1, p0)
        L = math.sqrt(dot(d, d))
        if L < 1e-4:
            return
        ax = mul(d, 1.0 / L)
        if abs(dot(ax, up)) > 0.96:
            up = (0.0, 1.0, 0.0)
        ay = norm(cross(up, ax))
        az = norm(cross(ax, ay))
        c = mul(add(p0, p1), 0.5)
        self.box_local(c, ax, ay, az, L, w, h, mi, uv_tile=uv_tile)

    def ibeam(self, p0, p1, flange_w, depth, web_t, flange_t, mi, uv_tile=36.0):
        """Viga doble T / canal simplificada (alma + alas superior e inferior)."""
        d = norm(sub(p1, p0))
        ay = norm(cross((0.0, 0.0, 1.0), d)) if abs(d[2]) < 0.95 else (0.0, 1.0, 0.0)
        az = norm(cross(d, ay))
        L = math.sqrt(dot(sub(p1, p0), sub(p1, p0)))
        c = mul(add(p0, p1), 0.5)
        # Alma
        self.box_local(c, d, ay, az, L, web_t, max(0.4, depth - flange_t * 2.0), mi, uv_tile=uv_tile)
        # Ala superior e inferior
        for sz_sign in (-1.0, 1.0):
            off = mul(az, sz_sign * (depth * 0.5 - flange_t * 0.5))
            self.box_local(add(c, off), d, ay, az, L, flange_w, flange_t, mi, uv_tile=uv_tile)

    def tube_chain(self, pts, r, sides, mi, cap_ends=True, uv_tile=28.0):
        """Tubo continuo a lo largo de una polilinea 3D (ideal para barrotes doblados/deformados)."""
        if len(pts) < 2:
            return
        # Frame inicial estable
        d0 = norm(sub(pts[1], pts[0]))
        ref = (0.0, 1.0, 0.0) if abs(d0[1]) < 0.9 else (1.0, 0.0, 0.0)
        u_vec = norm(cross(d0, ref))
        v_vec = norm(cross(d0, u_vec))
        rings = []
        s_acc = 0.0
        s_list = [0.0]
        for k in range(1, len(pts)):
            s_acc += math.sqrt(dot(sub(pts[k], pts[k - 1]), sub(pts[k], pts[k - 1])))
            s_list.append(s_acc)
        for k, p in enumerate(pts):
            if k == 0:
                t_vec = norm(sub(pts[1], pts[0]))
            elif k == len(pts) - 1:
                t_vec = norm(sub(pts[-1], pts[-2]))
            else:
                t_vec = norm(add(norm(sub(pts[k], pts[k - 1])), norm(sub(pts[k + 1], pts[k]))))
            # Transporte paralelo
            u_proj = sub(u_vec, mul(t_vec, dot(u_vec, t_vec)))
            if dot(u_proj, u_proj) < 1e-6:
                ref2 = (0.0, 1.0, 0.0) if abs(t_vec[1]) < 0.9 else (1.0, 0.0, 0.0)
                u_vec = norm(cross(t_vec, ref2))
            else:
                u_vec = norm(u_proj)
            v_vec = norm(cross(t_vec, u_vec))
            ring = []
            for i in range(sides):
                a = 2.0 * math.pi * i / sides
                off = add(mul(u_vec, math.cos(a) * r), mul(v_vec, math.sin(a) * r))
                ring.append(add(p, off))
            rings.append(ring)

        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            v0, v1 = s_list[k] / uv_tile, s_list[k + 1] / uv_tile
            c_mid = mul(add(pts[k], pts[k + 1]), 0.5)
            for i in range(sides):
                ni = (i + 1) % sides
                u0, u1 = i / float(sides), (i + 1) / float(sides)
                q = [r0[i], r0[ni], r1[ni], r1[i]]
                self._add_quad(q, mi, uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)], outward_ref=c_mid)
        if cap_ends and sides >= 3:
            # Tapa inicial y final
            t_start = norm(sub(pts[0], pts[1]))
            t_end = norm(sub(pts[-1], pts[-2]))
            for ring, cp, tn in ((rings[0], pts[0], t_start), (rings[-1], pts[-1], t_end)):
                bc = len(self.verts)
                self.verts.append(cp)
                for p in ring:
                    self.verts.append(p)
                for i in range(sides):
                    ni = (i + 1) % sides
                    p_a, p_b = ring[i], ring[ni]
                    if dot(cross(sub(p_a, cp), sub(p_b, cp)), tn) < 0:
                        self.tris.append((mi, [(bc, tn, (0.5, 0.5)), (bc + 1 + i, tn, (0, 0)), (bc + 1 + ni, tn, (1, 0))]))
                    else:
                        self.tris.append((mi, [(bc, tn, (0.5, 0.5)), (bc + 1 + ni, tn, (1, 0)), (bc + 1 + i, tn, (0, 0))]))

    def bent_bar(self, p0, p1, r, bend_vec, segs=6, sides=5, twist_vec=None, mi=0):
        """Barrote o tubo doblado con curva senoidal (+ opcion de latigazo en un extremo)."""
        pts = []
        for k in range(segs + 1):
            t = k / float(segs)
            p = lerp3(p0, p1, t)
            s = math.sin(t * math.pi)
            p = add(p, mul(bend_vec, s))
            if twist_vec is not None:
                p = add(p, mul(twist_vec, math.sin(t * math.pi * 2.0) * 0.5))
            pts.append(p)
        self.tube_chain(pts, r, sides, mi)

    def mesh_panel(self, p_bl, p_br, p_tr, p_tl, mi, nx=6, ny=4, deform_fn=None, uv_scale=18.0, hole_fn=None):
        """Panel de malla metalica subdividido (permite abombamiento, curvado y desgarros)."""
        w_len = math.sqrt(dot(sub(p_br, p_bl), sub(p_br, p_bl)))
        h_len = math.sqrt(dot(sub(p_tl, p_bl), sub(p_tl, p_bl)))
        grid = []
        for j in range(ny + 1):
            v = j / float(ny)
            left = lerp3(p_bl, p_tl, v)
            right = lerp3(p_br, p_tr, v)
            row = []
            for i in range(nx + 1):
                u = i / float(nx)
                p = lerp3(left, right, u)
                if deform_fn is not None:
                    p = add(p, deform_fn(u, v))
                row.append((p, (u * w_len / uv_scale, v * h_len / uv_scale)))
            grid.append(row)
        for j in range(ny):
            for i in range(nx):
                uc, vc = (i + 0.5) / nx, (j + 0.5) / ny
                if hole_fn is not None and hole_fn(uc, vc):
                    continue
                q = [grid[j][i][0], grid[j][i + 1][0], grid[j + 1][i + 1][0], grid[j + 1][i][0]]
                uvs = [grid[j][i][1], grid[j][i + 1][1], grid[j + 1][i + 1][1], grid[j + 1][i][1]]
                self._add_quad(q, mi, uvs=uvs)


# --------------------------------------------------------------------------- construccion del puente
def build_bridge_mesh():
    """Devuelve (verts, tris, materials) de `mc_bldg_bridge` en coordenadas locales (+X=u, +Y=w, +Z=z)."""
    mats = [MAT_RUST, MAT_DECK, MAT_MESH]
    MI_RUST, MI_DECK, MI_MESH = 0, 1, 2
    m = Mesh(uv_tile=36.0)
    rng = random.Random(1987)

    hw = BRIDGE_VIS_HW
    dt = BRIDGE_DECK_THICK
    rh = BRIDGE_RAIL_H

    # --- 1) Tablero principal inclinado (vigas I laterales + travesanos + chapa lagrimada) ---
    u0, u1 = BRIDGE_DECK_U0, BRIDGE_DECK_U1
    z0, z1 = BRIDGE_DECK_WEST_Z, BRIDGE_DECK_EAST_Z

    # Vigas principales C/I en ambos bordes
    for side in (-1.0, 1.0):
        wy = side * hw
        m.ibeam((u0 - 2.0, wy, z0 - dt * 0.5), (u1 + 2.0, wy, z1 - dt * 0.5),
                flange_w=4.4, depth=dt, web_t=1.2, flange_t=1.1, mi=MI_RUST, uv_tile=32.0)
        # Rodapie / zocalo metalico continuo a lo largo del tablero
        m.beam((u0, side * (hw - 0.5), z0 + 2.0), (u1, side * (hw - 0.5), z1 + 2.0),
               w=0.9, h=3.8, mi=MI_RUST, uv_tile=28.0)

    # Travesanos bajo el tablero cada ~40 u.
    n_cross = 16
    for k in range(n_cross + 1):
        uu = u0 + (u1 - u0) * (k / float(n_cross))
        zz = deck_z(uu)
        m.beam((uu, -hw + 1.0, zz - dt + 1.8), (uu, hw - 1.0, zz - dt + 1.8),
               w=3.2, h=3.6, mi=MI_RUST, uv_tile=28.0)
    # Larguero central de rigidez bajo el tablero
    m.beam((u0, 0.0, z0 - dt + 2.0), (u1, 0.0, z1 - dt + 2.0), w=3.2, h=3.2, mi=MI_RUST, uv_tile=32.0)

    # Superficie de chapa lagrimada (ligeramente hundida 0.25 u. bajo el ala superior de las vigas)
    seg_deck = 8
    for k in range(seg_deck):
        ua = u0 + (u1 - u0) * (k / float(seg_deck))
        ub = u0 + (u1 - u0) * ((k + 1) / float(seg_deck))
        za, zb = deck_z(ua) - 0.25, deck_z(ub) - 0.25
        # Ligero alabeo imperceptible en una junta vieja
        q_top = [(ua, -hw + 0.8, za), (ub, -hw + 0.8, zb), (ub, hw - 0.8, zb), (ua, hw - 0.8, za)]
        q_bot = [(ua, hw - 0.8, za - 1.3), (ub, hw - 0.8, zb - 1.3), (ub, -hw + 0.8, zb - 1.3), (ua, -hw + 0.8, za - 1.3)]
        uv_top = [(ua / 48.0, -hw / 48.0), (ub / 48.0, -hw / 48.0), (ub / 48.0, hw / 48.0), (ua / 48.0, hw / 48.0)]
        uv_bot = [(ua / 48.0, 0.0), (ub / 48.0, 0.0), (ub / 48.0, 1.4), (ua / 48.0, 1.4)]
        m._add_quad(q_top, MI_DECK, uvs=uv_top)
        m._add_quad(q_bot, MI_RUST, uvs=uv_bot)

    # --- 2) Barandillas del tablero principal + malla fina oxidada abombada/rasgada ---
    posts_u = [u0 + (u1 - u0) * (k / 15.0) for k in range(16)]
    for side in (-1.0, 1.0):
        wy = side * (hw + 0.2)
        # Pasamanos superior e intermedio (con leve abolladura junto a las dos aberturas extremas)
        top_pts = []
        mid_pts = []
        for k, uu in enumerate(posts_u):
            zz = deck_z(uu)
            # Leve deformacion en extremos (choque/presion durante el brote)
            d_out = 0.0
            d_z = 0.0
            if side < 0 and k == 1:
                d_out, d_z = -2.0, -0.9
            elif side < 0 and k == 14:
                d_out, d_z = -2.4, -1.3
            elif side > 0 and k == 13:
                d_out, d_z = 1.6, -0.5
            top_pts.append((uu, wy + d_out, zz + rh + d_z))
            mid_pts.append((uu, wy + d_out * 0.65, zz + rh * 0.50 + d_z * 0.4))
            # Poste vertical (tubo cuadrado 2.2 u.)
            p_base = (uu, wy, zz - 0.5)
            p_top = (uu, wy + d_out, zz + rh + d_z)
            m.beam(p_base, p_top, w=2.0, h=2.0, mi=MI_RUST, uv_tile=24.0, up=(1.0, 0.0, 0.0))
            # Pequeña cartela en la base del poste
            m.box_aa(uu - 2.0, uu + 2.0, wy - 1.6, wy + 1.6, zz - 0.5, zz + 2.8, MI_RUST, uv_tile=18.0)

        m.tube_chain(top_pts, r=1.45, sides=6, mi=MI_RUST, uv_tile=24.0)
        m.tube_chain(mid_pts, r=0.95, sides=5, mi=MI_RUST, uv_tile=24.0)

        # Paneles de malla metalica fina entre postes (subdivididos con abombamiento organico)
        wy_mesh = side * (hw - 0.55)
        for k in range(len(posts_u) - 1):
            ua, ub = posts_u[k] + 0.9, posts_u[k + 1] - 0.9
            za, zb = deck_z(ua), deck_z(ub)
            # Los paneles de los extremos (junto a las aberturas laterales!) van MAS deformados y rasgados
            is_west_edge = (k in (0, 1))
            is_east_edge = (k in (13, 14))
            phase = rng.uniform(0.0, math.pi * 2.0)

            def make_deform(side_s, is_we, is_ee, ph):
                def _def(u_t, v_t):
                    bulge = math.sin(u_t * math.pi) * math.sin(v_t * math.pi)
                    base_b = 1.4 * math.sin(u_t * math.pi + ph) * math.sin(v_t * math.pi)
                    dy = side_s * (base_b * 0.55)
                    dz = 0.0
                    if is_we or is_ee:
                        # Abombamiento fuerte hacia fuera + esquina superior desprendida
                        dy += side_s * (4.2 * bulge + (2.8 * (u_t if is_ee else 1.0 - u_t) * v_t))
                        dz -= 2.6 * (u_t if is_ee else 1.0 - u_t) * v_t * v_t
                    return (0.0, dy, dz)
                return _def

            def make_hole(side_s, idx):
                if idx == 0 and side_s < 0:
                    return lambda u_t, v_t: (u_t < 0.42 and v_t > 0.52)
                if idx == 14 and side_s < 0:
                    return lambda u_t, v_t: (u_t > 0.58 and v_t > 0.46)
                if idx == 1 and side_s > 0:
                    return lambda u_t, v_t: (0.28 < u_t < 0.64 and 0.18 < v_t < 0.52)
                if idx == 13 and side_s > 0:
                    return lambda u_t, v_t: (u_t > 0.65 and v_t < 0.45)
                return None

            m.mesh_panel(
                (ua, wy_mesh, za + 3.2), (ub, wy_mesh, zb + 3.2),
                (ub, wy_mesh, zb + rh - 1.2), (ua, wy_mesh, za + rh - 1.2),
                MI_MESH, nx=6, ny=4,
                deform_fn=make_deform(side, is_west_edge, is_east_edge, phase),
                uv_scale=15.0,
                hole_fn=make_hole(side, k),
            )

    # --- 3) Escalera ESTE (lado Bar, u=320..488, z=312..219, peldanos abiertos) ---
    _build_stair_and_opening(
        m, MI_RUST, MI_DECK, MI_MESH,
        u_top=BRIDGE_DECK_U1, z_top=BRIDGE_DECK_EAST_Z,
        u_bot=BRIDGE_EAST_U, z_bot=BRIDGE_EAST_GROUND_Z,
        n_steps=12, hw=hw, dt=dt, rh=rh, is_east=True, foot_sink=10.0,
    )

    # --- 4) Escalera OESTE (lado Paddock, u=-300..-495, z=290..184, peldanos abiertos) ---
    _build_stair_and_opening(
        m, MI_RUST, MI_DECK, MI_MESH,
        u_top=BRIDGE_DECK_U0, z_top=BRIDGE_DECK_WEST_Z,
        u_bot=BRIDGE_WEST_U, z_bot=BRIDGE_WEST_GROUND_Z,
        n_steps=14, hw=hw, dt=dt, rh=rh, is_east=False, foot_sink=16.0,
    )

    # --- 5) Pilar central pesado + cartelas + diagonales (sobre la mediana de la pista) ---
    pu = BRIDGE_PILLAR_U
    pz_top = deck_z(pu) - dt + 0.5
    pz_bot = 160.0  # enterrado bajo gz=192.6 para no flotar nunca
    # Columna H/cajon gruesa 12x12 u.
    m.box_aa(pu - 6.0, pu + 6.0, -6.0, 6.0, pz_bot, pz_top, MI_RUST, uv_tile=34.0)
    # Collarines/placas de refuerzo
    for rz in (196.0, pz_top - 4.0):
        m.box_aa(pu - 8.5, pu + 8.5, -8.5, 8.5, rz - 1.5, rz + 1.5, MI_RUST, uv_tile=24.0)
    # Viga cabezal transversal bajo el tablero
    m.beam((pu, -hw + 1.5, pz_top - 3.5), (pu, hw - 1.5, pz_top - 3.5), w=8.5, h=7.0, mi=MI_RUST, uv_tile=28.0)
    # Cartelas diagonales bajo el tablero hacia -u y +u
    for du in (-34.0, 34.0):
        p_col = (pu + (5.0 if du > 0 else -5.0), 0.0, pz_top - 34.0)
        p_dk = (pu + du, 0.0, deck_z(pu + du) - dt + 1.0)
        m.beam(p_col, p_dk, w=5.2, h=4.8, mi=MI_RUST, uv_tile=28.0)
    # Dos tornapuntas laterales sutiles desde el cabezal hacia los costados
    for side in (-1.0, 1.0):
        m.beam((pu, side * 5.0, pz_top - 26.0), (pu, side * (hw - 4.0), pz_top - 3.0),
               w=4.0, h=3.8, mi=MI_RUST, uv_tile=24.0)

    # --- 6) Patas auxiliares esbeltas bajo las escaleras (como en la foto real) ---
    # Lado Este (sobre el talud de la terraza del Bar, u=424)
    for side in (-1.0, 1.0):
        wy = side * (hw - 1.2)
        z_str = deck_z(424.0) - dt + 1.0
        m.beam((424.0, wy, 188.0), (424.0, wy, z_str), w=3.2, h=3.2, mi=MI_RUST, uv_tile=24.0, up=(1.0, 0.0, 0.0))
        m.beam((424.0, wy, z_str - 28.0), (390.0, wy, deck_z(390.0) - dt + 1.0), w=2.4, h=2.4, mi=MI_RUST, uv_tile=24.0)
    m.beam((424.0, -hw + 2.0, 224.0), (424.0, hw - 2.0, 224.0), w=2.4, h=2.4, mi=MI_RUST, uv_tile=24.0)

    # Lado Oeste (borde del Paddock junto a los neumaticos, u=-432)
    for side in (-1.0, 1.0):
        wy = side * (hw - 1.2)
        z_str = deck_z(-432.0) - dt + 1.0
        m.beam((-432.0, wy, 168.0), (-432.0, wy, z_str), w=3.2, h=3.2, mi=MI_RUST, uv_tile=24.0, up=(1.0, 0.0, 0.0))
        m.beam((-432.0, wy, z_str - 26.0), (-394.0, wy, deck_z(-394.0) - dt + 1.0), w=2.4, h=2.4, mi=MI_RUST, uv_tile=24.0)
    m.beam((-432.0, -hw + 2.0, 198.0), (-432.0, hw - 2.0, 198.0), w=2.4, h=2.4, mi=MI_RUST, uv_tile=24.0)

    # --- 7) Marco metalico del cartel central VACIO Y OXIDADO (sobre el pilar, lado sur) ---
    su0, su1 = pu - 40.0, pu + 40.0
    wy_s = -(hw + 0.6)
    z_base_l = deck_z(su0) + rh - 1.0
    z_base_r = deck_z(su1) + rh - 1.0
    sign_h = 37.0
    pivot = (pu, wy_s, (z_base_l + z_base_r) * 0.5)
    tilt = math.radians(-1.4)  # ligeramente vencido por el abandono

    bl = rot_y((su0, wy_s, z_base_l), pivot, tilt)
    br = rot_y((su1, wy_s, z_base_r), pivot, tilt)
    tl = rot_y((su0, wy_s, z_base_l + sign_h), pivot, tilt)
    tr = rot_y((su1, wy_s, z_base_r + sign_h), pivot, tilt)
    # 2 montantes verticales (prolongan sobre la barandilla) + 2 largueros horizontales
    m.beam((su0, wy_s, deck_z(su0) + 1.0), tl, w=2.6, h=2.6, mi=MI_RUST, uv_tile=24.0, up=(1.0, 0.0, 0.0))
    m.beam((su1, wy_s, deck_z(su1) + 1.0), tr, w=2.6, h=2.6, mi=MI_RUST, uv_tile=24.0, up=(1.0, 0.0, 0.0))
    m.beam(tl, tr, w=2.8, h=2.8, mi=MI_RUST, uv_tile=24.0)
    m.beam(bl, br, w=2.4, h=2.4, mi=MI_RUST, uv_tile=24.0)
    # Tirantes de esquina en L (marco vacio!)
    m.beam(lerp3(tl, tr, 0.16), lerp3(tl, bl, 0.28), w=1.6, h=1.6, mi=MI_RUST, uv_tile=18.0)
    m.beam(lerp3(tr, tl, 0.16), lerp3(tr, br, 0.28), w=1.6, h=1.6, mi=MI_RUST, uv_tile=18.0)
    # Un fleje/barra interior medio partido colgando en diagonal (estetica de abandono)
    m.bent_bar(lerp3(tl, tr, 0.72), lerp3(bl, br, 0.61), r=0.85, bend_vec=(2.5, -2.8, -1.8), segs=5, sides=4, mi=MI_RUST)
    # Un pequeno travesano oxidado intacto al lado izquierdo
    m.beam(lerp3(tl, tr, 0.28), lerp3(bl, br, 0.28), w=1.2, h=1.2, mi=MI_RUST, uv_tile=18.0)

    return m.verts, m.tris, mats


def _build_stair_and_opening(m, mi_rust, mi_deck, mi_mesh, u_top, z_top, u_bot, z_bot,
                             n_steps, hw, dt, rh, is_east, foot_sink):
    """Construye escalera de peldanos abiertos + abertura lateral diagonal CON deformaciones."""
    sgn = 1.0 if is_east else -1.0  # direccion desde el tablero hacia el pie de escalera

    # Zancas inclinadas (vigas C laterales)
    for side in (-1.0, 1.0):
        wy = side * hw
        p_t = (u_top, wy, z_top - dt * 0.5)
        p_b = (u_bot, wy, z_bot - 1.5)
        m.ibeam(p_t, p_b, flange_w=3.8, depth=7.2, web_t=1.2, flange_t=1.0, mi=mi_rust, uv_tile=30.0)
        # Zapata de acero al pie de la escalera (anclada al terreno/terraza)
        fx0, fx1 = sorted((u_bot - sgn * 8.0, u_bot + sgn * 4.0))
        m.box_aa(fx0, fx1, wy - 4.0, wy + 4.0, z_bot - foot_sink, z_bot + 1.2, mi_rust, uv_tile=20.0)

    # Umbral de llegada horizontal al pie
    lx0, lx1 = sorted((u_bot - sgn * 6.0, u_bot + sgn * 4.0))
    m.box_aa(lx0, lx1, -hw + 0.5, hw - 0.5, z_bot - 2.0, z_bot + 0.5, mi_deck, uv_tile=24.0)

    # Peldanos abiertos de acero (chapa lagrimada + cantonera frontal)
    du = (u_bot - u_top) / float(n_steps)
    dz = (z_bot - z_top) / float(n_steps)
    tread_d = abs(du) * 0.88  # deja rendija abierta entre peldanos como en la foto
    for k in range(n_steps):
        uc = u_top + (k + 0.5) * du
        zt = z_top + (k + 0.55) * dz
        x0, x1 = uc - tread_d * 0.5, uc + tread_d * 0.5
        m.box_aa(x0, x1, -hw + 0.8, hw - 0.8, zt - 1.4, zt, mi_deck, uv_tile=26.0)
        # Pequeña pestana lateral de sujecion en el borde del peldano
        nose_u = x1 if is_east else x0
        m.box_aa(nose_u - 0.9, nose_u + 0.9, -hw + 0.8, hw - 0.8, zt - 2.4, zt - 0.2, mi_rust, uv_tile=18.0)

    # --- ABERTURAS LATERALES EN LA TRANSICION ESCALERA <-> TABLERO (con deformaciones!) ---
    # Fracciones a lo largo de la escalera donde se levantan los montantes
    fracs = [0.0, 0.20, 0.40, 0.60, 0.80, 1.0]
    for side in (-1.0, 1.0):
        wy = side * (hw + 0.2)
        is_south = (side < 0.0)

        def stair_z(f):
            return z_top + f * (z_bot - z_top)

        def stair_u(f):
            return u_top + f * (u_bot - u_top)

        # Puntos del pasamanos inclinado (con abolladura leve en la zona de apertura)
        top_pts = []
        mid_pts = []
        posts_top = []
        posts_bot = []
        for idx, f in enumerate(fracs):
            uu = stair_u(f)
            zz = stair_z(f)
            d_out = 0.0
            d_z = 0.0
            # Deformaciones marcadas en la abertura lateral (como si hubiesen forzado las barras!)
            if is_east and is_south and idx == 1:
                d_out, d_z = -3.6, -2.1
            elif is_east and not is_south and idx == 2:
                d_out, d_z = 2.8, -1.0
            elif (not is_east) and is_south and idx == 1:
                d_out, d_z = -4.0, -1.6
            elif (not is_east) and not is_south and idx == 2:
                d_out, d_z = 3.1, -1.2

            p_b = (uu, wy, zz - 0.8)
            p_t = (uu, wy + d_out, zz + rh + d_z)
            posts_bot.append(p_b)
            posts_top.append(p_t)
            top_pts.append(p_t)
            mid_pts.append((uu, wy + d_out * 0.65, zz + rh * 0.48 + d_z * 0.5))

            # Montante vertical: si es el barrote danado, dibujarlo CURVADO/DOBLADO!
            if (is_east and is_south and idx == 1) or ((not is_east) and is_south and idx == 1):
                m.bent_bar(p_b, p_t, r=1.05, bend_vec=(sgn * 1.4, -3.4, 0.0),
                           twist_vec=(0.0, 1.3, 0.0), segs=7, sides=6, mi=mi_rust)
            elif (is_east and not is_south and idx == 2) or ((not is_east) and not is_south and idx == 2):
                m.bent_bar(p_b, p_t, r=1.05, bend_vec=(-sgn * 1.2, 2.9, 0.0),
                           segs=6, sides=5, mi=mi_rust)
            else:
                m.beam(p_b, p_t, w=2.0, h=2.0, mi=mi_rust, uv_tile=24.0, up=(1.0, 0.0, 0.0))

        # Pasamanos superior e intermedio continuos (con curvatura donde esta el golpe)
        m.tube_chain(top_pts, r=1.45, sides=6, mi=mi_rust, uv_tile=24.0)
        m.tube_chain(mid_pts, r=0.95, sides=5, mi=mi_rust, uv_tile=24.0)

        # Marco superior triangular/trapezoidal tipico de la foto: prolonga la linea horizontal
        # del tablero 14 u. hacia fuera conectandola diagonalmente al primer montante inclinado.
        p_ext = (u_top + sgn * 16.0, wy, z_top + rh - 0.5)
        m.beam((u_top, wy, z_top + rh), p_ext, w=2.2, h=2.2, mi=mi_rust, uv_tile=20.0)
        m.bent_bar(p_ext, top_pts[1], r=1.1,
                   bend_vec=(0.0, -2.1 if is_south else 1.4, -0.8), segs=5, sides=5, mi=mi_rust)

        # --- ABERTURA LATERAL PRINCIPAL (vanos 0-1 y 1-2): SIN chapa cerrada, SOLO diagonales y barrotes deformados! ---
        if is_south:
            # Tirante diagonal PARTIDO en dos cabos torcidos dentro de la abertura principal (vano 0-1)
            a0 = lerp3(posts_bot[0], posts_top[0], 0.14)
            a1 = lerp3(posts_bot[1], posts_top[1], 0.88)
            mid_gap_a = add(lerp3(a0, a1, 0.44), (0.0, -3.2, -2.2))
            mid_gap_b = add(lerp3(a0, a1, 0.62), (sgn * 1.5, 2.4, -3.8))
            m.bent_bar(a0, mid_gap_a, r=0.95, bend_vec=(0.0, -1.5, 0.8), segs=5, sides=5, mi=mi_rust)
            m.bent_bar(mid_gap_b, a1, r=0.95, bend_vec=(-sgn * 0.8, 1.8, -1.2), segs=5, sides=5, mi=mi_rust)

            # Contradispositivo diagonal sano pero ligeramente pandeado en vano 1-2
            b0 = lerp3(posts_bot[1], posts_top[1], 0.12)
            b1 = lerp3(posts_bot[2], posts_top[2], 0.86)
            m.bent_bar(b0, b1, r=0.9, bend_vec=(sgn * 1.1, -2.7, 1.2), segs=6, sides=5, mi=mi_rust)

            # Un barrote fino vertical suelto en el vano 0-1 torcido hacia fuera
            vp_b = lerp3(posts_bot[0], posts_bot[1], 0.52)
            vp_t = lerp3(posts_top[0], posts_top[1], 0.52)
            m.bent_bar(vp_b, vp_t, r=0.65, bend_vec=(0.0, -4.6, 0.0),
                       twist_vec=(sgn * 1.4, 0.0, 0.0), segs=6, sides=4, mi=mi_rust)

            # Jirones de malla metalica rasgada y abombada en vano 2-3 y 3-4 (deja 0-2 bien abierto!)
            wy_m = side * (hw - 0.5)
            for vi in (2, 3):
                m.mesh_panel(
                    (posts_bot[vi][0] + sgn * 0.8, wy_m, posts_bot[vi][2] + 4.0),
                    (posts_bot[vi + 1][0] - sgn * 0.8, wy_m, posts_bot[vi + 1][2] + 4.0),
                    (posts_top[vi + 1][0] - sgn * 0.8, wy_m, posts_top[vi + 1][2] - 1.5),
                    (posts_top[vi][0] + sgn * 0.8, wy_m, posts_top[vi][2] - 1.5),
                    mi_mesh, nx=5, ny=3,
                    deform_fn=(lambda u_t, v_t, s_i=vi: (0.0, -3.8 * math.sin(u_t * math.pi) * (0.4 + 0.6 * v_t), -2.2 * v_t * (1.0 - u_t if s_i == 2 else u_t))),
                    uv_scale=15.0,
                    hole_fn=(lambda u_t, v_t, s_i=vi: (u_t < 0.45 and v_t > 0.42) if s_i == 2 else (u_t > 0.60 and v_t < 0.48)),
                )
        else:
            # Lado norte: diagonales cruzadas abiertas con deformacion moderada (deja aberturas visibles!)
            a0 = lerp3(posts_bot[0], posts_top[0], 0.16)
            a1 = lerp3(posts_bot[1], posts_top[1], 0.84)
            m.bent_bar(a0, a1, r=0.95, bend_vec=(0.0, 2.8, -0.9), segs=6, sides=5, mi=mi_rust)
            c0 = lerp3(posts_bot[1], posts_top[1], 0.86)
            c1 = lerp3(posts_bot[0], posts_top[0], 0.14)
            # Solo la mitad superior de la segunda diagonal (rota en medio)
            m.bent_bar(c0, add(lerp3(c0, c1, 0.55), (0.0, 3.3, -2.5)), r=0.85, bend_vec=(0.0, 1.2, 0.6), segs=4, sides=4, mi=mi_rust)

            # Barrotes finos verticales en vano 1-2 (uno torcido hacia fuera)
            for t_bar, dy_b in ((0.33, 1.5), (0.66, 3.8)):
                vb = lerp3(posts_bot[1], posts_bot[2], t_bar)
                vt = lerp3(posts_top[1], posts_top[2], t_bar)
                m.bent_bar(vb, vt, r=0.65, bend_vec=(0.0, dy_b, 0.0), segs=5, sides=4, mi=mi_rust)

            # Malla fina deformada en vano 2-3 y 3-4
            wy_m = side * (hw - 0.5)
            for vi in (2, 3):
                m.mesh_panel(
                    (posts_bot[vi][0] + sgn * 0.8, wy_m, posts_bot[vi][2] + 4.0),
                    (posts_bot[vi + 1][0] - sgn * 0.8, wy_m, posts_bot[vi + 1][2] + 4.0),
                    (posts_top[vi + 1][0] - sgn * 0.8, wy_m, posts_top[vi + 1][2] - 1.5),
                    (posts_top[vi][0] + sgn * 0.8, wy_m, posts_top[vi][2] - 1.5),
                    mi_mesh, nx=5, ny=3,
                    deform_fn=(lambda u_t, v_t: (0.0, 3.0 * math.sin(u_t * math.pi) * math.sin(v_t * math.pi), -1.4 * v_t)),
                    uv_scale=15.0,
                    hole_fn=(lambda u_t, v_t, s_i=vi: (0.3 < u_t < 0.7 and v_t > 0.55) if s_i == 2 else False),
                )

        # Vano final inferior (4-5): barandilla abierta con dos barrotes inclinados al pie
        for t_bar in (0.35, 0.70):
            vb = lerp3(posts_bot[4], posts_bot[5], t_bar)
            vt = lerp3(posts_top[4], posts_top[5], t_bar)
            m.beam(vb, vt, w=1.1, h=1.1, mi=mi_rust, uv_tile=18.0, up=(1.0, 0.0, 0.0))


def build_gate_mesh():
    """Compuerta metalica oxidada que cierra cada entrada del puente hasta activar la electricidad."""
    mats = [MAT_RUST, MAT_MESH, MAT_GATE]
    MI_RUST, MI_MESH, MI_GATE = 0, 1, 2
    m = Mesh(uv_tile=28.0)

    hw = 37.5
    z0, z1 = -6.0, 68.0
    # Bastidor perimetral grueso + railes laterales
    m.box_aa(-2.2, 2.2, -hw, -hw + 3.8, z0, z1, MI_RUST, uv_tile=24.0)
    m.box_aa(-2.2, 2.2, hw - 3.8, hw, z0, z1, MI_RUST, uv_tile=24.0)
    m.box_aa(-2.0, 2.0, -hw, hw, z1 - 3.5, z1, MI_RUST, uv_tile=24.0)
    m.box_aa(-2.0, 2.0, -hw, hw, 0.0, 3.5, MI_RUST, uv_tile=24.0)
    m.box_aa(-2.0, 2.0, -hw, hw, 34.0, 37.0, MI_RUST, uv_tile=24.0)

    # Barrotes verticales (con ligero desgaste irregular)
    for k, yy in enumerate((-26.0, -16.0, -6.0, 4.0, 14.0, 24.0)):
        bow = 1.4 if k in (2, 3) else -0.6 if k == 4 else 0.3
        m.bent_bar((0.0, yy, 3.0), (0.0, yy, z1 - 3.0), r=0.95, bend_vec=(bow, 0.0, 0.0), segs=4, sides=5, mi=MI_RUST)

    # Malla metalica oxidada por detras de los barrotes
    m.mesh_panel((-1.1, -hw + 3.6, 3.5), (-1.1, hw - 3.6, 3.5),
                 (-1.1, hw - 3.6, z1 - 3.5), (-1.1, -hw + 3.6, z1 - 3.5),
                 MI_MESH, nx=6, ny=5,
                 deform_fn=lambda u_t, v_t: (1.2 * math.sin(u_t * math.pi) * math.sin(v_t * math.pi), 0.0, 0.0),
                 uv_scale=14.0)

    # Placa central industrial amarillo/negro de peligro (deja claro que esta bloqueado por electricidad)
    face_mats = {'-x': (MI_GATE, True), '+x': (MI_GATE, True)}
    m.box_local((0.0, 0.0, 41.0), (1, 0, 0), (0, 1, 0), (0, 0, 1), 3.6, 56.0, 15.0, MI_RUST, face_mats=face_mats)

    return m.verts, m.tris, mats


# --------------------------------------------------------------------------- texturas .tif (RGB y RGBA)
def write_tif_rgb(path, img):
    import numpy as np
    h, w, c = img.shape
    assert c == 3
    data = np.clip(img, 0, 255).astype('uint8').tobytes()
    n_ifd = 11
    ifd_off = 8
    bps_off = ifd_off + 2 + n_ifd * 12 + 4
    res_off = bps_off + 8
    data_off = res_off + 16
    out = bytearray(b'II' + struct.pack('<HI', 42, ifd_off))
    out += struct.pack('<H', n_ifd)
    entries = [
        (256, 4, 1, w),
        (257, 4, 1, h),
        (258, 3, 3, bps_off),
        (259, 3, 1, 1),       # sin comprimir
        (262, 3, 1, 2),       # RGB
        (273, 4, 1, data_off),
        (277, 3, 1, 3),       # 3 canales
        (278, 4, 1, h),
        (279, 4, 1, len(data)),
        (282, 5, 1, res_off),
        (283, 5, 1, res_off + 8),
    ]
    for tag, typ, cnt, val in entries:
        if typ == 3 and cnt == 1:
            out += struct.pack('<HHIHH', tag, typ, cnt, val, 0)
        else:
            out += struct.pack('<HHII', tag, typ, cnt, val)
    out += struct.pack('<I', 0)
    out += struct.pack('<4H', 8, 8, 8, 0)
    out += struct.pack('<4I', 72, 1, 72, 1)
    out += data
    with open(path, 'wb') as fh:
        fh.write(bytes(out))


def write_tif_rgba(path, img):
    import numpy as np
    h, w, c = img.shape
    assert c == 4
    data = np.clip(img, 0, 255).astype('uint8').tobytes()
    n_ifd = 12
    ifd_off = 8
    bps_off = ifd_off + 2 + n_ifd * 12 + 4
    res_off = bps_off + 8
    data_off = res_off + 16
    out = bytearray(b'II' + struct.pack('<HI', 42, ifd_off))
    out += struct.pack('<H', n_ifd)
    entries = [
        (256, 4, 1, w),
        (257, 4, 1, h),
        (258, 3, 4, bps_off),
        (259, 3, 1, 1),       # sin comprimir
        (262, 3, 1, 2),       # RGB
        (273, 4, 1, data_off),
        (277, 3, 1, 4),       # 4 canales (RGBA)
        (278, 4, 1, h),
        (279, 4, 1, len(data)),
        (282, 5, 1, res_off),
        (283, 5, 1, res_off + 8),
        (338, 3, 1, 2),       # ExtraSamples = unassociated alpha
    ]
    for tag, typ, cnt, val in entries:
        if typ == 3 and cnt == 1:
            out += struct.pack('<HHIHH', tag, typ, cnt, val, 0)
        else:
            out += struct.pack('<HHII', tag, typ, cnt, val)
    out += struct.pack('<I', 0)
    out += struct.pack('<4H', 8, 8, 8, 8)
    out += struct.pack('<4I', 72, 1, 72, 1)
    out += data
    with open(path, 'wb') as fh:
        fh.write(bytes(out))


def make_textures(dry=False):
    import numpy as np
    rs = np.random.RandomState(2026)

    def tile_noise(h, w, cy, cx):
        g = rs.rand(cy, cx).astype('float32')
        gy = np.linspace(0, cy, h, endpoint=False)
        gx = np.linspace(0, cx, w, endpoint=False)
        iy = gy.astype(int) % cy
        ix = gx.astype(int) % cx
        iy1 = (iy + 1) % cy
        ix1 = (ix + 1) % cx
        fy = (gy - np.floor(gy))[:, None]
        fx = (gx - np.floor(gx))[None, :]
        fy = fy * fy * (3.0 - 2.0 * fy)
        fx = fx * fx * (3.0 - 2.0 * fx)
        a = g[iy][:, ix]
        b = g[iy][:, ix1]
        c = g[iy1][:, ix]
        d = g[iy1][:, ix1]
        return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy

    # 1) Acero galvanizado muy oxidado (512x512 RGB)
    S = 512
    n_lo = tile_noise(S, S, 8, 8)
    n_md = tile_noise(S, S, 24, 24)
    n_hi = tile_noise(S, S, 64, 64)
    drip = tile_noise(S, S, 4, 48)
    grain = rs.rand(S, S).astype('float32')

    # Mascara de oxido: manchas fuertes + chorreones verticales
    rust_m = np.clip((n_lo * 0.50 + n_md * 0.30 + drip * 0.25 + n_hi * 0.15) * 1.45 - 0.32, 0.0, 1.0)
    deep_m = np.clip((n_md * 0.55 + drip * 0.35 + n_hi * 0.25) * 1.5 - 0.68, 0.0, 1.0)

    steel_col = np.array((98, 94, 90), 'float32')
    rust_col = np.array((118, 54, 26), 'float32')
    deep_col = np.array((62, 28, 16), 'float32')
    rust_img = (steel_col[None, None, :] * (1.0 - rust_m[..., None]) +
                rust_col[None, None, :] * rust_m[..., None])
    rust_img = rust_img * (1.0 - deep_m[..., None] * 0.65) + deep_col[None, None, :] * (deep_m[..., None] * 0.65)
    rust_img *= (0.86 + 0.22 * (n_hi[..., None] - 0.5) + 0.12 * (grain[..., None] - 0.5))
    rust_img = np.clip(rust_img, 0, 255)

    # 2) Chapa lagrimada oxidada / tablero desgastado (512x512 RGB)
    yy, xx = np.mgrid[0:S, 0:S].astype('float32') / S
    cell_x = (xx * 16.0) % 1.0 - 0.5
    cell_y = (yy * 16.0) % 1.0 - 0.5
    checker = (((xx * 16.0).astype(int) + (yy * 16.0).astype(int)) % 2) == 0
    d1 = np.abs(cell_x * 0.707 + cell_y * 0.707) < 0.11
    d2 = np.abs(cell_x * 0.707 - cell_y * 0.707) < 0.11
    l1 = np.abs(cell_x * 0.707 - cell_y * 0.707) < 0.34
    l2 = np.abs(cell_x * 0.707 + cell_y * 0.707) < 0.34
    bump = np.where(checker, d1 & l1, d2 & l2).astype('float32')
    n_dk = tile_noise(S, S, 12, 12)
    n_dk2 = tile_noise(S, S, 36, 36)
    rust_dk = np.clip((n_dk * 0.58 + n_dk2 * 0.42) * 1.45 - 0.25, 0.0, 1.0)
    # Desgaste central por pisadas (mas metal visto en las crestas)
    base_dk = np.array((66, 62, 58), 'float32')
    ox_dk = np.array((102, 46, 23), 'float32')
    deck_img = base_dk[None, None, :] * (1.0 - rust_dk[..., None]) + ox_dk[None, None, :] * rust_dk[..., None]
    deck_img += bump[..., None] * np.array((32, 28, 24), 'float32')[None, None, :]
    # Junta de soldadura sutil
    seam = (np.abs(yy - 0.5) < 0.008) | (np.abs(xx - 0.5) < 0.006)
    deck_img[seam] *= 0.60
    deck_img *= (0.88 + 0.18 * (grain[..., None] - 0.5))
    deck_img = np.clip(deck_img, 0, 255)

    # 3) Malla metalica fina oxidada RGBA (`lit_alphatest`, `GE128`, 512x512)
    # Rejilla rectangular fina (16 columnas x 12 filas por mosaico) parecida a la foto real
    fx_g = (xx * 16.0) % 1.0
    fy_g = (yy * 12.0) % 1.0
    dist_x = np.minimum(fx_g, 1.0 - fx_g)
    dist_y = np.minimum(fy_g, 1.0 - fy_g)
    n_m = tile_noise(S, S, 16, 16)
    n_m2 = tile_noise(S, S, 48, 48)
    wire_w_x = 0.078 + 0.025 * (n_m2 - 0.5)
    wire_w_y = 0.095 + 0.028 * (n_m2 - 0.5)
    wire = (dist_x < wire_w_x) | (dist_y < wire_w_y)
    # Acumulo de oxido en cruces
    cross_node = (dist_x < wire_w_x * 1.45) & (dist_y < wire_w_y * 1.45)
    mesh_rust = np.clip((n_m * 0.6 + n_m2 * 0.4 + cross_node.astype('float32') * 0.45) * 1.2 - 0.15, 0.0, 1.0)
    wire_steel = np.array((86, 82, 78), 'float32')
    wire_ox = np.array((128, 58, 25), 'float32')
    mesh_rgb = wire_steel[None, None, :] * (1.0 - mesh_rust[..., None]) + wire_ox[None, None, :] * mesh_rust[..., None]
    mesh_rgb *= (0.85 + 0.22 * (n_m2[..., None] - 0.5))
    mesh_img = np.zeros((S, S, 4), 'float32')
    mesh_img[..., :3] = np.clip(mesh_rgb, 0, 255)
    mesh_img[..., 3] = np.where(wire | cross_node, 255.0, 0.0)

    # 4) Franja industrial de peligro oxidada (512x256 RGB) para la compuerta del puente
    GH, GW = 256, 512
    gy, gx = np.mgrid[0:GH, 0:GW].astype('float32')
    stripe = ((gx + gy * 1.15) // 42.0).astype(int) % 2 == 0
    ng1 = tile_noise(GH, GW, 10, 18)
    ng2 = tile_noise(GH, GW, 28, 52)
    flake = np.clip((ng1 * 0.62 + ng2 * 0.45) * 1.4 - 0.58, 0.0, 1.0)
    yellow = np.array((178, 134, 34), 'float32')
    black = np.array((28, 26, 24), 'float32')
    g_rust = np.array((98, 42, 20), 'float32')
    gate_img = np.where(stripe[..., None], yellow[None, None, :], black[None, None, :])
    gate_img = gate_img * (1.0 - flake[..., None] * 0.85) + g_rust[None, None, :] * (flake[..., None] * 0.85)
    # Borde metalico oxidado oscuro
    border = (gy < 14) | (gy > GH - 15) | (gx < 14) | (gx > GW - 15)
    gate_img[border] = (54.0, 34.0, 24.0)
    gate_img = np.clip(gate_img * (0.86 + 0.18 * (ng2[..., None] - 0.5)), 0, 255)

    out_rgb = {
        'mc_img_bridge_rust_c': rust_img,
        'mc_img_bridge_deck_c': deck_img,
        'mc_img_bridge_gate_c': gate_img,
    }
    out_rgba = {
        'mc_img_bridge_mesh_c': mesh_img,
    }
    if not dry:
        os.makedirs(TEX_DIR, exist_ok=True)
        for name, img in out_rgb.items():
            write_tif_rgb(os.path.join(TEX_DIR, name + '.tif'), img)
        for name, img in out_rgba.items():
            write_tif_rgba(os.path.join(TEX_DIR, name + '.tif'), img)
    return list(out_rgb) + list(out_rgba)


# --------------------------------------------------------------------------- GDT
IMG_BLOCK = '''\t"{name}" ( "image.gdf" )
\t{{
\t\t"arabicUnsafe" "0"
\t\t"baseImage" "texture_assets\\\\zm_montecalo\\\\{name}.tif"
\t\t"clampU" "0"
\t\t"clampV" "0"
\t\t"colorSRGB" "0"
\t\t"compressionMethod" "{comp}"
\t\t"coreSemantic" "sRGB3chAlpha"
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
\t\t"semantic" "diffuseMap"
\t\t"streamable" "1"
\t\t"textureAtlasColumnCount" "1"
\t\t"textureAtlasRowCount" "1"
\t\t"type" "image"
\t}}'''

MAT_LIT_BLOCK = '''\t"{name}" ( "material.gdf" )
\t{{
\t\t"colorMap" "{img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit"
\t\t"surfaceType" "{surf}"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''

MAT_ALPHA_BLOCK = '''\t"{name}" ( "material.gdf" )
\t{{
\t\t"alphaTest" "GE128"
\t\t"cullFace" "None"
\t\t"colorMap" "{img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit_alphatest"
\t\t"surfaceType" "metal"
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


def update_gdt(model_specs):
    raw = open(GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    blocks = [(m.group(2), m.group(1)) for m in re.finditer(r'(\t"([^"]+)"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\})', text, re.S)]
    new = {
        'mc_img_bridge_rust_c': IMG_BLOCK.format(name='mc_img_bridge_rust_c', comp='compressed no alpha'),
        'mc_img_bridge_deck_c': IMG_BLOCK.format(name='mc_img_bridge_deck_c', comp='compressed no alpha'),
        'mc_img_bridge_gate_c': IMG_BLOCK.format(name='mc_img_bridge_gate_c', comp='compressed no alpha'),
        'mc_img_bridge_mesh_c': IMG_BLOCK.format(name='mc_img_bridge_mesh_c', comp='compressed high color'),
        MAT_RUST: MAT_LIT_BLOCK.format(name=MAT_RUST, img='mc_img_bridge_rust_c', surf='metal'),
        MAT_DECK: MAT_LIT_BLOCK.format(name=MAT_DECK, img='mc_img_bridge_deck_c', surf='metal'),
        MAT_GATE: MAT_LIT_BLOCK.format(name=MAT_GATE, img='mc_img_bridge_gate_c', surf='metal'),
        MAT_MESH: MAT_ALPHA_BLOCK.format(name=MAT_MESH, img='mc_img_bridge_mesh_c'),
    }
    for mname, mats in model_specs:
        new[mname] = XM_BLOCK.format(name=mname, folder=FOLDER, mats='\\r\\n'.join(mats) + '\\r\\n')

    seen = set()
    out = []
    for name, blk in blocks:
        out.append(new.get(name, blk))
        seen.add(name)
    for name, blk in new.items():
        if name not in seen:
            out.append(blk)
    with open(GDT, 'w', encoding='utf-8', newline=nl) as fh:
        fh.write('{\n' + '\n'.join(out) + '\n}\n')
    return len(out)


def patch_map_bridge_entity(map_path, dry=False):
    raw = open(map_path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.replace('\r\n', '\n').split('\n')

    cx, cy, ang = BRIDGE_AXIS
    replacement = [
        '{',
        f'guid "{BRIDGE_GUID}"',
        f'layer "{BRIDGE_LAYER}"',
        '"classname" "misc_model"',
        '"model" "mc_bldg_bridge"',
        f'"origin" "{cx} {cy} 0"',
        f'"angles" "0 {ang} 0"',
        '"lightingstate1" "1"',
        '"lightingstate2" "1"',
        '"lightingstate3" "1"',
        '"lightingstate4" "1"',
        '"modelscale" "1"',
        '"static" "1"',
        '}',
    ]

    i = 0
    found = False
    out = []
    while i < len(lines):
        if lines[i].strip() == '{':
            depth = 1
            j = i + 1
            while j < len(lines) and depth > 0:
                st = lines[j].strip()
                if st == '{':
                    depth += 1
                elif st == '}':
                    depth -= 1
                j += 1
            if (j - i) < 30 and any('"model" "mc_bldg_bridge"' in ln for ln in lines[i:j]):
                out.extend(replacement)
                found = True
                i = j
                continue
        out.append(lines[i])
        i += 1

    if not found:
        # Insertar al final del .map como entidad independiente si faltaba
        out.extend(replacement)
        print('[BRIDGE] mc_bldg_bridge no existia: anadida al final del .map')
    else:
        print(f'[BRIDGE] mc_bldg_bridge actualizada en {map_path} -> origin "{cx} {cy} 0", angles "0 {ang} 0"')

    if not dry:
        with open(map_path, 'w', encoding='utf-8', newline=nl) as fh:
            fh.write('\n'.join(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only-textures', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-bo3', action='store_true')
    ap.add_argument('--map', default=DEFAULT_MAP)
    args = ap.parse_args()

    texs = make_textures(dry=args.dry_run)
    print(f'[BRIDGE] texturas {"(dry-run) " if args.dry_run else ""}: {", ".join(texs)}')
    if args.only_textures:
        return

    bridge_v, bridge_t, bridge_m = build_bridge_mesh()
    gate_v, gate_t, gate_m = build_gate_mesh()
    print(f'[BRIDGE] mc_bldg_bridge: {len(bridge_v)} verts, {len(bridge_t)} tris, mats={bridge_m}')
    print(f'[BRIDGE] mc_env_bridge_gate: {len(gate_v)} verts, {len(gate_t)} tris, mats={gate_m}')

    # Validacion basica: cero normales degeneradas y limite vertices
    for label, verts, tris in (('mc_bldg_bridge', bridge_v, bridge_t), ('mc_env_bridge_gate', gate_v, gate_t)):
        assert len(verts) < 65535, f'{label}: supera 65535 vertices'
        bad_n = sum(1 for _, fv in tris for _, n, _ in fv if abs(n[0]) + abs(n[1]) + abs(n[2]) < 0.5)
        assert bad_n == 0, f'{label}: {bad_n} normales degeneradas'

    specs = [
        ('mc_bldg_bridge', bridge_m),
        ('mc_env_bridge_gate', gate_m),
    ]
    if not args.dry_run:
        roots = [REPO] if args.no_bo3 else [REPO, BO3]
        for root in roots:
            dst_dir = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER)
            os.makedirs(dst_dir, exist_ok=True)
            write_xmodel_bin(os.path.join(dst_dir, 'mc_bldg_bridge.XMODEL_BIN'),
                             bridge_v, bridge_t, bridge_m, object_name='mc_bldg_bridge',
                             comment='zm_montecalo rusted bridge (gen_bridge.py)')
            write_xmodel_bin(os.path.join(dst_dir, 'mc_env_bridge_gate.XMODEL_BIN'),
                             gate_v, gate_t, gate_m, object_name='mc_env_bridge_gate',
                             comment='zm_montecalo bridge power gate (gen_bridge.py)')
        total_assets = update_gdt(specs)
        print(f'[BRIDGE] GDT actualizado ({total_assets} entradas en {GDT})')
        patch_map_bridge_entity(args.map, dry=False)
    else:
        patch_map_bridge_entity(args.map, dry=True)
        print('[BRIDGE] --dry-run: sin escribir XMODEL_BIN, GDT ni .map')


if __name__ == '__main__':
    main()
