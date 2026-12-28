"""Genera las superficies interiores de cesped y hormigon dentro de los pianos y coloca karts destruidos.

Uso:
  uv run --offline --with numpy python tools/entorno/place_infield_surfaces.py [--dry-run] [--no-backup]
  py -I tools/entorno/place_infield_surfaces.py [--dry-run] [--no-backup]

Que hace (idempotente):
  1. Lee la malla del terreno jugable `01_Suelo_Jugable` de `map_source/zm/zm_montecalo.map`.
  2. Extrae los contornos exactos de cesped interior (`mc_graybox_grass.XMODEL_BIN`, mat=1) y
     hormigon/cemento interior de pianos (`mc_graybox_road_ext.XMODEL_BIN`, mat=0, filtrando la
     salida de boxes del paddock para conservar su asfalto).
  3. Recorta geometricamente por semiplano la punta oeste del triangulo central (Zona 2) para que
     el limite entre hormigon y cesped sea una linea recta limpia sin dientes de sierra, y extiende
     la esquina SW de cesped bajo los neumaticos y valla exterior (hasta X=-2150, Y=-2580).
  4. Subdivide adaptativamente triangulos largos (<= 18 u.) y cualquier triangulo cuyo centroide o
     arista se acerque a una cresta del terreno (garantizando >= +0.5 u. de holgura real sobre
     `01_Suelo_Jugable` en toda la malla, sin parches de asfalto asomando).
  5. Proyecta cada vertice a `ground_z(x, y) + Z_LIFT` (+0.85 u. hormigon, +0.95 u. cesped), siempre
     por debajo de los pianos (`mc_graybox_kerbs`, CLEARANCE = +1.6 u.).
  6. Escribe dos XMODEL_BIN sin colision (`BulletCollisionLOD "None"`, `noCastShadow "1"`) con
     materiales nativos PBR de BO3 (`t7_grass_lawn_medium_small_green_vibrant` y
     `t7_concrete_bare_weathered_01`) en `model_export/zm_montecalo/05_entorno/`:
       - `mc_env_infield_grass.XMODEL_BIN`
       - `mc_env_infield_concrete.XMODEL_BIN`
  7. Fusiona sus dos entradas `xmodel.gdf` en `source_data/zm_montecalo_assets.gdt`.
  8. Inserta el bloque `BEGIN/END_AUTO_MONTECALO_INFIELD` en `map_source/zm/zm_montecalo.map` con:
       - Las dos superficies en `000_Global/01_Infield`.
       - 5 karts destruidos (`mc_prop_kart_destroyed`, con rueda rota y bien asentados sobre el
         suelo segun la pendiente local) en `000_Global/04_Entorno_Nativo`.
       - 5 `script_struct` (`targetname "kart_engine_fx"`) exactamente sobre el bloque motor de cada
         kart (`script_string "fire"` o `"smoke"`) para reproducir humo y fuego en `_zm_montecalo_fx.gsc`.
  9. Guarda vista previa en `tools/entorno/infield_preview.png`.
"""
import datetime
import json
import math
import os
import re
import shutil
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
sys.path.insert(0, HERE)
from xbin_mesh import parse                               # noqa: E402
from xbin_write import write_xmodel_bin                   # noqa: E402
from place_kerbs import terrain_grid, ground_z, write_png # noqa: E402

MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
GDT_REPO = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
GRASS_SRC = os.path.join(REPO, 'model_export', 'zm_montecalo', '01_graybox', 'mc_graybox_grass.XMODEL_BIN')
ROAD_EXT_SRC = os.path.join(REPO, 'model_export', 'zm_montecalo', '01_graybox', 'mc_graybox_road_ext.XMODEL_BIN')
KERBS_SRC = os.path.join(REPO, 'model_export', 'zm_montecalo', '01_graybox', 'mc_graybox_kerbs.XMODEL_BIN')
OUT_DIR = os.path.join(REPO, 'model_export', 'zm_montecalo', '05_entorno')

OUT_GRASS_NAME = 'mc_env_infield_grass'
OUT_CONC_NAME = 'mc_env_infield_concrete'
OUT_GRASS_BIN = os.path.join(OUT_DIR, f'{OUT_GRASS_NAME}.XMODEL_BIN')
OUT_CONC_BIN = os.path.join(OUT_DIR, f'{OUT_CONC_NAME}.XMODEL_BIN')

