"""place_zona5_vegetacion.py - vegetacion asimetrica en los arcenes de la Zona 5 (carretera_heli_zone).

Dos perfiles diferenciados (configurables en zona5_vegetacion_config.json):
  - circuit_side (d < 0, borde interior/pista): vegetacion baja y plana (hojas/rastreras,
    cesped raso, matojos cortos y flores discretas). Prohibido arboles, helechos o arbustos.
  - forest_right_side (d > 0, lado derecho/bosque): capas densas (decals de hojas humedas y
    musgo, hierba alta y flores, helechos frondosos, arbustos oscuros y arboles de copa
    cerrada detras del clip exterior d = 224 u.).

Escribe en el .map (capa 000_Global/04_Entorno_Nativo, bloques idempotentes):
  - BEGIN/END_AUTO_MONTECALO_ZONA5_VEG_WORLD (mesh decals nonColliding de hojas/musgo)
  - BEGIN/END_AUTO_MONTECALO_ZONA5_VEG_ENTS  (misc_model sin colision)

No anade clips ni toca spawns, puertas (enter_carretera_heli / enter_carretera_bar), ventanas
de zombis, caja (chest_carretera), armas, radios ni reflection_probe. Apoya todo con Ground.z (tools/fase1/mapground.py).

Uso (con el .map cerrado en Radiant):
  uv run --offline --with numpy python tools\\entorno\\place_zona5_vegetacion.py [--dry-run] [--map RUTA] [--preview RUTA]
"""
import argparse
import json
import math
import os
import random
import re
import struct
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'fase1'), os.path.join(REPO, 'tools', 'fase2')]

import north_road_geom as NRG                                       # noqa: E402
import gen_north_road as GNR                                        # noqa: E402
import zonelib as ZL                                                # noqa: E402
import gen_fase2 as F2                                              # noqa: E402
from mapground import Ground                                        # noqa: E402
from place_ambientacion import angles, avoid_list, rz               # noqa: E402

CFG_PATH = os.path.join(HERE, 'zona5_vegetacion_config.json')
MARK_W_B = '// === BEGIN_AUTO_MONTECALO_ZONA5_VEG_WORLD ==='
MARK_W_E = '// === END_AUTO_MONTECALO_ZONA5_VEG_WORLD ==='
MARK_E_B = '// === BEGIN_AUTO_MONTECALO_ZONA5_VEG_ENTS ==='
MARK_E_E = '// === END_AUTO_MONTECALO_ZONA5_VEG_ENTS ==='

# Radios horizontales conservadores (u., a escala 1.0) para que ninguna hoja cruce la valla.
MODEL_RADIUS = {
    'p7_foliage_vines_floor_192_sway': 98.0,
    'p7_foliage_vines_floor_128_sway': 66.0,
    'p7_foliage_leaves_ivy_dead_128x64': 34.0,
    'p7_foliage_vines_floor_128x32_sway': 20.0,
    'p7_foliage_plant_clover_patch_01': 26.0,
    'p7_foliage_plant_clover_patch_02': 26.0,
    'p7_foliage_plant_heartleaf_03_low': 26.0,
    'p7_foliage_grass_tall_cluster_lrg_sway': 58.0,
    'p7_foliage_grass_tall_cluster_med_sway': 48.0,
    'p7_foliage_grass_large_sway': 46.0,
    'p7_foliage_grass_tall_cluster_sml_sway': 38.0,
    'p7_foliage_grass_02_sway': 64.0,
    'p7_foliage_weed_cluster_med_sway': 40.0,
    'p7_foliage_grass_tussock_green_1_sway': 28.0,
    'p7_foliage_grass_tussock_green_2_sway': 28.0,
    'p7_foliage_grass_tussock_green_3_sway': 28.0,
    'p7_foliage_grass_02_small': 18.0,
    'p7_foliage_weed_cluster_sml_b': 18.0,
    'p7_foliage_grass_flowers': 24.0,
    'p7_foliage_plant_lupine_2': 22.0,
    'p7_foliage_plant_lupine_3': 22.0,
    'p7_foliage_distictis_flowers_ground_128x32_yellow': 24.0,
}
CIRCUIT_ZONES = ('start_zone', 'recta_meta_zone', 'curva_sur_zone', 'paddock_central_zone')


