"""
gen_north_road.py  (Entorno - carretera perimetral norte-oeste + bloqueos de extremos)
======================================================================================
Genera la carretera de acceso perimetral (Zona 5 / carretera_heli_zone) fiel a la foto
aerea y satelite de Karting Montecalo, cerrando los dos extremos opuestos del mapa:

  1. Texturas procedurales TIF 512x512 en <BO3_ROOT>/texture_assets/zm_montecalo/:
       - `mc_img_log_bark_c.tif` -> corteza humeda de pino/eucalipto gallego
       - `mc_img_log_end_c.tif`  -> seccion de tronco cortado con anillos de crecimiento
  2. 3 XModels en model_export/zm_montecalo/05_entorno/ (y copia en BO3_ROOT):
       - `mc_env_north_road.XMODEL_BIN`      -> calzada de asfalto deteriorado humedo
         (`t7_asphalt_damaged_dark_wet`) conformada sobre `01_Suelo_Jugable` (+0.90 u.)
       - `mc_env_north_shoulder.XMODEL_BIN`  -> arcenes de tierra/hierba humeda
         (`t7_dirt_grassy_forest_ground`, +0.72 u.) recortados exactamente a la valla
       - `mc_env_log_pile_west.XMODEL_BIN`   -> pila altisima de ~74 troncos de madera
         (~255 u. / 6.5 m de altura) cerrando por completo el extremo Oeste/SO (abajo)
  3. Entidades nativas BO3 en el .map (capa `000_Global/04_Entorno_Nativo`, bloque
     `BEGIN/END_AUTO_MONTECALO_NORTH_ROAD_ENTS`):
       - Pila altisima de 18 coches apilados en 4 niveles (~245 u. / 6.2 m de altura)
         en el extremo NE junto al Bar (`veh_t7_city_car_static_dead`,
         `veh_t7_civ_car_compact`, `veh_t7_civ_gt`)
       - 4 coches abandonados aparcados junto a la valla a lo largo de la carretera
       - Bosque denso de arboles y arbustos nativos (`p7_foliage_tree_*`) sobre el
         talud exterior norte-oeste y flanqueando ambos bloqueos
  4. Brushes `clip` en worldspawn (`000_Global/01_Colisiones_Clip`, bloque
     `BEGIN/END_AUTO_MONTECALO_NORTH_ROAD_CLIPS`):
       - Cadena continua de clips siguiendo el borde exterior de la carretera (talud)
       - Muros clip solidos embebidos en la pila de coches (NE) y pila de troncos (Oeste)
       - Clips ajustados en los 4 coches aparcados
  5. Fusiona assets en `source_data/zm_montecalo_assets.gdt` y genera vista previa
     en `tools/entorno/north_road_preview.png`.

Uso:
  uv run --offline --with numpy python tools/entorno/gen_north_road.py [--only-textures] [--dry-run] [--no-bo3]
"""
import argparse
import math
import os
import random
import re
import shutil
import struct
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
sys.path.insert(0, HERE)

import north_road_geom as NRG                                   # noqa: E402
from xbin_mesh import parse                                     # noqa: E402
from xbin_write import write_xmodel_bin                         # noqa: E402
from place_kerbs import terrain_grid, ground_z, write_png       # noqa: E402

FOLDER = '05_entorno'
MAP_BO3 = os.path.join(BO3, 'map_source', 'zm', 'zm_montecalo.map')
MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
GDT_REPO = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
TEX_DIR = os.path.join(BO3, 'texture_assets', 'zm_montecalo')
OUT_REPO = os.path.join(REPO, 'model_export', 'zm_montecalo', FOLDER)
OUT_BO3 = os.path.join(BO3, 'model_export', 'zm_montecalo', FOLDER)
PREVIEW_PNG = os.path.join(HERE, 'north_road_preview.png')

FENCE_A_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', FOLDER, 'mc_env_fence_wood_a.XMODEL_BIN')
FENCE_B_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', FOLDER, 'mc_env_fence_wood_b.XMODEL_BIN')

# Materiales
MAT_ROAD = 't7_asphalt_damaged_dark_wet'
MAT_SHOULDER = 't7_dirt_grassy_forest_ground'
MAT_LOG_BARK = 'mc_mat_log_bark'
MAT_LOG_END = 'mc_mat_log_end'

# XModels generados
XM_ROAD = 'mc_env_north_road'
XM_SHOULDER = 'mc_env_north_shoulder'
XM_LOG_PILE = 'mc_env_log_pile_west'

# Modelos nativos BO3 verificados en model_export/
CAR_DEAD = 'veh_t7_city_car_static_dead'     # 130 x 72 x 61 u.
CAR_COMPACT = 'veh_t7_civ_car_compact'       # 134 x 69 x 62 u.
CAR_GT = 'veh_t7_civ_gt'                     # 204 x 90 x 56 u.
CAR_WRECK = 'mc_veh_wreck_sedan'             # sedan quemado (gen_car_wrecks.py), mismo sitio que ocupaba el GT

TREE_TALL = 'p7_foliage_tree_albizia_tall_full'
TREE_MED = 'p7_foliage_tree_olive_small'
TREE_BUSH = 'p7_foliage_tree_acacia_bush'

LAYER_ENV = '000_Global/04_Entorno_Nativo'
LAYER_CLIP = '000_Global/01_Colisiones_Clip'
B_CLIPS = '// === BEGIN_AUTO_MONTECALO_NORTH_ROAD_CLIPS ==='
E_CLIPS = '// === END_AUTO_MONTECALO_NORTH_ROAD_CLIPS ==='
B_ENTS = '// === BEGIN_AUTO_MONTECALO_NORTH_ROAD_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_NORTH_ROAD_ENTS ==='

Z_LIFT_ROAD = 0.90
Z_LIFT_SHOULDER = 0.72
UV_ROAD_TILE = 192.0
UV_SHOULDER_TILE = 160.0


# --------------------------------------------------------------------------- utilidades TIF 8-bit RGB
def write_tif_rgb(path, arr_u8):
    """Escribe un TIFF RGB 8-bit sin comprimir (compatible con BO3 APE / image.gdf)."""
    h, w, c = arr_u8.shape
    assert c == 3
    raw = arr_u8.tobytes()
    header_size = 8
    num_entries = 12
    ifd_offset = header_size
    ifd_size = 2 + num_entries * 12 + 4
    bps_offset = ifd_offset + ifd_size
    xres_offset = bps_offset + 6
    yres_offset = xres_offset + 8
    data_offset = yres_offset + 8

    def entry(tag, typ, cnt, val):
        return struct.pack('<HHII', tag, typ, cnt, val)

    entries = [
        entry(256, 4, 1, w),
        entry(257, 4, 1, h),
        entry(258, 3, 3, bps_offset),
        entry(259, 3, 1, 1),               # no compression
        entry(262, 3, 1, 2),               # RGB
        entry(273, 4, 1, data_offset),
        entry(277, 3, 1, 3),
        entry(278, 4, 1, h),
        entry(279, 4, 1, len(raw)),
        entry(282, 5, 1, xres_offset),
        entry(283, 5, 1, yres_offset),
        entry(296, 3, 1, 2),
    ]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<2sHI', b'II', 42, ifd_offset))
        fh.write(struct.pack('<H', num_entries))
        for e in entries:
            fh.write(e)
        fh.write(struct.pack('<I', 0))
        fh.write(struct.pack('<HHH', 8, 8, 8))
        fh.write(struct.pack('<II', 72, 1))
        fh.write(struct.pack('<II', 72, 1))
        fh.write(raw)