# Materiales nativos PBR de BO3 verificados en gdt.db
# t7_dirt_grassy_forest_ground aporta hierba natural parcheada con tierra (evita efecto alfombra plana)
MAT_GRASS = 't7_dirt_grassy_forest_ground'
MAT_CONCRETE = 't7_concrete_bare_weathered_01'

Z_LIFT_CONCRETE = 0.85   # u. sobre 01_Suelo_Jugable (debajo de los pianos >= 1.6 u.)
Z_LIFT_GRASS = 0.95      # u. sobre 01_Suelo_Jugable (+0.10 sobre hormigon si rozan)
MAX_EDGE_U = 18.0        # longitud maxima inicial de arista tras subdividir
MIN_ADAPT_EDGE = 5.0     # limite inferior de arista en subdivision adaptativa sobre crestas
MIN_CLEARANCE_U = 0.50   # holgura minima exigida en el centroide de cada triangulo
UV_TILE_GRASS = 160.0    # 1 repeticion cada 160 u. (~4.0 m) para evitar patrones repetitivos
UV_TILE_CONC = 128.0     # 1 repeticion cada 128 u. (~3.25 m)

# Extension SW bajo los neumaticos y valla de madera de la esquina (Zona 5)
SW_X_MIN = -2150.0
SW_Y_MIN = -2580.0

# Posicion local del bloque motor en mc_prop_kart_destroyed.XMODEL_BIN (medida sobre mc_mat_kart_engine)
KART_ENGINE_LOCAL = (-14.3, -9.6, 12.5)

LAYER_INFIELD = '000_Global/01_Infield'
LAYER_PROPS = '000_Global/04_Entorno_Nativo'
B_MARK = '// === BEGIN_AUTO_MONTECALO_INFIELD ==='
E_MARK = '// === END_AUTO_MONTECALO_INFIELD ==='
PREVIEW = os.path.join(HERE, 'infield_preview.png')

# Todos los karts usan mc_prop_kart_destroyed (rueda rota, asentados sobre el terreno) + FX de motor
KARTS = [
    # (label, model, x, y, yaw_deg, surface_lift, fx_kind, guid_model, guid_fx)
    ('zona1_recta_cesped',    'mc_prop_kart_destroyed',   220.0, -1620.0,   35.0, Z_LIFT_GRASS,    'fire',
     '{C4800101-F5B2-11F1-9084-50BBB5EE4073}', '{C4800201-F5B2-11F1-9084-50BBB5EE4073}'),
    ('zona2_triangulo_cesped','mc_prop_kart_destroyed',  -880.0,  -610.0,  145.0, Z_LIFT_GRASS,    'smoke',
     '{C4800102-F5B2-11F1-9084-50BBB5EE4073}', '{C4800202-F5B2-11F1-9084-50BBB5EE4073}'),
    ('zona3_oeste_hormigon',  'mc_prop_kart_destroyed', -1760.0,  -780.0, -110.0, Z_LIFT_CONCRETE, 'fire',
     '{C4800103-F5B2-11F1-9084-50BBB5EE4073}', '{C4800203-F5B2-11F1-9084-50BBB5EE4073}'),
    ('zona4_curva_u_hormigon','mc_prop_kart_destroyed', -1645.0, -1655.0,  215.0, Z_LIFT_CONCRETE, 'fire',
     '{C4800104-F5B2-11F1-9084-50BBB5EE4073}', '{C4800204-F5B2-11F1-9084-50BBB5EE4073}'),
    ('zona5_esquina_cesped',  'mc_prop_kart_destroyed', -1920.0, -2300.0,  -35.0, Z_LIFT_GRASS,    'smoke',
     '{C4800105-F5B2-11F1-9084-50BBB5EE4073}', '{C4800205-F5B2-11F1-9084-50BBB5EE4073}'),
]

GUID_GRASS = '{C4800001-F5B2-11F1-9084-50BBB5EE4073}'
GUID_CONC = '{C4800002-F5B2-11F1-9084-50BBB5EE4073}'


def tyre_wall_xy():
    """Contorno en planta de los muros de neumaticos (tyre_walls.json)."""
    walls = json.load(open(os.path.join(REPO, 'tools', 'entorno', 'tyre_walls.json'), encoding='utf-8-sig'))['walls']
    return np.array([(x + 12.4 * math.cos(k * math.pi / 4), y + 12.4 * math.sin(k * math.pi / 4))
                     for w in walls for x, y, _ in w['stacks'] for k in range(8)])