def circuit_clearance_fn(text):
    """Devuelve funcion dist_to_circuit(x, y): <0 dentro del circuito jugable, >0 fuera."""
    grid = ZL.Grid(text)
    _, masks, _, _ = ZL.analyse(grid)
    circ_mask = np.zeros_like(masks['start_zone'], dtype=bool)
    for z in CIRCUIT_ZONES:
        if masks.get(z) is not None:
            circ_mask |= masks[z]
    cell_step = abs(ZL.X0 - ZL.X1) / ZL.NX
    bnd = np.zeros_like(circ_mask)
    bnd[1:-1, 1:-1] = circ_mask[1:-1, 1:-1] & (
        ~circ_mask[:-2, 1:-1] | ~circ_mask[2:, 1:-1] | ~circ_mask[1:-1, :-2] | ~circ_mask[1:-1, 2:]
    )
    by, bx = np.where(bnd)
    bx_w = ZL.X0 + (bx + 0.5) * cell_step
    by_w = ZL.Y0 + (by + 0.5) * cell_step

    def dist_to_circuit(x, y):
        j, i = ZL.cell(x, y)
        inside = 0 <= j < ZL.NY and 0 <= i < ZL.NX and bool(circ_mask[j, i])
        d = float(np.min(np.hypot(bx_w - x, by_w - y)))
        return -d if inside else d

    return dist_to_circuit


def fm(v):
    s = f'{v:.3f}'.rstrip('0').rstrip('.')
    return '0' if s in ('', '-0') else s


def strip_block(text, begin, end):
    pat = re.escape(begin) + r'.*?' + re.escape(end) + r'\n?'
    return re.sub(pat, '', text, flags=re.S)


def make_guid_fn(prefix_hex):
    state = [0]

    def next_guid():
        state[0] += 1
        return '{%s%04X-F5B1-11F1-9084-50BBB5EE4073}' % (prefix_hex, state[0])

    return next_guid


def slope_matrix(ground, x, y, r):
    """Matriz de rotacion que lleva +Z a la normal del terreno medida a radio r."""
    z_xm = ground.z(x - r, y)
    z_xp = ground.z(x + r, y)
    z_ym = ground.z(x, y - r)
    z_yp = ground.z(x, y + r)
    if None in (z_xm, z_xp, z_ym, z_yp):
        return np.eye(3)
    n = np.array([z_xm - z_xp, z_ym - z_yp, 2.0 * r], dtype=np.float64)
    n /= np.linalg.norm(n)
    if n[2] < 0.35:
        return np.eye(3)
    v = np.cross(np.array([0.0, 0.0, 1.0]), n)
    s = np.linalg.norm(v)
    if s < 1e-6:
        return np.eye(3)
    K = np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]])
    return np.eye(3) + K + (K @ K) / (1.0 + n[2])


def ground_z_min(ground, x, y, radius):
    """Cota minima del terreno en (x, y) y en el perimetro de radio `radius` (ancla raices en talud)."""
    z0 = ground.z(x, y)
    if z0 is None:
        return None
    zs = [z0]
    if radius > 0.0:
        for k in range(8):
            ang = k * (math.pi / 4.0)
            zv = ground.z(x + math.cos(ang) * radius, y + math.sin(ang) * radius)
            if zv is not None:
                zs.append(zv)
        r_mid = radius * 0.5
        for k in range(4):
            ang = k * (math.pi / 2.0)
            zv = ground.z(x + math.cos(ang) * r_mid, y + math.sin(ang) * r_mid)
            if zv is not None:
                zs.append(zv)
    return min(zs)


