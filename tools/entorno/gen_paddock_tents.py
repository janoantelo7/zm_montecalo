"""
gen_paddock_tents.py  (Entorno - carpas pagoda reales del Paddock con dano apocalipsis zombi)
============================================================================================
Recrea desde cero (sin Blender, solo Python + numpy + xbin_write.py) las 2 piezas modulares
de las carpas del Paddock (`mc_bldg_box_west` y `mc_bldg_box_east`) fieles a la silueta real
de carpas pagoda blancas de Karting Montecalo y al volumen/pasillo original del mapa:

  - 4 modulos pagoda casi cuadrados (`BAY_LEN = 191.25 u.`, `depth = 208 u.`, `S = 0 .. 765`,
    `T = -94 .. +114`, coincidiendo al milimetro con las cotas originales del box):
      * `mc_bldg_box_west`: modulos 0 y 1 (`S = 0 .. 382.5`). Pasillo interior despejado para
        el pad del teletransporte (`S=193.1, T=9.4`).
      * `mc_bldg_box_east`: modulos 2 y 3 (`S = 382.5 .. 765`). Pared norte en `T = +114.0`
        (10 u. por detras del origen de `power_switch` en `T = +104.2` para que el interruptor
        quede 100 % dentro de la carpa y nunca asome al exterior).
  - Techos pagoda catenarios suaves (`16x16` por modulo con normales suaves por vertice y
    4 aristas diagonales marcadas), pinaculo metalico superior, faldon festoneado perimetral
    (`lit_alphatest`) y estructura tubular galvanizada enterrada en la pendiente.
  - Lona completa en AMBOS lados largos (norte `T=+114` y sur `T=-94`), con extremos oeste
    (`S=0`) y este (`S=765`) completamente abiertos como tunel transitable.
  - Toque apocalipsis zombi realista y contenido: cortes finos/desgarros rasgados (2-4 % de
    transparencia en los paneles danados, sin agujeros gigantes), pequenas solapas triangulares
    3D curvadas en los cortes, barro en bajos, chorreones de oxido y moho suave.

Texturas `.tif` generadas en `<BO3_ROOT>\\texture_assets\\zm_montecalo\\`:
  - `mc_img_tent_roof_c.tif`       (1024x1024 RGB)  lona blanca envejecida con tejido y pliegues
  - `mc_img_tent_wall_c.tif`       (1024x1024 RGBA) cortina plisada integra con barro y oxido
  - `mc_img_tent_wall_torn_c.tif`  (1024x1024 RGBA) cortina plisada con cortes finos realistas
  - `mc_img_tent_valance_c.tif`    (1024x256  RGBA) faldon festoneado con leves rasgaduras
  - `mc_img_tent_frame_c.tif`      (512x512   RGB)  aluminio galvanizado viejo con oxido

Uso:
  uv run --offline --with numpy python tools\\entorno\\gen_paddock_tents.py [--only-textures] [--dry-run] [--no-bo3]
"""
import argparse
import math
import os
import re
import struct
import sys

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

MAT_ROOF = 'mc_mat_tent_roof'
MAT_WALL = 'mc_mat_tent_wall'
MAT_WALL_TORN = 'mc_mat_tent_wall_torn'
MAT_VALANCE = 'mc_mat_tent_valance'
MAT_FRAME = 'mc_mat_tent_frame'
MATS = [MAT_ROOF, MAT_WALL, MAT_WALL_TORN, MAT_VALANCE, MAT_FRAME]

# Eje y huella exactos heredados del box original (T_NORTH=+114 deja power_switch 100% dentro)
ORIGIN = (105.20, -972.25)
YAW_DEG = -11.443
BAY_COUNT = 4
BAY_LEN = 191.25         # 4 x 191.25 = 765 u. (~4.85 x 5.28 m por pagoda, casi cuadradas)
T_SOUTH = -94.0          # coincide con pared sur original (median -92.6, min -95.7)
T_NORTH = 114.0          # coincide con pared norte original (max +114.1, detras de power_switch T=104.2)
EAVE_CLEARANCE = 130.0   # alinea con los 3 focos del alero (272 / 299 / 296)
PEAK_RISE = 98.0         # altura del pico catenario sobre el alero
VALANCE_DROP = 16.0      # caida del faldon festoneado
POST_SIZE = 3.6
POST_BURY = 16.0


# --------------------------------------------------------------------------- utilidades 3D
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    L = math.sqrt(dot(a, a))
    return (a[0] / L, a[1] / L, a[2] / L) if L > 1e-9 else (0.0, 0.0, 1.0)


def st_to_xy(s, t):
    rad = math.radians(YAW_DEG)
    c, sn = math.cos(rad), math.sin(rad)
    return (ORIGIN[0] + s * c - t * sn, ORIGIN[1] + s * sn + t * c)


def eave_z_at(s, xs, ys, g):
    cx, cy = st_to_xy(s, 0.5 * (T_SOUTH + T_NORTH))
    return float(ground_z(xs, ys, g, cx, cy)) + EAVE_CLEARANCE