def _value_noise_2d(rng, h, w, gh, gw):
    """Ruido periodico bilineal (tileable) para texturas procedurales."""
    g = rng.random((gh, gw))
    ys = np.linspace(0, gh, h, endpoint=False)
    xs = np.linspace(0, gw, w, endpoint=False)
    y0 = np.floor(ys).astype(np.int32) % gh
    x0 = np.floor(xs).astype(np.int32) % gw
    y1 = (y0 + 1) % gh
    x1 = (x0 + 1) % gw
    fy = (ys - np.floor(ys))[:, None]
    fx = (xs - np.floor(xs))[None, :]
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    v00 = g[y0[:, None], x0[None, :]]
    v01 = g[y0[:, None], x1[None, :]]
    v10 = g[y1[:, None], x0[None, :]]
    v11 = g[y1[:, None], x1[None, :]]
    return (v00 * (1 - fx) + v01 * fx) * (1 - fy) + (v10 * (1 - fx) + v11 * fx) * fy


def generate_textures(tex_dir):
    """Genera mc_img_log_bark_c.tif y mc_img_log_end_c.tif (512x512)."""
    rng = np.random.default_rng(20261215)
    S = 512

    # 1. Corteza de pino/eucalipto humedo (grietas verticales pronunciadas + musgo sutil)
    n_ridge = _value_noise_2d(rng, S, S, 8, 48)
    n_fine = _value_noise_2d(rng, S, S, 24, 128)
    n_macro = _value_noise_2d(rng, S, S, 6, 12)
    n_moss = _value_noise_2d(rng, S, S, 10, 16)
    fissure = np.power(np.clip(0.55 * n_ridge + 0.35 * n_fine + 0.10 * n_macro, 0.0, 1.0), 1.35)
    # Paleta marron-grisacea humeda oscura (realista de noche en Galicia)
    r = 44.0 + 68.0 * fissure + 12.0 * (n_macro - 0.5)
    g = 34.0 + 52.0 * fissure + 10.0 * (n_macro - 0.5)
    b = 26.0 + 36.0 * fissure + 6.0 * (n_macro - 0.5)
    # Sutil tono verdoso de musgo humedo en grietas
    moss_mask = np.clip((n_moss - 0.62) * 2.4, 0.0, 1.0) * (1.0 - fissure * 0.6)
    r = r * (1.0 - 0.35 * moss_mask) + 32.0 * moss_mask
    g = g * (1.0 - 0.20 * moss_mask) + 48.0 * moss_mask
    b = b * (1.0 - 0.40 * moss_mask) + 22.0 * moss_mask
    bark = np.stack([np.clip(r, 12, 160), np.clip(g, 10, 140), np.clip(b, 8, 110)], axis=-1).astype(np.uint8)
    bark_path = os.path.join(tex_dir, 'mc_img_log_bark_c.tif')
    write_tif_rgb(bark_path, bark)

    # 2. Seccion cortada del tronco (anillos de crecimiento + grietas radiales + borde corteza)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float64)
    nx = (xx / (S - 1)) * 2.0 - 1.0
    ny = (yy / (S - 1)) * 2.0 - 1.0
    ang = np.arctan2(ny, nx)
    rad = np.sqrt(nx * nx + ny * ny)
    # Perturbacion organica de los anillos
    wobble = 0.035 * np.sin(3 * ang + 0.4) + 0.022 * np.cos(5 * ang - 1.1) + 0.014 * np.sin(7 * ang + 2.0)
    r_eff = rad + wobble
    rings = 0.5 + 0.5 * np.sin(r_eff * 68.0 + 2.0 * _value_noise_2d(rng, S, S, 16, 16))
    fine_g = _value_noise_2d(rng, S, S, 64, 64)
    # Duramen (centro mas oscuro) -> albura (exterior mas claro)
    wood_tone = 0.72 + 0.28 * np.clip(r_eff / 0.85, 0.0, 1.0)
    ring_mod = 0.78 + 0.22 * rings
    er = (148.0 * wood_tone * ring_mod + 16.0 * (fine_g - 0.5))
    eg = (112.0 * wood_tone * ring_mod + 14.0 * (fine_g - 0.5))
    eb = (74.0 * wood_tone * ring_mod + 10.0 * (fine_g - 0.5))
    # Grietas radiales secas
    for ca in (0.35, 1.95, -1.25, -2.55):
        da = np.abs(np.arctan2(np.sin(ang - ca), np.cos(ang - ca)))
        crack = np.exp(-((da * np.maximum(rad, 0.05)) / 0.012) ** 2) * np.clip(1.0 - rad / 0.82, 0.0, 1.0)
        er *= (1.0 - 0.65 * crack)
        eg *= (1.0 - 0.65 * crack)
        eb *= (1.0 - 0.65 * crack)
    # Anillo exterior de corteza oscura (rad > 0.86)
    rim = np.clip((r_eff - 0.84) / 0.06, 0.0, 1.0)
    er = er * (1.0 - rim) + 46.0 * rim
    eg = eg * (1.0 - rim) + 34.0 * rim
    eb = eb * (1.0 - rim) + 24.0 * rim
    endcap = np.stack([np.clip(er, 15, 210), np.clip(eg, 12, 175), np.clip(eb, 10, 130)], axis=-1).astype(np.uint8)
    end_path = os.path.join(tex_dir, 'mc_img_log_end_c.tif')
    write_tif_rgb(end_path, endcap)
    print(f'[TEX] Generadas: {bark_path} y {end_path}')


# --------------------------------------------------------------------------- geometria 3D y malla
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    L = math.sqrt(dot(a, a))
    return (a[0] / L, a[1] / L, a[2] / L) if L > 1e-9 else (0.0, 0.0, 1.0)


def build_fence_inner_limit(pts, out_n):
    """Calcula para cada muestra del eje de la carretera la distancia maxima interior (negativa)
    antes de tocar la valla de madera (`mc_env_fence_wood_a` y `mc_env_fence_wood_b`).
    Garantiza que el arcen nunca invada el interior de la pista.
    """
    fv_list = []
    for fp in (FENCE_A_BIN, FENCE_B_BIN):
        if os.path.exists(fp):
            v, _ = parse(fp)
            fv_list.append(np.asarray(v, dtype=np.float64)[:, :2])
    if not fv_list:
        return np.full(len(pts), -(NRG.ROAD_HALF_W + NRG.SHOULDER_IN_W), dtype=np.float64)

    fpts = np.vstack(fv_list)
    # Submuestreo de vertices de valla para velocidad (~cada 4)
    fpts = fpts[::4]
    in_lim = np.full(len(pts), -(NRG.ROAD_HALF_W + NRG.SHOULDER_IN_W), dtype=np.float64)
    for i in range(len(pts)):
        c = pts[i]
        n = out_n[i]
        t = np.array([-n[1], n[0]])
        rel = fpts - c
        along = np.abs(rel @ t)
        near = rel[along < 65.0]
        if len(near):
            sd = near @ n
            # Solo puntos del lado interior (sd < 0)
            inside = sd[sd < -40.0]
            if len(inside):
                # La valla mas cercana al eje en el lado interior (max de valores negativos)
                fence_d = float(np.max(inside))
                # Dejar +6 u. de margen para que el arcen muera justo en la base de los postes
                in_lim[i] = max(fence_d + 4.0, -(NRG.ROAD_HALF_W + 150.0))
    # Suavizado ligero para evitar saltos por huecos de puertas (ej. Puerta 6)
    kernel = np.array([0.15, 0.2, 0.3, 0.2, 0.15])
    padded = np.pad(in_lim, 2, mode='edge')
    return np.convolve(padded, kernel, mode='valid')


