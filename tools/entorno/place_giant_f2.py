"""place_giant_f2.py - Fase 2 de ambientacion inspirada en The Giant (escombros 3D y muros vestidos).

Que anade en el .map (100% idempotente, bloque BEGIN/END_AUTO_MONTECALO_GIANT_F2_ENTS
en la capa `000_Global/14_Ambientacion`, concentrado en esquinas, bases de muros y zonas muertas
para no interferir nunca con spawns, puertas, perks, NavMesh ni el training en pista):
  1. Micro-escombros 3D (hormigon, cascotes y grava: `p7_debris_concrete_rubble_sm_*`,
     `p7_debris_rockychunks_small_*`, `p7_debris_brick_chunk_hlf_01`) pegados a pies de muros,
     fachadas del Bar, bases de casetas de perks, pilares del puente, barricadas sur y coches.
  2. Cristales rotos (`p7_debris_glass_shards_04/05`) bajo la cristalera del Bar, puertas de la
     terraza y ventanillas de coches siniestrados en la Carretera Norte.
  3. Madera astillada, pales rotos y sacos sueltos (`p7_pallet_wood_damaged`,
     `p7_debris_wood_board_cluster_*`, `p7_debris_wood_plywood_*`, `p7_sandbag_01/02`)
     en escapatorias, boxes y pie de barricadas.
  4. Detalle arquitectonico en paredes planas (tecnica estrella de zm_giant):
     - Bajantes/tuberias metalicas (`p7_pipe_metal_hp_4_straight_64_bare`, `water_straight_64_white`)
       en esquinas exteriores del Bar.
     - Conductos electricos y cajas de registro (`p7_conduit_metal_1_straight_64`,
       `p7_electrical_box_set2_box06`) en fachada del Bar, casetas de perks, boxes y puente.
     - Tablones de avisos/tiempos (`p7_zm_der2_bulletin_board`) en terraza del Bar y Carpa Este.
     - Mobiliario oxidado de taller (`p7_shelf_industrial_vintage_96`,
       `p7_desk_metal_old_01_body_rusty`) pegado a las lonas muertas interiores de los Boxes
       (lejos de cajas viejas, Double Tap 2, power_switch y teletransporte).
     - Tramos selectivos de alambre de espino (`p7_barbed_wire`) sobre marcos de barricadas sur
       y bloqueos perimetrales.

Uso (con el .map cerrado en Radiant):
  uv run --offline --with numpy python tools/entorno/place_giant_f2.py [--dry-run] [--map RUTA]
"""
import argparse
import json
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [
    HERE,
    os.path.join(REPO, 'tools', 'bar_interior'),
    os.path.join(REPO, 'tools', 'fase2'),
]

from place_kerbs import terrain_grid, ground_z  # noqa: E402
from place_giant_f1 import SurfaceResolver  # noqa: E402
import gen_bar_interior as BAR  # noqa: E402
import gen_bridge as BR  # noqa: E402
import gen_road_puddles_fx as RP  # noqa: E402
import place_perk_nooks as NOOK  # noqa: E402

MAP_DEFAULT = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
FASE2_CFG = os.path.join(REPO, 'tools', 'fase2', 'fase2_config.json')
AMB_CFG = os.path.join(HERE, 'ambientacion_config.json')

LAYER = '000_Global/14_Ambientacion'
B_ENTS = '// === BEGIN_AUTO_MONTECALO_GIANT_F2_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_GIANT_F2_ENTS ==='

BOX_ORIGIN = (105.20, -972.25)
BOX_YAW = -11.443

RUBBLE_SM = [
    'p7_debris_concrete_rubble_sm_06',
    'p7_debris_concrete_rubble_sm_14',
    'p7_debris_concrete_rubble_sm_00',
    'p7_debris_concrete_rubble_sm_03',
]
ROCK_CHUNKS = [
    'p7_debris_rockychunks_small_07',
    'p7_debris_rockychunks_small_08',
    'p7_debris_rockychunks_small_10',
    'p7_debris_brick_chunk_hlf_01',
]
GLASS_SHARDS = ['p7_debris_glass_shards_04', 'p7_debris_glass_shards_05']
WOOD_CLUSTERS = [
    'p7_debris_wood_board_cluster_01',
    'p7_debris_wood_board_cluster_02',
    'p7_debris_wood_board_cluster_03',
    'p7_debris_wood_plywood_2x4_flat',
    'p7_debris_wood_plywood_2x8_cracked',
]