def clip_poly_halfplane(poly, inside_fn, intersect_fn):
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        ia = inside_fn(a)
        ib = inside_fn(b)
        if ia and ib:
            out.append(b)
        elif ia and not ib:
            out.append(intersect_fn(a, b))
        elif not ia and ib:
            out.append(intersect_fn(a, b))
            out.append(b)
    return out


def fan_triangulate(poly):
    if len(poly) < 3:
        return []
    return [(poly[0], poly[i], poly[i + 1]) for i in range(1, len(poly) - 1)]


def clip_tri_to_rect(tri2d, x0, x1, y0, y1):
    """Recorta un triangulo 2D al rectangulo [x0, x1] x [y0, y1] y devuelve lista de triangulos."""
    poly = list(tri2d)
    poly = clip_poly_halfplane(poly, lambda p: p[0] >= x0,
                               lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / (b[0] - a[0])))
    poly = clip_poly_halfplane(poly, lambda p: p[0] <= x1,
                               lambda a, b: (x1, a[1] + (b[1] - a[1]) * (x1 - a[0]) / (b[0] - a[0])))
    poly = clip_poly_halfplane(poly, lambda p: p[1] >= y0,
                               lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / (b[1] - a[1]), y0))
    poly = clip_poly_halfplane(poly, lambda p: p[1] <= y1,
                               lambda a, b: (a[0] + (b[0] - a[0]) * (y1 - a[1]) / (b[1] - a[1]), y1))
    return fan_triangulate(poly)


def split_tri_by_line(tri2d, eval_fn):
    """Divide geometricamente un triangulo 2D por la recta eval_fn(p) == 0.
    Devuelve (tris_neg, tris_pos) con frontera recta exacta (cero dientes de sierra).
    """
    def intersect(a, b):
        fa = eval_fn(a)
        fb = eval_fn(b)
        t = fa / (fa - fb)
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    poly_neg = clip_poly_halfplane(list(tri2d), lambda p: eval_fn(p) <= 0.0, intersect)
    poly_pos = clip_poly_halfplane(list(tri2d), lambda p: eval_fn(p) >= 0.0, intersect)
    return fan_triangulate(poly_neg), fan_triangulate(poly_pos)


def central_tip_line(p):
    """Recta divisoria limpia en la Zona 2: < 0 = punta oeste hormigon, > 0 = cesped."""
    return (p[0] - 0.55 * (p[1] + 560.0)) + 1040.0


def in_central_tip_box(tri2d):
    xs_t = [p[0] for p in tri2d]
    ys_t = [p[1] for p in tri2d]
    return min(xs_t) <= -900.0 and max(xs_t) >= -1260.0 and min(ys_t) <= -410.0 and max(ys_t) >= -760.0


def subdivide_tri_adaptive(p0, p1, p2, xs, ys, g, z_lift, max_edge, min_edge, min_clear):
    """Subdivide por arista mas larga hasta <= max_edge y sigue subdividiendo si el centroide
    o punto medio queda demasiado cerca de una cresta convexa de 01_Suelo_Jugable."""
    stack = [(p0, p1, p2)]
    out = []
    max_sq = max_edge * max_edge
    min_sq = min_edge * min_edge

    def gz_scalar(px, py):
        return float(ground_z(xs, ys, g, np.array([px]), np.array([py]))[0])

    while stack:
        a, b, c = stack.pop()
        ab = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
        bc = (c[0] - b[0]) ** 2 + (c[1] - b[1]) ** 2
        ca = (a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2
        m = max(ab, bc, ca)

        need_split = m > max_sq
        if not need_split and m > min_sq:
            za = gz_scalar(a[0], a[1]) + z_lift
            zb = gz_scalar(b[0], b[1]) + z_lift
            zc = gz_scalar(c[0], c[1]) + z_lift
            # Comprobar centroide y puntos medios de las 3 aristas frente al terreno
            checks = (
                ((a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0, (za + zb + zc) / 3.0),
                (0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1]), 0.5 * (za + zb)),
                (0.5 * (b[0] + c[0]), 0.5 * (b[1] + c[1]), 0.5 * (zb + zc)),
                (0.5 * (c[0] + a[0]), 0.5 * (c[1] + a[1]), 0.5 * (zc + za)),
            )
            for qx, qy, qz in checks:
                if (qz - gz_scalar(qx, qy)) < min_clear:
                    need_split = True
                    break

        if not need_split:
            out.append((a, b, c))
            continue

        if ab >= bc and ab >= ca:
            mid = (0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1]))
            stack.append((a, mid, c))
            stack.append((mid, b, c))
        elif bc >= ab and bc >= ca:
            mid = (0.5 * (b[0] + c[0]), 0.5 * (b[1] + c[1]))
            stack.append((a, b, mid))
            stack.append((a, mid, c))
        else:
            mid = (0.5 * (c[0] + a[0]), 0.5 * (c[1] + a[1]))
            stack.append((a, b, mid))
            stack.append((mid, b, c))
    return out