def emit_ground_decal(guid, layer, ground, mat, cx, cy, length_u, width_v, yaw_deg,
                      z_delta=0.35, grid_n=5, peak_alpha=180, rng=None, label='',
                      tile_uv=False, sort_layer='Grunge', editor_sort=-1):
    """Emite un brush `mesh` deferred decal nonColliding conformado al suelo con bordes suaves."""
    rad = math.radians(yaw_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    vx, vy = -math.sin(rad), math.cos(rad)
    hu, hv = length_u * 0.5, width_v * 0.5
    p1 = rng.uniform(0.0, 2.0 * math.pi) if rng else 0.0
    p2 = rng.uniform(0.0, 2.0 * math.pi) if rng else 1.2
    uv_off_u = rng.uniform(0.0, 512.0) if (rng and tile_uv) else 0.0
    uv_off_v = rng.uniform(0.0, 512.0) if (rng and tile_uv) else 0.0

    pts_z = []
    for r in range(grid_n):
        tv = 1.0 - 2.0 * (r / float(grid_n - 1))
        lv = tv * hv
        row = []
        for c in range(grid_n):
            tu = -1.0 + 2.0 * (c / float(grid_n - 1))
            lu = tu * hu
            wx = cx + lu * ux + lv * vx
            wy = cy + lu * uy + lv * vy
            wz = ground.z(wx, wy)
            if wz is None:
                return None
            row.append((wx, wy, wz + z_delta, tu, tv, lu, lv))
        pts_z.append(row)

    lines = []
    if label:
        lines.append(f'// zona5_veg_decal ({label})')
    lines.extend([
        '{',
        f' guid "{guid}"',
        ' mesh',
        ' {',
        f' layer "{layer}"',
        ' contents nonColliding;',
        ' toolFlags;',
        f'  {mat}',
        '  lightmap_gray',
        f'  {grid_n} {grid_n} 0 8',
    ])
    for r in range(grid_n):
        lines.append('  (')
        for c in range(grid_n):
            wx, wy, wz, tu, tv, lu, lv = pts_z[r][c]
            if r == 0 or r == grid_n - 1 or c == 0 or c == grid_n - 1:
                alpha = 0
            else:
                dist = math.hypot(tu, tv)
                ang = math.atan2(tv, tu)
                rmod = 1.0 + 0.14 * math.sin(2.0 * ang + p1) + 0.09 * math.cos(3.0 * ang + p2)
                d_eff = dist / max(0.55, rmod)
                falloff = max(0.0, 1.0 - d_eff * d_eff) ** 0.72
                alpha = int(round(max(24, min(255, peak_alpha * falloff))))
            if tile_uv:
                u_tex = (lu + hu) * 8.0 + uv_off_u
                v_tex = -(lv + hv) * 8.0 - uv_off_v
                lmu, lmv = u_tex / 1024.0, v_tex / 1024.0
            else:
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
        f'  decalEditorSort {editor_sort}',
        ' }',
        '}',
    ])
    return '\n'.join(lines)


def misc_model_ent(guid, layer, model, x, y, z, pitch, yaw, roll, scale=1.0):
    lines = [
        '{',
        f'guid "{guid}"',
        f'layer "{layer}"',
        '"classname" "misc_model"',
        f'"model" "{model}"',
        f'"origin" "{fm(x)} {fm(y)} {fm(z)}"',
        f'"angles" "{fm(pitch)} {fm(yaw)} {fm(roll)}"',
    ]
    if abs(scale - 1.0) > 1e-3:
        lines.append(f'"modelscale" "{fm(scale)}"')
    lines.append('}')
    return '\n'.join(lines)


