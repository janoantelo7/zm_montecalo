"""Genera charcos, parches de asfalto humedo, microdetalles de margen, probes locales y anclajes FX.

Issue #33 — Ambientacion nocturna humeda tras la lluvia en `zm_montecalo`.

Que hace (100% idempotente):
  1. Lee la malla del terreno jugable `01_Suelo_Jugable` de `map_source/zm/zm_montecalo.map`
     (via `place_kerbs.terrain_grid` / `ground_z`), la spline de la carretera exterior
     (`north_road_geom`) y las farolas activas de `tools/fase2/fase2_config.json`.
  2. Inserta el bloque `BEGIN/END_AUTO_MONTECALO_PUDDLES_WORLD` dentro de `worldspawn`
     (capa `000_Global/04_Charcos_FX`) con decals nativos de BO3 (`mesh` con
     `contents nonColliding;` y alpha por vertice radial/organico para evitar cortes):
       - `t7_decal_grunge_water_puddle_02` (charcos reflectantes definidos)
       - `t7_decal_grunge_water_puddle_blend` (parches amplios de asfalto encharcado)
       - `t7_decal_grunge_water_stain_01` / `04` (escorrentias y manchas oscuras humedas)
       - `t7_decal_grunge_oil_stain_wet_01` / `02` / `03` (manchas humedas de aceite en boxes/karts)
  3. Inserta el bloque `BEGIN/END_AUTO_MONTECALO_PUDDLES_ENTS` al final del `.map`
     (capa `000_Global/04_Charcos_FX`) con:
       - Microdetalles nativos en margenes (`p7_foliage_leaves_dead_*`,
         `p7_rock_pebble_strip_*`, pequenos restos junto al Bar y boxes), sin colision y
         adaptados a la pendiente local.
       - 4 `reflection_probe` locales con blending suave (Bar/Recta Sur, Recta/Paddock,
         Curva Oeste/Sur, Carretera Norte) para reflejos calidos locales con paralaje real.
       - Anclajes `script_struct` (`targetname "montecalo_ambient_fx"`) para bruma/niebla
         baja rasante y motas/polillas en los conos de luz (reproducidos en `_zm_montecalo_fx.gsc`).

Uso:
  uv run --offline --with numpy python tools/entorno/gen_road_puddles_fx.py [--dry-run] [--map RUTA]
"""
import argparse
import collections
import json
import math
import os
import re
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase2'))

from place_kerbs import terrain_grid, ground_z  # noqa: E402
import place_infield_surfaces as INFIELD        # noqa: E402
import north_road_geom as NRG                   # noqa: E402
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
from xbin_mesh import parse as parse_xbin       # noqa: E402

MAP_DEFAULT = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
CFG_PATH = os.path.join(REPO, 'tools', 'fase2', 'fase2_config.json')
GRASS_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', '05_entorno', 'mc_env_infield_grass.XMODEL_BIN')
ROAD_MAIN_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', '01_graybox', 'mc_graybox_road_main.XMODEL_BIN')

LAYER = '000_Global/04_Charcos_FX'
LAYER_CLIP = '000_Global/01_Colisiones_Clip'
B_WORLD = '// === BEGIN_AUTO_MONTECALO_PUDDLES_WORLD ==='
E_WORLD = '// === END_AUTO_MONTECALO_PUDDLES_WORLD ==='
B_ENTS = '// === BEGIN_AUTO_MONTECALO_PUDDLES_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_PUDDLES_ENTS ==='

Z_LIFT_TRACK = 0.25      # u. sobre 01_Suelo_Jugable (por debajo de pianos +1.6 y concreto +0.85)
Z_LIFT_TRACK_LINE = 0.36 # u. sobre 01_Suelo_Jugable (lineas blancas de pista, debajo de cesped/hormigon/pianos)
Z_LIFT_GRASS = 0.95      # cota de mc_env_infield_grass sobre 01_Suelo_Jugable
Z_LIFT_GRASS_DECAL = 1.15 # u. sobre 01_Suelo_Jugable (+0.20 sobre mc_env_infield_grass)
Z_LIFT_NORTH_ROAD = 1.12 # u. sobre 01_Suelo_Jugable (+0.22 sobre mc_env_north_road que esta en +0.90)

# Materiales nativos BO3 verificados en gdt.db, mp_combine y zm_giant
MAT_PUDDLE = 't7_decal_grunge_water_puddle_02'
MAT_PUDDLE_BLEND = 't7_decal_grunge_water_puddle_blend'
MAT_WATER_STAIN_1 = 't7_decal_grunge_water_stain_01'
MAT_WATER_STAIN_4 = 't7_decal_grunge_water_stain_04'
MAT_OIL_WET_1 = 't7_decal_grunge_oil_stain_wet_01'
MAT_OIL_WET_2 = 't7_decal_grunge_oil_stain_wet_02'
MAT_OIL_WET_3 = 't7_decal_grunge_oil_stain_wet_03'
MAT_DIRT_EROSION = 't7_decal_grunge_dirt_erosion'
MAT_TRACK_LINE = 't7_decal_signage_street_lines_white'
MAT_FLARE_RED = 't7_metal_painted_red'

# Props nativos BO3 de margen verificados en gdt.db y prefabs oficiales
PROP_LEAVES_LG = 'p7_foliage_leaves_ivy_dead_128x64'
PROP_LEAVES_SM = 'p7_foliage_leaves_ivy_dead_32x16'
PROP_PEBBLE_16 = 'p7_rock_pebble_strip_16'
PROP_PEBBLE_32 = 'p7_rock_pebble_strip_32'
PROP_PAPER_1 = 'p7_debris_paper_sheet_01'
PROP_PAPER_2 = 'p7_debris_trash_paper_02'
PROP_PAPER_3 = 'p7_debris_trash_paper_03'
PROP_CUP_1 = 'p7_debris_trash_cup_coffee_02'

# Mechones de hierba 3D y props de escapatoria (verificados en prefabs oficiales BO3)
GRASS_TUFTS = [
    'p7_foliage_grass_tussock_green_1_sway',
    'p7_foliage_grass_tussock_green_2_sway',
    'p7_foliage_grass_tussock_green_3_sway',
    'p7_foliage_grass_tussock_green_1_dry_sway',
    'p7_foliage_grass_tussock_green_2_dry_sway',
    'p7_foliage_grass_dry_02',
    'p7_foliage_grass_dry_03',
]
PROP_KART_OVERTURNED = 'mc_prop_kart_overturned'
PROP_EXTINGUISHER = 'p7_fire_extinguisher_digital'
PROP_CRATE_LONG = 'p7_crate_wood_01'
PROP_CRATE_SHORT = 'p7_crate_wood_01_short'
PROP_CRATE_OPEN = 'p7_crate_wood_01_short_open'
PROP_CRATE_LID = 'p7_crate_wood_01_short_open_lid'
PROP_SANDBAG = 'p7_sandbag_stack_44_middle'
PROP_TIRE = 'p7_tire_rubber_worn'

FAROLA_LIGHT_LOCAL = (56.0, 0.0, 331.0)


def fm(v):
    s = f'{float(v):.3f}'.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def make_guid(prefix_hex, idx):
    assert re.fullmatch(r'[0-9A-Fa-f]{8}', prefix_hex), f'GUID prefix no hexadecimal: {prefix_hex}'
    return '{%s-%04X-11F1-9084-50BBB5EE4073}' % (prefix_hex.upper(), idx)


