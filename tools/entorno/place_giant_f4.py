"""place_giant_f4.py - Fase 4 de ambientacion inspirada en The Giant (reflection_probe locales).

Que anade en el .map (100% idempotente, bloque BEGIN/END_AUTO_MONTECALO_GIANT_F4_ENTS
en la capa `000_Global/07_Iluminacion`, complementando las 5 probes existentes con 12
probes locales de menor volumen para interiores cerrados y sectores iluminados):
  Interiores (evitan que el suelo de plaqueta/sangre refleje el cielo exterior):
    1. Salon principal del Bar (centro + barra en L + damero)
    2. Bano / Aseos del Bar (reflejo verdoso del fluorescente sobre plaquetas y sangre)
    3. Cabina PaP encima del Bar (Pack-a-Punch + reloj + ventanales)
    4. Carpa Oeste de Boxes (teletransporte + cajas viejas + foco alero)
    5. Carpa Este de Boxes (electricidad + Double Tap 2 + focos norte/sur)
  Exteriores locales (reflejos reales de farolas, puente y fuego en charcos y asfalto):
    6. Terraza exterior del Bar (plaqueta blanca + focos calidos de fachada)
    7. Puente peatonal y paso inferior (acero oxidado + pianos + focos del puente)
    8. Recta de Meta / Parrilla (charco bajo el arco de meta + farola sur_meta)
    9. Recta Sur / Escapatoria y Hoguera SO (reflejo calido de bidon y hoguera)
   10. Curva Oeste / Juggernog (farola oeste_mid + oeste_nw)
   11. Recta Norte (farolas norte_02 y norte_03 + Speed Cola / Stamin-Up)
   12. Carretera Norte Este y Oeste (2 tramos independientes con coches siniestrados)

IMPORTANTE: tras ejecutar este script y compilar BSP (`-CompileMap`), es obligatorio
re-hornear las probes con `radiant_modtools.exe -ledSilent +low +localprobes` desde
`BO3_ROOT\\bin` con ruta absoluta (pulsando No al guardar) antes de `-Link -Deploy`.

Uso:
  uv run --offline --with numpy python tools/entorno/place_giant_f4.py [--dry-run] [--map RUTA]
"""
import argparse
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [
    HERE,
    os.path.join(REPO, 'tools', 'bar_interior'),
]

from place_kerbs import terrain_grid, ground_z  # noqa: E402
import gen_bar_interior as BAR  # noqa: E402
import gen_bridge as BR  # noqa: E402

MAP_DEFAULT = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
LAYER = '000_Global/07_Iluminacion'
B_ENTS = '// === BEGIN_AUTO_MONTECALO_GIANT_F4_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_GIANT_F4_ENTS ==='

BOX_ORIGIN = (105.20, -972.25)
BOX_YAW = -11.443

_gid = [0]


def make_guid(prefix_hex='F4E00001'):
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


def emit_probe(ent_idx, name, origin, size_min, size_max, blend_mins, blend_maxs,
               angles=(0.0, 0.0, 0.0), resolution='3x'):
    """Emite una entidad `reflection_probe` rectangular (formato verificado en zm_giant_light.map)."""
    lines = [
        f'// entity {ent_idx} (probe_{name})',
        '{',
        f'guid "{make_guid("F4E10001")}"',
        f'layer "{LAYER}"',
        '"classname" "reflection_probe"',
        f'"targetname" "mc_probe_{name}"',
        '"name" "probe"',
        f'"origin" "{fm(origin[0])} {fm(origin[1])} {fm(origin[2])}"',
        f'"angles" "{fm(angles[0])} {fm(angles[1])} {fm(angles[2])}"',
        f'"size_min" "{fm(size_min[0])} {fm(size_min[1])} {fm(size_min[2])}"',
        f'"size_max" "{fm(size_max[0])} {fm(size_max[1])} {fm(size_max[2])}"',
        f'"blend_mins" "{fm(blend_mins[0])} {fm(blend_mins[1])} {fm(blend_mins[2])}"',
        f'"blend_maxs" "{fm(blend_maxs[0])} {fm(blend_maxs[1])} {fm(blend_maxs[2])}"',
        f'"resolution" "{resolution}"',
        '"adaptive_quality_boost" "Off"',
        '"ao_power" "2"',
        '"ao_range" "16"',
        '"ao_strength" "1"',
        '"ao_strength_double_sided" "0.2"',
        '"box" "1"',
        '"client_server" "ClientSide"',
        '"debugColor" "0.2 0.9 0.6"',
        '"exploderFade" "1"',
        '"grid_density" "0"',
        '"high_detail" "1"',
        '"in_play_space" "1"',
        '"inpaint_occluded_rays" "1"',
        '}',
    ]
    return '\n'.join(lines)