def collect_existing(text, cfg):
    """Recoge props, vehiculos, arboles existentes y spawners de carretera_heli_zone."""
    props, vehicles, trees, spawners = [], [], [], []
    for m in re.finditer(r'^\{\n(?:(?!\{|\}).*\n)*?\}', text, re.M):
        kv = dict(re.findall(r'^"([^"]+)" "([^"]*)"', m.group(0), re.M))
        if 'origin' not in kv:
            continue
        x, y = [float(v) for v in kv['origin'].split()[:2]]
        md = kv.get('model', '')
        tn = kv.get('targetname', '')
        if tn == 'carretera_heli_zone_spawners' or tn == 'player_respawn_point' or tn == 'carretera_heli_zone_respawns':
            spawners.append((x, y, tn))
        if kv.get('classname') in ('misc_model', 'script_model'):
            if 'p7_foliage_tree_' in md and 'acacia_bush' not in md:
                trees.append((x, y))
            elif 'veh_' in md or 'mc_veh_' in md:
                vehicles.append((x, y))
            elif 'p7_foliage_' not in md:
                props.append((x, y))
    return props, vehicles, trees, spawners


def in_window_corridor(x, y, win_cfg):
    half_w = win_cfg['width'] * 0.5
    length = win_cfg['length']
    for wx, wy, ex, ey in win_cfg['salidas']:
        dx, dy = ex - wx, ey - wy
        ln = math.hypot(dx, dy)
        if ln < 1e-3:
            continue
        ux, uy = dx / ln, dy / ln
        vx, vy = x - wx, y - wy
        proj = vx * ux + vy * uy
        perp = abs(ux * vy - uy * vx)
        if -25.0 <= proj <= length and perp <= half_w:
            return True
    return False