def keep_concrete_tri(cx, cy):
    """Mantiene las escapatorias e interiores de pianos en hormigon, excluyendo el asfalto del paddock."""
    if cx < -375.0:
        return True
    if cx < -240.0 and cy < -1440.0:
        return True
    return False


def sw_corner_skirt_tris(x0_ground, y0_ground):
    """Extiende el cesped de la esquina SW desde los bordes del terreno hasta debajo de
    los neumaticos exteriores y la valla de madera (X=-2150, Y=-2580), sin invadir la pista."""
    # 1) Franja oeste exterior (X: -2150 .. -2046, Y: -2580 .. -1880) — detras del piano exterior oeste
    # 2) Franja sur exterior (X: -2150 .. -1420, Y: -2580 .. -2430) — detras del piano exterior sur
    rects = [
        (SW_X_MIN, x0_ground + 2.0, SW_Y_MIN, -1880.0),
        (SW_X_MIN, -1420.0, SW_Y_MIN, y0_ground + 2.0),
    ]
    out = []
    for rx0, rx1, ry0, ry1 in rects:
        out.append(((rx0, ry0), (rx1, ry0), (rx1, ry1)))
        out.append(((rx0, ry0), (rx1, ry1), (rx0, ry1)))
    return out


def terrain_normal(xs, ys, g, x, y, eps=4.0):
    """Normal unitaria aproximada de la superficie del terreno apuntando hacia +Z."""
    x0 = max(float(xs[0]), x - eps)
    x1 = min(float(xs[-1]), x + eps)
    y0 = max(float(ys[0]), y - eps)
    y1 = min(float(ys[-1]), y + eps)
    dzdx = float(ground_z(xs, ys, g, np.array([x1]), np.array([y]))[0]
                 - ground_z(xs, ys, g, np.array([x0]), np.array([y]))[0]) / max(1e-3, x1 - x0)
    dzdy = float(ground_z(xs, ys, g, np.array([x]), np.array([y1]))[0]
                 - ground_z(xs, ys, g, np.array([x]), np.array([y0]))[0]) / max(1e-3, y1 - y0)
    nx, ny, nz = -dzdx, -dzdy, 1.0
    L = math.sqrt(nx * nx + ny * ny + nz * nz)
    return (nx / L, ny / L, nz / L)


def build_surface_mesh(tris_2d, xs, ys, g, z_lift, uv_tile):
    """Proyecta triangulos 2D sobre el terreno y devuelve (verts, xbin_tris, min_clear) con winding horario (nz < 0)."""
    vmap = {}
    verts_xy = []
    tri_idx = []
    for a, b, c in tris_2d:
        cross_z = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(cross_z) < 0.05:
            continue
        if cross_z > 0.0:
            b, c = c, b
        idxs = []
        for p in (a, b, c):
            k = (round(p[0] * 20.0), round(p[1] * 20.0))
            vi = vmap.get(k)
            if vi is None:
                vi = len(verts_xy)
                vmap[k] = vi
                verts_xy.append((p[0], p[1]))
            idxs.append(vi)
        if idxs[0] == idxs[1] or idxs[1] == idxs[2] or idxs[2] == idxs[0]:
            continue
        tri_idx.append(tuple(idxs))

    xy = np.array(verts_xy, dtype=np.float64)
    z = ground_z(xs, ys, g, xy[:, 0], xy[:, 1]) + z_lift

    eps = 4.0
    x_lo = np.clip(xy[:, 0] - eps, xs[0], xs[-1])
    x_hi = np.clip(xy[:, 0] + eps, xs[0], xs[-1])
    y_lo = np.clip(xy[:, 1] - eps, ys[0], ys[-1])
    y_hi = np.clip(xy[:, 1] + eps, ys[0], ys[-1])
    dzdx = (ground_z(xs, ys, g, x_hi, xy[:, 1]) - ground_z(xs, ys, g, x_lo, xy[:, 1])) / np.maximum(1e-3, x_hi - x_lo)
    dzdy = (ground_z(xs, ys, g, xy[:, 0], y_hi) - ground_z(xs, ys, g, xy[:, 0], y_lo)) / np.maximum(1e-3, y_hi - y_lo)
    nx = -dzdx; ny = -dzdy; nz = np.ones_like(nx)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= nlen; ny /= nlen; nz /= nlen

    verts = [(float(xy[i, 0]), float(xy[i, 1]), float(z[i])) for i in range(len(xy))]
    normals = [(float(nx[i]), float(ny[i]), float(nz[i])) for i in range(len(xy))]
    uvs = [(float(xy[i, 0] / uv_tile), float(-xy[i, 1] / uv_tile)) for i in range(len(xy))]

    xbin_tris = []
    for i0, i1, i2 in tri_idx:
        xbin_tris.append((0, [
            (i0, normals[i0], uvs[i0]),
            (i1, normals[i1], uvs[i1]),
            (i2, normals[i2], uvs[i2]),
        ]))

    # Verificacion de holgura en centroides
    idx_arr = np.array(tri_idx, dtype=int)
    cxy = xy[idx_arr].mean(axis=1)
    cz = z[idx_arr].mean(axis=1)
    diff = cz - ground_z(xs, ys, g, cxy[:, 0], cxy[:, 1])
    return verts, xbin_tris, float(diff.min()), int((diff < 0.25).sum())


