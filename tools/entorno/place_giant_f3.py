"""place_giant_f3.py - Fase 3 de ambientacion inspirada en The Giant (FX vivos + FXAnim).

Que anade en el .map (100% idempotente, bloque BEGIN/END_AUTO_MONTECALO_GIANT_F3_ENTS
en la capa `000_Global/14_Ambientacion`, sin colision y sin tocar luces estaticas ni zonas):
  1. Goteras con fisica (`water_drip_phys`, `water_drip_slow`) cayendo exactamente desde los
     huecos rotos del falso techo del Bar y del Bano (gen_bar_interior.py).
  2. Motas de polvo flotando en haces de luz (`dust_motes_lamp`) bajo los plafones LED del Bar,
     Bano, Cabina PaP y focos de Boxes + polvo cayendo (`dust_fall_sm`) por los huecos rotos.
  3. Chispas electricas (`elec_sparks_sm`, `elec_sparks_wind`) junto al cuadro de electricidad
     de boxes, consola de teletransporte, compuerta electrica del puente y 2 farolas apagadas.
  4. Atmosfera exterior viva: parpadeo calido de fuego (`barrel_fire_light`) en los 3 bidones
     ardiendo y la hoguera SO, pavesas rasantes (`embers_blowing`), ceniza lenta (`ash_float`)
     y humo sutil de escombros (`rubble_smoke`) junto a los coches siniestrados.
  5. Props animados por viento (`FXAnim`, formato exacto de zm_giant_fxanim.map):
     - 10 montones de papeles/periodicos movidos por el viento (`p7_fxanim_gp_trash_*`).
     - 4 cadenas metalicas balanceandose (`p7_fxanim_gp_chain_metal_hang_03_smod` + `siege_anim`)
       bajo el tablero del puente y aleros de boxes.
     - 1 cable chispeando en el suelo (`scriptbundle_scene` `p7_fxanim_gp_wire_sparking_ground_01_bundle`)
       en la zona del cuadro electrico de boxes.

Uso (con el .map cerrado en Radiant):
  uv run --offline --with numpy python tools/entorno/place_giant_f3.py [--dry-run] [--map RUTA]
"""
import argparse
import json
import math
import os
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

MAP_DEFAULT = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
AMB_CFG = os.path.join(HERE, 'ambientacion_config.json')
FASE2_CFG = os.path.join(REPO, 'tools', 'fase2', 'fase2_config.json')

LAYER = '000_Global/14_Ambientacion'
B_ENTS = '// === BEGIN_AUTO_MONTECALO_GIANT_F3_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_GIANT_F3_ENTS ==='

# Marco local de las carpas de Boxes (de gen_paddock_tents.py)
BOX_ORIGIN = (105.20, -972.25)
BOX_YAW = -11.443

_gid = [0]


def make_guid(prefix_hex='F3A00001'):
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


def emit_fx_struct(ent_idx, fx_key, x, y, z, angles=(0.0, 0.0, 0.0), label=''):
    return '\n'.join([
        f'// entity {ent_idx}' + (f' ({label})' if label else ''),
        '{',
        f'guid "{make_guid("F3F10001")}"',
        f'layer "{LAYER}"',
        '"classname" "script_struct"',
        '"targetname" "montecalo_ambient_fx"',
        f'"script_string" "{fx_key}"',
        f'"origin" "{fm(x)} {fm(y)} {fm(z)}"',
        f'"angles" "{fm(angles[0])} {fm(angles[1])} {fm(angles[2])}"',
        '}',
    ])


def emit_fxanim_model(ent_idx, model, x, y, z, angles=(0.0, 0.0, 0.0),
                      scale=1.0, siege_anim=None, label=''):
    lines = [
        f'// entity {ent_idx}' + (f' ({label})' if label else ''),
        '{',
        f'guid "{make_guid("F3A10001")}"',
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
    ]
    if siege_anim:
        lines.append(f'"siege_anim" "{siege_anim}"')
    lines.append('}')
    return '\n'.join(lines)