def write_png(path, rgb):
    """Guarda un array uint8 (H, W, 3) como PNG sin depender de matplotlib/Pillow."""
    h, w, _ = rgb.shape
    raw = b''.join(b'\x00' + rgb[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(png)


def render_preview(path, road, cfg, placed, existing_trees, vehicles):
    """Vista cenital PNG distinguiendo ambos arcenes (circuit_side vs forest_right_side)."""
    pts, _tg, on, _sc = road
    W, H = 1600, 760
    x0, x1 = -2800.0, 3200.0
    y0, y1 = -1650.0, 580.0
    img = np.full((H, W, 3), (18, 22, 24), dtype=np.uint8)

    def to_px(x, y):
        px = int(round((x - x0) / (x1 - x0) * (W - 1)))
        py = int(round((y1 - y) / (y1 - y0) * (H - 1)))
        return px, py

    def disc(x, y, rad_px, color, ring=False):
        cx, cy = to_px(x, y)
        r2 = rad_px * rad_px
        for dy in range(-rad_px, rad_px + 1):
            yy = cy + dy
            if not (0 <= yy < H):
                continue
            for dx in range(-rad_px, rad_px + 1):
                xx = cx + dx
                if not (0 <= xx < W):
                    continue
                d2 = dx * dx + dy * dy
                if d2 <= r2 and (not ring or d2 >= (rad_px - 2) * (rad_px - 2)):
                    img[yy, xx] = color

    # Bandas de arcen y asfalto
    for i in range(0, len(pts), 1):
        p, n = pts[i], on[i]
        for d in range(-230, -148, 8):
            q = p + n * d
            disc(q[0], q[1], 2, (42, 56, 38))   # circuit_side shoulder tint
        for d in range(-148, 149, 10):
            q = p + n * d
            disc(q[0], q[1], 2, (52, 55, 62))   # asphalt
        for d in range(148, 240, 8):
            q = p + n * d
            disc(q[0], q[1], 2, (34, 48, 30))   # forest_right_side shoulder tint
        for d in range(240, 420, 14):
            q = p + n * d
            disc(q[0], q[1], 3, (22, 34, 24))   # forest bank
        # Linea de clip exterior d = 224
        q = p + n * NRG.OUTER_CLIP_OFF
        disc(q[0], q[1], 1, (190, 130, 50))

    # Arboles existentes (NORTH_ROAD)
    for tx, ty in existing_trees:
        disc(tx, ty, 7, (38, 82, 50))

    # Colores por capa/perfil
    palette = {
        ('circuit_side', 'leaves_damp_decals'): (135, 95, 55),
        ('circuit_side', 'fallen_leaves_ivy'): (165, 115, 65),
        ('circuit_side', 'tall_grass_meadow'): (110, 210, 95),
        ('circuit_side', 'wildflowers_forest'): (235, 200, 245),
        ('circuit_side', 'fence_base_low_grass'): (150, 215, 110),
        ('forest_right_side', 'leaves_damp_decals'): (135, 95, 55),
        ('forest_right_side', 'fallen_leaves_ivy'): (165, 115, 65),
        ('forest_right_side', 'tall_grass_meadow'): (90, 190, 90),
        ('forest_right_side', 'wildflowers_forest'): (225, 195, 245),
        ('forest_right_side', 'ferns_bank'): (45, 210, 130),
        ('forest_right_side', 'shrubs_dense'): (30, 140, 75),
        ('forest_right_side', 'canopy_trees'): (20, 95, 55),
    }
    radii = {
        'leaves_damp_decals': 6, 'fallen_leaves_ivy': 3, 'tall_grass_meadow': 3, 'wildflowers_forest': 3,
        'fence_base_low_grass': 2,
        'ferns_bank': 4, 'shrubs_dense': 6, 'canopy_trees': 12,
    }
    for side, layer_name, x, y in placed:
        col = palette.get((side, layer_name), (200, 200, 200))
        rad = radii.get(layer_name, 3)
        disc(x, y, rad, col)
        if layer_name == 'canopy_trees':
            disc(x, y, 3, (12, 55, 32))

    # Vehiculos y exclusiones
    for vx, vy in vehicles:
        disc(vx, vy, 5, (140, 140, 155))
    for pt in cfg['exclusions']['points']:
        disc(pt['x'], pt['y'], 10, (240, 80, 70), ring=True)
    for wx, wy, _ex, _ey in cfg['exclusions']['zombie_windows']['salidas']:
        disc(wx, wy, 7, (255, 190, 60), ring=True)

    # Leyenda compacta (esquina inferior derecha: cajas de color)
    ly = H - 30
    lx = 24
    for col in ((175, 220, 95), (245, 240, 130), (165, 115, 65), (45, 210, 130), (30, 140, 75), (20, 95, 55), (240, 80, 70)):
        img[ly:ly + 14, lx:lx + 24] = col
        lx += 34

    write_png(path, img)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=ZL.MAP_PATH)
    ap.add_argument('--preview', default='')
    a = ap.parse_args()

    cfg = json.load(open(CFG_PATH, encoding='utf-8'))
    layer = cfg['layer']
    raw = open(a.map, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    text = strip_block(text, MARK_W_B, MARK_W_E)
    text = strip_block(text, MARK_E_B, MARK_E_E)
    if f'"{layer}" flags' not in text:
        sys.exit(f'[ZONA5_VEG] No encuentro la capa {layer} en el .map.')

    ground = Ground(text)
    road = NRG.sample_centerline()
    pts, tang, out_n, s_cum = road
    in_lim = GNR.build_fence_inner_limit(pts, out_n)
    total_s = float(s_cum[-1])
    s_lo = max(0.0, float(cfg['s_range'][0]))
    s_hi = min(total_s, float(cfg['s_range'][1]))

    def fence_d_at(s):
        idx = int(np.searchsorted(s_cum, float(np.clip(s, s_cum[0], s_cum[-1])), side='right')) - 1
        idx = max(0, min(len(in_lim) - 1, idx))
        return float(in_lim[idx])

    dist_to_circuit = circuit_clearance_fn(text)
    avoid = avoid_list(text)
    props, vehicles, existing_trees, spawners = collect_existing(text, cfg)
    exc = cfg['exclusions']
    rng = random.Random(cfg['seed'])

    w_guid = make_guid_fn('D5A1')
    e_guid = make_guid_fn('D5A2')
    world = [MARK_W_B]
    ents = [MARK_E_B]
    placed = []
    counts = {}

    # Seguimiento de separacion por capa y arboles globales
    layer_pts = {}
    all_tree_pts = list(existing_trees)

    def in_barrier_puddle(x, y):
        for bp in exc.get('barrier_puddles', []):
            ax, ay = bp['a']
            bx, by = bp['b']
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy)
            if ln < 1e-3:
                continue
            ux, uy = dx / ln, dy / ln
            nx, ny = -uy, ux
            mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
            vx, vy = x - mx, y - my
            proj_u = abs(vx * ux + vy * uy)
            proj_n = vx * nx + vy * ny
            if proj_u <= (ln * 0.5 + float(bp.get('pad_side', 18.0))) and -float(bp.get('depth_in', 18.0)) <= proj_n <= float(bp.get('depth_out', 120.0)):
                return True
        return False

    def blocked(x, y, s, d, is_tree=False, is_decal=False, walkable_low=False):
        if ground.z(x, y) is None:
            return True
        if in_barrier_puddle(x, y):
            return True
        if walkable_low:
            # Vegetacion baja 100% pisable (col=0): solo deja libres umbrales de puertas, ventanas y centro de coches
            for pt in exc['points']:
                if pt['name'] in ('enter_carretera_bar', 'enter_carretera_heli') and math.hypot(x - pt['x'], y - pt['y']) < 52.0:
                    return True
                if pt['name'] in ('ar_marksman', 'mc_probe_carretera_este', 'mc_probe_carretera_oeste') and math.hypot(x - pt['x'], y - pt['y']) < 24.0:
                    return True
            for wx, wy, _ex, _ey in exc['zombie_windows']['salidas']:
                if math.hypot(x - wx, y - wy) < 32.0:
                    return True
            if not is_decal:
                for vx, vy in vehicles:
                    if math.hypot(x - vx, y - vy) < 24.0:
                        return True
            return False
        if in_window_corridor(x, y, exc['zombie_windows']) and not is_decal:
            return True
        for pt in exc['points']:
            r_lim = pt['r_tree'] if is_tree else pt['r']
            if math.hypot(x - pt['x'], y - pt['y']) < r_lim:
                return True
        if not is_decal:
            for sx, sy, _tn in spawners:
                if math.hypot(x - sx, y - sy) < exc['spawner_clear_r']:
                    return True
            for ax, ay, dist, _what in avoid:
                if math.hypot(x - ax, y - ay) < dist:
                    return True
            for vx, vy in vehicles:
                if math.hypot(x - vx, y - vy) < exc['vehicle_clear_r']:
                    return True
            if not is_tree:
                for px, py in props:
                    if math.hypot(x - px, y - py) < exc['prop_clear_r']:
                        return True
        if is_tree:
            # Arboles siempre detras del clip exterior
            if d < NRG.OUTER_CLIP_OFF + 24.0:
                return True
            for tx, ty in all_tree_pts:
                if math.hypot(x - tx, y - ty) < exc['existing_tree_min_dist']:
                    return True
        return False

    for side in ('circuit_side', 'forest_right_side'):
        # Semillas independientes por lado para poder tunear el lado circuito sin mover el bosque
        rng = random.Random(cfg['seed'] + (101 if side == 'circuit_side' else 0))
        for lcfg in cfg[side]['layers']:
            lname = lcfg['name']
            key = (side, lname)
            layer_pts[key] = []
            counts[key] = 0
            is_decal = lcfg['kind'] == 'decal'
            is_tree = bool(lcfg.get('is_tree', False))
            walkable_low = bool(lcfg.get('walkable_low', False))
            clamp_fence = bool(lcfg.get('clamp_fence', False))
            min_dist = float(lcfg['min_dist'])

            s = s_lo + rng.uniform(0.0, lcfg['s_step'] * 0.6)
            while s <= s_hi:
                if rng.random() <= lcfg['prob']:
                    d_lo_cur, d_hi_cur = float(lcfg['d_range'][0]), float(lcfg['d_range'][1])
                    if is_decal:
                        mat = rng.choice(lcfg['materials'])
                        su = rng.uniform(lcfg['size_u'][0], lcfg['size_u'][1])
                        sv = rng.uniform(lcfg['size_v'][0], lcfg['size_v'][1])
                        yaw_off = rng.uniform(-6.0, 6.0) if clamp_fence else rng.uniform(-18.0, 18.0)
                        ang_off = math.radians(abs(yaw_off))
                        r_eff = (sv * 0.5) * math.cos(ang_off) + (su * 0.5) * math.sin(ang_off)
                        model, scale = None, 1.0
                    else:
                        model = rng.choice(lcfg['models'])
                        scale = rng.uniform(lcfg['scale'][0], lcfg['scale'][1])
                        r_eff = MODEL_RADIUS.get(model, 36.0) * scale
                        mat, su, sv, yaw_off = None, 0.0, 0.0, 0.0
                    f_margin = float(lcfg.get('fence_margin', 18.0))
                    c_margin = float(lcfg.get('circuit_margin', 52.0))
                    f_band_max = lcfg.get('fence_band_max')
                    if clamp_fence:
                        d_min_fence = fence_d_at(s) + r_eff + f_margin
                        if (not is_decal) and d_min_fence > d_hi_cur - 2.0 and lcfg.get('compact_models'):
                            model = rng.choice(lcfg['compact_models'])
                            scale = min(scale, 0.92)
                            r_eff = MODEL_RADIUS.get(model, 36.0) * scale
                            d_min_fence = fence_d_at(s) + r_eff + f_margin
                        if f_band_max is not None:
                            d_hi_cur = min(d_hi_cur, d_min_fence + float(f_band_max))
                        if d_min_fence > d_hi_cur:
                            s += max(20.0, lcfg['s_step'] + rng.uniform(-lcfg['s_jitter'], lcfg['s_jitter']))
                            continue
                        d_lo_cur = max(d_lo_cur, d_min_fence)
                    d = rng.uniform(d_lo_cur, d_hi_cur)
                    c, tg, on = NRG.eval_at_s(pts, tang, out_n, s_cum, s)
                    wx = float(c[0] + on[0] * d)
                    wy = float(c[1] + on[1] * d)
                    # Verificar separacion dentro de la misma capa y resguardo respecto al circuito jugable
                    too_close = any(math.hypot(wx - ox, wy - oy) < min_dist for ox, oy in layer_pts[key])
                    circuit_ok = (not clamp_fence) or (dist_to_circuit(wx, wy) >= r_eff + c_margin)
                    if not too_close and circuit_ok and not blocked(wx, wy, s, d, is_tree=is_tree, is_decal=is_decal, walkable_low=walkable_low):
                        yaw_road = math.degrees(math.atan2(tg[1], tg[0]))
                        if is_decal:
                            alpha = rng.randint(lcfg['alpha'][0], lcfg['alpha'][1])
                            yaw = yaw_road + yaw_off
                            blk = emit_ground_decal(
                                w_guid(), layer, ground, mat, wx, wy, su, sv, yaw,
                                z_delta=lcfg['z_delta'], peak_alpha=alpha, rng=rng,
                                label=f'{side}_{lname}_{counts[key]}',
                            )
                            if blk:
                                world.append(blk)
                                layer_pts[key].append((wx, wy))
                                placed.append((side, lname, wx, wy))
                                counts[key] += 1
                        else:
                            root_r = float(lcfg.get('root_radius', 0.0)) * scale
                            z_base = ground_z_min(ground, wx, wy, root_r) if root_r > 0.0 else ground.z(wx, wy)
                            wz = z_base - rng.uniform(lcfg['z_sink'][0], lcfg['z_sink'][1])
                            if lcfg.get('align_road', False):
                                aj = float(lcfg.get('align_jitter', 18.0))
                                yaw = yaw_road + rng.uniform(-aj, aj) + (180.0 if rng.random() < 0.5 else 0.0)
                            else:
                                yaw = rng.uniform(0.0, 360.0)
                            tilt_r = lcfg.get('tilt_r', 0)
                            if tilt_r > 0:
                                T = slope_matrix(ground, wx, wy, tilt_r)
                                pitch, yaw_f, roll = angles(T @ rz(yaw))
                            else:
                                pitch, yaw_f, roll = 0.0, yaw, 0.0
                            ents.append(misc_model_ent(e_guid(), layer, model, wx, wy, wz, pitch, yaw_f, roll, scale))
                            layer_pts[key].append((wx, wy))
                            if is_tree:
                                all_tree_pts.append((wx, wy))
                            placed.append((side, lname, wx, wy))
                            counts[key] += 1
                s += max(20.0, lcfg['s_step'] + rng.uniform(-lcfg['s_jitter'], lcfg['s_jitter']))

    # Charcos de barro delante de barreras comprables (p. ej. Puerta 6 enter_carretera_heli)
    n_puddle_decals = 0
    bp_rng = random.Random(cfg['seed'] + 777)
    for bp in exc.get('barrier_puddles', []):
        ax, ay = bp['a']
        bx, by = bp['b']
        dx, dy = bx - ax, by - ay
        ln = math.hypot(dx, dy)
        if ln < 1e-3:
            continue
        ux, uy = dx / ln, dy / ln
        nx, ny = -uy, ux
        mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
        yaw_u = math.degrees(math.atan2(uy, ux))
        for idx, dc in enumerate(bp.get('decals', [])):
            cx = mx + ux * float(dc.get('off_u', 0.0)) + nx * float(dc.get('off_n', 50.0))
            cy = my + uy * float(dc.get('off_u', 0.0)) + ny * float(dc.get('off_n', 50.0))
            blk = emit_ground_decal(
                w_guid(), layer, ground, dc['mat'], cx, cy,
                float(dc['size_u']), float(dc['size_v']), yaw_u + float(dc.get('yaw_off', 0.0)),
                z_delta=float(dc.get('z_delta', 1.10)), grid_n=int(dc.get('grid_n', 5)),
                peak_alpha=int(dc.get('alpha', 235)), rng=bp_rng,
                label=f"barrier_puddle_{bp['name']}_{idx}",
                tile_uv=bool(dc.get('tile_uv', False)),
                sort_layer=dc.get('sort', 'Grunge'),
                editor_sort=int(dc.get('editor_sort', -1)),
            )
            if blk:
                world.append(blk)
                n_puddle_decals += 1

    world.append(MARK_W_E)
    ents.append(MARK_E_E)

    # Resumen por perfil y capa
    n_world = sum(v for (_, ln), v in counts.items() if 'decals' in ln) + n_puddle_decals
    n_ents = sum(v for (_, ln), v in counts.items() if 'decals' not in ln)
    print(f'[ZONA5_VEG] total={n_ents} misc_model + {n_world} mesh decals ({n_puddle_decals} charco barrera) (capa {layer})')
    for side in ('circuit_side', 'forest_right_side'):
        tot = sum(counts[(side, l['name'])] for l in cfg[side]['layers'])
        detail = ', '.join(f"{l['name']}={counts[(side, l['name'])]}" for l in cfg[side]['layers'])
        print(f'  - {side} ({tot}): {detail}')

    # Vista previa cenital PNG
    prev = a.preview or os.path.join(REPO, cfg['preview_path'])
    render_preview(prev, road, cfg, placed, existing_trees, vehicles)
    print(f'[PREVIEW] {prev}')

    # Insertar y validar con zonelib
    doc = F2.MapDoc(text)
    end_w = doc.find(F2.G_WORLD)[1]
    doc.lines[end_w:end_w] = world
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += ents + ['']
    out = doc.text()

    rep, _, _, ok = ZL.analyse(ZL.Grid(out))
    print('[ZONA5_VEG] ' + rep[0])
    if not ok:
        sys.exit('\n'.join(rep) + '\n[ZONA5_VEG] Fallo validacion de zonas; no escribo el .map.')

    if a.dry_run:
        print('[DRY-RUN] .map no modificado.')
        return

    with open(a.map, 'w', encoding='utf-8', newline='') as fh:
        fh.write(out.replace('\n', nl))
    print(f'[MAP] actualizado: {a.map}')


if __name__ == '__main__':
    main()