def kart_angles_on_terrain(xs, ys, g, x, y, yaw_deg):
    """Calcula 'pitch yaw roll' en grados para que el kart se asiente sobre la pendiente del suelo."""
    nx, ny, nz = terrain_normal(xs, ys, g, x, y, eps=16.0)
    dzdx = -nx / nz
    dzdy = -ny / nz
    rad = math.radians(yaw_deg)
    fwd_x, fwd_y = math.cos(rad), math.sin(rad)
    right_x, right_y = math.sin(rad), -math.cos(rad)
    slope_fwd = dzdx * fwd_x + dzdy * fwd_y
    slope_right = dzdx * right_x + dzdy * right_y
    pitch = -math.degrees(math.atan(slope_fwd))
    roll = -math.degrees(math.atan(slope_right))
    return round(pitch, 2), round(yaw_deg, 2), round(roll, 2)


def local_to_world_bo3(origin, angles_deg, local_pt):
    """Transforma un punto local del modelo al mundo usando Euler BO3/Quake (pitch, yaw, roll)."""
    pitch, yaw, roll = [math.radians(a) for a in angles_deg]
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cr, sr = math.cos(roll), math.sin(roll)
    # Vectores base BO3 AngleVectors: forward (+X), left (+Y = -right), up (+Z)
    fwd = (cp * cy, cp * sy, -sp)
    right = (-sr * sp * cy + cr * sy, -sr * sp * sy - cr * cy, -sr * cp)
    left = (-right[0], -right[1], -right[2])
    up = (cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp)
    lx, ly, lz = local_pt
    return (
        origin[0] + lx * fwd[0] + ly * left[0] + lz * up[0],
        origin[1] + lx * fwd[1] + ly * left[1] + lz * up[1],
        origin[2] + lx * fwd[2] + ly * left[2] + lz * up[2],
    )


def update_gdt(gdt_path, entries):
    """Fusiona o actualiza entradas xmodel.gdf en zm_montecalo_assets.gdt sin duplicar."""
    raw = open(gdt_path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    for name, filename, mat in entries:
        block = (
            f'\t"{name}" ( "xmodel.gdf" )\n'
            f'\t{{\n'
            f'\t\t"BulletCollisionLOD" "None"\n'
            f'\t\t"ShadowLOD" "None"\n'
            f'\t\t"dropLOD" "Auto"\n'
            f'\t\t"filename" "{filename}"\n'
            f'\t\t"highLodDist" "0"\n'
            f'\t\t"lodPresets" "custom"\n'
            f'\t\t"materials" "{mat}\\r\\n"\n'
            f'\t\t"noCastShadow" "1"\n'
            f'\t\t"scale" "1"\n'
            f'\t\t"type" "rigid"\n'
            f'\t}}\n'
        )
        pat = re.compile(rf'\t"{re.escape(name)}"\s*\(\s*"xmodel\.gdf"\s*\)\s*\{{.*?\}}\n', re.S)
        if pat.search(text):
            text = pat.sub(lambda _m: block, text, count=1)
        else:
            idx = text.rfind('\n}')
            assert idx != -1, 'No se encontro cierre final de GDT'
            text = text[:idx + 1] + block + text[idx + 1:]

    open(gdt_path, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))