def local_to_world(ox, oy, oz, yaw_deg, local_xyz):
    rad = math.radians(yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    lx, ly, lz = local_xyz
    return (ox + lx * ca - ly * sa, oy + lx * sa + ly * ca, oz + lz)


def terrain_slope_angles(xs, ys, g, x, y, yaw_deg):
    """Calcula (pitch, yaw, roll) en convencion Radiant para asentar un prop plano sobre el terreno."""
    d = 12.0
    rad = math.radians(yaw_deg)
    fx, fy = math.cos(rad), math.sin(rad)
    rx, ry = math.sin(rad), -math.cos(rad)  # derecha (+X fwd, -Y right)
    zf = float(ground_z(xs, ys, g, x + fx * d, y + fy * d))
    zb = float(ground_z(xs, ys, g, x - fx * d, y - fy * d))
    zr = float(ground_z(xs, ys, g, x + rx * d, y + ry * d))
    zl = float(ground_z(xs, ys, g, x - rx * d, y - ry * d))
    pitch = -math.degrees(math.atan2(zf - zb, 2.0 * d))
    roll = -math.degrees(math.atan2(zr - zl, 2.0 * d))
    # Limitar a angulos suaves para evitar artefactos en bordes de talud
    pitch = max(-18.0, min(18.0, pitch))
    roll = max(-18.0, min(18.0, roll))
    return (pitch, yaw_deg % 360.0, roll)


def build_decal_mesh(guid, mat, cx, cy, length_u, width_v, yaw_deg, xs, ys, g,
                     z_lift=Z_LIFT_TRACK, grid_n=5, peak_alpha=225,
                     tile_uv=False, sort_layer='Water', rng=None):
    """Construye un brush `mesh` deferred decal conformado exactamente al terreno.

    Orden de vertices verificado contra `01_Suelo_Jugable` en zm_montecalo.map:
      - Cada bloque `(...)` recorre columnas `c = 0..grid_n-1` a lo largo de `+ux`
      - Los bloques `r = 0..grid_n-1` avanzan a lo largo de `-uy`
      - Normal resultante: `(-uy) x (+ux) = +Z` (hacia arriba).
    Alpha por vertice: 0 en todo el perimetro para fusion organica sin cortes rectos.
    """
    rad = math.radians(yaw_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    vx, vy = -math.sin(rad), math.cos(rad)  # +90 deg CCW -> ux x v = +Z

    half_u = length_u * 0.5
    half_v = width_v * 0.5

    # Fase organica para distorsionar ligeramente la silueta de opacidad (sin romper bordes a 0)
    p1 = rng.uniform(0, 2 * math.pi) if rng is not None else 0.0
    p2 = rng.uniform(0, 2 * math.pi) if rng is not None else 1.3
    uv_off_u = rng.uniform(0, 512.0) if (tile_uv and rng is not None) else 0.0
    uv_off_v = rng.uniform(0, 512.0) if (tile_uv and rng is not None) else 0.0

    lines = [
        '{',
        f' guid "{guid}"',
        ' mesh',
        ' {',
        f' layer "{LAYER}"',
        ' contents nonColliding;',
        ' toolFlags;',
        f'  {mat}',
        '  lightmap_gray',
        f'  {grid_n} {grid_n} 0 8',
    ]

    for r in range(grid_n):
        # r=0 -> +half_v, r=grid_n-1 -> -half_v (avanza en -v)
        tv = 1.0 - 2.0 * (r / float(grid_n - 1))  # +1 .. -1
        lv = tv * half_v
        lines.append('  (')
        for c in range(grid_n):
            # c=0 -> -half_u, c=grid_n-1 -> +half_u (avanza en +u)
            tu = -1.0 + 2.0 * (c / float(grid_n - 1))  # -1 .. +1
            lu = tu * half_u

            wx = cx + lu * ux + lv * vx
            wy = cy + lu * uy + lv * vy
            wz = float(ground_z(xs, ys, g, wx, wy)) + z_lift

            # Alpha radial suave con ligera modulacion organica (siempre 0 en bordes del patch)
            if r == 0 or r == grid_n - 1 or c == 0 or c == grid_n - 1:
                alpha = 0
            else:
                dist = math.hypot(tu, tv)
                # Modulacion suave de radio para romper simetria ovalada
                ang = math.atan2(tv, tu)
                rad_mod = 1.0 + 0.16 * math.sin(2.0 * ang + p1) + 0.10 * math.cos(3.0 * ang + p2)
                d_eff = dist / max(0.5, rad_mod)
                falloff = max(0.0, 1.0 - d_eff * d_eff)
                falloff = falloff ** 0.75
                alpha = int(round(max(18, min(255, peak_alpha * falloff))))

            if tile_uv:
                # 8 texels por unidad (mismo estandar que 01_Suelo_Jugable y mp_combine)
                u_tex = (lu + half_u) * 8.0 + uv_off_u
                v_tex = -(lv + half_v) * 8.0 - uv_off_v
                lmu = u_tex / 1024.0
                lmv = v_tex / 1024.0
            else:
                # Mapeo 0..1024 completo sobre el decal
                u_tex = (c / float(grid_n - 1)) * 1024.0
                v_tex = -(r / float(grid_n - 1)) * 1024.0
                lmu = (c / float(grid_n - 1)) * 8.0
                lmv = -(r / float(grid_n - 1)) * 8.0

            lines.append(
                f'\tv {fm(wx)} {fm(wy)} {fm(wz)} c 255 255 255 {alpha} '
                f't {fm(u_tex)} {fm(v_tex)} {fm(lmu)} {fm(lmv)}'
            )
        lines.append('  )')

    lines.extend([
        f'  decalLayerSort "{sort_layer}"',
        '  decalEditorSort -1',
        ' }',
        '}',
    ])
    return '\n'.join(lines)


def build_misc_model(ent_idx, guid, model, x, y, z, angles, scale=1.0):
    lines = [
        f'// entity {ent_idx}',
        '{',
        f'guid "{guid}"',
        f'layer "{LAYER}"',
        '"classname" "misc_model"',
        f'"model" "{model}"',
        f'"origin" "{fm(x)} {fm(y)} {fm(z)}"',
        f'"angles" "{fm(angles[0])} {fm(angles[1])} {fm(angles[2])}"',
    ]
    if abs(scale - 1.0) > 1e-3:
        lines.append(f'"modelscale" "{fm(scale)}"')
    lines.append('}')
    return '\n'.join(lines)


def build_fx_struct(ent_idx, guid, x, y, z, fx_kind, yaw_deg=0.0):
    return '\n'.join([
        f'// entity {ent_idx}',
        '{',
        f'guid "{guid}"',
        f'layer "{LAYER}"',
        '"classname" "script_struct"',
        '"targetname" "montecalo_ambient_fx"',
        f'"script_string" "{fx_kind}"',
        f'"origin" "{fm(x)} {fm(y)} {fm(z)}"',
        f'"angles" "0 {fm(yaw_deg % 360.0)} 0"',
        '}',
    ])


def build_oriented_box_brush(guid, layer, mat, cx, cy, z0, z1, hx, hy, yaw_deg, non_colliding=False):
    """Construye un brush convexo orientado en XY (clip para NavMesh o detalle pequeno).
    En formato .map de BO3, (p1-p0) x (p2-p0) apunta HACIA EL INTERIOR del brush.
    """
    rad = math.radians(yaw_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    vx, vy = -math.sin(rad), math.cos(rad)
    cz = 0.5 * (z0 + z1)
    center = (cx, cy, cz)

    def pt(su, sv, z):
        return (cx + su * hx * ux + sv * hy * vx, cy + su * hx * uy + sv * hy * vy, z)

    # 8 esquinas
    b00, b10, b11, b01 = pt(-1, -1, z0), pt(1, -1, z0), pt(1, 1, z0), pt(-1, 1, z0)
    t00, t10, t11, t01 = pt(-1, -1, z1), pt(1, -1, z1), pt(1, 1, z1), pt(-1, 1, z1)

    raw_faces = [
        (b00, b10, b11),  # abajo
        (t00, t01, t11),  # arriba
        (b00, b01, t01),  # -u
        (b10, t10, t11),  # +u
        (b00, t00, t10),  # -v
        (b01, b11, t11),  # +v
    ]

    lines = ['{', f' guid "{guid}"', f' layer "{layer}"']
    if non_colliding:
        lines.append(' contents nonColliding;')
    for p0, p1, p2 in raw_faces:
        ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        bx, by, bz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx = ay * bz - az * by
        ny = az * bx - ax * bz
        nz = ax * by - ay * bx
        inward = nx * (center[0] - p0[0]) + ny * (center[1] - p0[1]) + nz * (center[2] - p0[2])
        if inward < 0:
            p1, p2 = p2, p1
        lines.append(
            f' ( {fm(p0[0])} {fm(p0[1])} {fm(p0[2])} ) '
            f'( {fm(p1[0])} {fm(p1[1])} {fm(p1[2])} ) '
            f'( {fm(p2[0])} {fm(p2[1])} {fm(p2[2])} ) '
            f'{mat} 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'
        )
    lines.append('}')
    return '\n'.join(lines)


def build_point_light(ent_idx, guid, name, x, y, z, color, radius, stops):
    """Luz puntual calibrada para zm_factory (falloffdistance=12, bulbRadius=0.01, sin culling)."""
    return '\n'.join([
        f'// entity {ent_idx}',
        '{',
        f'guid "{guid}"',
        f'layer "{LAYER}"',
        '"classname" "light"',
        '"PRIMARY_NOSHADOWMAP" "1"',
        f'"_color" "{color}"',
        '"animmode" "loop"',
        '"animscale" "1"',
        '"bulbRadius" "0.01"',
        '"def" "white_light"',
        '"dirSpan" "100 100 100"',
        '"exploderFade" "1"',
        f'"name" "{name}"',
        f'"origin" "{fm(x)} {fm(y)} {fm(z)}"',
        f'"radius" "{int(radius)}"',
        '"shadowUpdate" "Never"',
        f'"stops" "{fm(stops)}"',
        '"ENABLE_FALLOFF" "1"',
        '"PRIMARY_TYPE" "PRIMARY_OMNI"',
        '"client_server" "ClientSide"',
        '"def_tile" "1 1"',
        '"excludeDedicated" "Off"',
        '"falloffdistance" "12"',
        '"far_edge" "0.95"',
        '"lightingstate1" "1"',
        '"lightingstate2" "1"',
        '"lightingstate3" "1"',
        '"lightingstate4" "1"',
        '"penumbraRadius" "1.5"',
        '"roundness" "0.5"',
        '"shadowmapScale" "1"',
        '"superellipse" "0.75 1 0.75 1"',
        '"volumetricSampleCount" "1"',
        '"spawnflags" "82"',
        '}',
    ])


def build_reflection_probe(ent_idx, guid, name, x, y, z, size_max, size_min,
                           radius=1200, blend='96 96 64'):
    return '\n'.join([
        f'// entity {ent_idx}',
        '{',
        f'guid "{guid}"',
        f'layer "{LAYER}"',
        '"classname" "reflection_probe"',
        '"ao_power" "2"',
        '"ao_range" "16"',
        '"ao_strength_double_sided" "0.2"',
        '"exploderFade" "1"',
        f'"origin" "{fm(x)} {fm(y)} {fm(z)}"',
        f'"radius" "{int(radius)}"',
        '"resolution" "3x"',
        '"adaptive_quality_boost" "Off"',
        '"ao_strength" "1"',
        f'"blend_maxs" "{blend}"',
        f'"blend_mins" "{blend}"',
        '"box" "1"',
        '"client_server" "ClientSide"',
        '"debugColor" "0.3 0.75 1"',
        '"grid_density" "0"',
        '"high_detail" "1"',
        '"in_play_space" "1"',
        '"inpaint_occluded_rays" "1"',
        f'"name" "{name}"',
        '"placement_offset" "72"',
        f'"size_max" "{size_max}"',
        f'"size_min" "{size_min}"',
        '}',
    ])


def collect_puddle_specs(pts, tang, out_n, s_cum, rng):
    """Define los charcos y parches humedos en pista, pianos, terraza del Bar, boxes y carretera."""
    specs = []
    # Formato: (cx, cy, length_u, width_v, yaw_deg, mat, z_lift, grid_n, peak_alpha, tile_uv, sort_layer)

    # --- 1) Terraza del Bar y Zona de Salida (start_zone) ---
    bar_track = [
        # Delante del Bar / acceso sur y guardarrail
        (1920, -1310, 210, 145,  14, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 235, False, 'Water'),
        (2120, -1355, 260, 175, -18, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 200, True,  'Water'),
        (1690, -1415, 225, 140,  22, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 230, False, 'Water'),
        (1520, -1580, 290, 165,  18, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 210, True,  'Water'),
        (1810, -1525, 180, 120, -12, MAT_WATER_STAIN_1,Z_LIFT_TRACK, 5, 195, False, 'Grunge'),
        (1340, -1540, 205, 130,  15, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 225, False, 'Water'),
        (1570, -1040, 215, 145, -28, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 220, False, 'Water'),
        (1405,  -845, 240, 155,  12, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 195, True,  'Water'),
    ]
    specs.extend(bar_track)

    # --- 2) Recta Sur / Meta y borde del quitamiedos ---
    recta_sur = [
        (1060, -1720, 245, 150,  16, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 235, False, 'Water'),
        ( 710, -1840, 285, 165,  17, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 205, True,  'Water'),
        ( 440, -1935, 210, 135,  21, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 230, False, 'Water'),
        (  90, -2035, 260, 155,  14, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 200, True,  'Water'),
        (-280, -2140, 220, 140,  12, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 235, False, 'Water'),
        (-690, -2215, 275, 160,   9, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 205, True,  'Water'),
        (-1040,-2255, 215, 140,   6, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 230, False, 'Water'),
        ( 520, -1740, 175, 115,  16, MAT_WATER_STAIN_4,Z_LIFT_TRACK, 5, 185, False, 'Grunge'),
    ]
    specs.extend(recta_sur)

    # --- 3) Curva Sur / Curva Oeste junto a los pianos ---
    curva_oeste = [
        (-1380, -2215, 250, 155,  28, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 240, False, 'Water'),
        (-1685, -2040, 280, 165,  52, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 215, True,  'Water'),
        (-1830, -1710, 230, 145,  78, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 235, False, 'Water'),
        (-1845, -1350, 265, 155,  88, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 210, True,  'Water'),
        (-1815, -1010, 220, 135,  96, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 230, False, 'Water'),
        (-1745,  -660, 255, 150, 112, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 205, True,  'Water'),
        (-1520,  -415, 225, 145, 142, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 235, False, 'Water'),
        (-1410, -1580, 195, 130, -40, MAT_WATER_STAIN_1,Z_LIFT_TRACK, 5, 190, False, 'Grunge'),
        (-1120, -1755, 225, 145, -25, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 225, False, 'Water'),
    ]
    specs.extend(curva_oeste)

    # --- 4) Recta Norte / Meta (recta_meta_zone) junto a pianos y muro ---
    recta_norte = [
        (-1180,  -365, 260, 150,  -8, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 205, True,  'Water'),
        ( -780,  -425, 215, 135, -11, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 235, False, 'Water'),
        ( -360,  -470, 275, 160, -12, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 210, True,  'Water'),
        (  110,  -530, 220, 140, -13, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 235, False, 'Water'),
        (  560,  -605, 265, 155, -14, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 205, True,  'Water'),
        (  960,  -690, 215, 140, -15, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 230, False, 'Water'),
        (  310,  -430, 190, 125, -12, MAT_WATER_STAIN_4,Z_LIFT_TRACK, 5, 190, False, 'Grunge'),
    ]
    specs.extend(recta_norte)

    # --- 5) Paddock / Boxes / Carpas / Chicane central (charcos + manchas humedas de aceite) ---
    paddock_boxes = [
        ( 660, -1260, 235, 150,  -12, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 230, False, 'Water'),
        ( 420, -1210, 260, 165,   15, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 200, True,  'Water'),
        ( 160, -1280, 210, 135,  -18, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 225, False, 'Water'),
        (-160, -1370, 240, 150,   24, MAT_PUDDLE_BLEND, Z_LIFT_TRACK, 7, 205, True,  'Water'),
        (-540, -1430, 220, 140,  -15, MAT_PUDDLE,       Z_LIFT_TRACK, 5, 230, False, 'Water'),
        ( 590, -1085, 145, 115,   32, MAT_OIL_WET_1,    Z_LIFT_TRACK, 5, 215, False, 'Grunge'),
        ( 285, -1165, 135, 105,  -48, MAT_OIL_WET_2,    Z_LIFT_TRACK, 5, 210, False, 'Grunge'),
        ( 495, -1355, 140, 110,   65, MAT_OIL_WET_3,    Z_LIFT_TRACK, 5, 200, False, 'Grunge'),
        (-420, -1120, 160, 120,  -22, MAT_OIL_WET_1,    Z_LIFT_TRACK, 5, 195, False, 'Grunge'),
        ( 930, -1160, 205, 135,   10, MAT_WATER_STAIN_1,Z_LIFT_TRACK, 5, 190, False, 'Grunge'),
    ]
    specs.extend(paddock_boxes)

    # --- 6) Carretera exterior norte-oeste (a lo largo de north_road_geom) ---
    total_s = float(s_cum[-1])
    # Evitar los dos bloqueos extremos (s < 260 coches, s > total_s - 240 troncos)
    road_samples = [
        ( 420, -52, 230, 130, MAT_PUDDLE,        235, False, 'Water'),
        ( 790,  48, 285, 150, MAT_PUDDLE_BLEND,  210, True,  'Water'),
        (1180, -45, 220, 125, MAT_PUDDLE,        230, False, 'Water'),
        (1560,  55, 260, 145, MAT_PUDDLE_BLEND,  205, True,  'Water'),
        (1950, -55, 235, 135, MAT_PUDDLE,        235, False, 'Water'),
        (2380,  42, 270, 145, MAT_PUDDLE_BLEND,  210, True,  'Water'),
        (2820, -48, 225, 130, MAT_PUDDLE,        235, False, 'Water'),
        (3250,  50, 260, 140, MAT_PUDDLE_BLEND,  205, True,  'Water'),
        (3680, -40, 220, 125, MAT_PUDDLE,        230, False, 'Water'),
        (4120,  48, 255, 140, MAT_PUDDLE_BLEND,  205, True,  'Water'),
        (4560, -45, 215, 125, MAT_PUDDLE,        230, False, 'Water'),
        (4980,  40, 240, 135, MAT_WATER_STAIN_1, 195, False, 'Grunge'),
        (1720,  15, 145, 105, MAT_OIL_WET_2,     205, False, 'Grunge'),
    ]
    for s_val, lat_off, l_u, w_v, mat, peak_a, tile_uv, sort_l in road_samples:
        if s_val < 250.0 or s_val > total_s - 230.0:
            continue
        xy, tg, on = NRG.eval_at_s(pts, tang, out_n, s_cum, s_val)
        cx = float(xy[0] + on[0] * lat_off)
        cy = float(xy[1] + on[1] * lat_off)
        yaw = math.degrees(math.atan2(tg[1], tg[0])) + float(rng.uniform(-12.0, 12.0))
        grid_n = 7 if tile_uv else 5
        specs.append((cx, cy, l_u, w_v, yaw, mat, Z_LIFT_NORTH_ROAD, grid_n, peak_a, tile_uv, sort_l))

    # --- 7) Parches de tierra/erosion y charcos suaves en bordes de escapatorias de hierba ---
    grass_runoff_decals = [
        # Escapatoria principal Z1 (transicion asfalto sur -> hierba y alrededor del kart/cajas)
        ( 565, -1625, 195, 115,  15, MAT_DIRT_EROSION,  Z_LIFT_GRASS_DECAL, 5, 185, False, 'Grunge'),
        ( 425, -1660, 210, 120,  16, MAT_DIRT_EROSION,  Z_LIFT_GRASS_DECAL, 5, 195, False, 'Grunge'),
        ( 285, -1685, 185, 110,  18, MAT_DIRT_EROSION,  Z_LIFT_GRASS_DECAL, 5, 180, False, 'Grunge'),
        ( 465, -1585, 165, 105,  12, MAT_PUDDLE,        Z_LIFT_GRASS_DECAL, 5, 195, False, 'Water'),
        ( 350, -1565, 155,  95, -15, MAT_WATER_STAIN_1, Z_LIFT_GRASS_DECAL, 5, 175, False, 'Grunge'),
        # Triangulo central Z2 (parche de tierra junto al kart humeante)
        (-865,  -635, 185, 120, -20, MAT_DIRT_EROSION,  Z_LIFT_GRASS_DECAL, 5, 180, False, 'Grunge'),
    ]
    specs.extend(grass_runoff_decals)

    return specs


def collect_runoff_scene(xs, ys, g):
    """Escena narrativa de la escapatoria principal Z1 (ref. 1 + ref. 2) y toques ligeros en Z2/Z5.

    Devuelve: (models, clips, flare_brushes, flare_lights, flare_fx_structs)
      - Centro de la escapatoria Z1 despejado para entrenar/cruzar.
      - Borde derecho (norte, junto a pianos/PaP): 2 pilas de sacos + 3 cajas de armas + tapa + bengala roja.
      - Fondo-derecha: kart volcado + extintor tumbado hacia el kart ardiendo + 3 neumaticos sueltos.
    """
    models = []  # (model, x, y, z, (pitch, yaw, roll), scale)
    clips = []   # (cx, cy, z0, z1, hx, hy, yaw_deg)
    flare_brushes = []
    flare_lights = []
    flare_fx = []

    def gz(x, y):
        return float(ground_z(xs, ys, g, x, y)) + Z_LIFT_GRASS

    # 1) Kart volcado (mc_prop_kart_overturned, pivote Z=0 en el suelo, 6035 verts) ligeramente retrasado al borde norte
    kx, ky = 360.0, -1538.0
    kz = gz(kx, ky)
    models.append((PROP_KART_OVERTURNED, kx, ky, kz, terrain_slope_angles(xs, ys, g, kx, ky, 128.0), 1.0))
    clips.append((kx, ky, kz - 8.0, kz + 46.0, 42.0, 30.0, 128.0))

    # 2) Extintor tumbado en el suelo entre el kart ardiendo (220,-1620) y el kart volcado (360,-1538)
    ex, ey = 292.0, -1575.0
    ez = gz(ex, ey)
    models.append((PROP_EXTINGUISHER, ex, ey, ez + 5.5, (90.0, 62.0, 0.0), 1.0))

    # 3) Cajas de armas de madera + tapa + 2 pilas de sacos pegadas al borde norte (derecho en la vista)
    # Direccion del piano norte en X=450..630: yaw ~ 166 deg (-14 deg)
    # Sacos traseros (p7_sandbag_stack_44_middle tiene lado largo en Y -> yaw_off = -90 -> 76 deg)
    for sx, sy, syaw in ((502.0, -1506.0, 76.0), (558.0, -1520.0, 76.0)):
        sz = gz(sx, sy)
        sp, syw, sr = terrain_slope_angles(xs, ys, g, sx, sy, syaw)
        models.append((PROP_SANDBAG, sx, sy, sz - 0.5, (sp, syw, sr), 0.92))

    # Caja larga + caja corta base + caja corta abierta apilada + tapa apoyada
    c1x, c1y = 548.0, -1536.0
    c1z = gz(c1x, c1y)
    models.append((PROP_CRATE_LONG, c1x, c1y, c1z, terrain_slope_angles(xs, ys, g, c1x, c1y, 166.0), 0.72))

    c2x, c2y = 496.0, -1524.0
    c2z = gz(c2x, c2y)
    models.append((PROP_CRATE_SHORT, c2x, c2y, c2z, terrain_slope_angles(xs, ys, g, c2x, c2y, 158.0), 0.82))
    # Caja abierta encima de la caja corta
    models.append((PROP_CRATE_OPEN, c2x + 2.0, c2y - 1.0, c2z + 25.0, (0.0, 172.0, 0.0), 0.68))
    # Tapa suelta apoyada en el suelo junto a la caja
    lidx, lidy = 516.0, -1546.0
    models.append((PROP_CRATE_LID, lidx, lidy, gz(lidx, lidy) + 1.5, (12.0, 146.0, 0.0), 0.72))

    # Clip unico limpio para NavMesh envolviendo cajas + sacos (sin molestar al pasillo central)
    cz_mid = gz(526.0, -1524.0)
    clips.append((526.0, -1524.0, cz_mid - 8.0, cz_mid + 56.0, 58.0, 28.0, 166.0))

    # 4) Bengala roja encendida delante de las cajas de armas
    fx, fy = 518.0, -1566.0
    fz = gz(fx, fy)
    # Cilindro/prisma fino fisico rojo (nonColliding para no trabar al jugador)
    flare_brushes.append((fx, fy, fz, fz + 2.6, 5.2, 1.3, 38.0))
    # Luz roja puntual suave calibrada a zm_factory (refleja en cajas, pianos y charcos)
    flare_lights.append(('runoff_flare_red_light', fx + 3.5, fy + 2.5, fz + 10.5, '1.0 0.14 0.08', 180, 8.4))
    # FX de chispas y columna fina de humo en la punta de la bengala
    flare_fx.append((fx + 4.2, fy + 3.2, fz + 2.0, 'flare_embers', 38.0))
    flare_fx.append((fx + 4.2, fy + 3.2, fz + 4.0, 'flare_smoke', 38.0))

    # OJO: los neumaticos salen de pie; ejecutar despues place_ambientacion.py, que los tumba.
    # 5) 3 neumaticos sueltos (p7_tire_rubber_worn) junto a bordes norte/kart volcado
    for tx, ty, tp, tyaw, tr, dz in (
        (270.0, -1518.0,  0.0,  22.0,  0.0, 0.0),
        (422.0, -1496.0,  0.0, 115.0,  0.0, 0.0),
        (440.0, -1504.0, 24.0, 162.0,  0.0, 3.5),
    ):
        models.append((PROP_TIRE, tx, ty, gz(tx, ty) + dz, (tp, tyaw, tr), 0.92))

    # 6) Toques ligeros en las otras dos islas de cesped (Z2 triangulo y Z5 esquina SW, sin colision)
    for tx, ty, tyaw in ((-830.0, -585.0, 35.0), (-925.0, -645.0, 140.0), (-1860.0, -2255.0, 18.0), (-1965.0, -2340.0, 85.0)):
        models.append((PROP_TIRE, tx, ty, gz(tx, ty), terrain_slope_angles(xs, ys, g, tx, ty, tyaw), 0.90))
    z2ex, z2ey = -855.0, -635.0
    models.append((PROP_EXTINGUISHER, z2ex, z2ey, gz(z2ex, z2ey) + 5.5, (90.0, 145.0, 0.0), 1.0))

    # 7) Colision solida (clip limpio) para los 5 karts destruidos sin rueda de place_infield_surfaces.KARTS
    for _lbl, _mdl, dkx, dky, dkyaw, surf_lift, _fk, _gm, _gfx in INFIELD.KARTS:
        dkz = float(ground_z(xs, ys, g, dkx, dky)) + surf_lift
        clips.append((dkx, dky, dkz - 8.0, dkz + 34.0, 39.0, 32.0, dkyaw))

    return models, clips, flare_brushes, flare_lights, flare_fx


def build_track_limit_lines(xs, ys, g):
    """Extrae los bordes reales de pista de mc_graybox_road_main.XMODEL_BIN y genera cintas `mesh`
    de linea blanca pintada (`t7_decal_signage_street_lines_white`) conformadas sobre 01_Suelo_Jugable.

    Convencion de UV verificada en mp_combine_vista.map (V = -131.072 .. -900.098, alpha = 195).
    """
    if not os.path.exists(ROAD_MAIN_BIN):
        return []
    verts, tris = parse_xbin(ROAD_MAIN_BIN)
    v = np.asarray(verts, dtype=np.float64)

    # Soldar vertices compartidos en XY (0.5 u.)
    q = np.round(v[:, :2] * 2.0).astype(np.int64)
    vid = {}
    remap = np.empty(len(v), dtype=np.int64)
    inv = {}
    for i, key in enumerate(map(tuple, q)):
        if key not in vid:
            vid[key] = len(vid)
            inv[vid[key]] = v[i, :2]
        remap[i] = vid[key]

    edge_owners = collections.defaultdict(list)
    for tri_verts, _mat_i, _ in tris:
        a, b, c = int(remap[tri_verts[0]]), int(remap[tri_verts[1]]), int(remap[tri_verts[2]])
        if a == b or b == c or c == a:
            continue
        for u, w, opp in ((a, b, c), (b, c, a), (c, a, b)):
            edge_owners[(min(u, w), max(u, w))].append((u, w, opp))

    # Aristas frontera dirigidas para que el interior del asfalto quede siempre a la IZQUIERDA (u -> w)
    dir_edges = []
    out_adj = collections.defaultdict(list)
    for _key, owners in edge_owners.items():
        if len(owners) != 1:
            continue
        u, w, opp = owners[0]
        pu, pw, po = inv[u], inv[w], inv[opp]
        # Si (pw - pu) x (po - pu) < 0, el interior esta a la derecha -> invertir a (w -> u)
        cross_z = (pw[0] - pu[0]) * (po[1] - pu[1]) - (pw[1] - pu[1]) * (po[0] - pu[0])
        if cross_z < 0:
            u, w = w, u
        # Filtrar bordes de la explanada abierta del Bar al este (como en la foto aerea de referencia)
        mid = 0.5 * (inv[u] + inv[w])
        if mid[0] > 1680.0 and mid[1] > -1360.0:
            continue
        dir_edges.append((u, w))
        out_adj[u].append(w)

    # Trazar cadenas dirigidas continuas (elgiendo el giro mas suave en cruces de grado 4)
    used = set()
    chains = []
    for u0, w0 in dir_edges:
        if (u0, w0) in used:
            continue
        chain = [u0, w0]
        used.add((u0, w0))
        while True:
            cur = chain[-1]
            prev = chain[-2]
            cands = [nxt for nxt in out_adj.get(cur, []) if (cur, nxt) not in used]
            if not cands:
                break
            if len(cands) == 1:
                nxt = cands[0]
            else:
                d_in = inv[cur] - inv[prev]
                dn = np.linalg.norm(d_in)
                d_in = d_in / max(dn, 1e-9)
                best_dot, nxt = -2.0, cands[0]
                for c_id in cands:
                    d_out = inv[c_id] - inv[cur]
                    d_out = d_out / max(np.linalg.norm(d_out), 1e-9)
                    dp = float(d_in[0] * d_out[0] + d_in[1] * d_out[1])
                    if dp > best_dot:
                        best_dot, nxt = dp, c_id
            used.add((cur, nxt))
            chain.append(nxt)
            if nxt == chain[0]:
                break
        # Descartar lazos muy cortos (hueco del portico de meta o muescas pequenas < 1100 u.)
        pts_c = [inv[k] for k in chain]
        total_len = sum(float(np.linalg.norm(pts_c[k + 1] - pts_c[k])) for k in range(len(pts_c) - 1))
        if total_len < 1100.0:
            continue
        chains.append(pts_c)

    # Subdividir segmentos largos (<= 18 u.) para conformacion suave al terreno y emitir meshes 2 x N
    INSET_OUT = 2.0   # borde exterior de la linea (hacia afuera del asfalto)
    INSET_IN = 9.5    # borde interior de la linea (7.5 u. ~ 19 cm de ancho)
    MAX_SEG = 18.0
    MAX_COLS = 32
    ALPHA = 195

    meshes = []
    mesh_idx = 0
    for pts_c in chains:
        closed = float(np.linalg.norm(pts_c[0] - pts_c[-1])) < 1.0
        sub = [pts_c[0]]
        for k in range(len(pts_c) - 1):
            a, b = pts_c[k], pts_c[k + 1]
            L = float(np.linalg.norm(b - a))
            if L < 0.5:
                continue
            steps = max(1, int(math.ceil(L / MAX_SEG)))
            for s_i in range(1, steps + 1):
                sub.append(a + (b - a) * (s_i / float(steps)))

        m = len(sub)
        if m < 3:
            continue

        # Calcular normales interiores (izquierda de la tangente) suavizadas con miter acotado
        row_in = []   # Row 0 (mas hacia el interior del asfalto = izquierda)
        row_out = []  # Row 1 (mas hacia el borde = derecha) -> (Row1 - Row0) x tangente = +Z!
        s_arc = [0.0]
        for k in range(1, m):
            s_arc.append(s_arc[-1] + float(np.linalg.norm(sub[k] - sub[k - 1])))

        for k in range(m):
            if k == 0:
                p_prev = sub[-2] if closed else sub[0]
                p_next = sub[1]
            elif k == m - 1:
                p_prev = sub[-2]
                p_next = sub[1] if closed else sub[-1]
            else:
                p_prev = sub[k - 1]
                p_next = sub[k + 1]

            d1 = sub[k] - p_prev
            d2 = p_next - sub[k]
            l1, l2 = float(np.linalg.norm(d1)), float(np.linalg.norm(d2))
            if l1 > 1e-6 and l2 > 1e-6:
                t1 = d1 / l1
                t2 = d2 / l2
                n1 = np.array([-t1[1], t1[0]])
                n2 = np.array([-t2[1], t2[0]])
                nb = n1 + n2
                nbl = float(np.linalg.norm(nb))
                if nbl > 1e-4:
                    nb = nb / nbl
                    denom = max(0.65, float(nb[0] * n1[0] + nb[1] * n1[1]))
                    miter = min(1.5, 1.0 / denom)
                    n_vec = nb * miter
                else:
                    n_vec = n1
            elif l2 > 1e-6:
                t2 = d2 / l2
                n_vec = np.array([-t2[1], t2[0]])
            else:
                t1 = d1 / max(l1, 1e-6)
                n_vec = np.array([-t1[1], t1[0]])

            pi = sub[k] + n_vec * INSET_IN
            po = sub[k] + n_vec * INSET_OUT
            zi = float(ground_z(xs, ys, g, pi[0], pi[1])) + Z_LIFT_TRACK_LINE
            zo = float(ground_z(xs, ys, g, po[0], po[1])) + Z_LIFT_TRACK_LINE
            row_in.append((float(pi[0]), float(pi[1]), zi, s_arc[k]))
            row_out.append((float(po[0]), float(po[1]), zo, s_arc[k]))

        # Trocear en cintas de <= MAX_COLS columnas (con 1 vertice solapado para continuidad exacta)
        start = 0
        while start < m - 1:
            end = min(m, start + MAX_COLS)
            if end - start < 2:
                break
            mesh_idx += 1
            guid = make_guid('D3360001', mesh_idx)
            cols = end - start
            ml = [
                f'// auto_track_line {mesh_idx}',
                '{',
                f' guid "{guid}"',
                ' mesh',
                ' {',
                f' layer "{LAYER}"',
                ' contents nonColliding;',
                ' toolFlags;',
                f'  {MAT_TRACK_LINE}',
                '  lightmap_gray',
                f'  2 {cols} 0 8',
                '  (',
            ]
            for x, y, z, sa in row_in[start:end]:
                u_t = sa * 6.0
                ml.append(f'\tv {fm(x)} {fm(y)} {fm(z)} c 255 255 255 {ALPHA} t {fm(u_t)} -131.072 {fm(u_t/1024.0)} -0.128')
            ml.append('  )')
            ml.append('  (')
            for x, y, z, sa in row_out[start:end]:
                u_t = sa * 6.0
                ml.append(f'\tv {fm(x)} {fm(y)} {fm(z)} c 255 255 255 {ALPHA} t {fm(u_t)} -900.098 {fm(u_t/1024.0)} -0.879')
            ml.extend([
                '  )',
                '  decalLayerSort "Signage - Old"',
                '  decalEditorSort -1',
                ' }',
                '}',
            ])
            meshes.append('\n'.join(ml))
            if end == m:
                break
            start = end - 1

    return meshes


def collect_grass_tufts(xs, ys, g, rng):
    """Muestrea mechones 3D nativos estrictamente sobre los poligonos reales de mc_env_infield_grass."""
    if not os.path.exists(GRASS_BIN):
        return []
    verts, _ = parse_xbin(GRASS_BIN)
    v = np.asarray(verts, dtype=np.float64)

    # Zonas de exclusion (karts, cajas, bengala y pasillo central limpio de Z1)
    exclusions = [
        (220.0, -1620.0, 62.0),   # kart ardiendo Z1
        (360.0, -1538.0, 58.0),   # kart volcado Z1
        (526.0, -1524.0, 74.0),   # cajas + sacos Z1
        (518.0, -1566.0, 34.0),   # bengala Z1
        (292.0, -1575.0, 26.0),   # extintor Z1
        (-880.0, -610.0, 62.0),   # kart Z2
        (-1920.0, -2300.0, 62.0), # kart Z5
    ]

    islands = [
        # (name, x0, x1, y0, y1, target_count, min_spacing, keep_center_clear)
        ('Z1',  -80.0,  685.0, -1820.0, -1465.0, 26, 48.0, True),
        ('Z2', -1380.0, -320.0, -1080.0, -420.0, 22, 58.0, False),
        ('Z5', -2550.0, -1150.0, -2540.0, -1650.0, 28, 85.0, False),
    ]

    out = []  # (model, x, y, z, angles, scale)
    for name, x0, x1, y0, y1, target_n, min_d, keep_center in islands:
        mask = (v[:, 0] >= x0) & (v[:, 0] <= x1) & (v[:, 1] >= y0) & (v[:, 1] <= y1)
        pts_i = v[mask]
        if len(pts_i) == 0:
            continue
        order = rng.permutation(len(pts_i))
        placed = []
        for idx in order:
            if len(placed) >= target_n:
                break
            px, py = float(pts_i[idx, 0]), float(pts_i[idx, 1])
            # Evitar el borde extremo (para que los mechones no invadan el asfalto)
            if name == 'Z1' and keep_center:
                # Dejar una franja central pisada mas abierta (mas mechones en margenes/bordes)
                if 280.0 < px < 610.0 and -1620.0 < py < -1575.0 and rng.rand() < 0.72:
                    continue
            if any(math.hypot(px - ex, py - ey) < er for ex, ey, er in exclusions):
                continue
            if any(math.hypot(px - qx, py - qy) < min_d for qx, qy in placed):
                continue
            placed.append((px, py))
            model = GRASS_TUFTS[int(rng.randint(0, len(GRASS_TUFTS)))]
            yaw = float(rng.uniform(0.0, 360.0))
            sc = float(rng.uniform(0.68, 1.12))
            pz = float(ground_z(xs, ys, g, px, py)) + Z_LIFT_GRASS - 1.2
            ang = terrain_slope_angles(xs, ys, g, px, py, yaw)
            out.append((model, px, py, pz, ang, sc))
    return out


def collect_microdetail_specs(pts, tang, out_n, s_cum, rng):
    """Microdetalles nativos (hojas humedas, gravilla y pequenos restos) en margenes."""
    # Formato: (model, x, y, yaw_deg, z_lift, scale)
    props = []

    # Hojas y restos junto a terraza del Bar y quitamiedos sur
    bar_and_south = [
        (PROP_LEAVES_LG, 2240, -1380,  22, 0.3, 1.05),
        (PROP_LEAVES_SM, 2060, -1420, 115, 0.3, 1.10),
        (PROP_CUP_1,     1985, -1265,  48, 0.3, 1.00),
        (PROP_PAPER_1,   1845, -1295, 132, 0.4, 1.00),
        (PROP_PAPER_2,   1730, -1365,  19, 0.4, 1.00),
        (PROP_LEAVES_LG, 1590, -1625,  18, 0.3, 1.00),
        (PROP_PEBBLE_32, 1390, -1685,  18, 0.3, 1.15),
        (PROP_LEAVES_LG, 1140, -1770,  16, 0.3, 1.05),
        (PROP_PEBBLE_32,  820, -1875,  17, 0.3, 1.10),
        (PROP_LEAVES_SM,  490, -1980,  25, 0.3, 1.15),
        (PROP_PEBBLE_32,   60, -2105,  15, 0.3, 1.15),
        (PROP_LEAVES_LG, -420, -2225,  10, 0.3, 1.05),
        (PROP_PEBBLE_32, -910, -2315,   8, 0.3, 1.15),
    ]
    props.extend(bar_and_south)

    # Gravilla y hojas junto a pianos y bordes de Curva Oeste / Sur
    west_curve = [
        (PROP_LEAVES_LG, -1490, -2290,  32, 0.3, 1.10),
        (PROP_PEBBLE_32, -1780, -2080,  58, 0.3, 1.15),
        (PROP_LEAVES_LG, -1935, -1680,  84, 0.3, 1.05),
        (PROP_PEBBLE_16, -1925, -1310,  90, 0.3, 1.20),
        (PROP_LEAVES_SM, -1910,  -950,  98, 0.3, 1.15),
        (PROP_PEBBLE_32, -1835,  -590, 118, 0.3, 1.10),
        (PROP_LEAVES_LG, -1580,  -310, 145, 0.3, 1.05),
    ]
    props.extend(west_curve)

    # Recta Norte y Paddock / Boxes
    north_and_paddock = [
        (PROP_PEBBLE_32, -1080,  -295,  -8, 0.3, 1.10),
        (PROP_LEAVES_SM,  -620,  -355, -11, 0.3, 1.10),
        (PROP_PEBBLE_16,  -120,  -415, -12, 0.3, 1.15),
        (PROP_LEAVES_LG,   440,  -495, -14, 0.3, 1.00),
        (PROP_PEBBLE_32,   880,  -575, -15, 0.3, 1.10),
        (PROP_PAPER_3,     635, -1155,  72, 0.4, 1.00),
        (PROP_CUP_1,       340, -1145, 160, 0.4, 1.00),
        (PROP_PAPER_1,     195, -1225, -35, 0.4, 1.00),
        (PROP_LEAVES_SM,   765, -1210,  44, 0.3, 1.05),
    ]
    props.extend(north_and_paddock)

    # Margenes de la carretera exterior norte-oeste (borde bosque exterior y borde valla)
    total_s = float(s_cum[-1])
    road_edge_samples = [
        ( 520,  125, PROP_LEAVES_LG, 1.15),
        ( 880, -118, PROP_PEBBLE_32, 1.15),
        (1260,  132, PROP_LEAVES_LG, 1.10),
        (1680,  126, PROP_PEBBLE_32, 1.10),
        (2060, -115, PROP_LEAVES_SM, 1.20),
        (2480,  130, PROP_LEAVES_LG, 1.15),
        (2920,  128, PROP_PEBBLE_32, 1.15),
        (3380, -116, PROP_LEAVES_LG, 1.10),
        (3820,  132, PROP_LEAVES_LG, 1.15),
        (4260,  126, PROP_PEBBLE_32, 1.15),
        (4720,  130, PROP_LEAVES_LG, 1.20),
        (5080, -114, PROP_LEAVES_SM, 1.15),
    ]
    for s_val, lat_off, model, sc in road_edge_samples:
        if s_val < 260.0 or s_val > total_s - 220.0:
            continue
        xy, tg, on = NRG.eval_at_s(pts, tang, out_n, s_cum, s_val)
        px = float(xy[0] + on[0] * lat_off)
        py = float(xy[1] + on[1] * lat_off)
        yaw = math.degrees(math.atan2(tg[1], tg[0])) + float(rng.uniform(-25.0, 25.0))
        props.append((model, px, py, yaw, 1.05, sc))

    return props


def collect_ambient_fx_specs(cfg, pts, tang, out_n, s_cum, xs, ys, g):
    """Puntos de bruma/niebla baja rasante + motas/polillas en conos de luz."""
    # Formato: (x, y, z, fx_kind, yaw_deg)
    fx_list = []

    # 1) Bruma / niebla baja rasante (16 puntos estrategicos en curvas, quitamiedos, bar, carpas y carretera)
    fog_points = [
        # Terraza del Bar y recta sur / quitamiedos
        (1940, -1370, 'ground_fog_slow',    15),
        (1320, -1620, 'ground_fog_wind',    18),
        ( 620, -1870, 'ground_fog_factory', 16),
        (-280, -2140, 'ground_fog_slow',    12),
        # Curva Sur / Oeste y pianos
        (-1360, -2210, 'ground_fog_factory', 35),
        (-1810, -1680, 'ground_fog_slow',    80),
        (-1820, -1040, 'ground_fog_wind',    95),
        (-1540,  -430, 'ground_fog_factory',140),
        # Recta Norte / Meta
        ( -780,  -415, 'ground_fog_slow',   -10),
        (  120,  -520, 'ground_fog_wind',   -12),
        (  940,  -680, 'ground_fog_factory',-15),
        # Paddock / Carpas / Boxes
        (  560, -1170, 'ground_fog_slow',    10),
        (  -40, -1340, 'ground_fog_factory', 20),
    ]
    for fx_x, fx_y, kind, yaw in fog_points:
        fz = float(ground_z(xs, ys, g, fx_x, fx_y)) + 8.0
        fx_list.append((fx_x, fx_y, fz, kind, yaw))

    # 3 puntos de bruma rasante en la carretera exterior norte-oeste
    total_s = float(s_cum[-1])
    for s_val, kind in ((1150, 'ground_fog_factory'), (2650, 'ground_fog_slow'), (4200, 'ground_fog_wind')):
        if s_val < total_s - 250.0:
            xy, tg, _ = NRG.eval_at_s(pts, tang, out_n, s_cum, s_val)
            fz = float(ground_z(xs, ys, g, float(xy[0]), float(xy[1]))) + 9.0
            yaw = math.degrees(math.atan2(tg[1], tg[0]))
            fx_list.append((float(xy[0]), float(xy[1]), fz, kind, yaw))

    # 2) Motas sutiles en conos de luz de todas las farolas activas + polillas en 3 farolas clave
    moth_poles = {'sur_meta', 'carretera_ne', 'carretera_nw'}
    for pole in cfg.get('lighting', {}).get('poles', []):
        if not pole.get('active', False):
            continue
        px, py = pole['xy']
        face = float(pole.get('face', 0.0))
        pz = float(ground_z(xs, ys, g, px, py))
        lx, ly, lz = local_to_world(px, py, pz, face, FAROLA_LIGHT_LOCAL)
        # Motas en el cono de luz (~85 u. debajo del foco LED)
        fx_list.append((lx, ly, lz - 85.0, 'light_motes', face))
        if pole.get('name') in moth_poles:
            fx_list.append((lx, ly, lz - 18.0, 'light_moths', face))

    # Motas suaves delante de la fachada sur del Bar (zona terraza)
    for bx, by in ((1890.0, -1245.0), (2180.0, -1180.0)):
        bz = float(ground_z(xs, ys, g, bx, by)) + 95.0
        fx_list.append((bx, by, bz, 'light_motes', 200.0))

    return fx_list


def collect_local_probes(xs, ys, g):
    """4 reflection probes locales para capturar reflejos calidos locales con paralaje correcto."""
    defs = [
        ('probe_terraza_bar',     1750.0, -1420.0, '750 480 320',  '750 480 260',  950),
        ('probe_recta_paddock',    350.0,  -900.0, '950 650 320',  '950 650 260', 1150),
        ('probe_curva_oeste',    -1550.0, -1350.0, '750 950 320',  '750 950 260', 1150),
        ('probe_carretera_norte',  300.0,  -120.0, '1850 420 320', '1850 420 260',1900),
    ]
    out = []
    for name, px, py, smax, smin, rad in defs:
        pz = float(ground_z(xs, ys, g, px, py)) + 100.0
        out.append((name, px, py, pz, smax, smin, rad))
    return out


def insert_world_block(text, world_block):
    """Reemplaza o inserta el bloque de brushes/meshes dentro de worldspawn (entity 0)."""
    text = re.sub(re.escape(B_WORLD) + r'.*?' + re.escape(E_WORLD) + r'\n?', '', text, flags=re.S)
    # Localizar cierre de worldspawn (justo antes de `// entity 1`)
    m = re.search(r'\n\}\n// entity 1\b', text)
    assert m is not None, 'No se encontro el cierre de worldspawn antes de // entity 1'
    pos = m.start()
    return text[:pos] + '\n' + world_block + text[pos:]


def insert_ents_block(text, ents_block):
    """Reemplaza o inserta el bloque de entidades al final del .map."""
    text = re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS) + r'\n?', '', text, flags=re.S)
    return text.rstrip('\n') + '\n' + ents_block + '\n'


def main():
    ap = argparse.ArgumentParser(description='Genera charcos, microdetalles, probes locales y anclajes FX.')
    ap.add_argument('--map', default=MAP_DEFAULT, help='Ruta al .map (por defecto map_source/zm/zm_montecalo.map)')
    ap.add_argument('--dry-run', action='store_true', help='No escribe cambios en el .map')
    args = ap.parse_args()

    raw = open(args.map, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    cfg = json.load(open(CFG_PATH, encoding='utf-8'))
    xs, ys, g = terrain_grid(text)
    pts, tang, out_n, s_cum = NRG.sample_centerline(32)
    rng = np.random.RandomState(202633)

    # 1) Decals de charcos/asfalto humedo + lineas blancas de pista + clips limpios + bengala fisica
    puddle_specs = collect_puddle_specs(pts, tang, out_n, s_cum, rng)
    track_line_meshes = build_track_limit_lines(xs, ys, g)
    runoff_models, runoff_clips, flare_brushes, flare_lights, flare_fx = collect_runoff_scene(xs, ys, g)
    tuft_models = collect_grass_tufts(xs, ys, g, rng)

    world_lines = [B_WORLD]
    for i, (cx, cy, l_u, w_v, yaw, mat, z_lift, gn, peak_a, tile_uv, sort_l) in enumerate(puddle_specs, 1):
        guid = make_guid('D33A0001', i)
        world_lines.append(f'// auto_puddle_decal {i} ({mat})')
        world_lines.append(build_decal_mesh(
            guid, mat, cx, cy, l_u, w_v, yaw, xs, ys, g,
            z_lift=z_lift, grid_n=gn, peak_alpha=peak_a,
            tile_uv=tile_uv, sort_layer=sort_l, rng=rng,
        ))
    world_lines.extend(track_line_meshes)
    for i, (cx, cy, z0, z1, hx, hy, yaw) in enumerate(runoff_clips, 1):
        world_lines.append(f'// auto_runoff_clip {i}')
        world_lines.append(build_oriented_box_brush(
            make_guid('D33E0001', i), LAYER_CLIP, 'clip', cx, cy, z0, z1, hx, hy, yaw, non_colliding=False,
        ))
    for i, (cx, cy, z0, z1, hx, hy, yaw) in enumerate(flare_brushes, 1):
        world_lines.append(f'// auto_runoff_flare_stick {i}')
        world_lines.append(build_oriented_box_brush(
            make_guid('D33F0001', i), LAYER, MAT_FLARE_RED, cx, cy, z0, z1, hx, hy, yaw, non_colliding=True,
        ))
    world_lines.append(E_WORLD)
    world_block = '\n'.join(world_lines)

    # 2) Entidades: microdetalles + escena escapatoria + mechones 3D + probes + luz bengala + FX
    # Limpiar bloque anterior primero para calcular el ultimo numero de entidad real
    clean_text = re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS) + r'\n?', '', text, flags=re.S)
    ent_num = max(int(m) for m in re.findall(r'^// entity (\d+)$', clean_text, flags=re.M))

    ents_lines = [B_ENTS]

    micro_specs = collect_microdetail_specs(pts, tang, out_n, s_cum, rng)
    for i, (model, mx, my, yaw, z_lift, sc) in enumerate(micro_specs, 1):
        ent_num += 1
        mz = float(ground_z(xs, ys, g, mx, my)) + z_lift
        ang = terrain_slope_angles(xs, ys, g, mx, my, yaw)
        ents_lines.append(build_misc_model(ent_num, make_guid('D33B0001', i), model, mx, my, mz, ang, scale=sc))

    for i, (model, rx, ry, rz, ang, sc) in enumerate(runoff_models, 1):
        ent_num += 1
        ents_lines.append(build_misc_model(ent_num, make_guid('D3370001', i), model, rx, ry, rz, ang, scale=sc))

    for i, (model, tx, ty, tz, ang, sc) in enumerate(tuft_models, 1):
        ent_num += 1
        ents_lines.append(build_misc_model(ent_num, make_guid('D3380001', i), model, tx, ty, tz, ang, scale=sc))

    probe_specs = collect_local_probes(xs, ys, g)
    for i, (name, px, py, pz, smax, smin, rad) in enumerate(probe_specs, 1):
        ent_num += 1
        ents_lines.append(build_reflection_probe(ent_num, make_guid('D33C0001', i), name, px, py, pz, smax, smin, rad))

    for i, (lname, lx, ly, lz, col, rad, stops) in enumerate(flare_lights, 1):
        ent_num += 1
        ents_lines.append(build_point_light(ent_num, make_guid('D3390001', i), lname, lx, ly, lz, col, rad, stops))

    fx_specs = collect_ambient_fx_specs(cfg, pts, tang, out_n, s_cum, xs, ys, g) + flare_fx
    for i, (fx_x, fx_y, fx_z, kind, yaw) in enumerate(fx_specs, 1):
        ent_num += 1
        ents_lines.append(build_fx_struct(ent_num, make_guid('D33D0001', i), fx_x, fx_y, fx_z, kind, yaw))

    ents_lines.append(E_ENTS)
    ents_block = '\n'.join(ents_lines)

    n_fog = sum(1 for x in fx_specs if x[3].startswith('ground_fog'))
    n_motes = sum(1 for x in fx_specs if x[3] == 'light_motes')
    n_moths = sum(1 for x in fx_specs if x[3] == 'light_moths')
    n_flare = sum(1 for x in fx_specs if x[3].startswith('flare_'))
    print(f'[CHARCOS] {len(puddle_specs)} decals conformados (Water + Grunge/Oil/Dirt)')
    print(f'[LINEAS]  {len(track_line_meshes)} cintas de linea blanca de limite de pista ({MAT_TRACK_LINE})')
    print(f'[MARGEN]  {len(micro_specs)} microdetalles nativos (hojas, gravilla, restos)')
    print(f'[HIERBA]  {len(tuft_models)} mechones 3D + {len(runoff_models)} props de escapatoria + {len(runoff_clips)} clips NavMesh (incl. 5 karts)')
    print(f'[PROBES]  {len(probe_specs)} reflection_probe locales + {len(flare_lights)} luz bengala roja')
    print(f'[FX]      {len(fx_specs)} anclajes montecalo_ambient_fx ({n_fog} bruma, {n_motes} motas, {n_moths} polillas, {n_flare} bengala)')

    if args.dry_run:
        print('[DRY-RUN] sin escribir cambios')
        return

    out_text = insert_world_block(text, world_block)
    out_text = insert_ents_block(out_text, ents_block)
    with open(args.map, 'w', encoding='utf-8', newline='') as fh:
        fh.write(out_text.replace('\n', nl))
    print(f'[MAP] actualizado: {args.map}')


if __name__ == '__main__':
    main()