_gid = [0]


def make_guid(prefix_hex='F2A00001'):
    _gid[0] += 1
    assert re.fullmatch(r'[0-9A-Fa-f]{8}', prefix_hex)
    return '{%s-%04X-11F1-9084-50BBB5EE4073}' % (prefix_hex.upper(), _gid[0])


def fm(v):
    s = f'{float(v):.3f}'.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def box_xy(s, t):
    a = math.radians(BOX_YAW)
    c, sn = math.cos(a), math.sin(a)
    return BOX_ORIGIN[0] + s * c - t * sn, BOX_ORIGIN[1] + s * sn + t * c


def emit_model(ent_idx, model, x, y, z, angles=(0.0, 0.0, 0.0), scale=1.0, label=''):
    lines = [
        f'// entity {ent_idx}' + (f' ({label})' if label else ''),
        '{',
        f'guid "{make_guid("F2B10001")}"',
        f'layer "{LAYER}"',
        '"classname" "misc_model"',
        f'"model" "{model}"',
        f'"origin" "{fm(x)} {fm(y)} {fm(z)}"',
        f'"angles" "{fm(angles[0])} {fm(angles[1])} {fm(angles[2])}"',
        f'"modelscale" "{fm(scale)}"',
        '"lightingstate1" "1"',
        '"lightingstate2" "1"',
        '"lightingstate3" "1"',
        '"lightingstate4" "1"',
        '"static" "1"',
        '}',
    ]
    return '\n'.join(lines)