def build_ribbon_xmodel(pts, out_n, s_cum, d_min_arr, d_max_arr, n_cross, z_lift, xs, ys, zs, mat_name, uv_tile):
    """Genera una cinta 3D (verts, tris, [mat_name]) conformada sobre 01_Suelo_Jugable."""
    n_along = len(pts)
    verts = []
    uvs = []
    normals = []

    for i in range(n_along):
        c = pts[i]
        n = out_n[i]
        d0 = float(d_min_arr[i])
        d1 = float(d_max_arr[i])
        s = float(s_cum[i])
        for j in range(n_cross):
            frac = j / float(n_cross - 1)
            d = d0 + (d1 - d0) * frac
            wx = float(np.clip(c[0] + n[0] * d, xs[0], xs[-1]))
            wy = float(np.clip(c[1] + n[1] * d, ys[0], ys[-1]))
            wz = float(ground_z(xs, ys, zs, wx, wy)) + z_lift
            # Normal local aproximada por diferencias finitas sobre el terreno
            eps = 8.0
            zx1 = float(ground_z(xs, ys, zs, min(xs[-1], wx + eps), wy))
            zx0 = float(ground_z(xs, ys, zs, max(xs[0], wx - eps), wy))
            zy1 = float(ground_z(xs, ys, zs, wx, min(ys[-1], wy + eps)))
            zy0 = float(ground_z(xs, ys, zs, wx, max(ys[0], wy - eps)))
            nx = -(zx1 - zx0) / (2.0 * eps)
            ny = -(zy1 - zy0) / (2.0 * eps)
            nn = norm((nx, ny, 1.0))
            verts.append((wx, wy, wz))
            normals.append(nn)
            uvs.append((s / uv_tile, d / uv_tile))

    tris = []
    for i in range(n_along - 1):
        for j in range(n_cross - 1):
            v00 = i * n_cross + j
            v01 = i * n_cross + (j + 1)
            v10 = (i + 1) * n_cross + j
            v11 = (i + 1) * n_cross + (j + 1)
            # Asegurar orientacion hacia +Z (orden horario visto desde arriba en pv_blender_cod/xbin_write)
            p00, p01, p10 = verts[v00], verts[v01], verts[v10]
            e1 = sub(p01, p00)
            e2 = sub(p10, p00)
            cz = cross(e1, e2)[2]
            if cz > 0:
                # (v00, v10, v01) tiene winding horario mirando desde +Z
                t1 = (v00, v10, v01)
                t2 = (v01, v10, v11)
            else:
                t1 = (v00, v01, v10)
                t2 = (v01, v11, v10)
            for a, b, c_ in (t1, t2):
                tris.append((0, [(a, normals[a], uvs[a]), (b, normals[b], uvs[b]), (c_, normals[c_], uvs[c_])]))

    return verts, tris, [mat_name]