def build_probes(xs, ys, g, start_idx):
    probes = []
    idx = start_idx

    def add(name, origin, smin, smax, bmin, bmax, yaw=0.0, res='3x'):
        nonlocal idx
        probes.append(emit_probe(idx, name, origin, smin, smax, bmin, bmax,
                                 angles=(0.0, yaw % 360.0, 0.0), resolution=res))
        idx += 1

    # --- 1) INTERIORES CERRADOS (cajas ajustadas, blend corto para evitar fugas del cielo) ---
    # 1. Salon del Bar (s=0..385, t=0..370, z=222..360; centro s=185, t=185, z=288)
    bx, by = BAR.W2(185.0, 185.0)
    add('bar_salon', (bx, by, 288.0),
        (215.0, 185.0, 68.0), (200.0, 185.0, 74.0),
        (16.0, 16.0, 12.0), (16.0, 16.0, 12.0),
        yaw=BAR.WALL_YAW, res='4x')

    # 2. Bano / Aseos del Bar (s=393..525, t=0..370, z=222..360; centro s=460, t=190, z=286)
    ax, ay = BAR.W2(460.0, 190.0)
    add('bar_bano', (ax, ay, 286.0),
        (68.0, 188.0, 66.0), (68.0, 182.0, 74.0),
        (12.0, 12.0, 10.0), (12.0, 12.0, 10.0),
        yaw=BAR.WALL_YAW, res='4x')

    # 3. Cabina PaP encima del Bar (s=4..244, t=24..348, z=374..496; centro s=128, t=186, z=434)
    px, py = BAR.W2(128.0, 186.0)
    add('pap_cabin', (px, py, 434.0),
        (126.0, 164.0, 62.0), (122.0, 164.0, 64.0),
        (16.0, 16.0, 12.0), (16.0, 16.0, 12.0),
        yaw=BAR.WALL_YAW, res='4x')

    # 4. Carpa Oeste de Boxes (S=0..382, T=-94..+114; centro S=191, T=10)
    bw_x, bw_y = box_xy(191.0, 10.0)
    bw_gz = float(ground_z(xs, ys, g, bw_x, bw_y))
    add('box_west', (bw_x, bw_y, bw_gz + 78.0),
        (195.0, 110.0, 82.0), (195.0, 110.0, 115.0),
        (28.0, 24.0, 20.0), (28.0, 24.0, 20.0),
        yaw=BOX_YAW, res='3x')

    # 5. Carpa Este de Boxes (S=382..765, T=-94..+114; centro S=573, T=10)
    be_x, be_y = box_xy(573.0, 10.0)
    be_gz = float(ground_z(xs, ys, g, be_x, be_y))
    add('box_east', (be_x, be_y, be_gz + 78.0),
        (195.0, 110.0, 82.0), (195.0, 110.0, 115.0),
        (28.0, 24.0, 20.0), (28.0, 24.0, 20.0),
        yaw=BOX_YAW, res='3x')

    # --- 2) EXTERIORES LOCALES (reflejos precisos de farolas, puente y fuego) ---
    # 6. Terraza exterior del Bar (s=240, t=-85, sobre la plaqueta blanca)
    tx, ty = BAR.W2(240.0, -85.0)
    add('bar_terrace', (tx, ty, BAR.TERRACE_Z + 72.0),
        (280.0, 95.0, 76.0), (295.0, 88.0, 140.0),
        (48.0, 32.0, 32.0), (48.0, 32.0, 32.0),
        yaw=BAR.WALL_YAW, res='3x')

    # 7. Entorno del Puente peatonal (centro del tablero y pista inferior)
    pr_x, pr_y, _ = BR.bridge_world(14.0, 0.0, 0.0)
    pr_gz = float(ground_z(xs, ys, g, pr_x, pr_y))
    add('bridge_area', (pr_x, pr_y, pr_gz + 105.0),
        (420.0, 220.0, 115.0), (420.0, 220.0, 165.0),
        (72.0, 64.0, 48.0), (72.0, 64.0, 48.0),
        yaw=BR.BRIDGE_AXIS[2], res='3x')

    # 8. Recta de Meta / Parrilla (charcos junto a meta + farola sur_meta)
    mz = float(ground_z(xs, ys, g, 1260.0, -1540.0))
    add('recta_meta', (1260.0, -1540.0, mz + 95.0),
        (440.0, 280.0, 105.0), (440.0, 280.0, 180.0),
        (80.0, 64.0, 48.0), (80.0, 64.0, 48.0),
        yaw=15.8, res='3x')

    # 9. Recta Sur y Curva Sur / Hoguera SO (reflejo calido de bidon y fuego)
    sz = float(ground_z(xs, ys, g, -320.0, -2060.0))
    add('recta_sur', (-320.0, -2060.0, sz + 95.0),
        (680.0, 360.0, 110.0), (680.0, 360.0, 190.0),
        (96.0, 80.0, 64.0), (96.0, 80.0, 64.0),
        yaw=14.0, res='3x')

    # 10. Curva Oeste / Juggernog
    wz = float(ground_z(xs, ys, g, -1820.0, -1120.0))
    add('curva_oeste', (-1820.0, -1120.0, wz + 95.0),
        (360.0, 620.0, 110.0), (360.0, 620.0, 190.0),
        (80.0, 96.0, 64.0), (80.0, 96.0, 64.0),
        yaw=0.0, res='3x')

    # 11. Recta Norte (tramo largo con farolas norte_02 y norte_03)
    nz = float(ground_z(xs, ys, g, 240.0, -390.0))
    add('recta_norte', (240.0, -390.0, nz + 95.0),
        (760.0, 240.0, 110.0), (760.0, 240.0, 190.0),
        (96.0, 64.0, 64.0), (96.0, 64.0, 64.0),
        yaw=-10.0, res='3x')

    # 12. Carretera Norte Este (zona coches siniestrados y salida Puerta 8)
    cz = float(ground_z(xs, ys, g, 1520.0, -470.0))
    add('carretera_este', (1520.0, -470.0, cz + 100.0),
        (680.0, 320.0, 115.0), (680.0, 320.0, 200.0),
        (96.0, 72.0, 64.0), (96.0, 72.0, 64.0),
        yaw=-14.0, res='3x')

    return probes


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

    xs, ys, g = terrain_grid(text)
    ent_nums = [int(m.group(1)) for m in re.finditer(r'^// entity (\d+)', text, re.M)]
    next_ent = (max(ent_nums) + 1) if ent_nums else 1600

    probes = build_probes(xs, ys, g, next_ent)
    ents_block = B_ENTS + '\n' + '\n'.join(probes) + '\n' + E_ENTS + '\n'

    bad_guids = [
        g_str for g_str in re.findall(r'guid "\{([^}]+)\}"', ents_block)
        if not re.fullmatch(r'[0-9A-Fa-f-]+', g_str)
    ]
    assert not bad_guids, f'GUIDs no hexadecimales detectados: {bad_guids[:5]}'

    print(f'[GIANT_F4] Reflection probes locales generadas: {len(probes)} (5 interiores + 7 exteriores)')
    if args.dry_run:
        print('[GIANT_F4] --dry-run completado sin escribir el .map.')
        return

    if not text.endswith('\n'):
        text += '\n'
    text = text + ents_block

    with open(args.map, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print(f'[GIANT_F4] Escrito correctamente en {args.map}')


if __name__ == '__main__':
    main()