def build_phase2_entities(xs, ys, g, surf, f2_cfg, amb_cfg, start_idx):
    ents = []
    idx = start_idx
    rng = random.Random(202612242)
    counts = {'rubble': 0, 'glass': 0, 'wood_sandbag': 0, 'arch_wall': 0, 'workshop': 0, 'barbed': 0}

    def add_ground_prop(model, x, y, yaw=None, scale=1.0, z_off=0.0, cat='rubble', label='', slope=True):
        nonlocal idx
        if not surf.in_bounds(x, y):
            return
        z = surf.base_z(x, y) + z_off
        yw = rng.uniform(0.0, 360.0) if yaw is None else yaw
        ang = RP.terrain_slope_angles(xs, ys, g, x, y, yw) if slope else (0.0, yw % 360.0, 0.0)
        ents.append(emit_model(idx, model, x, y, z, angles=ang, scale=scale, label=label))
        idx += 1
        counts[cat] += 1

    def add_world_prop(model, x, y, z, angles=(0.0, 0.0, 0.0), scale=1.0, cat='arch_wall', label=''):
        nonlocal idx
        ents.append(emit_model(idx, model, x, y, z, angles=angles, scale=scale, label=label))
        idx += 1
        counts[cat] += 1

    # -------------------------------------------------------------------------
    # 1) MICRO-ESCOMBROS 3D EN PIES DE MUROS, ESQUINAS, PUENTE, BARRICADAS Y COCHES
    # -------------------------------------------------------------------------
    # 1a) Base de la fachada exterior del Bar (terraza sur, esquina SE, pared este y pasillo NO)
    bar_rubble_local = [
        (145.0, -10.0, 0.85), (255.0, -10.0, 0.90), (368.0, -10.0, 0.80),
        (518.0, -10.0, 0.85), (536.0, 125.0, 0.90), (536.0, 290.0, 0.85),
    ]
    for k, (ls, lt, sc) in enumerate(bar_rubble_local):
        wx, wy = BAR.W2(ls, lt)
        add_ground_prop(RUBBLE_SM[k % len(RUBBLE_SM)], wx, wy, scale=sc, cat='rubble', label=f'rubble_bar_{k}')
        add_ground_prop(ROCK_CHUNKS[k % len(ROCK_CHUNKS)], wx + rng.uniform(-14, 14), wy + rng.uniform(-10, 10),
                        scale=sc * 0.85, cat='rubble', label=f'rock_bar_{k}')

    # 1b) Pies de pilares y bases del Puente peatonal
    for k, (u, w) in enumerate((
        (BR.BRIDGE_PILLAR_U, BR.BRIDGE_VIS_HW + 10.0),
        (BR.BRIDGE_PILLAR_U, -(BR.BRIDGE_VIS_HW + 10.0)),
        (BR.BRIDGE_WEST_U + 20.0, BR.BRIDGE_VIS_HW + 12.0),
        (BR.BRIDGE_WEST_U + 20.0, -(BR.BRIDGE_VIS_HW + 12.0)),
        (BR.BRIDGE_EAST_U - 24.0, -(BR.BRIDGE_VIS_HW + 10.0)),
    )):
        wx, wy, _ = BR.bridge_world(u, w, 0.0)
        add_ground_prop(RUBBLE_SM[k % len(RUBBLE_SM)], wx, wy, scale=0.85, cat='rubble', label=f'rubble_bridge_{k}')
        add_ground_prop(ROCK_CHUNKS[k % len(ROCK_CHUNKS)], wx + 12.0, wy - 8.0, scale=0.8, cat='rubble', label=f'rock_bridge_{k}')

    # 1c) Pie de las 3 barricadas sur + sellos de hormigon + escapatorias + coches carretera
    rubble_world_spots = [
        # Barricadas sur (justo en el margen de valla, sin obstruir ventanas)
        (1210.0, -1728.0, 0.85), (1308.0, -1696.0, 0.80),
        (1668.0, -1582.0, 0.85), (1765.0, -1550.0, 0.80),
        (2130.0, -1436.0, 0.85), (2228.0, -1404.0, 0.80),
        # Sellos de hormigon bajo puente y este
        (1375.0, -1045.0, 0.90), (1300.0, -1245.0, 0.90), (2755.0, -1245.0, 1.0),
        # Escapatoria Curva Sur, Hoguera SO, Curva Oeste, Triangulo Central
        (205.0, -1675.0, 0.90), (435.0, -1585.0, 0.85),
        (-1685.0, -2360.0, 0.95), (-1885.0, -2345.0, 0.90),
        (-1825.0, -545.0, 0.90), (-1740.0, -805.0, 0.85),
        (-840.0, -580.0, 0.90), (-755.0, -645.0, 0.85),
        # Bordes de Boxes / Paddock
        (95.0, -1060.0, 0.85), (865.0, -1140.0, 0.90), (490.0, -1190.0, 0.80),
        # Puerta 6, Puerta 8 y coches siniestrados Carretera Norte
        (310.0, -335.0, 0.85), (1780.0, -675.0, 0.85),
        (1355.0, -475.0, 0.95), (835.0, -365.0, 0.90), (-435.0, -135.0, 0.95),
        (2715.0, -765.0, 1.05), (2730.0, -580.0, 1.00),
    ]
    for k, (wx, wy, sc) in enumerate(rubble_world_spots):
        add_ground_prop(RUBBLE_SM[k % len(RUBBLE_SM)], wx, wy, scale=sc, cat='rubble', label=f'rubble_w_{k}')
        if k % 2 == 0:
            add_ground_prop(ROCK_CHUNKS[k % len(ROCK_CHUNKS)], wx + rng.uniform(-16, 16), wy + rng.uniform(-16, 16),
                            scale=sc * 0.85, cat='rubble', label=f'rock_w_{k}')

    # 1d) Esquinas exteriores de las 3 casetas de perks
    for pid, pinfo in f2_cfg.get('perks', {}).items():
        nook = pinfo.get('nook')
        if not nook or not nook.get('booth'):
            continue
        fr = NOOK.Frame(nook)
        half_out = NOOK.HALF_IN + NOOK.POST + 8.0
        for sgn in (-1.0, 1.0):
            px, py = fr.xy(sgn * half_out, nook['wall'] + 24.0)
            add_ground_prop(RUBBLE_SM[int(sgn > 0)], px, py, scale=0.80, cat='rubble', label=f'rubble_perk_{pinfo.get("name")}')

    # -------------------------------------------------------------------------
    # 2) CRISTALES ROTOS (cristalera Bar, terraza y ventanillas de coches)
    # -------------------------------------------------------------------------
    glass_spots = [
        # Terraza del Bar (junto a puertas y fachada)
        (*BAR.W2(48.0, -34.0), 0.95, 'glass_bar_door1'),
        (*BAR.W2(180.0, -28.0), 0.90, 'glass_bar_mid'),
        (*BAR.W2(438.0, -30.0), 0.90, 'glass_bar_door2'),
        # Pie de la cristalera oeste (zona barrera blanca)
        (1748.0, -1082.0, 0.95, 'glass_bar_win1'),
        (1722.0, -995.0, 0.90, 'glass_bar_win2'),
        # Junto a los coches de la Carretera Norte
        (1408.0, -482.0, 1.00, 'glass_car_1a'),
        (1355.0, -432.0, 0.95, 'glass_car_1b'),
        (842.0, -364.0, 0.95, 'glass_car_2'),
        (-435.0, -142.0, 1.00, 'glass_car_3a'),
        (-488.0, -95.0, 0.90, 'glass_car_3b'),
        (-2128.0, -735.0, 0.95, 'glass_car_4'),
        (2742.0, -795.0, 1.05, 'glass_carpile_1'),
        (2760.0, -615.0, 1.00, 'glass_carpile_2'),
        # Junto a Boxes (faros/botellas rotas)
        (*box_xy(385.0, -72.0), 0.85, 'glass_boxes'),
    ]
    for k, (wx, wy, sc, lbl) in enumerate(glass_spots):
        add_ground_prop(GLASS_SHARDS[k % len(GLASS_SHARDS)], wx, wy, scale=sc, z_off=0.3, cat='glass', label=lbl)

    # -------------------------------------------------------------------------
    # 3) MADERA ASTILLADA, PALES ROTOS Y SACOS SUELTOS (en margenes/escapatorias)
    # -------------------------------------------------------------------------
    wood_spots = [
        # (model, x, y, yaw, scale, label)
        ('p7_pallet_wood_damaged', 885.0, -1165.0, 74.0, 0.95, 'pallet_box_east'),
        ('p7_pallet_wood_damaged', 65.0, -1015.0, 15.0, 0.95, 'pallet_box_west'),
        ('p7_pallet_wood_damaged', 2695.0, -695.0, 112.0, 1.00, 'pallet_carpile'),
        ('p7_pallet_wood_damaged', -1845.0, -615.0, 38.0, 0.95, 'pallet_curva_w'),
        (WOOD_CLUSTERS[0], 1245.0, -1690.0, 18.0, 0.90, 'wood_barricade_1'),
        (WOOD_CLUSTERS[1], 1722.0, -1542.0, 198.0, 0.90, 'wood_barricade_2'),
        (WOOD_CLUSTERS[2], 2168.0, -1398.0, 16.0, 0.90, 'wood_barricade_3'),
        (WOOD_CLUSTERS[3], 335.0, -1635.0, 42.0, 0.95, 'plywood_curva_sur'),
        (WOOD_CLUSTERS[4], -795.0, -625.0, 130.0, 0.95, 'plywood_triangulo'),
        (WOOD_CLUSTERS[0], 1768.0, -650.0, 88.0, 0.90, 'wood_door8'),
        (WOOD_CLUSTERS[1], 370.0, -315.0, 165.0, 0.90, 'wood_door6'),
        (WOOD_CLUSTERS[3], -1725.0, -2335.0, 52.0, 0.95, 'plywood_bonfire'),
    ]
    for mdl, wx, wy, yw, sc, lbl in wood_spots:
        add_ground_prop(mdl, wx, wy, yaw=yw, scale=sc, z_off=0.4, cat='wood_sandbag', label=lbl)

    # Sacos terreros sueltos apoyados en esquinas para romper lineas rectas
    sandbag_spots = [
        ('p7_sandbag_01', 1295.0, -1700.0, 112.0, 1.0, 'sb_barricade_1'),
        ('p7_sandbag_02', 1682.0, -1575.0, 285.0, 1.0, 'sb_barricade_2'),
        ('p7_sandbag_01', 2145.0, -1425.0, 108.0, 1.0, 'sb_barricade_3'),
        ('p7_sandbag_02', *BR.bridge_world(BR.BRIDGE_WEST_U - 6.0, 44.0, 0.0)[:2], 24.0, 1.0, 'sb_bridge_w1'),
        ('p7_sandbag_01', *BR.bridge_world(BR.BRIDGE_WEST_U - 14.0, -44.0, 0.0)[:2], 145.0, 1.0, 'sb_bridge_w2'),
        ('p7_sandbag_02', 858.0, -1125.0, 62.0, 1.0, 'sb_box_east'),
        ('p7_sandbag_01', 110.0, -1075.0, 195.0, 1.0, 'sb_box_west'),
        ('p7_sandbag_02', 1785.0, -678.0, 32.0, 1.0, 'sb_door8'),
        ('p7_sandbag_01', 298.0, -338.0, 175.0, 1.0, 'sb_door6'),
        ('p7_sandbag_02', -1605.0, -1165.0, 84.0, 1.0, 'sb_door3'),
    ]
    for mdl, wx, wy, yw, sc, lbl in sandbag_spots:
        add_ground_prop(mdl, wx, wy, yaw=yw, scale=sc, z_off=0.0, cat='wood_sandbag', label=lbl)

    # -------------------------------------------------------------------------
    # 4) VESTIR PAREDES PLANAS (conductos, bajantes, cajas electricas, tablones)
    # -------------------------------------------------------------------------
    outer = BAR.OUTER

    def bar_edge(ei):
        a, b = outer[ei], outer[(ei + 1) % len(outer)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ll = math.hypot(dx, dy)
        ux, uy = dx / ll, dy / ll
        nx, ny = uy, -ux  # normal saliente
        nyaw = math.degrees(math.atan2(ny, nx)) % 360.0
        uyaw = math.degrees(math.atan2(uy, ux)) % 360.0
        return a, ll, ux, uy, nx, ny, nyaw, uyaw

    # 4a) Fachada Sur del Bar (arista 0, hacia la terraza blanca)
    a, ll, ux, uy, nx, ny, nyaw, uyaw = bar_edge(0)
    # Bajante metalica vertical junto a la esquina SE (s=518, z=219..347 -> 2 tramos de 64 u.)
    for seg_i, z0 in enumerate((BAR.TERRACE_Z, BAR.TERRACE_Z + 64.0)):
        px, py = a[0] + ux * 518.0 + nx * 3.5, a[1] + uy * 518.0 + ny * 3.5
        add_world_prop('p7_pipe_metal_hp_4_straight_64_bare', px, py, z0,
                       angles=(0.0, nyaw, 0.0), scale=1.0, cat='arch_wall', label=f'bar_pipe_se_{seg_i}')
    # Conducto electrico vertical subiendo hacia el foco sur (s=162) + caja de registro
    px, py = a[0] + ux * 162.0 + nx * 2.5, a[1] + uy * 162.0 + ny * 2.5
    add_world_prop('p7_electrical_box_set2_box06', px, py, BAR.TERRACE_Z + 58.0,
                   angles=(0.0, nyaw, 0.0), scale=0.80, cat='arch_wall', label='bar_ebox_south')
    add_world_prop('p7_conduit_metal_1_straight_64', px, py, BAR.TERRACE_Z + 68.0,
                   angles=(270.0, nyaw, 0.0), scale=1.0, cat='arch_wall', label='bar_conduit_south_1')
    add_world_prop('p7_conduit_metal_1_straight_64', px, py, BAR.TERRACE_Z + 132.0,
                   angles=(270.0, nyaw, 0.0), scale=0.60, cat='arch_wall', label='bar_conduit_south_2')
    # Tablon de avisos/tiempos en la fachada sur de la terraza (entre Puerta 1 y escopeta: s=208)
    px, py = a[0] + ux * 208.0 + nx * 2.0, a[1] + uy * 208.0 + ny * 2.0
    add_world_prop('p7_zm_der2_bulletin_board', px, py, BAR.TERRACE_Z + 62.0,
                   angles=(0.0, (nyaw - 90.0) % 360.0, 0.0), scale=1.15, cat='arch_wall', label='bar_bulletin_south')

    # 4b) Fachada Este y Norte del Bar (bajantes en esquina NE y caja electrica junto a Puerta 8)
    a_e, ll_e, ux_e, uy_e, nx_e, ny_e, nyaw_e, _ = bar_edge(1)
    for seg_i, z0 in enumerate((BAR.TERRACE_Z, BAR.TERRACE_Z + 64.0)):
        px, py = a_e[0] + ux_e * (ll_e - 14.0) + nx_e * 3.5, a_e[1] + uy_e * (ll_e - 14.0) + ny_e * 3.5
        add_world_prop('p7_pipe_metal_water_straight_64_white', px, py, z0,
                       angles=(0.0, nyaw_e, 0.0), scale=1.0, cat='arch_wall', label=f'bar_pipe_ne_{seg_i}')

    a_nw, ll_nw, ux_nw, uy_nw, nx_nw, ny_nw, nyaw_nw, _ = bar_edge(3)
    px, py = a_nw[0] + ux_nw * (ll_nw * 0.45) + nx_nw * 2.5, a_nw[1] + uy_nw * (ll_nw * 0.45) + ny_nw * 2.5
    gz_nw = max(BAR.TERRACE_Z, float(ground_z(xs, ys, g, px, py)))
    add_world_prop('p7_electrical_box_set2_box06', px, py, gz_nw + 56.0,
                   angles=(0.0, nyaw_nw, 0.0), scale=0.80, cat='arch_wall', label='bar_ebox_nw')
    add_world_prop('p7_conduit_metal_1_straight_64', px, py, gz_nw + 66.0,
                   angles=(270.0, nyaw_nw, 0.0), scale=1.1, cat='arch_wall', label='bar_conduit_nw')

    # 4c) Casetas de Perks: caja electrica + conducto vertical en un lateral exterior
    for pid, pinfo in f2_cfg.get('perks', {}).items():
        nook = pinfo.get('nook')
        if not nook or not nook.get('booth'):
            continue
        pname = pinfo.get('name', pid)
        fr = NOOK.Frame(nook)
        half_out = NOOK.HALF_IN + NOOK.POST + 2.0
        px, py = fr.xy(half_out, nook['wall'] + 22.0)
        gz = float(ground_z(xs, ys, g, px, py))
        side_yaw = math.degrees(math.atan2(fr.u[1], fr.u[0])) % 360.0
        add_world_prop('p7_electrical_box_set2_box06', px, py, gz + 52.0,
                       angles=(0.0, side_yaw, 0.0), scale=0.72, cat='arch_wall', label=f'perk_ebox_{pname}')
        add_world_prop('p7_conduit_metal_1_straight_64', px, py, gz + 60.0,
                       angles=(270.0, side_yaw, 0.0), scale=0.95, cat='arch_wall', label=f'perk_conduit_{pname}')

    # 4d) Pilares y accesos del Puente peatonal: conductos y cajas de mando electrico
    byaw = BR.BRIDGE_AXIS[2]
    for sgn, lbl in ((1.0, 'n'), (-1.0, 's')):
        px, py, _ = BR.bridge_world(BR.BRIDGE_PILLAR_U, sgn * (BR.BRIDGE_VIS_HW + 2.5), 0.0)
        gz = float(ground_z(xs, ys, g, px, py))
        add_world_prop('p7_conduit_metal_1_straight_64', px, py, gz + 12.0,
                       angles=(270.0, byaw, 0.0), scale=1.45, cat='arch_wall', label=f'bridge_conduit_{lbl}')
    for u_gate, g_yaw, lbl in (
        (BR.BRIDGE_WEST_U + 8.0, (byaw + 90.0) % 360.0, 'bridge_ebox_w'),
        (BR.BRIDGE_EAST_U - 8.0, (byaw - 90.0) % 360.0, 'bridge_ebox_e'),
    ):
        px, py, _ = BR.bridge_world(u_gate, BR.BRIDGE_VIS_HW + 2.5, 0.0)
        gz = float(ground_z(xs, ys, g, px, py))
        add_world_prop('p7_electrical_box_set2_box06', px, py, gz + 54.0,
                       angles=(0.0, g_yaw, 0.0), scale=0.75, cat='arch_wall', label=lbl)

    # -------------------------------------------------------------------------
    # 5) MOBILIARIO DE TALLER OXIDADO EN BOXES (pegado a paredes muertas, sin tapar paso/perks)
    #    - Carpa Oeste: cajas viejas en S=17..95, T=53..84; TP en (311,-927) -> S~195, T~+84
    #      => Pared sur interior S=210..355, T=-74 esta 100% despejada!
    #    - Carpa Este: Double Tap 2 en pared sur; power_switch en la pared norte (S=510..550, T=+104).
    #      => En la pared norte (T=+94) no poner nada entre S=498 y S=562.
    # -------------------------------------------------------------------------
    # Carpa Oeste (pared sur interior, mirando hacia +T / norte)
    ws_x, ws_y = box_xy(245.0, -74.0)
    add_ground_prop('p7_shelf_industrial_vintage_96', ws_x, ws_y, yaw=(BOX_YAW + 180.0) % 360.0,
                    scale=0.88, cat='workshop', label='box_w_shelf', slope=False)
    wd_x, wd_y = box_xy(338.0, -70.0)
    add_ground_prop('p7_desk_metal_old_01_body_rusty', wd_x, wd_y, yaw=(BOX_YAW + 90.0) % 360.0,
                    scale=0.92, cat='workshop', label='box_w_desk', slope=False)

    # Carpa Este (pared norte interior, mirando hacia -T / sur, frente a Double Tap 2)
    # S=453: el interruptor ocupa S~510..550 en esta misma pared y la estanteria mide +-44;
    # con S=485 lo tapaba por la izquierda.
    es_x, es_y = box_xy(453.0, 94.0)
    add_ground_prop('p7_shelf_industrial_vintage_96', es_x, es_y, yaw=BOX_YAW % 360.0,
                    scale=0.88, cat='workshop', label='box_e_shelf', slope=False)
    ed_x, ed_y = box_xy(580.0, 90.0)
    add_ground_prop('p7_desk_metal_old_01_body_rusty', ed_x, ed_y, yaw=(BOX_YAW - 90.0) % 360.0,
                    scale=0.92, cat='workshop', label='box_e_desk', slope=False)
    # Caja electrica junto a la lona sur donde esta el interruptor de electricidad
    pe_x, pe_y = box_xy(588.0, -88.0)
    add_world_prop('p7_electrical_box_set2_box06', pe_x, pe_y,
                   float(ground_z(xs, ys, g, pe_x, pe_y)) + 58.0,
                   angles=(0.0, (BOX_YAW + 90.0) % 360.0, 0.0), scale=0.85,
                   cat='workshop', label='box_e_power_ebox')

    # -------------------------------------------------------------------------
    # 6) ALAMBRE DE ESPINO SELECTIVO (p7_barbed_wire, sin nieve)
    # -------------------------------------------------------------------------
    barbed_spots = [
        # Sobre los dinteles/bordes superiores de las 3 barricadas sur (altura ~86 u., fuera de paso)
        (1257.0, -1729.7, 88.0, 197.65, 0.85, 'barbed_barricade_1'),
        (1715.9, -1582.1, 88.0, 197.65, 0.85, 'barbed_barricade_2'),
        (2177.0, -1438.7, 88.0, 197.65, 0.85, 'barbed_barricade_3'),
        # Sobre el bloqueo de hormigon s3 al este de la valla sur
        (2815.0, -1242.0, 44.0, 198.0, 0.95, 'barbed_seal_s3a'),
        (2895.0, -1216.0, 44.0, 198.0, 0.95, 'barbed_seal_s3b'),
        # Coronando bloqueos bajo el puente (sellos s1/s2)
        (1385.0, -1105.0, 42.0, 90.0, 0.85, 'barbed_seal_s1'),
        # Tramo junto a la valla norte en la zona de Puerta 6 y Puerta 8
        (485.0, -378.0, 108.0, 169.0, 0.90, 'barbed_north_p6'),
        (1640.0, -685.0, 108.0, 177.0, 0.90, 'barbed_north_p8'),
    ]
    for wx, wy, dz, yw, sc, lbl in barbed_spots:
        gz = float(ground_z(xs, ys, g, wx, wy))
        add_world_prop('p7_barbed_wire', wx, wy, gz + dz,
                       angles=(0.0, yw % 360.0, 0.0), scale=sc, cat='barbed', label=lbl)

    return ents, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=MAP_DEFAULT)
    args = ap.parse_args()

    with open(args.map, encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    text = re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS) + r'\n?', '', text, flags=re.S)

    if f'"{LAYER}" flags' not in text:
        text, n = re.subn(
            r'^("000_Global/07_Iluminacion" flags[^\n]*\n)',
            r'\1"%s" flags \n' % LAYER,
            text, count=1, flags=re.M
        )
        assert n == 1, 'No se pudo registrar la capa en la cabecera del .map'

    xs, ys, g = terrain_grid(text)
    surf = SurfaceResolver(xs, ys, g)
    f2_cfg = json.load(open(FASE2_CFG, encoding='utf-8'))
    amb_cfg = json.load(open(AMB_CFG, encoding='utf-8'))

    ent_nums = [int(m.group(1)) for m in re.finditer(r'^// entity (\d+)', text, re.M)]
    next_ent = (max(ent_nums) + 1) if ent_nums else 1400

    ents, counts = build_phase2_entities(xs, ys, g, surf, f2_cfg, amb_cfg, next_ent)
    ents_block = B_ENTS + '\n' + '\n'.join(ents) + '\n' + E_ENTS + '\n'

    bad_guids = [
        g_str for g_str in re.findall(r'guid "\{([^}]+)\}"', ents_block)
        if not re.fullmatch(r'[0-9A-Fa-f-]+', g_str)
    ]
    assert not bad_guids, f'GUIDs no hexadecimales detectados: {bad_guids[:5]}'

    print(f'[GIANT_F2] Micro-escombros 3D (rubble/cascotes): {counts["rubble"]}')
    print(f'[GIANT_F2] Cristales rotos: {counts["glass"]}')
    print(f'[GIANT_F2] Madera rota, pales y sacos sueltos: {counts["wood_sandbag"]}')
    print(f'[GIANT_F2] Paredes vestidas (bajantes/conductos/cajas/tablon): {counts["arch_wall"]}')
    print(f'[GIANT_F2] Mobiliario de taller en Boxes: {counts["workshop"]}')
    print(f'[GIANT_F2] Alambre de espino selectivo: {counts["barbed"]}')
    print(f'[GIANT_F2] Total entidades Fase 2: {len(ents)}')

    if args.dry_run:
        print('[GIANT_F2] --dry-run completado sin escribir el .map.')
        return

    if not text.endswith('\n'):
        text += '\n'
    text = text + ents_block

    with open(args.map, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print(f'[GIANT_F2] Escrito correctamente en {args.map}')


if __name__ == '__main__':
    main()