def _add_log_to_mesh(verts, tris, p0, p1, r0, r1, sides, bark_mi, end_mi, rng):
    """Anade un tronco cilindrico organico con ligera curvatura y tapas de anillos."""
    d_vec = sub(p1, p0)
    length = math.sqrt(dot(d_vec, d_vec))
    if length < 1.0:
        return
    ax = mul(d_vec, 1.0 / length)
    ref = (0.0, 0.0, 1.0) if abs(ax[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = norm(cross(ax, ref))
    v = norm(cross(ax, u))

    # 3 segmentos axiales para ligera curvatura natural del tronco
    n_seg = 3
    bow_u = rng.uniform(-3.5, 3.5)
    bow_v = rng.uniform(-2.5, 2.5)
    rings = []
    ring_normals = []
    ang_phase = rng.uniform(0.0, 2.0 * math.pi)
    # Pequena irregularidad de radio por angulo (tronco natural, no tubo industrial)
    rad_jitter = [1.0 + rng.uniform(-0.07, 0.07) for _ in range(sides)]

    for si in range(n_seg + 1):
        t = si / float(n_seg)
        bow = math.sin(math.pi * t)
        center = add(add(p0, mul(d_vec, t)), add(mul(u, bow_u * bow), mul(v, bow_v * bow)))
        rad = r0 * (1.0 - t) + r1 * t
        ring_idx = []
        ring_n = []
        for k in range(sides):
            ang = ang_phase + 2.0 * math.pi * k / sides
            ca, sa = math.cos(ang), math.sin(ang)
            n_dir = add(mul(u, ca), mul(v, sa))
            pt = add(center, mul(n_dir, rad * rad_jitter[k]))
            ring_idx.append(len(verts))
            verts.append(pt)
            ring_n.append(norm(n_dir))
        rings.append(ring_idx)
        ring_normals.append(ring_n)

    # Superficie lateral de corteza
    u_circ = 2.0 * math.pi * 0.5 * (r0 + r1)
    for si in range(n_seg):
        v0_uv = (si / float(n_seg)) * (length / 96.0)
        v1_uv = ((si + 1) / float(n_seg)) * (length / 96.0)
        for k in range(sides):
            k2 = (k + 1) % sides
            a = rings[si][k]
            b = rings[si][k2]
            c_ = rings[si + 1][k2]
            d_ = rings[si + 1][k]
            u0 = (k / float(sides)) * (u_circ / 48.0)
            u1 = ((k + 1) / float(sides)) * (u_circ / 48.0)
            na, nb = ring_normals[si][k], ring_normals[si][k2]
            nc, nd = ring_normals[si + 1][k2], ring_normals[si + 1][k]
            # Comprobar orientacion hacia fuera
            e1 = sub(verts[b], verts[a])
            e2 = sub(verts[c_], verts[a])
            if dot(cross(e1, e2), na) > 0:
                # Winding horario desde fuera -> (a, c_, b) y (a, d_, c_)
                tris.append((bark_mi, [(a, na, (u0, v0_uv)), (c_, nc, (u1, v1_uv)), (b, nb, (u1, v0_uv))]))
                tris.append((bark_mi, [(a, na, (u0, v0_uv)), (d_, nd, (u0, v1_uv)), (c_, nc, (u1, v1_uv))]))
            else:
                tris.append((bark_mi, [(a, na, (u0, v0_uv)), (b, nb, (u1, v0_uv)), (c_, nc, (u1, v1_uv))]))
                tris.append((bark_mi, [(a, na, (u0, v0_uv)), (c_, nc, (u1, v1_uv)), (d_, nd, (u0, v1_uv))]))

    # Tapas circulares (anillos de madera)
    for end_i, (ring_idx, cap_n, center_pt) in enumerate((
        (rings[0], mul(ax, -1.0), p0),
        (rings[-1], ax, p1),
    )):
        c_idx = len(verts)
        verts.append(center_pt)
        for k in range(sides):
            k2 = (k + 1) % sides
            ia = ring_idx[k]
            ib = ring_idx[k2]
            a1 = 2.0 * math.pi * k / sides
            a2 = 2.0 * math.pi * k2 / sides
            uv_c = (0.5, 0.5)
            uv_a = (0.5 + 0.48 * math.cos(a1), 0.5 + 0.48 * math.sin(a1))
            uv_b = (0.5 + 0.48 * math.cos(a2), 0.5 + 0.48 * math.sin(a2))
            e1 = sub(verts[ia], center_pt)
            e2 = sub(verts[ib], center_pt)
            if dot(cross(e1, e2), cap_n) > 0:
                tris.append((end_mi, [(c_idx, cap_n, uv_c), (ib, cap_n, uv_b), (ia, cap_n, uv_a)]))
            else:
                tris.append((end_mi, [(c_idx, cap_n, uv_c), (ia, cap_n, uv_a), (ib, cap_n, uv_b)]))


def build_log_pile_xmodel(pts, tang, out_n, s_cum, xs, ys, zs):
    """Construye la pila altisima de troncos en el extremo Oeste/SO de la carretera.
    Cierra de pared a pared (desde la valla oeste X=-1985 hasta el talud X=-2655)
    y alcanza ~255-275 u. (~6.5 m) de altura sobre la calzada.
    """
    rng = random.Random(77052026)
    s_center = float(s_cum[-1] - NRG.LOG_PILE_S_FROM_END)
    center_xy, tg, on = NRG.eval_at_s(pts, tang, out_n, s_cum, s_center)
    # tg apunta hacia -Y (sur, hacia fuera del mapa); -tg apunta hacia +Y (norte, hacia el jugador)
    # on apunta hacia -X (oeste, hacia el talud); -on apunta hacia +X (este, hacia la valla oeste)
    base_z = float(ground_z(xs, ys, zs, float(center_xy[0]), float(center_xy[1])))

    verts = []
    tris = []
    n_logs = 0

    # 7 niveles en piramide robusta de troncos transversales (orientados en direccion on: de valla a talud)
    # Cada nivel combina 2-3 troncos a lo ancho (solapados en el centro) y varias filas en profundidad (s)
    # Nivel 0..6: sube desde Z_rel = 12 hasta Z_rel = 248 (tope ~272 u.)
    tiers = [
        # (z_rel, y_offsets_along_tg, x_span_d_range, radius_range, yaw_jitter_deg)
        (13.0,  [-105, -68, -32, 4, 42, 78, 112], (-330, 355), (14.5, 18.0), 6.0),
        (42.0,  [-88, -50, -14, 22, 58, 94],      (-325, 350), (14.0, 17.5), 7.0),
        (72.0,  [-72, -34, 4, 42, 78],            (-320, 345), (13.5, 17.0), 8.0),
        (103.0, [-54, -18, 18, 56],               (-315, 340), (13.0, 16.5), 9.0),
        (134.0, [-38, 0, 38],                     (-310, 335), (12.5, 16.0), 10.0),
        (165.0, [-26, 12, 46],                    (-305, 330), (12.0, 15.5), 11.0),
        (196.0, [-14, 22],                        (-295, 320), (11.5, 15.0), 12.0),
        (225.0, [2],                              (-280, 305), (11.0, 14.5), 13.0),
    ]

    for tier_idx, (z_rel, s_offs, (d_min, d_max), (r_lo, r_hi), yaw_jit) in enumerate(tiers):
        for s_off in s_offs:
            # Dividir el ancho total (~680 u.) en 2 o 3 troncos ligeramente solapados para que parezca tala real
            n_pieces = 3 if (tier_idx % 2 == 0) else 2
            span = d_max - d_min
            piece_step = span / float(n_pieces)
            for pi in range(n_pieces):
                da = d_min + pi * piece_step - rng.uniform(12.0, 38.0)
                db = d_min + (pi + 1) * piece_step + rng.uniform(12.0, 38.0)
                da = max(d_min - 20.0, da)
                db = min(d_max + 20.0, db)
                ds_a = s_off + rng.uniform(-12.0, 12.0)
                ds_b = s_off + rng.uniform(-12.0, 12.0) + math.tan(math.radians(rng.uniform(-yaw_jit, yaw_jit))) * (db - da) * 0.25

                p0_xy = center_xy + on * da + tg * ds_a
                p1_xy = center_xy + on * db + tg * ds_b
                gz0 = float(ground_z(xs, ys, zs, float(np.clip(p0_xy[0], xs[0], xs[-1])), float(np.clip(p0_xy[1], ys[0], ys[-1]))))
                gz1 = float(ground_z(xs, ys, zs, float(np.clip(p1_xy[0], xs[0], xs[-1])), float(np.clip(p1_xy[1], ys[0], ys[-1]))))
                # En niveles altos aplanar gradualmente la cota para formar una cresta imponente
                blend_flat = min(1.0, tier_idx / 4.5)
                z0 = (gz0 * (1.0 - blend_flat) + base_z * blend_flat) + z_rel + rng.uniform(-4.0, 4.0)
                z1 = (gz1 * (1.0 - blend_flat) + base_z * blend_flat) + z_rel + rng.uniform(-4.0, 4.0)

                r0 = rng.uniform(r_lo, r_hi)
                r1 = r0 * rng.uniform(0.84, 1.0)
                _add_log_to_mesh(
                    verts, tris,
                    (float(p0_xy[0]), float(p0_xy[1]), z0),
                    (float(p1_xy[0]), float(p1_xy[1]), z1),
                    r0, r1, 10, 0, 1, rng,
                )
                n_logs += 1

    # Troncos inclinados/apoyados en la cara frontal (-tg = cara norte visible al jugador) para aspecto organico
    spill_specs = [
        # (d_base, s_base, d_top, s_top, z_base_rel, z_top_rel, rad)
        (-220, -148, -140, -52, 12.0, 125.0, 14.5),
        (-65,  -158,  25,  -45, 13.0, 165.0, 15.5),
        (115,  -152,  35,  -38, 12.0, 145.0, 14.0),
        (240,  -138, 175,  -48, 13.0, 118.0, 13.5),
        (-155, -135, -245, -25, 12.0, 180.0, 13.0),
        (45,   -142, 155,  -18, 12.0, 195.0, 13.5),
        # Dos troncos rodados al pie de la pila sobre el asfalto
        (-130, -155,  60,  -175, 13.0, 12.0, 13.5),
        (95,   -140, 230,  -152, 12.5, 13.0, 12.5),
    ]
    for d0, s0, d1, s1, zb, zt, rad in spill_specs:
        p0_xy = center_xy + on * d0 + tg * s0
        p1_xy = center_xy + on * d1 + tg * s1
        gz0 = float(ground_z(xs, ys, zs, float(np.clip(p0_xy[0], xs[0], xs[-1])), float(np.clip(p0_xy[1], ys[0], ys[-1]))))
        gz1 = float(ground_z(xs, ys, zs, float(np.clip(p1_xy[0], xs[0], xs[-1])), float(np.clip(p1_xy[1], ys[0], ys[-1]))))
        _add_log_to_mesh(
            verts, tris,
            (float(p0_xy[0]), float(p0_xy[1]), gz0 + zb),
            (float(p1_xy[0]), float(p1_xy[1]), gz1 + zt),
            rad, rad * 0.9, 10, 0, 1, rng,
        )
        n_logs += 1

    print(f'[LOGS] Pila oeste: {n_logs} troncos, {len(verts)} verts, {len(tris)} tris, base_z={base_z:.1f}, top_z~{base_z + 245:.1f}')
    return verts, tris, [MAT_LOG_BARK, MAT_LOG_END], center_xy, tg, on


# --------------------------------------------------------------------------- entidades .map
def fmt(v):
    return f'{v:.2f}'.rstrip('0').rstrip('.') if abs(v) > 1e-4 else '0'


def misc_model_ent(guid, model, x, y, z, pitch, yaw, roll, layer=LAYER_ENV, scale=None):
    lines = [
        '{',
        f'guid "{guid}"',
        f'layer "{layer}"',
        '"classname" "misc_model"',
        f'"model" "{model}"',
        f'"origin" "{fmt(x)} {fmt(y)} {fmt(z)}"',
        f'"angles" "{fmt(pitch)} {fmt(yaw)} {fmt(roll)}"',
    ]
    if scale is not None and abs(scale - 1.0) > 1e-3:
        lines.append(f'"modelscale" "{fmt(scale)}"')
    lines.append('}')
    return '\n'.join(lines)


def oriented_clip_brush(guid, label, cx, cy, tang_xy, half_len, half_thick, z0, z1):
    """Crea un brush prisma rectangular orientado con material `clip` (6 caras, mano izquierda iwmap 4)."""
    tx, ty = tang_xy
    nx, ny = -ty, tx  # perpendicular

    def corner(sl, sn):
        return (cx + tx * sl + nx * sn, cy + ty * sl + ny * sn)

    # 4 esquinas en orden antihorario visto desde arriba: p0(-L,-T), p1(+L,-T), p2(+L,+T), p3(-L,+T)
    p0 = corner(-half_len, -half_thick)
    p1 = corner(+half_len, -half_thick)
    p2 = corner(+half_len, +half_thick)
    p3 = corner(-half_len, +half_thick)

    s = 'clip 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'
    faces = [
        # Bottom (-Z)
        f' ( {fmt(p2[0])} {fmt(p2[1])} {fmt(z0)} ) ( {fmt(p3[0])} {fmt(p3[1])} {fmt(z0)} ) ( {fmt(p0[0])} {fmt(p0[1])} {fmt(z0)} ) {s}',
        # Top (+Z)
        f' ( {fmt(p0[0])} {fmt(p0[1])} {fmt(z1)} ) ( {fmt(p3[0])} {fmt(p3[1])} {fmt(z1)} ) ( {fmt(p2[0])} {fmt(p2[1])} {fmt(z1)} ) {s}',
        # Side p0->p1 (normal -n)
        f' ( {fmt(p0[0])} {fmt(p0[1])} {fmt(z1)} ) ( {fmt(p1[0])} {fmt(p1[1])} {fmt(z1)} ) ( {fmt(p1[0])} {fmt(p1[1])} {fmt(z0)} ) {s}',
        # Side p1->p2 (normal +t)
        f' ( {fmt(p1[0])} {fmt(p1[1])} {fmt(z1)} ) ( {fmt(p2[0])} {fmt(p2[1])} {fmt(z1)} ) ( {fmt(p2[0])} {fmt(p2[1])} {fmt(z0)} ) {s}',
        # Side p2->p3 (normal +n)
        f' ( {fmt(p2[0])} {fmt(p2[1])} {fmt(z1)} ) ( {fmt(p3[0])} {fmt(p3[1])} {fmt(z1)} ) ( {fmt(p3[0])} {fmt(p3[1])} {fmt(z0)} ) {s}',
        # Side p3->p0 (normal -t)
        f' ( {fmt(p3[0])} {fmt(p3[1])} {fmt(z1)} ) ( {fmt(p0[0])} {fmt(p0[1])} {fmt(z1)} ) ( {fmt(p0[0])} {fmt(p0[1])} {fmt(z0)} ) {s}',
    ]
    return '\n'.join([
        f'// auto_north_road_clip ({label})',
        '{',
        f' guid "{guid}"',
        f' layer "{LAYER_CLIP}"',
        *faces,
        '}',
    ])


def build_car_pile_entities(pts, tang, out_n, s_cum, xs, ys, zs):
    """Construye la pila altisima de coches apilados en el extremo NE (junto al Bar).
    18 vehiculos nativos BO3 en 4 niveles apilados (~245 u. / 6.2 m de altura),
    cerrando completamente el paso desde la valla norte (Y=-940) hasta el bosque (Y=-410).
    """
    center_xy, tg, on = NRG.eval_at_s(pts, tang, out_n, s_cum, NRG.CAR_PILE_S)
    # Angulo perpendicular a la carretera (direccion de la barrera de coches)
    road_yaw = math.degrees(math.atan2(tg[1], tg[0]))    # ~167 deg (apunta al oeste)
    across_yaw = math.degrees(math.atan2(on[1], on[0]))  # ~77 deg (apunta al norte)
    base_z = float(ground_z(xs, ys, zs, float(center_xy[0]), float(center_xy[1])))

    # Especificacion: (model, d_across, s_along, z_off, pitch, yaw_rel_across, roll)
    # d_across va desde -235 (junto a la valla NE) hasta +240 (dentro del talud norte)
    # s_along: + = hacia el jugador (oeste), - = detras (este, hacia X_MAX=2944)
    specs = [
        # --- NIVEL 1 (Base: 6 coches cerrando de pared a pared) ---
        (CAR_GT,      -210.0,  -8.0,   0.0,   4.0,   14.0,   -5.0),
        (CAR_DEAD,    -105.0,  26.0,  -1.0,  -3.0,  -18.0,    4.0),
        (CAR_COMPACT,  -15.0, -18.0,   0.0,   5.0,   24.0,   -6.0),
        (CAR_GT,        82.0,  22.0,  -1.0,  -4.0, -162.0,    5.0),
        (CAR_DEAD,     172.0, -14.0,   0.0,   6.0,   12.0,   -8.0),
        (CAR_COMPACT,  235.0,  18.0,   2.0,  -8.0,  -28.0,   14.0),

        # --- NIVEL 2 (Segundo piso: 5 coches aplastados/cruzados sobre el Nivel 1) ---
        (CAR_DEAD,    -165.0,   8.0,  52.0,  14.0,   32.0,  -18.0),
        (CAR_COMPACT,  -65.0,  -6.0,  55.0, -16.0, -155.0,   22.0),
        (CAR_GT,        28.0,  14.0,  53.0,  11.0,  -18.0,  -14.0),
        (CAR_DEAD,     125.0,  -8.0,  56.0, -18.0,   26.0,   25.0),
        (CAR_COMPACT,  200.0,   4.0,  60.0,  15.0, -148.0,  -20.0),

        # --- NIVEL 3 (Tercer piso: 4 coches volcados/encabalgados, ~110..175 u.) ---
        (CAR_COMPACT, -115.0,  -2.0, 108.0, -22.0,   16.0,  158.0),  # boca abajo!
        (CAR_DEAD,     -15.0,   8.0, 112.0,  19.0,  -34.0,  -28.0),
        (CAR_GT,        80.0,  -6.0, 106.0, -15.0,  166.0,   32.0),
        (CAR_DEAD,     158.0,   2.0, 114.0,  24.0,  -14.0, -145.0),  # volcado

        # --- NIVEL 4 (Corona / Cumbre: 3 coches alcanzando ~235-250 u. de altura) ---
        (CAR_DEAD,     -60.0,   0.0, 162.0,  26.0,  -22.0,   36.0),
        (CAR_COMPACT,   35.0,  -4.0, 168.0, -24.0,  152.0, -162.0),  # volcado en la cima
        (CAR_DEAD,     112.0,   4.0, 158.0,  20.0,   28.0,  -32.0),
    ]

    ents = []
    car_pts = []
    for idx, (model, d_acc, s_al, z_off, pitch, yaw_rel, roll) in enumerate(specs):
        p = center_xy + on * d_acc + tg * s_al
        wx = float(np.clip(p[0], xs[0], xs[-1]))
        wy = float(np.clip(p[1], ys[0], ys[-1]))
        gz = float(ground_z(xs, ys, zs, wx, wy))
        # Nivel 1 sigue el terreno exacto; niveles superiores mezclan hacia plano horizontal para mantener la torre recta
        blend = min(1.0, z_off / 120.0)
        wz = (gz * (1.0 - blend) + base_z * blend) + z_off
        yaw = (across_yaw + yaw_rel) % 360.0
        guid = f'{{C610{idx + 1:04X}-F5B3-11F1-9084-50BBB5EE4073}}'
        ents.append(misc_model_ent(guid, model, wx, wy, wz, pitch, yaw, roll))
        car_pts.append((wx, wy))

    print(f'[CARS] Pila NE: {len(ents)} coches en 4 niveles en ({center_xy[0]:.0f}, {center_xy[1]:.0f}), base_z={base_z:.1f}, top_z~{base_z + 235:.1f}')
    return ents, car_pts, center_xy, tg, on


def build_parked_cars(pts, tang, out_n, s_cum, xs, ys, zs):
    """Coloca 4 coches abandonados aparcados junto a la valla (fiel a la foto aerea),
    lejos de Puerta 6, del aterrizaje y del estrellado, dejando siempre >= 190 u. libres.
    Devuelve (ents, clip_brushes, car_xy_list).
    """
    # Distancias s desde el extremo NE:
    #   s~0..150   = pila de coches NE
    #   s~360      = helicoptero estrellado (2560, -560)
    #   s~1030     = aterrizaje helicoptero (1900, -440)
    #   s~2580     = frente a Puerta 6 (368, -355)
    #   s~4090     = vertice curva NO (-1100, +65)
    #   s~5200..5700 = recta oeste (coche abandonado de la foto abajo-izquierda)
    #   s~5850     = pila de troncos oeste
    specs = [
        # (label, model, s, d_from_center, yaw_offset_deg, half_l, half_w)
        ('parked_bar_w',    CAR_DEAD,    1540.0, -118.0,  -4.0, 68.0, 38.0),
        ('parked_north_e',  CAR_COMPACT, 2120.0, -114.0,   6.0, 70.0, 37.0),
        ('parked_north_w',  CAR_DEAD,    3420.0, -112.0,  -8.0, 68.0, 38.0),
        ('parked_west_sw',  CAR_WRECK,   5640.0, -128.0, -12.0, 104.0, 47.0),
    ]

    ents = []
    clips = []
    car_xy = []
    for i, (label, model, s_val, d_off, yaw_off, hl, hw) in enumerate(specs):
        c, tg, on = NRG.eval_at_s(pts, tang, out_n, s_cum, s_val)
        p = c + on * d_off
        wx, wy = float(p[0]), float(p[1])
        wz = float(ground_z(xs, ys, zs, wx, wy)) + Z_LIFT_ROAD
        # Pendiente longitudinal del terreno para asentar las 4 ruedas
        p_fwd = p + tg * 45.0
        p_bwd = p - tg * 45.0
        zf = float(ground_z(xs, ys, zs, float(np.clip(p_fwd[0], xs[0], xs[-1])), float(np.clip(p_fwd[1], ys[0], ys[-1]))))
        zb = float(ground_z(xs, ys, zs, float(np.clip(p_bwd[0], xs[0], xs[-1])), float(np.clip(p_bwd[1], ys[0], ys[-1]))))
        pitch = -math.degrees(math.atan2(zf - zb, 90.0))
        yaw = (math.degrees(math.atan2(tg[1], tg[0])) + yaw_off) % 360.0
        rad = math.radians(yaw)
        car_tg = (math.cos(rad), math.sin(rad))

        e_guid = f'{{C620{i + 1:04X}-F5B3-11F1-9084-50BBB5EE4073}}'
        c_guid = f'{{C621{i + 1:04X}-F5B3-11F1-9084-50BBB5EE4073}}'
        ents.append(misc_model_ent(e_guid, model, wx, wy, wz, pitch, yaw, 0.0))
        clips.append(oriented_clip_brush(c_guid, label, wx, wy, car_tg, hl, hw, wz - 24.0, wz + 76.0))
        car_xy.append((wx, wy))
    print(f'[PARKED] {len(ents)} coches abandonados con clip colocados junto a la valla')
    return ents, clips, car_xy


def build_forest_entities(pts, tang, out_n, s_cum, xs, ys, zs):
    """Planta el bosque exterior a lo largo de todo el talud norte-oeste y flanqueando los dos bloqueos."""
    rng = random.Random(90122026)
    ents = []
    tree_xy = []
    idx = 0
    total_s = float(s_cum[-1])

    # Fila 1 (borde inmediato del talud: arbustos + arboles medianos) y Fila 2 (copa alta densa)
    for row_i, (s_step, d_lo, d_hi, models, z_sink) in enumerate((
        (170.0, 255.0, 305.0, [TREE_MED, TREE_BUSH, TREE_TALL], 10.0),
        (210.0, 325.0, 410.0, [TREE_TALL, TREE_TALL, TREE_MED], 16.0),
    )):
        s = 20.0 + (row_i * 85.0)
        while s <= total_s + 40.0:
            c, _tg, on = NRG.eval_at_s(pts, tang, out_n, s_cum, min(s, total_s))
            d = rng.uniform(d_lo, d_hi)
            p = c + on * d
            wx, wy = float(p[0]), float(p[1])
            # Mantener dentro del terreno jugable/skybox con margen
            if xs[0] + 15.0 <= wx <= xs[-1] - 15.0 and ys[0] + 15.0 <= wy <= ys[-1] - 15.0:
                wz = float(ground_z(xs, ys, zs, wx, wy)) - z_sink
                mdl = rng.choice(models)
                yaw = rng.uniform(0.0, 360.0)
                idx += 1
                guid = f'{{C630{idx:04X}-F5B3-11F1-9084-50BBB5EE4073}}'
                ents.append(misc_model_ent(guid, mdl, wx, wy, wz, 0.0, yaw, 0.0))
                tree_xy.append((wx, wy))
            s += s_step + rng.uniform(-35.0, 35.0)

    # Bosquete extra detras de la pila de troncos (sur del bloqueo oeste) para cerrar el horizonte
    for wx, wy, mdl in [
        (-2500.0, -1330.0, TREE_TALL),
        (-2280.0, -1370.0, TREE_TALL),
        (-2130.0, -1350.0, TREE_MED),
        (-2420.0, -1480.0, TREE_TALL),
        (-2210.0, -1520.0, TREE_BUSH),
    ]:
        wz = float(ground_z(xs, ys, zs, wx, wy)) - 14.0
        idx += 1
        guid = f'{{C630{idx:04X}-F5B3-11F1-9084-50BBB5EE4073}}'
        ents.append(misc_model_ent(guid, mdl, wx, wy, wz, 0.0, rng.uniform(0, 360), 0.0))
        tree_xy.append((wx, wy))

    print(f'[FOREST] {len(ents)} arboles/arbustos nativos en el talud exterior y extremo oeste')
    return ents, tree_xy


def build_containment_clips(pts, tang, out_n, s_cum, xs, ys, zs, car_ctr, car_tg, car_on, log_ctr, log_tg, log_on):
    """Genera los brushes clip de contencion:
      1. Cadena continua exterior a lo largo del talud (OUTER_CLIP_OFF = 198 u.)
      2. Muro clip solido en la pila de coches (extremo NE)
      3. Muro clip solido en la pila de troncos (extremo Oeste/SO)
    """
    clips = []
    cid = 0

    # 1. Cadena de clips en el borde exterior de la carretera (desde NE hasta pila de troncos)
    s_start = 10.0
    s_end = float(s_cum[-1] - NRG.LOG_PILE_S_FROM_END + 60.0)
    step = 110.0
    s_vals = list(np.arange(s_start, s_end, step)) + [s_end]
    for i in range(len(s_vals) - 1):
        sa, sb = float(s_vals[i]), float(s_vals[i + 1])
        pa, _ta, na = NRG.eval_at_s(pts, tang, out_n, s_cum, sa)
        pb, _tb, nb = NRG.eval_at_s(pts, tang, out_n, s_cum, sb)
        qa = pa + na * NRG.OUTER_CLIP_OFF
        qb = pb + nb * NRG.OUTER_CLIP_OFF
        seg = qb - qa
        seg_len = float(np.linalg.norm(seg))
        if seg_len < 1.0:
            continue
        t_unit = (float(seg[0] / seg_len), float(seg[1] / seg_len))
        mid = 0.5 * (qa + qb)
        gz = float(ground_z(xs, ys, zs, float(np.clip(mid[0], xs[0], xs[-1])), float(np.clip(mid[1], ys[0], ys[-1]))))
        cid += 1
        guid = f'{{C640{cid:04X}-F5B3-11F1-9084-50BBB5EE4073}}'
        # +12 u. de solape en cada extremo para cero rendijas en las curvas
        clips.append(oriented_clip_brush(
            guid, f'outer_bank_{i:02d}', float(mid[0]), float(mid[1]),
            t_unit, seg_len * 0.5 + 12.0, 14.0, gz - 64.0, gz + 520.0,
        ))

    # 2. Muro clip solido de la pila de coches NE (cubre desde la valla NE d=-290 hasta d=+250)
    car_gz = float(ground_z(xs, ys, zs, float(car_ctr[0]), float(car_ctr[1])))
    car_mid = car_ctr + car_on * (-20.0) - car_tg * 12.0  # ligeramente metido en la pila
    cid += 1
    clips.append(oriented_clip_brush(
        f'{{C640{cid:04X}-F5B3-11F1-9084-50BBB5EE4073}}',
        'car_pile_ne_blockade',
        float(car_mid[0]), float(car_mid[1]),
        (float(car_on[0]), float(car_on[1])),
        295.0, 58.0, car_gz - 80.0, car_gz + 560.0,
    ))

    # 3. Muro clip solido de la pila de troncos Oeste (cubre desde la valla oeste d=-350 hasta X_MIN d=+390)
    log_gz = float(ground_z(xs, ys, zs, float(log_ctr[0]), float(log_ctr[1])))
    log_mid = log_ctr + log_on * 20.0 + log_tg * 10.0
    cid += 1
    clips.append(oriented_clip_brush(
        f'{{C640{cid:04X}-F5B3-11F1-9084-50BBB5EE4073}}',
        'log_pile_west_blockade',
        float(log_mid[0]), float(log_mid[1]),
        (float(log_on[0]), float(log_on[1])),
        380.0, 92.0, log_gz - 80.0, log_gz + 560.0,
    ))

    print(f'[CLIPS] {len(clips)} brushes clip de contencion (talud exterior + 2 bloqueos de fin de mapa)')
    return clips


# --------------------------------------------------------------------------- GDT y .map
def parse_gdt_blocks(path):
    if not os.path.exists(path):
        return []
    txt = open(path, 'r', encoding='utf-8').read()
    pat = re.compile(r'(\t"([^"]+)"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\})', re.DOTALL)
    return [(m.group(2), m.group(1)) for m in pat.finditer(txt)]


def gdt_image(name, tif_name):
    rel = f'texture_assets\\\\zm_montecalo\\\\{tif_name}'
    return f'''\t"{name}" ( "image.gdf" )
\t{{
\t\t"arabicUnsafe" "0"
\t\t"baseImage" "{rel}"
\t\t"clampU" "0"
\t\t"clampV" "0"
\t\t"colorSRGB" "0"
\t\t"compressionMethod" "compressed no alpha"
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


def gdt_material(name, img_name, surf='wood'):
    return f'''\t"{name}" ( "material.gdf" )
\t{{
\t\t"colorMap" "{img_name}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit"
\t\t"surfaceType" "{surf}"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''


def gdt_xmodel(name, mats, no_cast_shadow='1'):
    mats_field = '\\r\\n'.join(mats) + '\\r\\n'
    return f'''\t"{name}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "None"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\{FOLDER}\\\\{name}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats_field}"
\t\t"noCastShadow" "{no_cast_shadow}"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''


def merge_gdt(gdt_path):
    existing = parse_gdt_blocks(gdt_path)
    new_blocks = {
        'mc_img_log_bark_c': gdt_image('mc_img_log_bark_c', 'mc_img_log_bark_c.tif'),
        'mc_img_log_end_c': gdt_image('mc_img_log_end_c', 'mc_img_log_end_c.tif'),
        MAT_LOG_BARK: gdt_material(MAT_LOG_BARK, 'mc_img_log_bark_c', 'wood'),
        MAT_LOG_END: gdt_material(MAT_LOG_END, 'mc_img_log_end_c', 'wood'),
        XM_ROAD: gdt_xmodel(XM_ROAD, [MAT_ROAD], no_cast_shadow='1'),
        XM_SHOULDER: gdt_xmodel(XM_SHOULDER, [MAT_SHOULDER], no_cast_shadow='1'),
        XM_LOG_PILE: gdt_xmodel(XM_LOG_PILE, [MAT_LOG_BARK, MAT_LOG_END], no_cast_shadow='0'),
    }
    ordered = []
    seen = set()
    for name, blk in existing:
        ordered.append(new_blocks.get(name, blk))
        seen.add(name)
    for name, blk in new_blocks.items():
        if name not in seen:
            ordered.append(blk)
    content = '{\n' + '\n'.join(ordered) + '\n}\n'
    with open(gdt_path, 'w', encoding='utf-8', newline='\r\n') as fh:
        fh.write(content)
    print(f'[GDT] Actualizado: {gdt_path} ({len(ordered)} assets)')


def inject_block(text, begin_mark, end_mark, body, anchor_before_ent1=False):
    nl = '\r\n' if '\r\n' in text else '\n'
    block = nl.join([begin_mark, body.replace('\r\n', '\n').replace('\n', nl), end_mark])
    pat = re.compile(re.escape(begin_mark) + r'.*?' + re.escape(end_mark), re.DOTALL)
    if pat.search(text):
        return pat.sub(lambda _m: block, text, count=1)
    if anchor_before_ent1:
        anchor = '// === END_AUTO_MONTECALO_FASE1_CLIPS ==='
        k = text.find(anchor)
        if k >= 0:
            k += len(anchor)
            return text[:k] + nl + block + text[k:]
        idx_ent1 = text.find('// entity 1')
        close_ent0 = text.rfind('}', 0, idx_ent1)
        return text[:close_ent0] + block + nl + text[close_ent0:]
    # Entidades: al final del archivo
    return text.rstrip() + nl + block + nl


def save_preview(pts, out_n, in_lim, car_pts, parked_xy, tree_xy, log_ctr):
    W, H = 1280, 660
    X0, X1 = -2750.0, 3050.0
    Y0, Y1 = -2500.0, 500.0
    img = np.full((H, W, 3), 26, dtype=np.uint8)

    def to_px(x, y):
        return int((x - X0) / (X1 - X0) * (W - 1)), int((Y1 - y) / (Y1 - Y0) * (H - 1))

    # Caja jugable
    x0, y0 = to_px(-2672, 448)
    x1, y1 = to_px(2944, -2432)
    img[y0:y1, x0:x0 + 2] = (0, 170, 210)
    img[y0:y1, x1 - 1:x1 + 1] = (0, 170, 210)
    img[y0:y0 + 2, x0:x1] = (0, 170, 210)
    img[y1 - 1:y1 + 1, x0:x1] = (0, 170, 210)

    # Arcen (verde oscuro) y asfalto (gris claro)
    for i in range(len(pts)):
        c = pts[i]
        n = out_n[i]
        for d in np.linspace(float(in_lim[i]), NRG.ROAD_HALF_W + NRG.SHOULDER_OUT_W, 18):
            p = c + n * d
            px, py = to_px(p[0], p[1])
            if 1 <= px < W - 1 and 1 <= py < H - 1:
                col = (120, 125, 132) if abs(d) <= NRG.ROAD_HALF_W else (64, 92, 56)
                img[py - 1:py + 2, px - 1:px + 2] = col

    # Vallas en rojo/verde
    for fp, col in ((FENCE_A_BIN, (220, 55, 55)), (FENCE_B_BIN, (65, 210, 95))):
        if os.path.exists(fp):
            v, _ = parse(fp)
            for p in v[::6]:
                px, py = to_px(p[0], p[1])
                if 1 <= px < W - 1 and 1 <= py < H - 1:
                    img[py - 1:py + 2, px - 1:px + 2] = col

    # Arboles (verde brillante)
    for wx, wy in tree_xy:
        px, py = to_px(wx, wy)
        if 3 <= px < W - 3 and 3 <= py < H - 3:
            img[py - 3:py + 4, px - 3:px + 4] = (35, 160, 55)

    # Pila de coches (rojo-naranja), coches aparcados (amarillo), pila de troncos (marron)
    for wx, wy in car_pts:
        px, py = to_px(wx, wy)
        if 4 <= px < W - 4 and 4 <= py < H - 4:
            img[py - 4:py + 5, px - 4:px + 5] = (255, 70, 40)
    for wx, wy in parked_xy:
        px, py = to_px(wx, wy)
        if 4 <= px < W - 4 and 4 <= py < H - 4:
            img[py - 4:py + 5, px - 4:px + 5] = (255, 225, 45)
    lx, ly = to_px(log_ctr[0], log_ctr[1])
    img[max(0, ly - 16):min(H, ly + 17), max(0, lx - 55):min(W, lx + 56)] = (175, 110, 52)

    write_png(PREVIEW_PNG, img)
    print(f'[PREVIEW] Guardada: {PREVIEW_PNG}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only-textures', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-bo3', action='store_true')
    args = ap.parse_args()

    generate_textures(TEX_DIR)
    if args.only_textures:
        return

    map_src = MAP_BO3 if (not args.no_bo3 and os.path.exists(MAP_BO3)) else MAP_REPO
    print(f'[MAP] Leyendo terreno desde: {map_src}')
    text = open(map_src, 'r', encoding='utf-8').read()
    xs, ys, zs = terrain_grid(text)
    print(f'[TERRAIN] X=[{xs[0]}, {xs[-1]}], Y=[{ys[0]}, {ys[-1]}], Z=[{zs.min():.1f}, {zs.max():.1f}]')

    pts, tang, out_n, s_cum = NRG.sample_centerline(28)
    print(f'[ROAD] Longitud total eje: {s_cum[-1]:.1f} u. (~{s_cum[-1] / 39.37:.1f} m), {len(pts)} muestras')

    in_lim = build_fence_inner_limit(pts, out_n)

    # 1. Calzada de asfalto
    road_dmin = np.full(len(pts), -NRG.ROAD_HALF_W, dtype=np.float64)
    road_dmax = np.full(len(pts), +NRG.ROAD_HALF_W, dtype=np.float64)
    rv, rt, rm = build_ribbon_xmodel(
        pts, out_n, s_cum, road_dmin, road_dmax, 11, Z_LIFT_ROAD, xs, ys, zs, MAT_ROAD, UV_ROAD_TILE,
    )
    print(f'[XMODEL] {XM_ROAD}: {len(rv)} verts, {len(rt)} tris')

    # 2. Arcenes de tierra/hierba (desde la valla hasta el borde exterior del arcen)
    sh_dmax = np.full(len(pts), NRG.ROAD_HALF_W + NRG.SHOULDER_OUT_W, dtype=np.float64)
    sv, st, sm = build_ribbon_xmodel(
        pts, out_n, s_cum, in_lim, sh_dmax, 13, Z_LIFT_SHOULDER, xs, ys, zs, MAT_SHOULDER, UV_SHOULDER_TILE,
    )
    print(f'[XMODEL] {XM_SHOULDER}: {len(sv)} verts, {len(st)} tris')

    # 3. Pila altisima de troncos en el extremo Oeste/SO
    lv, lt, lm, log_ctr, log_tg, log_on = build_log_pile_xmodel(pts, tang, out_n, s_cum, xs, ys, zs)

    # 4. Pila altisima de coches NE + coches aparcados + bosque + clips
    car_pile_ents, car_pts, car_ctr, car_tg, car_on = build_car_pile_entities(pts, tang, out_n, s_cum, xs, ys, zs)
    parked_ents, parked_clips, parked_xy = build_parked_cars(pts, tang, out_n, s_cum, xs, ys, zs)
    forest_ents, tree_xy = build_forest_entities(pts, tang, out_n, s_cum, xs, ys, zs)
    cont_clips = build_containment_clips(
        pts, tang, out_n, s_cum, xs, ys, zs, car_ctr, car_tg, car_on, log_ctr, log_tg, log_on,
    )

    # Entidades misc_model para los 3 XModels custom (origen 0 0 0)
    custom_ents = [
        misc_model_ent('{C6000001-F5B3-11F1-9084-50BBB5EE4073}', XM_ROAD, 0, 0, 0, 0, 0, 0),
        misc_model_ent('{C6000002-F5B3-11F1-9084-50BBB5EE4073}', XM_SHOULDER, 0, 0, 0, 0, 0, 0),
        misc_model_ent('{C6000003-F5B3-11F1-9084-50BBB5EE4073}', XM_LOG_PILE, 0, 0, 0, 0, 0, 0),
    ]

    all_ents = custom_ents + car_pile_ents + parked_ents + forest_ents
    all_clips = cont_clips + parked_clips

    save_preview(pts, out_n, in_lim, car_pts, parked_xy, tree_xy, log_ctr)

    if args.dry_run:
        print('[DRY-RUN] Sin escribir XMODEL_BIN, GDT ni .map')
        return

    os.makedirs(OUT_REPO, exist_ok=True)
    for name, vv, tt, mm in (
        (XM_ROAD, rv, rt, rm),
        (XM_SHOULDER, sv, st, sm),
        (XM_LOG_PILE, lv, lt, lm),
    ):
        p_repo = os.path.join(OUT_REPO, f'{name}.XMODEL_BIN')
        write_xmodel_bin(p_repo, vv, tt, mm)
        print(f'[WRITE] {p_repo} ({os.path.getsize(p_repo) // 1024} KB)')
        if not args.no_bo3:
            os.makedirs(OUT_BO3, exist_ok=True)
            p_bo3 = os.path.join(OUT_BO3, f'{name}.XMODEL_BIN')
            shutil.copy2(p_repo, p_bo3)

    merge_gdt(GDT_REPO)

    # Inyectar clips (worldspawn) y entidades en .map
    text = inject_block(text, B_CLIPS, E_CLIPS, '\n'.join(all_clips), anchor_before_ent1=True)
    text = inject_block(text, B_ENTS, E_ENTS, '\n'.join(all_ents), anchor_before_ent1=False)

    # Escribir en BO3_ROOT y sincronizar al repo
    targets = [MAP_REPO] if args.no_bo3 else [MAP_BO3, MAP_REPO]
    for tgt in targets:
        with open(tgt, 'w', encoding='utf-8', newline='\r\n') as fh:
            fh.write(text)
        print(f'[MAP] Actualizado: {tgt} ({os.path.getsize(tgt):,} bytes)')


if __name__ == '__main__':
    main()