class Mesh:
    def __init__(self):
        self.verts = []
        self.tris = []

    def add_quad(self, p0, p1, p2, p3, uv0, uv1, uv2, uv3, mi,
                 normals=None, double_sided=False):
        if normals is None:
            n = norm(cross(sub(p1, p0), sub(p2, p0)))
            n0 = n1 = n2 = n3 = n
        else:
            n0, n1, n2, n3 = normals
        base = len(self.verts)
        self.verts.extend([p0, p1, p2, p3])
        # Orden horario visto desde fuera (convencion xbin_write)
        self.tris.append((mi, [(base + 0, n0, uv0), (base + 2, n2, uv2), (base + 1, n1, uv1)]))
        self.tris.append((mi, [(base + 0, n0, uv0), (base + 3, n3, uv3), (base + 2, n2, uv2)]))
        if double_sided:
            self.tris.append((mi, [(base + 0, mul(n0, -1.0), uv0), (base + 1, mul(n1, -1.0), uv1), (base + 2, mul(n2, -1.0), uv2)]))
            self.tris.append((mi, [(base + 0, mul(n0, -1.0), uv0), (base + 2, mul(n2, -1.0), uv2), (base + 3, mul(n3, -1.0), uv3)]))

    def add_tri(self, p0, p1, p2, uv0, uv1, uv2, mi, double_sided=False):
        n = norm(cross(sub(p1, p0), sub(p2, p0)))
        base = len(self.verts)
        self.verts.extend([p0, p1, p2])
        self.tris.append((mi, [(base + 0, n, uv0), (base + 2, n, uv2), (base + 1, n, uv1)]))
        if double_sided:
            nb = mul(n, -1.0)
            self.tris.append((mi, [(base + 0, nb, uv0), (base + 1, nb, uv1), (base + 2, nb, uv2)]))

    def add_smooth_grid(self, grid_pts, grid_uvs, mi, double_sided=False):
        """Emite una malla R x C con normales suavizadas por vertice (cero facetado)."""
        R = len(grid_pts)
        C = len(grid_pts[0])
        base = len(self.verts)
        for r in range(R):
            for c in range(C):
                self.verts.append(grid_pts[r][c])

        acc = [[(0.0, 0.0, 0.0) for _ in range(C)] for _ in range(R)]
        for r in range(R - 1):
            for c in range(C - 1):
                p00 = grid_pts[r][c]
                p10 = grid_pts[r + 1][c]
                p11 = grid_pts[r + 1][c + 1]
                p01 = grid_pts[r][c + 1]
                n = cross(sub(p10, p00), sub(p11, p00))
                if dot(n, n) < 1e-12:
                    n = cross(sub(p11, p00), sub(p01, p00))
                n = norm(n)
                for rr, cc in ((r, c), (r + 1, c), (r + 1, c + 1), (r, c + 1)):
                    acc[rr][cc] = add(acc[rr][cc], n)

        norms = [[norm(acc[r][c]) for c in range(C)] for r in range(R)]
        for r in range(R - 1):
            for c in range(C - 1):
                i00 = base + r * C + c
                i10 = base + (r + 1) * C + c
                i11 = base + (r + 1) * C + (c + 1)
                i01 = base + r * C + (c + 1)
                n00, n10, n11, n01 = norms[r][c], norms[r + 1][c], norms[r + 1][c + 1], norms[r][c + 1]
                u00, u10, u11, u01 = grid_uvs[r][c], grid_uvs[r + 1][c], grid_uvs[r + 1][c + 1], grid_uvs[r][c + 1]
                self.tris.append((mi, [(i00, n00, u00), (i11, n11, u11), (i10, n10, u10)]))
                self.tris.append((mi, [(i00, n00, u00), (i01, n01, u01), (i11, n11, u11)]))
                if double_sided:
                    self.tris.append((mi, [(i00, mul(n00, -1.0), u00), (i10, mul(n10, -1.0), u10), (i11, mul(n11, -1.0), u11)]))
                    self.tris.append((mi, [(i00, mul(n00, -1.0), u00), (i11, mul(n11, -1.0), u11), (i01, mul(n01, -1.0), u01)]))

    def add_beam(self, p0, p1, w, h, mi, uv_tile=28.0):
        d = sub(p1, p0)
        L = math.sqrt(dot(d, d))
        if L < 1e-4:
            return
        ax = mul(d, 1.0 / L)
        up = (0.0, 0.0, 1.0) if abs(ax[2]) < 0.92 else (1.0, 0.0, 0.0)
        ay = norm(cross(up, ax))
        az = norm(cross(ax, ay))
        hw, hh = w * 0.5, h * 0.5

        def corner(end_p, iy, iz):
            return add(add(end_p, mul(ay, iy * hw)), mul(az, iz * hh))

        v = [
            corner(p0, -1, -1), corner(p0, 1, -1), corner(p0, 1, 1), corner(p0, -1, 1),
            corner(p1, -1, -1), corner(p1, 1, -1), corner(p1, 1, 1), corner(p1, -1, 1),
        ]
        faces = [
            (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
            (0, 3, 2, 1), (4, 5, 6, 7),
        ]
        u_len = L / uv_tile
        for i0, i1, i2, i3 in faces:
            self.add_quad(
                v[i0], v[i1], v[i2], v[i3],
                (0.0, 0.0), (0.25, 0.0), (0.25, u_len), (0.0, u_len),
                mi,
            )


# --------------------------------------------------------------------------- geometria pagoda
def add_pagoda_roof(mesh, s0, s1, xs, ys, g):
    """Techo catenario concavo en 4 panos triangulares suaves (normales suaves + 4 aristas nitidas)."""
    sc = 0.5 * (s0 + s1)
    tc = 0.5 * (T_SOUTH + T_NORTH)
    ez0 = eave_z_at(s0, xs, ys, g)
    ez1 = eave_z_at(s1, xs, ys, g)
    ezc = 0.5 * (ez0 + ez1)

    # 4 esquinas con ligero vuelo de alero (+2.5 u.)
    s_min = sc + (s0 - sc) * 1.015
    s_max = sc + (s1 - sc) * 1.015
    t_min = tc + (T_SOUTH - tc) * 1.022
    t_max = tc + (T_NORTH - tc) * 1.022

    # 4 lados (en sentido CCW visto desde arriba -> normal +Z hacia arriba)
    # Cada cara se parametriza por:
    #   r in [0..1] (0 = pico central, 1 = borde del alero)
    #   a in [0..1] (a lo largo del borde entre esquina izquierda y derecha)
    sides = [
        ((s_min, t_min), (s_max, t_min)),  # Sur
        ((s_max, t_min), (s_max, t_max)),  # Este
        ((s_max, t_max), (s_min, t_max)),  # Norte
        ((s_min, t_max), (s_min, t_min)),  # Oeste
    ]
    NR = 12   # 12 anillos catenarios desde el pico hasta el alero (curva continua sin escalones)
    NA = 8    # 8 divisiones a lo largo de cada alero
    k_cat = 2.65
    denom = math.cosh(k_cat) - 1.0

    for (sa, ta), (sb, tb) in sides:
        pts_grid = []
        uvs_grid = []
        for ir in range(NR + 1):
            r = ir / float(NR)
            # Curva catenaria hiperbolica pura: suave en el alero, afilada y elegante en el pico
            cat = (math.cosh(k_cat * (1.0 - r)) - 1.0) / denom
            row_p = []
            row_u = []
            for ia in range(NA + 1):
                a = ia / float(NA)
                es = sa + a * (sb - sa)
                et = ta + a * (tb - ta)
                sv = sc + r * (es - sc)
                tv = tc + r * (et - tc)
                # Suave panza de lona tensada entre las dos aristas diagonales (maxima a mitad de pano)
                u_s = (sv - s0) / (s1 - s0)
                ez_lin = ez0 + u_s * (ez1 - ez0)
                sag = -2.4 * math.sin(math.pi * r) * math.sin(math.pi * a)
                z = ez_lin + PEAK_RISE * cat + sag
                x, y = st_to_xy(sv, tv)
                row_p.append((x, y, z))
                # UV limpia por pano: u = a (0..1 a lo largo del borde), v = r (0 pico -> 1 alero)
                row_u.append((a, r))
            pts_grid.append(row_p)
            uvs_grid.append(row_u)
        mesh.add_smooth_grid(pts_grid, uvs_grid, 0, double_sided=True)

    # Pinaculo metalico superior + mastil central interior + 4 tensores diagonales a las esquinas
    px, py = st_to_xy(sc, tc)
    peak_z = ezc + PEAK_RISE
    hub_z = ezc + 18.0
    mesh.add_beam((px, py, peak_z - 6.0), (px, py, peak_z + 10.0), 1.8, 1.8, 4)
    mesh.add_beam((px, py, hub_z), (px, py, peak_z - 1.0), 2.4, 2.4, 4)
    for su, ez in ((s0, ez0), (s1, ez1)):
        for tv in (T_SOUTH, T_NORTH):
            cx, cy = st_to_xy(su, tv)
            mesh.add_beam((cx, cy, ez), (px, py, hub_z + 16.0), 1.3, 1.3, 4)


def add_valance(mesh, s0, s1, t_side, xs, ys, g, drop=VALANCE_DROP, sag_at=0.0):
    """Faldon festoneado colgando bajo el alero (perfil ondulado identico a la foto real)."""
    segs = 8
    ez0 = eave_z_at(s0, xs, ys, g)
    ez1 = eave_z_at(s1, xs, ys, g)
    sign_out = 1.0 if t_side > 0 else -1.0
    rad = math.radians(YAW_DEG)
    nx, ny = -math.sin(rad) * sign_out * 1.6, math.cos(rad) * sign_out * 1.6

    for k in range(segs):
        fa = k / float(segs)
        fb = (k + 1) / float(segs)
        sa = s0 + fa * (s1 - s0)
        sb = s0 + fb * (s1 - s0)
        ea = ez0 + fa * (ez1 - ez0)
        eb = ez0 + fb * (ez1 - ez0)
        sag_a = sag_at * math.sin(math.pi * fa) if sag_at else 0.0
        sag_b = sag_at * math.sin(math.pi * fb) if sag_at else 0.0
        xa, ya = st_to_xy(sa, t_side)
        xb, yb = st_to_xy(sb, t_side)
        p_tl = (xa + nx, ya + ny, ea - sag_a)
        p_tr = (xb + nx, yb + ny, eb - sag_b)
        p_br = (xb + nx, yb + ny, eb - drop - sag_b * 1.3)
        p_bl = (xa + nx, ya + ny, ea - drop - sag_a * 1.3)
        ua = fa * 3.0
        ub = fb * 3.0
        mesh.add_quad(p_bl, p_br, p_tr, p_tl, (ua, 1.0), (ub, 1.0), (ub, 0.0), (ua, 0.0), 3, double_sided=True)


def add_curtain_panel(mesh, s0, s1, t_side, xs, ys, g, mat_idx,
                      u0=0.0, u1=1.0, flat_inside=False, curl_flap=False, flap_side=1.0, phase=0.0):
    """Panel de cortina vertical de PVC con pliegues suaves y opcional solapa pequena en el corte."""
    cols = 10
    rows = 5
    ez0 = eave_z_at(s0, xs, ys, g)
    ez1 = eave_z_at(s1, xs, ys, g)
    sign_out = 1.0 if t_side > 0 else -1.0
    rad = math.radians(YAW_DEG)
    nx, ny = -math.sin(rad) * sign_out, math.cos(rad) * sign_out

    pts_grid = []
    uvs_grid = []
    for r in range(rows + 1):
        fv = r / float(rows)  # 0 arriba (alero), 1 abajo (suelo)
        row_p = []
        row_u = []
        for c in range(cols + 1):
            fu = c / float(cols)
            sv = s0 + fu * (s1 - s0)
            x0, y0 = st_to_xy(sv, t_side)
            gz = float(ground_z(xs, ys, g, x0, y0)) - 2.0
            ez = ez0 + fu * (ez1 - ez0) - 2.0
            z = ez + fv * (gz - ez)
            if flat_inside:
                # Lona tensa y recta (sin meterse hacia adentro detras de power_switch)
                off = 0.6 * (0.5 + 0.5 * math.sin(fu * math.pi * 6.0 + phase)) * math.sin(fv * math.pi)
            else:
                pleat = 1.1 * math.sin(fu * math.pi * 7.0 + phase) * math.sin(fv * math.pi * 0.85)
                billow = 1.2 * math.sin(fv * math.pi) * math.sin(fu * math.pi)
                off = pleat + billow
            row_p.append((x0 + nx * off, y0 + ny * off, z))
            row_u.append((u0 + fu * (u1 - u0), fv))
        pts_grid.append(row_p)
        uvs_grid.append(row_u)

    # Emitir con normales suaves por vertice para pliegues realistas
    mesh.add_smooth_grid(pts_grid, uvs_grid, mat_idx, double_sided=True)

    # Pequena solapa triangular 3D despegada del corte en L/diagonal (coincide con el tajo en u~0.42..0.52)
    if curl_flap:
        sa = s0 + 0.42 * (s1 - s0)
        sb = s0 + 0.54 * (s1 - s0)
        sm = s0 + 0.51 * (s1 - s0)
        xa, ya = st_to_xy(sa, t_side)
        xb, yb = st_to_xy(sb, t_side)
        xm, ym = st_to_xy(sm, t_side)
        gza = float(ground_z(xs, ys, g, xa, ya))
        gzb = float(ground_z(xs, ys, g, xb, yb))
        ez_m = 0.5 * (ez0 + ez1)
        za = gza + 0.66 * (ez_m - gza)
        zb = gzb + 0.34 * (ez_m - gzb)
        tip = (xm + nx * (9.5 * flap_side), ym + ny * (9.5 * flap_side), gza + 30.0)
        mesh.add_tri(
            (xa, ya, za), tip, (xb, yb, zb),
            (0.15, 0.25), (0.35, 0.72), (0.28, 0.58),
            1, double_sided=True,
        )


def build_tent_half(bay_indices, xs, ys, g):
    """Construye una mitad (2 modulos pagoda cuadrados) con lona completa en ambos lados largos."""
    mesh = Mesh()
    s_indices = sorted(set([i for i in bay_indices] + [i + 1 for i in bay_indices]))

    # 1) Postes verticales (enterrados -16 u.) y vigas transversales
    for si in s_indices:
        sv = si * BAY_LEN
        ez = eave_z_at(sv, xs, ys, g)
        xn, yn = st_to_xy(sv, T_NORTH)
        xs_p, ys_p = st_to_xy(sv, T_SOUTH)
        gzn = float(ground_z(xs, ys, g, xn, yn))
        gzs = float(ground_z(xs, ys, g, xs_p, ys_p))
        mesh.add_beam((xn, yn, gzn - POST_BURY), (xn, yn, ez + 1.0), POST_SIZE, POST_SIZE, 4)
        mesh.add_beam((xs_p, ys_p, gzs - POST_BURY), (xs_p, ys_p, ez + 1.0), POST_SIZE, POST_SIZE, 4)
        mesh.add_beam((xs_p, ys_p, ez - 1.5), (xn, yn, ez - 1.5), 2.8, 3.4, 4)

    # 2) Modulos pagoda (techo catenario suave, faldones y cortinas completas Norte + Sur)
    for bi in bay_indices:
        s0 = bi * BAY_LEN
        s1 = (bi + 1) * BAY_LEN
        ez0 = eave_z_at(s0, xs, ys, g)
        ez1 = eave_z_at(s1, xs, ys, g)

        # Vigas longitudinales norte y sur
        for t_side in (T_SOUTH, T_NORTH):
            xa, ya = st_to_xy(s0, t_side)
            xb, yb = st_to_xy(s1, t_side)
            mesh.add_beam((xa, ya, ez0 - 1.5), (xb, yb, ez1 - 1.5), 2.8, 3.4, 4)

        # Techo catenario suave de 4 panos (integro, sin huecos de cielo)
        add_pagoda_roof(mesh, s0, s1, xs, ys, g)

        # Faldon festoneado perimetral
        add_valance(mesh, s0, s1, T_NORTH, xs, ys, g, sag_at=(2.5 if bi == 1 else 0.0))
        add_valance(mesh, s0, s1, T_SOUTH, xs, ys, g, sag_at=(2.5 if bi == 2 else 0.0))

        # Faldon festoneado en extremos abiertos oeste (bi=0) y este (bi=3)
        if bi == 0:
            xs0, ys0 = st_to_xy(s0, T_SOUTH)
            xn0, yn0 = st_to_xy(s0, T_NORTH)
            mesh.add_quad(
                (xs0 - 1.4, ys0, ez0 - VALANCE_DROP), (xn0 - 1.4, yn0, ez0 - VALANCE_DROP),
                (xn0 - 1.4, yn0, ez0), (xs0 - 1.4, ys0, ez0),
                (0.0, 1.0), (3.0, 1.0), (3.0, 0.0), (0.0, 0.0), 3, double_sided=True,
            )
        if bi == BAY_COUNT - 1:
            xs1, ys1 = st_to_xy(s1, T_SOUTH)
            xn1, yn1 = st_to_xy(s1, T_NORTH)
            mesh.add_quad(
                (xs1 + 1.4, ys1, ez1 - VALANCE_DROP), (xn1 + 1.4, yn1, ez1 - VALANCE_DROP),
                (xn1 + 1.4, yn1, ez1), (xs1 + 1.4, ys1, ez1),
                (0.0, 1.0), (3.0, 1.0), (3.0, 0.0), (0.0, 0.0), 3, double_sided=True,
            )

        # ---- Pared NORTE (T = +114.0): completa en los 4 modulos ----
        # Mod. 2 contiene power_switch en S=528.8, T=104.2 -> lona integra y tensa (flat_inside=True)
        if bi == 0:
            add_curtain_panel(mesh, s0 + 2.0, s1 - 2.0, T_NORTH, xs, ys, g, 2, curl_flap=True, flap_side=1.0, phase=0.4)
        elif bi == 1:
            add_curtain_panel(mesh, s0 + 2.0, s1 - 2.0, T_NORTH, xs, ys, g, 1, phase=1.3)
        elif bi == 2:
            add_curtain_panel(mesh, s0 + 2.0, s1 - 2.0, T_NORTH, xs, ys, g, 1, flat_inside=True, phase=0.0)
        elif bi == 3:
            add_curtain_panel(mesh, s0 + 2.0, s1 - 2.0, T_NORTH, xs, ys, g, 2, curl_flap=True, flap_side=1.0, phase=2.0)

        # ---- Pared SUR (T = -94.0): completa en los 4 modulos (entradas abiertas por Oeste y Este) ----
        if bi == 0:
            add_curtain_panel(mesh, s0 + 2.0, s1 - 2.0, T_SOUTH, xs, ys, g, 1, phase=0.8)
        elif bi == 1:
            add_curtain_panel(mesh, s0 + 2.0, s1 - 2.0, T_SOUTH, xs, ys, g, 2, curl_flap=True, flap_side=1.0, phase=1.7)
        elif bi == 2:
            add_curtain_panel(mesh, s0 + 2.0, s1 - 2.0, T_SOUTH, xs, ys, g, 2, curl_flap=True, flap_side=-0.8, phase=0.3)
        elif bi == 3:
            add_curtain_panel(mesh, s0 + 2.0, s1 - 2.0, T_SOUTH, xs, ys, g, 1, phase=2.4)

    return mesh


# --------------------------------------------------------------------------- texturas procedurales
def _tile_noise(rng, h, w, cells_y, cells_x):
    import numpy as np
    grid = rng.random((cells_y, cells_x)).astype(np.float32)
    yy = (np.arange(h, dtype=np.float32) / h) * cells_y
    xx = (np.arange(w, dtype=np.float32) / w) * cells_x
    y0 = np.floor(yy).astype(np.int32) % cells_y
    y1 = (y0 + 1) % cells_y
    x0 = np.floor(xx).astype(np.int32) % cells_x
    x1 = (x0 + 1) % cells_x
    fy = (yy - np.floor(yy))[:, None]
    fx = (xx - np.floor(xx))[None, :]
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    top = grid[y0[:, None], x0[None, :]] * (1.0 - fx) + grid[y0[:, None], x1[None, :]] * fx
    bot = grid[y1[:, None], x0[None, :]] * (1.0 - fx) + grid[y1[:, None], x1[None, :]] * fx
    return top * (1.0 - fy) + bot * fy


def _fbm(rng, h, w, base=4, octaves=4):
    import numpy as np
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    norm_s = 0.0
    for k in range(octaves):
        c = base * (2 ** k)
        acc += amp * _tile_noise(rng, h, w, c, c)
        norm_s += amp
        amp *= 0.5
    return acc / norm_s


def write_tif_rgb(path, arr):
    import numpy as np
    h, w, _ = arr.shape
    raw = np.clip(arr, 0, 255).astype(np.uint8).tobytes()
    header = struct.pack('<2sHI', b'II', 42, 8)
    entries = [
        (256, 4, 1, w), (257, 4, 1, h), (258, 3, 3, 8 + 2 + 12 * 9 + 4),
        (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, 8 + 2 + 12 * 9 + 4 + 6),
        (277, 3, 1, 3), (278, 4, 1, h), (279, 4, 1, len(raw)),
    ]
    ifd = struct.pack('<H', len(entries))
    for tag, typ, cnt, val in entries:
        ifd += struct.pack('<HHII', tag, typ, cnt, val)
    ifd += struct.pack('<I', 0)
    bps = struct.pack('<3H', 8, 8, 8)
    with open(path, 'wb') as fh:
        fh.write(header + ifd + bps + raw)


def write_tif_rgba(path, arr):
    import numpy as np
    h, w, _ = arr.shape
    raw = np.clip(arr, 0, 255).astype(np.uint8).tobytes()
    header = struct.pack('<2sHI', b'II', 42, 8)
    off_bps = 8 + 2 + 12 * 10 + 4
    off_px = off_bps + 8
    entries = [
        (256, 4, 1, w), (257, 4, 1, h), (258, 3, 4, off_bps),
        (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, off_px),
        (277, 3, 1, 4), (278, 4, 1, h), (279, 4, 1, len(raw)),
        (338, 3, 1, 2),
    ]
    ifd = struct.pack('<H', len(entries))
    for tag, typ, cnt, val in entries:
        ifd += struct.pack('<HHII', tag, typ, cnt, val)
    ifd += struct.pack('<I', 0)
    bps = struct.pack('<4H', 8, 8, 8, 8)
    with open(path, 'wb') as fh:
        fh.write(header + ifd + bps + raw)


def _make_base_tarp(rng, H, W, with_pleats=True):
    """Lona PVC blanca envejecida con pliegues suaves, costuras, suciedad/barro y chorreones."""
    import numpy as np
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u = x / W
    v = y / H  # 0 arriba, 1 abajo

    fbm = _fbm(rng, H, W, base=6, octaves=4)
    streaks = _tile_noise(rng, H, W, 4, 48)
    fine = _tile_noise(rng, H, W, 64, 64)

    r = 192.0 + (fbm - 0.5) * 28.0 + (fine - 0.5) * 9.0
    g = 191.0 + (fbm - 0.5) * 28.0 + (fine - 0.5) * 9.0
    b = 188.0 + (fbm - 0.5) * 25.0 + (fine - 0.5) * 9.0

    weave = 0.5 * np.sin(x * 0.9) + 0.5 * np.sin(y * 0.9)
    r += weave * 2.0
    g += weave * 2.0
    b += weave * 2.0

    if with_pleats:
        pleat = np.sin(u * math.pi * 12.0 + fbm * 1.1) * 0.5 + 0.5
        shade = 0.87 + 0.18 * pleat
        r *= shade
        g *= shade
        b *= shade
        seam = np.exp(-((v - 0.035) / 0.010) ** 2) * 0.14 + np.exp(-((v - 0.52) / 0.007) ** 2) * 0.08
        r *= (1.0 - seam)
        g *= (1.0 - seam)
        b *= (1.0 - seam)
        grom = ((np.abs((u * 14.0) % 1.0 - 0.5) < 0.05) & (np.abs(v - 0.022) < 0.009)).astype(np.float32)
        r *= (1.0 - grom * 0.50)
        g *= (1.0 - grom * 0.50)
        b *= (1.0 - grom * 0.48)

    rust_m = np.clip((streaks - 0.66) * 3.0, 0.0, 1.0) * np.exp(-v * 2.8) * (0.4 + 0.6 * fbm)
    r = r * (1.0 - rust_m * 0.48) + 108.0 * (rust_m * 0.48)
    g = g * (1.0 - rust_m * 0.48) + 74.0 * (rust_m * 0.48)
    b = b * (1.0 - rust_m * 0.48) + 46.0 * (rust_m * 0.48)

    mud = np.clip((v - 0.72) / 0.28, 0.0, 1.0) ** 1.45 * (0.45 + 0.75 * fbm)
    mud = np.clip(mud, 0.0, 0.85)
    r = r * (1.0 - mud * 0.62) + 66.0 * (mud * 0.62)
    g = g * (1.0 - mud * 0.62) + 56.0 * (mud * 0.62)
    b = b * (1.0 - mud * 0.62) + 44.0 * (mud * 0.62)

    moss = np.clip((fbm - 0.72) * 3.5, 0.0, 1.0) * np.clip((v - 0.45) * 1.4, 0.0, 1.0) * 0.35
    r = r * (1.0 - moss) + 48.0 * moss
    g = g * (1.0 - moss) + 56.0 * moss
    b = b * (1.0 - moss) + 42.0 * moss

    return np.stack([r, g, b], axis=-1)


def generate_textures(dry=False):
    import numpy as np
    rng = np.random.RandomState(202644)
    out_rgb = {}
    out_rgba = {}

    # 1) Techo pagoda (1024x1024 RGB, UV por pano: u = a lo largo del alero, v = 0 pico -> 1 alero)
    S = 1024
    roof = _make_base_tarp(rng, S, S, with_pleats=False)
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    u = x / S
    v = y / S  # 0 pico, 1 alero
    # Costuras termoselladas suaves bajando desde el pico + ligera suciedad progresiva hacia el alero
    seams = (np.exp(-((u - 0.33) / 0.004) ** 2) + np.exp(-((u - 0.67) / 0.004) ** 2)) * 0.08
    eave_grime = (v ** 3.2) * 0.22
    roof *= (1.0 - seams - eave_grime)[..., None]
    out_rgb['mc_img_tent_roof_c'] = roof

    # 2) Cortina plisada limpia (1024x1024 RGBA)
    wall = _make_base_tarp(rng, S, S, with_pleats=True)
    alpha_clean = np.full((S, S), 255.0, dtype=np.float32)
    out_rgba['mc_img_tent_wall_c'] = np.concatenate([wall, alpha_clean[..., None]], axis=-1)

    # 3) Cortina con cortes realistas de lona (1024x1024 RGBA): rajas finas (~3% transparente, sin agujeros ovalados)
    torn = _make_base_tarp(rng, S, S, with_pleats=True)
    alpha_torn = np.full((S, S), 255.0, dtype=np.float32)
    n_rip = _fbm(rng, S, S, base=16, octaves=4)

    # Raja diagonal fina tipo cuchillada/desgarro en L en el centro (u~0.44..0.52, v~0.30..0.68)
    u_curve1 = 0.45 + 0.07 * (v - 0.32) / 0.36 + 0.014 * (n_rip - 0.5)
    d1 = np.abs(u - u_curve1)
    m1 = (v > 0.31) & (v < 0.68)
    w1 = 0.004 + 0.015 * (np.maximum(0.0, np.sin((v - 0.31) / 0.37 * math.pi)) ** 1.3)
    rip1 = m1 & (d1 < w1)

    # Desgarro secundario corto en angulo (corte en L cruzando hacia la derecha)
    v_curve1b = 0.65 - 0.06 * (u - 0.50) / 0.14 + 0.010 * (n_rip - 0.5)
    d1b = np.abs(v - v_curve1b)
    m1b = (u > 0.49) & (u < 0.63)
    w1b = 0.003 + 0.008 * np.sin((u - 0.49) / 0.14 * math.pi)
    rip1b = m1b & (d1b < w1b)

    # 3 zarpazos finos y afilados en el tercio izquierdo (u~0.20..0.28, v~0.42..0.66)
    rip2 = np.zeros((S, S), dtype=bool)
    for k, u_off in enumerate((-0.024, 0.0, 0.024)):
        uc = 0.23 + u_off + 0.045 * (v - 0.44) / 0.22 + 0.005 * (n_rip - 0.5)
        mc = (v > (0.43 + k * 0.015)) & (v < (0.64 - k * 0.010))
        wc = 0.0022 + 0.0035 * np.sin((v - 0.43) / 0.21 * math.pi)
        rip2 |= mc & (np.abs(u - uc) < wc)

    # Pequena raja vertical en el bajo derecho (u~0.77, v~0.76..0.99)
    uc3 = 0.77 + 0.012 * (n_rip - 0.5)
    m3 = v > 0.76
    w3 = 0.003 + 0.012 * (np.maximum(0.0, (v - 0.76) / 0.24) ** 1.4)
    rip3 = m3 & (np.abs(u - uc3) < w3)

    hole = rip1 | rip1b | rip2 | rip3
    alpha_torn[hole] = 0.0

    # Deshilachado oscuro y leve mancha seca pegada estrictamente al filo del corte
    near_cut = (
        (m1 & (d1 >= w1) & (d1 < w1 + 0.014)) |
        (m1b & (d1b >= w1b) & (d1b < w1b + 0.010)) |
        (m3 & (np.abs(u - uc3) >= w3) & (np.abs(u - uc3) < w3 + 0.012))
    )
    fray = near_cut.astype(np.float32) * (0.45 + 0.55 * n_rip)
    torn[:, :, 0] = torn[:, :, 0] * (1.0 - fray * 0.52) + 64.0 * (fray * 0.52)
    torn[:, :, 1] = torn[:, :, 1] * (1.0 - fray * 0.52) + 42.0 * (fray * 0.52)
    torn[:, :, 2] = torn[:, :, 2] * (1.0 - fray * 0.52) + 34.0 * (fray * 0.52)

    near_claw = (v > 0.41) & (v < 0.67) & (np.abs(u - (0.23 + 0.045 * (v - 0.44) / 0.22)) < 0.052)
    smudge = near_claw.astype(np.float32) * np.clip((n_rip - 0.48) * 2.2, 0.0, 0.65)
    torn[:, :, 0] = torn[:, :, 0] * (1.0 - smudge * 0.58) + 84.0 * (smudge * 0.58)
    torn[:, :, 1] = torn[:, :, 1] * (1.0 - smudge * 0.58) + 22.0 * (smudge * 0.58)
    torn[:, :, 2] = torn[:, :, 2] * (1.0 - smudge * 0.58) + 20.0 * (smudge * 0.58)

    out_rgba['mc_img_tent_wall_torn_c'] = np.concatenate([torn, alpha_torn[..., None]], axis=-1)

    # 4) Faldon festoneado (1024x256 RGBA): ondas suaves como la foto real
    VH, VW = 256, 1024
    val = _make_base_tarp(rng, VH, VW, with_pleats=False)
    vy, vx = np.mgrid[0:VH, 0:VW].astype(np.float32)
    vu, vv = vx / VW, vy / VH
    wave = 0.72 + 0.22 * np.abs(np.sin(vu * math.pi * 6.0))
    notch = ((np.abs(vu - 0.34) < 0.014) & (vv > 0.64))
    val_alpha = np.where((vv <= wave) & (~notch), 255.0, 0.0).astype(np.float32)
    hem_trim = (vv > wave - 0.06) & (vv <= wave)
    val[hem_trim] *= 0.80
    out_rgba['mc_img_tent_valance_c'] = np.concatenate([val, val_alpha[..., None]], axis=-1)

    # 5) Estructura de aluminio/acero galvanizado viejo con oxido (512x512 RGB)
    FS = 512
    fn = _fbm(rng, FS, FS, base=8, octaves=4)
    brush = _tile_noise(rng, FS, FS, 6, 48)
    fr = 128.0 + (fn - 0.5) * 32.0 + (brush - 0.5) * 14.0
    fg = 131.0 + (fn - 0.5) * 30.0 + (brush - 0.5) * 14.0
    fb = 134.0 + (fn - 0.5) * 28.0 + (brush - 0.5) * 14.0
    rust_band = np.clip((fn - 0.58) * 3.0, 0.0, 1.0) * 0.65
    fr = fr * (1.0 - rust_band) + 106.0 * rust_band
    fg = fg * (1.0 - rust_band) + 58.0 * rust_band
    fb = fb * (1.0 - rust_band) + 34.0 * rust_band
    out_rgb['mc_img_tent_frame_c'] = np.stack([fr, fg, fb], axis=-1)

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
\t\t"cullFace" "{cull}"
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
\t\t"surfaceType" "plastic"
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
    raw = open(GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    blocks = [(m.group(2), m.group(1)) for m in re.finditer(r'(\t"([^"]+)"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\})', text, re.S)]
    mats_str = '\\r\\n'.join(MATS) + '\\r\\n'
    new = {
        'mc_img_tent_roof_c': IMG_BLOCK.format(name='mc_img_tent_roof_c', comp='compressed no alpha'),
        'mc_img_tent_frame_c': IMG_BLOCK.format(name='mc_img_tent_frame_c', comp='compressed no alpha'),
        'mc_img_tent_wall_c': IMG_BLOCK.format(name='mc_img_tent_wall_c', comp='compressed high color'),
        'mc_img_tent_wall_torn_c': IMG_BLOCK.format(name='mc_img_tent_wall_torn_c', comp='compressed high color'),
        'mc_img_tent_valance_c': IMG_BLOCK.format(name='mc_img_tent_valance_c', comp='compressed high color'),
        MAT_ROOF: MAT_LIT_BLOCK.format(name=MAT_ROOF, img='mc_img_tent_roof_c', cull='None', surf='plastic'),
        MAT_FRAME: MAT_LIT_BLOCK.format(name=MAT_FRAME, img='mc_img_tent_frame_c', cull='Back', surf='metal'),
        MAT_WALL: MAT_ALPHA_BLOCK.format(name=MAT_WALL, img='mc_img_tent_wall_c'),
        MAT_WALL_TORN: MAT_ALPHA_BLOCK.format(name=MAT_WALL_TORN, img='mc_img_tent_wall_torn_c'),
        MAT_VALANCE: MAT_ALPHA_BLOCK.format(name=MAT_VALANCE, img='mc_img_tent_valance_c'),
        'mc_bldg_box_west': XM_BLOCK.format(name='mc_bldg_box_west', folder=FOLDER, mats=mats_str),
        'mc_bldg_box_east': XM_BLOCK.format(name='mc_bldg_box_east', folder=FOLDER, mats=mats_str),
    }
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


def main():
    ap = argparse.ArgumentParser(description='Genera carpas pagoda del Paddock con dano apocalipsis zombi.')
    ap.add_argument('--only-textures', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-bo3', action='store_true')
    args = ap.parse_args()

    tex_names = generate_textures(dry=args.dry_run)
    print(f'[TEXTURAS] {len(tex_names)} generadas en {TEX_DIR}: {", ".join(tex_names)}')
    if args.only_textures:
        return

    raw = open(MAP_REPO, encoding='utf-8', newline='').read()
    xs, ys, g = terrain_grid(raw.replace('\r\n', '\n'))

    roots = [REPO] if args.no_bo3 else [REPO, BO3]
    for name, bays in (('mc_bldg_box_west', (0, 1)), ('mc_bldg_box_east', (2, 3))):
        mesh = build_tent_half(bays, xs, ys, g)
        zvals = [v[2] for v in mesh.verts]
        print(f'[MODELO]   {name}: {len(mesh.verts)} verts, {len(mesh.tris)} tris, Z=[{min(zvals):.1f}, {max(zvals):.1f}]')
        if not args.dry_run:
            for root in roots:
                dst = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER, name + '.XMODEL_BIN')
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                write_xmodel_bin(dst, mesh.verts, mesh.tris, MATS, name)

    if not args.dry_run:
        total = update_gdt()
        print(f'[GDT]      Actualizado {GDT} ({total} assets)')
    else:
        print('--dry-run: no se escriben archivos')


if __name__ == '__main__':
    main()
