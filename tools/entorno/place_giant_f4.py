"""place_giant_f4.py - Fase 4 de ambientacion inspirada en The Giant (reflection_probe locales).

Que anade en el .map (100% idempotente, bloque BEGIN/END_AUTO_MONTECALO_GIANT_F4_ENTS
en la capa `000_Global/07_Iluminacion`, complementando las 5 probes existentes con 11
probes locales de menor volumen para interiores cerrados y sectores iluminados):
  Interiores (evitan que el suelo de plaqueta/sangre refleje el cielo exterior):
    1. Salon principal del Bar (centro + barra en L + damero)
    2. Bano / Aseos del Bar (reflejo verdoso del fluorescente sobre plaquetas y sangre)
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


def make_target_plane(normal, point, origin):
    """Construye un plano de proyeccion de reflejo `nx ny nz w` en coordenadas de mundo.

    Formato verificado en zm_giant_light.map + Reflection_Probes.pdf:
      - `normal` es la normal unitaria HACIA EL INTERIOR de la sala (apuntando al centro `origin`).
      - `w = n . point` (con `point` desplazado 2 u. hacia dentro desde la pared/suelo/techo).
      - Comprueba que `n . origin > w` para garantizar orientacion correcta.
    """
    nx, ny, nz = normal
    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    w = nx * point[0] + ny * point[1] + nz * point[2]
    dist = nx * origin[0] + ny * origin[1] + nz * origin[2] - w
    if dist < 0.0:
        nx, ny, nz, w = -nx, -ny, -nz, -w
        dist = -dist
    assert dist > 1.0, f'targetPlane demasiado cerca/invertido respecto a origin ({dist:.2f} u.)'
    return f'{fm(nx)} {fm(ny)} {fm(nz)} {fm(w)}'


def emit_probe(ent_idx, name, origin, size_min, size_max, blend_mins, blend_maxs,
               angles=(0.0, 0.0, 0.0), resolution='3x', target_planes=None):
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
        '"ao_power" "1"',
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
    ]
    if target_planes:
        for i, tp in enumerate(target_planes[:6]):
            lines.append(f'"targetPlane{i}" "{tp}"')
    lines.append('}')
    return '\n'.join(lines)


def build_probes(xs, ys, g, start_idx):
    probes = []
    idx = start_idx

    def add(name, origin, smin, smax, bmin, bmax, yaw=0.0, res='3x', target_planes=None):
        nonlocal idx
        probes.append(emit_probe(idx, name, origin, smin, smax, bmin, bmax,
                                 angles=(0.0, yaw % 360.0, 0.0), resolution=res,
                                 target_planes=target_planes))
        idx += 1

    # Vectores unitarios de los marcos locales del Bar y las Carpas de Boxes
    bar_a = math.radians(BAR.WALL_YAW)
    bar_u = (math.cos(bar_a), math.sin(bar_a), 0.0)
    bar_n = (-math.sin(bar_a), math.cos(bar_a), 0.0)
    box_a = math.radians(BOX_YAW)
    box_u = (math.cos(box_a), math.sin(box_a), 0.0)
    box_n = (-math.sin(box_a), math.cos(box_a), 0.0)

    # --- 1) INTERIORES CERRADOS (1 sonda/sala ajustada, sin invadir sala contigua, 6 targetPlane) ---
    # 1. Salon del Bar (s=-10..385, t=0..371, z=222..359.5; pared oeste oblicua OUTLINE[0]->OUTLINE[4])
    bx, by = BAR.W2(185.0, 185.0)
    bar_orig = (bx, by, 290.0)
    win_mid = (0.5 * (BAR.OUTLINE[0][0] + BAR.OUTLINE[4][0]),
               0.5 * (BAR.OUTLINE[0][1] + BAR.OUTLINE[4][1]))
    win_n = (BAR.WIN_N[0], BAR.WIN_N[1], 0.0)
    bar_planes = [
        make_target_plane((0.0, 0.0, 1.0), (bx, by, BAR.FLOOR_Z + 2.0), bar_orig),
        make_target_plane((0.0, 0.0, -1.0), (bx, by, BAR.DROP_CEIL_Z - 2.0), bar_orig),
        make_target_plane(bar_n, (*BAR.W2(185.0, 2.0), 290.0), bar_orig),
        make_target_plane((-bar_n[0], -bar_n[1], 0.0), (*BAR.W2(185.0, 369.0), 290.0), bar_orig),
        make_target_plane((-bar_u[0], -bar_u[1], 0.0), (*BAR.W2(BAR.BATH_WALL_S0 - 2.0, 185.0), 290.0), bar_orig),
        make_target_plane(win_n, (win_mid[0] + 2.0 * win_n[0], win_mid[1] + 2.0 * win_n[1], 290.0), bar_orig),
    ]
    add('bar_salon', bar_orig,
        (195.0, 185.0, 68.0), (200.0, 185.0, 70.0),
        (14.0, 14.0, 10.0), (14.0, 14.0, 10.0),
        yaw=BAR.WALL_YAW, res='4x', target_planes=bar_planes)

    # 2. Bano / Aseos del Bar (estrictamente s=393..525.5, t=0..371, z=222..359.5)
    ax, ay = BAR.W2(459.25, 185.5)
    bano_orig = (ax, ay, 290.0)
    bano_planes = [
        make_target_plane((0.0, 0.0, 1.0), (ax, ay, BAR.FLOOR_Z + 2.0), bano_orig),
        make_target_plane((0.0, 0.0, -1.0), (ax, ay, BAR.DROP_CEIL_Z - 2.0), bano_orig),
        make_target_plane(bar_n, (*BAR.W2(459.25, 2.0), 290.0), bano_orig),
        make_target_plane((-bar_n[0], -bar_n[1], 0.0), (*BAR.W2(459.25, 369.0), 290.0), bano_orig),
        make_target_plane(bar_u, (*BAR.W2(BAR.BATH_WALL_S1 + 2.0, 185.5), 290.0), bano_orig),
        make_target_plane((-bar_u[0], -bar_u[1], 0.0), (*BAR.W2(523.5, 185.5), 290.0), bano_orig),
    ]
    add('bar_bano', bano_orig,
        (66.0, 185.0, 68.0), (66.0, 185.0, 70.0),
        (10.0, 10.0, 8.0), (10.0, 10.0, 8.0),
        yaw=BAR.WALL_YAW, res='4x', target_planes=bano_planes)

    # 3. Carpa Oeste de Boxes (S=0..382.5, T=-94..+114; centro S=191.25, T=10)
    bw_x, bw_y = box_xy(191.25, 10.0)
    bw_gz = float(ground_z(xs, ys, g, bw_x, bw_y))
    bw_orig = (bw_x, bw_y, bw_gz + 76.0)
    bw_planes = [
        make_target_plane((0.0, 0.0, 1.0), (bw_x, bw_y, bw_gz + 2.0), bw_orig),
        make_target_plane((0.0, 0.0, -1.0), (bw_x, bw_y, bw_gz + 142.0), bw_orig),
        make_target_plane(box_n, (*box_xy(191.25, -92.0), bw_orig[2]), bw_orig),
        make_target_plane((-box_n[0], -box_n[1], 0.0), (*box_xy(191.25, 112.0), bw_orig[2]), bw_orig),
        make_target_plane(box_u, (*box_xy(2.0, 10.0), bw_orig[2]), bw_orig),
        make_target_plane((-box_u[0], -box_u[1], 0.0), (*box_xy(380.5, 10.0), bw_orig[2]), bw_orig),
    ]
    add('box_west', bw_orig,
        (191.0, 104.0, 78.0), (191.0, 104.0, 78.0),
        (24.0, 16.0, 16.0), (24.0, 16.0, 16.0),
        yaw=BOX_YAW, res='3x', target_planes=bw_planes)

    # 4. Carpa Este de Boxes (S=382.5..765, T=-94..+114; centro S=573.75, T=10)
    be_x, be_y = box_xy(573.75, 10.0)
    be_gz = float(ground_z(xs, ys, g, be_x, be_y))
    be_orig = (be_x, be_y, be_gz + 76.0)
    be_planes = [
        make_target_plane((0.0, 0.0, 1.0), (be_x, be_y, be_gz + 2.0), be_orig),
        make_target_plane((0.0, 0.0, -1.0), (be_x, be_y, be_gz + 142.0), be_orig),
        make_target_plane(box_n, (*box_xy(573.75, -92.0), be_orig[2]), be_orig),
        make_target_plane((-box_n[0], -box_n[1], 0.0), (*box_xy(573.75, 112.0), be_orig[2]), be_orig),
        make_target_plane(box_u, (*box_xy(384.5, 10.0), be_orig[2]), be_orig),
        make_target_plane((-box_u[0], -box_u[1], 0.0), (*box_xy(763.0, 10.0), be_orig[2]), be_orig),
    ]
    add('box_east', be_orig,
        (191.0, 104.0, 78.0), (191.0, 104.0, 78.0),
        (24.0, 16.0, 16.0), (24.0, 16.0, 16.0),
        yaw=BOX_YAW, res='3x', target_planes=be_planes)

    # --- 2) EXTERIORES LOCALES (mosaico sin duplicados, fundido amplio 112..176 u.) ---
    # 5. Terraza exterior del Bar (llega justo hasta la fachada sur t=0 sin entrar al Bar)
    tx, ty = BAR.W2(250.0, -95.0)
    add('bar_terrace', (tx, ty, BAR.TERRACE_Z + 76.0),
        (320.0, 130.0, 82.0), (310.0, 95.0, 150.0),
        (96.0, 64.0, 32.0), (96.0, 32.0, 32.0),
        yaw=BAR.WALL_YAW, res='3x')

    # 6. Entorno del Puente peatonal (origen a +68 u. sobre pista = 42 u. bajo el tablero)
    pr_x, pr_y, _ = BR.bridge_world(14.0, 0.0, 0.0)
    pr_gz = float(ground_z(xs, ys, g, pr_x, pr_y))
    add('bridge_area', (pr_x, pr_y, pr_gz + 68.0),
        (420.0, 260.0, 80.0), (420.0, 260.0, 225.0),
        (128.0, 96.0, 48.0), (128.0, 96.0, 48.0),
        yaw=BR.BRIDGE_AXIS[2], res='3x')

    # 7. Recta de Meta / Parrilla y acceso sur del Bar
    mz = float(ground_z(xs, ys, g, 1440.0, -1580.0))
    add('recta_meta', (1440.0, -1580.0, mz + 95.0),
        (560.0, 320.0, 110.0), (620.0, 320.0, 190.0),
        (144.0, 112.0, 64.0), (144.0, 112.0, 64.0),
        yaw=15.0, res='3x')

    # 8. Recta Sur y Hoguera SO
    sz = float(ground_z(xs, ys, g, -160.0, -2060.0))
    add('recta_sur', (-160.0, -2060.0, sz + 95.0),
        (1080.0, 360.0, 115.0), (1080.0, 360.0, 195.0),
        (176.0, 128.0, 64.0), (176.0, 128.0, 64.0),
        yaw=13.0, res='3x')

    # 9. Paddock Central / Chicane / Hoguera de neumaticos (entre carpas y recta sur)
    pz = float(ground_z(xs, ys, g, -120.0, -1460.0))
    add('paddock_center', (-120.0, -1460.0, pz + 95.0),
        (1080.0, 360.0, 115.0), (1060.0, 360.0, 195.0),
        (176.0, 128.0, 64.0), (176.0, 128.0, 64.0),
        yaw=5.0, res='3x')

    # 10. Curva Suroeste
    swz = float(ground_z(xs, ys, g, -1720.0, -2040.0))
    add('curva_sw', (-1720.0, -2040.0, swz + 95.0),
        (660.0, 420.0, 115.0), (660.0, 420.0, 195.0),
        (144.0, 128.0, 64.0), (144.0, 128.0, 64.0),
        yaw=0.0, res='3x')

    # 11. Curva Oeste / Juggernog
    wz = float(ground_z(xs, ys, g, -1780.0, -1180.0))
    add('curva_oeste', (-1780.0, -1180.0, wz + 95.0),
        (600.0, 540.0, 115.0), (620.0, 540.0, 195.0),
        (144.0, 144.0, 64.0), (144.0, 144.0, 64.0),
        yaw=0.0, res='3x')

    # 12. Curva Noroeste
    nwz = float(ground_z(xs, ys, g, -1640.0, -460.0))
    add('curva_nw', (-1640.0, -460.0, nwz + 95.0),
        (640.0, 340.0, 115.0), (640.0, 360.0, 195.0),
        (144.0, 112.0, 64.0), (144.0, 112.0, 64.0),
        yaw=0.0, res='3x')

    # 13. Recta Norte Oeste (Stamin-Up)
    rnwz = float(ground_z(xs, ys, g, -480.0, -520.0))
    add('recta_norte_w', (-480.0, -520.0, rnwz + 95.0),
        (620.0, 300.0, 115.0), (620.0, 300.0, 195.0),
        (160.0, 96.0, 64.0), (160.0, 96.0, 64.0),
        yaw=-8.0, res='3x')

    # 14. Recta Norte Este (Speed Cola / Puerta 6)
    rnez = float(ground_z(xs, ys, g, 580.0, -660.0))
    add('recta_norte_e', (580.0, -660.0, rnez + 95.0),
        (560.0, 300.0, 115.0), (560.0, 300.0, 195.0),
        (160.0, 96.0, 64.0), (160.0, 96.0, 64.0),
        yaw=-12.0, res='3x')

    # 15. Carretera Norte Este (salida Puerta 8 y coches siniestrados este)
    cez = float(ground_z(xs, ys, g, 1560.0, -440.0))
    add('carretera_este', (1560.0, -440.0, cez + 100.0),
        (820.0, 340.0, 120.0), (820.0, 340.0, 200.0),
        (160.0, 96.0, 64.0), (160.0, 96.0, 64.0),
        yaw=-14.0, res='3x')

    # 16. Carretera Norte Oeste (tramo coches siniestrados oeste)
    cwz = float(ground_z(xs, ys, g, -380.0, -60.0))
    add('carretera_oeste', (-380.0, -60.0, cwz + 100.0),
        (1180.0, 340.0, 120.0), (1180.0, 360.0, 200.0),
        (160.0, 96.0, 64.0), (160.0, 96.0, 64.0),
        yaw=-8.0, res='3x')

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

    print(f'[GIANT_F4] Reflection probes locales generadas: {len(probes)} (4 interiores + 12 exteriores)')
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