def emit_scene_bundle(ent_idx, bundle, x, y, z, yaw=0.0, targetname='fxanim_mc_wire', label=''):
    return '\n'.join([
        f'// entity {ent_idx}' + (f' ({label})' if label else ''),
        '{',
        f'guid "{make_guid("F3B10001")}"',
        f'layer "{LAYER}"',
        '"classname" "scriptbundle_scene"',
        f'"angles" "0 {fm(yaw)} 0"',
        '"auto-run" "init"',
        '"include_in_probes" "1"',
        f'"origin" "{fm(x)} {fm(y)} {fm(z)}"',
        f'"targetname" "{targetname}"',
        '"_color" "0.1 0.1 0.3"',
        '"lightingstate1" "1"',
        '"lightingstate2" "1"',
        '"lightingstate3" "1"',
        '"lightingstate4" "1"',
        f'"scriptbundlename" "{bundle}"',
        '"spawnflags" "1"',
        '}',
    ])


def build_phase3_entities(xs, ys, g, surf, amb_cfg, f2_cfg, start_idx):
    ents = []
    idx = start_idx
    counts = {'fx_bar': 0, 'fx_ext': 0, 'fxanim_paper': 0, 'fxanim_chain': 0, 'fxanim_scene': 0}

    def add_fx(key, x, y, z, angles=(0.0, 0.0, 0.0), cat='fx_ext', label=''):
        nonlocal idx
        ents.append(emit_fx_struct(idx, key, x, y, z, angles=angles, label=label))
        idx += 1
        counts[cat] += 1

    # -------------------------------------------------------------------------
    # 1) BAR Y BANO: goteras en huecos rotos del falso techo + polvo bajo focos
    # -------------------------------------------------------------------------
    z_ceil = BAR.DROP_CEIL_Z - 1.5  # 358.0 (justo dentro del hueco del falso techo)
    # Goteras cayendo de los huecos rotos reales (ver gen_bar_interior.py drop_ceiling_brushes)
    bar_drips = [
        # (s, t, key, label)
        (96.0, 60.0, 'water_drip_phys', 'drip_bar_entrada_sur'),
        (216.0, 252.0, 'water_drip_phys', 'drip_bar_centro_norte'),
        (324.0, 96.0, 'water_drip_slow', 'drip_bar_paso_barra'),
        (420.0, 120.0, 'water_drip_phys', 'drip_bano_entrada'),
        (492.0, 300.0, 'water_drip_slow', 'drip_bano_lavabo'),
    ]
    for ls, lt, key, lbl in bar_drips:
        wx, wy = BAR.W2(ls, lt)
        add_fx(key, wx, wy, z_ceil, angles=(0.0, 0.0, 0.0), cat='fx_bar', label=lbl)

    # Polvo cayendo despacio desde huecos rotos del falso techo del Bar
    for ls, lt, lbl in (
        (96.0, 60.0, 'dust_fall_bar_sur'),
        (216.0, 252.0, 'dust_fall_bar_norte'),
        (36.0, 228.0, 'dust_fall_bar_cristalera'),
    ):
        wx, wy = BAR.W2(ls, lt)
        add_fx('dust_fall_sm', wx, wy, z_ceil - 4.0, cat='fx_bar', label=lbl)

    # Motas de polvo bailando en los haces de los plafones LED del Bar y Bano
    for ls, lt, lz, lbl in (
        (296.0, 195.0, 316.0, 'motes_bar_barra'),
        (125.0, 165.0, 316.0, 'motes_bar_centro'),
        (460.0, 225.0, 316.0, 'motes_bano_fluorescente'),
    ):
        wx, wy = BAR.W2(ls, lt)
        add_fx('dust_motes_lamp', wx, wy, lz, cat='fx_bar', label=lbl)

    # Motas de polvo en la Cabina PaP encima del Bar (plafones cab_led_pap y cab_led_desk)
    for ls, lt, lbl in ((194.0, 186.0, 'motes_pap_cabin'), (88.0, 186.0, 'motes_pap_desk')):
        wx, wy = BAR.W2(ls, lt)
        add_fx('dust_motes_lamp', wx, wy, 456.0, cat='fx_bar', label=lbl)

    # Motas de polvo bajo focos de las carpas de Boxes + polvo cayendo del techo rasgado oeste
    for spot in f2_cfg.get('lighting', {}).get('paddock_spots', []):
        sx, sy, sz = spot['xyz']
        add_fx('dust_motes_lamp', sx, sy, sz - 36.0, cat='fx_bar', label=f"motes_{spot['name']}")
    bx_hole, by_hole = box_xy(210.0, 10.0)
    add_fx('dust_fall_sm', bx_hole, by_hole, float(ground_z(xs, ys, g, bx_hole, by_hole)) + 142.0,
           cat='fx_bar', label='dust_fall_box_west')

    # -------------------------------------------------------------------------
    # 2) CHISPAS ELECTRICAS (electricidad, teletransporte, puente, farolas rotas)
    # -------------------------------------------------------------------------
    # Cuadro de electricidad / Double Tap 2 en carpa este
    px_sw, py_sw = box_xy(598.0, -82.0)
    add_fx('elec_sparks_sm', px_sw, py_sw, float(ground_z(xs, ys, g, px_sw, py_sw)) + 64.0,
           angles=(0.0, BOX_YAW + 90.0, 0.0), cat='fx_ext', label='sparks_power_switch')
    # Consola de teletransporte en carpa oeste
    add_fx('elec_sparks_sm', 311.0, -927.0, 145.8 + 44.0,
           angles=(0.0, 258.9, 0.0), cat='fx_ext', label='sparks_tp_console')
    # Compuerta electrica oeste del puente (pista visual de bloqueo electrico)
    bw_x, bw_y, _ = BR.bridge_world(BR.BRIDGE_WEST_U + 4.0, 28.0, 0.0)
    add_fx('elec_sparks_wind', bw_x, bw_y, BR.BRIDGE_WEST_GROUND_Z + 56.0,
           angles=(0.0, BR.BRIDGE_AXIS[2] + 180.0, 0.0), cat='fx_ext', label='sparks_bridge_gate_w')
    # 2 farolas apagadas/averiadas con chispas intermitentes en lo alto
    for pole_name in ('sur_mid_w', 'norte_01'):
        for pole in f2_cfg.get('lighting', {}).get('poles', []):
            if pole.get('name') == pole_name:
                fx_x, fx_y = pole['xy']
                gz = float(ground_z(xs, ys, g, fx_x, fx_y))
                add_fx('elec_sparks_wind', fx_x, fx_y, gz + 318.0,
                       angles=(0.0, pole.get('face', 0.0), 0.0), cat='fx_ext', label=f'sparks_pole_{pole_name}')

    # -------------------------------------------------------------------------
    # 3) FUEGO VIVO, BRASAS, CENIZA FLOTANTE Y HUMO DE COCHES
    # -------------------------------------------------------------------------
    # Parpadeo de luz calida dinamica de The Giant en los 3 bidones ardiendo + hoguera SO
    for bi, fb in enumerate(amb_cfg.get('fire_barrels', [])):
        fx_x, fx_y = fb['xy']
        gz = float(ground_z(xs, ys, g, fx_x, fx_y))
        add_fx('barrel_fire_light', fx_x, fx_y, gz + 44.0, cat='fx_ext', label=f'fire_light_barrel_{bi+1}')
    bf_x, bf_y = amb_cfg['bonfire']['xy']
    bf_gz = float(ground_z(xs, ys, g, bf_x, bf_y))
    add_fx('barrel_fire_light', bf_x, bf_y, bf_gz + 32.0, cat='fx_ext', label='fire_light_bonfire')
    # Brasas arrastradas por el viento junto a la hoguera y el bidon de Recta Sur
    add_fx('embers_blowing', bf_x + 35.0, bf_y + 38.0, bf_gz + 10.0,
           angles=(0.0, 42.0, 0.0), cat='fx_ext', label='embers_bonfire')
    add_fx('embers_blowing', 318.0, -1885.0, float(ground_z(xs, ys, g, 318.0, -1885.0)) + 16.0,
           angles=(0.0, 22.0, 0.0), cat='fx_ext', label='embers_barrel_sur')
    # Ceniza lenta flotando en 3 zonas abiertas nocturnas
    for ax, ay, ah, lbl in (
        (1260.0, -1520.0, 82.0, 'ash_meta_sur'),
        (460.0, -1140.0, 92.0, 'ash_paddock'),
        (580.0, -255.0, 86.0, 'ash_carretera'),
    ):
        add_fx('ash_float', ax, ay, float(ground_z(xs, ys, g, ax, ay)) + ah, cat='fx_ext', label=lbl)
    # Humo rasante sutil saliendo de coches siniestrados en la Carretera Norte
    for sx, sy, lbl in (
        (1381.8, -457.1, 'smoke_car_nroad_e'),
        (2795.0, -720.0, 'smoke_carpile_east'),
    ):
        add_fx('rubble_smoke', sx, sy, float(ground_z(xs, ys, g, sx, sy)) + 18.0, cat='fx_ext', label=lbl)

    # -------------------------------------------------------------------------
    # 4) FXANIM DE VIENTO: 10 papeles/periodicos animados por shader
    # -------------------------------------------------------------------------
    paper_models = [
        'p7_fxanim_gp_trash_paper_floor_pile_01_s3_mod',
        'p7_fxanim_gp_trash_newspaper_02_s2_mod',
        'p7_fxanim_gp_trash_newspaper_03_s2_mod',
    ]
    paper_spots = [
        # (x, y, yaw, scale, model_idx, label)
        (BAR.W2(245.0, -95.0)[0], BAR.W2(245.0, -95.0)[1], 24.0, 0.95, 0, 'fxanim_paper_terrace'),
        (1455.0, -1565.0, 112.0, 1.0, 1, 'fxanim_paper_meta'),
        (1140.0, -1625.0, 38.0, 0.95, 2, 'fxanim_paper_parrilla'),
        (285.0, -1065.0, -18.0, 1.0, 0, 'fxanim_paper_box_w'),
        (615.0, -1105.0, 162.0, 0.95, 1, 'fxanim_paper_box_e'),
        (-310.0, -2060.0, 84.0, 1.0, 2, 'fxanim_paper_recta_sur'),
        (-1680.0, -1240.0, 52.0, 0.95, 0, 'fxanim_paper_curva_w'),
        (260.0, -430.0, 175.0, 1.0, 1, 'fxanim_paper_recta_n'),
        (1180.0, -425.0, 148.0, 1.0, 0, 'fxanim_paper_nroad_e'),
        (-540.0, -115.0, 210.0, 0.95, 2, 'fxanim_paper_nroad_w'),
    ]
    for x, y, yaw, sc, mi, lbl in paper_spots:
        z = surf.base_z(x, y) + 0.5
        ang = RP.terrain_slope_angles(xs, ys, g, x, y, yaw)
        ents.append(emit_fxanim_model(idx, paper_models[mi], x, y, z, angles=ang, scale=sc, label=lbl))
        idx += 1
        counts['fxanim_paper'] += 1

    # -------------------------------------------------------------------------
    # 5) FXANIM COLGANTES: 4 cadenas metalicas balanceandose (siege_anim)
    # -------------------------------------------------------------------------
    chain_model = 'p7_fxanim_gp_chain_metal_hang_03_smod'
    chain_anim = 'p7_fxanim_gp_chain_metal_hang_03_s3_sanim'
    # 2 cadenas colgando de los bordes laterales inferiores del tablero del puente
    for u, w, lbl in (
        (-145.0, BR.BRIDGE_VIS_HW - 2.0, 'fxanim_chain_bridge_w'),
        (150.0, -(BR.BRIDGE_VIS_HW - 2.0), 'fxanim_chain_bridge_e'),
    ):
        cx, cy, _ = BR.bridge_world(u, w, 0.0)
        cz = BR.deck_z(u) - BR.BRIDGE_DECK_THICK - 1.0
        ents.append(emit_fxanim_model(idx, chain_model, cx, cy, cz,
                                      angles=(0.0, BR.BRIDGE_AXIS[2], 0.0),
                                      scale=0.85, siege_anim=chain_anim, label=lbl))
        idx += 1
        counts['fxanim_chain'] += 1
    # 2 cadenas colgando en lo alto del alero norte de las carpas de boxes
    for s_box, lbl in ((191.0, 'fxanim_chain_box_w'), (573.0, 'fxanim_chain_box_e')):
        cx, cy = box_xy(s_box, 108.0)
        cz = float(ground_z(xs, ys, g, cx, cy)) + 128.0
        ents.append(emit_fxanim_model(idx, chain_model, cx, cy, cz,
                                      angles=(0.0, BOX_YAW, 0.0),
                                      scale=0.80, siege_anim=chain_anim, label=lbl))
        idx += 1
        counts['fxanim_chain'] += 1

    # -------------------------------------------------------------------------
    # 6) FXANIM SCENE: cable suelto chispeando en el suelo junto a la electricidad
    # -------------------------------------------------------------------------
    wx_wire, wy_wire = box_xy(555.0, -76.0)
    wz_wire = surf.base_z(wx_wire, wy_wire) + 1.0
    ents.append(emit_scene_bundle(
        idx, 'p7_fxanim_gp_wire_sparking_ground_01_bundle',
        wx_wire, wy_wire, wz_wire, yaw=(BOX_YAW + 180.0) % 360.0,
        targetname='fxanim_mc_power_wire', label='fxanim_sparking_wire_boxes'
    ))
    idx += 1
    counts['fxanim_scene'] += 1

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

    # Limpiar bloque previo para idempotencia 100%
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
    amb_cfg = json.load(open(AMB_CFG, encoding='utf-8'))
    f2_cfg = json.load(open(FASE2_CFG, encoding='utf-8'))

    ent_nums = [int(m.group(1)) for m in re.finditer(r'^// entity (\d+)', text, re.M)]
    next_ent = (max(ent_nums) + 1) if ent_nums else 1200

    ents, counts = build_phase3_entities(xs, ys, g, surf, amb_cfg, f2_cfg, next_ent)
    ents_block = B_ENTS + '\n' + '\n'.join(ents) + '\n' + E_ENTS + '\n'

    bad_guids = [
        g_str for g_str in re.findall(r'guid "\{([^}]+)\}"', ents_block)
        if not re.fullmatch(r'[0-9A-Fa-f-]+', g_str)
    ]
    assert not bad_guids, f'GUIDs no hexadecimales detectados: {bad_guids[:5]}'

    print(f'[GIANT_F3] FX interior (goteras/polvo/motas): {counts["fx_bar"]}')
    print(f'[GIANT_F3] FX exterior (chispas/fuego/brasas/ceniza/humo): {counts["fx_ext"]}')
    print(f'[GIANT_F3] FXAnim papeles con viento: {counts["fxanim_paper"]}')
    print(f'[GIANT_F3] FXAnim cadenas colgantes: {counts["fxanim_chain"]}')
    print(f'[GIANT_F3] FXAnim scene (cable chispeando): {counts["fxanim_scene"]}')
    print(f'[GIANT_F3] Total entidades Fase 3: {len(ents)}')

    if args.dry_run:
        print('[GIANT_F3] --dry-run completado sin escribir el .map.')
        return

    if not text.endswith('\n'):
        text += '\n'
    text = text + ents_block

    with open(args.map, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print(f'[GIANT_F3] Escrito correctamente en {args.map}')


if __name__ == '__main__':
    main()