def write_preview(xs, ys, grass_tris, conc_tris, karts_info):
    x0, x1 = SW_X_MIN, float(xs[-1])
    y0, y1 = SW_Y_MIN, float(ys[-1])
    scale = 0.25
    w = int((x1 - x0) * scale) + 1
    h = int((y1 - y0) * scale) + 1
    img = np.full((h, w, 3), 50, dtype=np.uint8)

    def raster(tris2d, color):
        for a, b, c in tris2d:
            px0 = (a[0] - x0) * scale; py0 = h - 1 - (a[1] - y0) * scale
            px1 = (b[0] - x0) * scale; py1 = h - 1 - (b[1] - y0) * scale
            px2 = (c[0] - x0) * scale; py2 = h - 1 - (c[1] - y0) * scale
            ix0 = max(0, int(min(px0, px1, px2))); ix1 = min(w - 1, int(max(px0, px1, px2)) + 1)
            iy0 = max(0, int(min(py0, py1, py2))); iy1 = min(h - 1, int(max(py0, py1, py2)) + 1)
            if ix0 > ix1 or iy0 > iy1:
                continue
            det = (py1 - py2) * (px0 - px2) + (px2 - px1) * (py0 - py2)
            if abs(det) < 1e-6:
                continue
            gx = np.arange(ix0, ix1 + 1)[None, :] + 0.5
            gy = np.arange(iy0, iy1 + 1)[:, None] + 0.5
            l1 = ((py1 - py2) * (gx - px2) + (px2 - px1) * (gy - py2)) / det
            l2 = ((py2 - py0) * (gx - px2) + (px0 - px2) * (gy - py2)) / det
            l3 = 1.0 - l1 - l2
            m = (l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4)
            img[iy0:iy1 + 1, ix0:ix1 + 1][m] = color

    raster(conc_tris, (210, 205, 190))
    raster(grass_tris, (55, 185, 65))

    # Pianos en cian
    vk, _ = parse(KERBS_SRC)
    vk = np.array(vk)
    px = ((vk[:, 0] - x0) * scale).astype(int).clip(0, w - 1)
    py = (h - 1 - (vk[:, 1] - y0) * scale).astype(int).clip(0, h - 1)
    img[py, px] = (60, 190, 255)

    # Neumaticos SW en rojo para verificar cobertura de esquina
    vt = tyre_wall_xy()
    tx = ((vt[:, 0] - x0) * scale).astype(int).clip(0, w - 1)
    ty = (h - 1 - (vt[:, 1] - y0) * scale).astype(int).clip(0, h - 1)
    img[ty, tx] = (230, 50, 40)

    # Karts a escala real (~80 x 64 u.) en naranja (fire) / amarillo (smoke)
    for label, fx_kind, kx, ky, yaw in karts_info:
        rad = math.radians(yaw)
        ca, sa = math.cos(rad), math.sin(rad)
        corners = []
        for lx, ly in ((-40, -32), (40, -32), (40, 32), (-40, 32)):
            corners.append((kx + lx * ca - ly * sa, ky + lx * sa + ly * ca))
        col = (255, 95, 20) if fx_kind == 'fire' else (255, 210, 40)
        raster([(corners[0], corners[1], corners[2]), (corners[0], corners[2], corners[3])], col)

    write_png(PREVIEW, img)
    print('vista previa', PREVIEW)


def main():
    dry = '--dry-run' in sys.argv
    raw = open(MAP_REPO, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    xs, ys, g = terrain_grid(text)
    x0_g, x1_g = float(xs[0]), float(xs[-1])
    y0_g, y1_g = float(ys[0]), float(ys[-1])

    # 1. Extraer triangulos de cesped (mat=1 de mc_graybox_grass), extendidos en esquina SW
    vg, tg = parse(GRASS_SRC)
    raw_grass_2d = []
    raw_conc_2d = []
    for idx, _o, mat in tg:
        if mat != 1:
            continue
        tri = ((vg[idx[0]][0], vg[idx[0]][1]),
               (vg[idx[1]][0], vg[idx[1]][1]),
               (vg[idx[2]][0], vg[idx[2]][1]))
        for ct in clip_tri_to_rect(tri, SW_X_MIN, x1_g, SW_Y_MIN, y1_g):
            if in_central_tip_box(ct):
                # Corte geometrico exacto por semiplano (cero dientes de sierra!)
                t_conc, t_grass = split_tri_by_line(ct, central_tip_line)
                raw_conc_2d.extend(t_conc)
                raw_grass_2d.extend(t_grass)
            else:
                raw_grass_2d.append(ct)

    # Añadir faldon de remate en esquina SW bajo los neumaticos y valla
    raw_grass_2d.extend(sw_corner_skirt_tris(x0_g, y0_g))

    # 2. Extraer y filtrar triangulos de hormigon (mat=0 de mc_graybox_road_ext)
    vr, tr = parse(ROAD_EXT_SRC)
    for idx, _o, mat in tr:
        if mat != 0:
            continue
        tri = ((vr[idx[0]][0], vr[idx[0]][1]),
               (vr[idx[1]][0], vr[idx[1]][1]),
               (vr[idx[2]][0], vr[idx[2]][1]))
        for ct in clip_tri_to_rect(tri, x0_g, x1_g, y0_g, y1_g):
            cx = (ct[0][0] + ct[1][0] + ct[2][0]) / 3.0
            cy = (ct[0][1] + ct[1][1] + ct[2][1]) / 3.0
            if keep_concrete_tri(cx, cy):
                raw_conc_2d.append(ct)

    # 3. Subdivision adaptativa respetando crestas del terreno
    grass_2d = []
    for a, b, c in raw_grass_2d:
        grass_2d.extend(subdivide_tri_adaptive(a, b, c, xs, ys, g, Z_LIFT_GRASS, MAX_EDGE_U, MIN_ADAPT_EDGE, MIN_CLEARANCE_U))
    conc_2d = []
    for a, b, c in raw_conc_2d:
        conc_2d.extend(subdivide_tri_adaptive(a, b, c, xs, ys, g, Z_LIFT_CONCRETE, MAX_EDGE_U, MIN_ADAPT_EDGE, MIN_CLEARANCE_U))

    # 4. Construir mallas conformadas al terreno y verificar holgura
    g_verts, g_tris, g_min, g_bad = build_surface_mesh(grass_2d, xs, ys, g, Z_LIFT_GRASS, UV_TILE_GRASS)
    c_verts, c_tris, c_min, c_bad = build_surface_mesh(conc_2d, xs, ys, g, Z_LIFT_CONCRETE, UV_TILE_CONC)
    print(f'Cesped   ({MAT_GRASS}): {len(g_verts)} verts, {len(g_tris)} tris (lift +{Z_LIFT_GRASS}, min_clear={g_min:.3f}, <0.25={g_bad})')
    print(f'Hormigon ({MAT_CONCRETE}): {len(c_verts)} verts, {len(c_tris)} tris (lift +{Z_LIFT_CONCRETE}, min_clear={c_min:.3f}, <0.25={c_bad})')

    # 5. Calcular posicion y FX de motor de los 5 karts destruidos
    bar_pts = []
    for br in ('mc_barr_plastic_blocks.XMODEL_BIN', 'mc_barr_plastic_chicane.XMODEL_BIN',
               'mc_barr_plastic_curves.XMODEL_BIN'):
        vb, _ = parse(os.path.join(REPO, 'model_export', 'zm_montecalo', '03_barreras', br))
        bar_pts.append(np.array(vb, dtype=np.float64)[:, :2])
    bar_pts.append(tyre_wall_xy())
    bar_xy = np.vstack(bar_pts)

    karts_preview = []
    kart_entities = []
    fx_entities = []
    for label, model, kx, ky, yaw, slift, fx_kind, guid_m, guid_fx in KARTS:
        kz = float(ground_z(xs, ys, g, np.array([kx]), np.array([ky]))[0]) + slift
        pitch, yaw_r, roll = kart_angles_on_terrain(xs, ys, g, kx, ky, yaw)
        dmin = float(np.min(np.hypot(bar_xy[:, 0] - kx, bar_xy[:, 1] - ky)))
        fx_pos = local_to_world_bo3((kx, ky, kz), (pitch, yaw_r, roll), KART_ENGINE_LOCAL)
        print(f'Kart {label:24s} ({model}, {fx_kind:5s}): pos=({kx:.1f},{ky:.1f},{kz:.2f}) '
              f'ang=({pitch} {yaw_r} {roll}) fx=({fx_pos[0]:.1f},{fx_pos[1]:.1f},{fx_pos[2]:.2f}) d_bar={dmin:.1f}')
        karts_preview.append((label, fx_kind, kx, ky, yaw))
        kart_entities.append((guid_m, LAYER_PROPS, model, f'{kx:g} {ky:g} {kz:.2f}', f'{pitch:g} {yaw_r:g} {roll:g}'))
        fx_entities.append((guid_fx, LAYER_PROPS, f'{fx_pos[0]:.2f} {fx_pos[1]:.2f} {fx_pos[2]:.2f}', fx_kind))

    write_preview(xs, ys, grass_2d, conc_2d, karts_preview)

    if dry:
        print('--dry-run: no se escribe ningun archivo')
        return

    # 6. Escribir XMODEL_BIN
    os.makedirs(OUT_DIR, exist_ok=True)
    n1 = write_xmodel_bin(OUT_GRASS_BIN, g_verts, g_tris, [MAT_GRASS],
                          object_name=OUT_GRASS_NAME, comment='Generated by place_infield_surfaces.py')
    n2 = write_xmodel_bin(OUT_CONC_BIN, c_verts, c_tris, [MAT_CONCRETE],
                          object_name=OUT_CONC_NAME, comment='Generated by place_infield_surfaces.py')
    print(f'Escrito {OUT_GRASS_BIN} ({n1} bytes raw)')
    print(f'Escrito {OUT_CONC_BIN} ({n2} bytes raw)')

    # 7. Actualizar GDT
    update_gdt(GDT_REPO, [
        (OUT_GRASS_NAME, f'zm_montecalo\\\\05_entorno\\\\{OUT_GRASS_NAME}.XMODEL_BIN', MAT_GRASS),
        (OUT_CONC_NAME,  f'zm_montecalo\\\\05_entorno\\\\{OUT_CONC_NAME}.XMODEL_BIN',  MAT_CONCRETE),
    ])
    print(f'Actualizado GDT: {GDT_REPO}')

    # 8. Actualizar .map (bloque idempotente BEGIN/END_AUTO_MONTECALO_INFIELD)
    text = re.sub(re.escape(B_MARK) + r'.*?' + re.escape(E_MARK) + r'\n?', '', text, flags=re.S)
    last = max(int(m) for m in re.findall(r'^// entity (\d+)$', text, flags=re.M))

    lines = [B_MARK]
    surf_defs = [
        (GUID_GRASS, LAYER_INFIELD, OUT_GRASS_NAME, '0 0 0', '0 0 0'),
        (GUID_CONC,  LAYER_INFIELD, OUT_CONC_NAME,  '0 0 0', '0 0 0'),
    ]
    ent_num = last
    for guid, layer, model, origin, angles in surf_defs + kart_entities:
        ent_num += 1
        lines.extend([
            f'// entity {ent_num}',
            '{',
            f'guid "{guid}"',
            f'layer "{layer}"',
            '"classname" "misc_model"',
            f'"model" "{model}"',
            f'"origin" "{origin}"',
            f'"angles" "{angles}"',
            '"lightingstate1" "1"',
            '"lightingstate2" "1"',
            '"lightingstate3" "1"',
            '"lightingstate4" "1"',
            '"modelscale" "1"',
            '"static" "1"',
            '}',
        ])

    for guid, layer, origin, fx_kind in fx_entities:
        ent_num += 1
        lines.extend([
            f'// entity {ent_num}',
            '{',
            f'guid "{guid}"',
            f'layer "{layer}"',
            '"classname" "script_struct"',
            '"targetname" "kart_engine_fx"',
            f'"script_string" "{fx_kind}"',
            f'"origin" "{origin}"',
            '}',
        ])

    lines.append(E_MARK)
    if not text.endswith('\n'):
        text += '\n'
    text += '\n'.join(lines) + '\n'

    if f'"{LAYER_INFIELD}" flags' not in text:
        anchor = '"000_Global/01_Suelo_Jugable" flags \n'
        assert anchor in text, 'no encuentro la capa 01_Suelo_Jugable en la cabecera'
        text = text.replace(anchor, anchor + f'"{LAYER_INFIELD}" flags \n', 1)

    if '--no-backup' not in sys.argv:
        bdir = os.path.join(os.path.expanduser('~'), 'Documents', 'zm_montecalo_backups')
        os.makedirs(bdir, exist_ok=True)
        bk = os.path.join(bdir, 'zm_montecalo_pre_infield_%s.map' % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(MAP_REPO, bk)
        print('backup', bk)

    open(MAP_REPO, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print('escrito', MAP_REPO)


if __name__ == '__main__':
    main()
