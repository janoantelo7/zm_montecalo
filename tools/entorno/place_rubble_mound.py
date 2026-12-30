"""Coloca una montana de piedras, ladrillos y escombros contra mc_env_tyre_wall_oeste_medio.

Ubicacion: hormigon interior de recta_meta_zone (Island 1), pegado a la cara noreste
del muro de ruedas `mc_env_tyre_wall_oeste_medio`. Usa 100 % modelos y decals nativos
de BO3 verificados en `gdt.db` (sin nieve).

Capas:
  0. 3 decals `mesh` feathered 5x5 sobre el hormigon (z_delta = +1.12..+1.16 sobre 01_Suelo_Jugable).
  1. Nucleo principal pegado al muro: 3x `p7_debris_concrete_rubble_pile_02` + 2x `pile_01`.
  2. Manto denso de ladrillos/piedras y bloques angulosos de hormigon roto.
  3. Faldon exterior 100 % pisable: 2x `scattered_01` + 2x `pile_03` + 48 piedras/ladrillos sueltos.
  4. 2 brushes `clip` altos sobre el nucleo pegado al muro (impiden saltar al otro lado).

Uso (con el .map cerrado en Radiant):
  uv run --offline --with numpy python tools\\entorno\\place_rubble_mound.py [--dry-run] [--map RUTA]
"""
import argparse
import math
import os
import random
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [
    HERE,
    os.path.join(REPO, 'tools', 'bar_interior'),
    os.path.join(REPO, 'tools', 'fase2'),
]

from xbin_mesh import parse                                     # noqa: E402
from place_kerbs import terrain_grid, ground_z                  # noqa: E402
from place_giant_f1 import find_worldspawn_end                  # noqa: E402
import gen_fase2 as F2                                          # noqa: E402

MAP_DEFAULT = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
TYRE_WALL_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', '05_entorno', 'mc_env_tyre_wall_oeste_medio.XMODEL_BIN')
CONCRETE_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', '05_entorno', 'mc_env_infield_concrete.XMODEL_BIN')

LAYER = '000_Global/14_Ambientacion'
B_BRUSHES = '// === BEGIN_AUTO_MONTECALO_RUBBLE_MOUND_BRUSHES ==='
E_BRUSHES = '// === END_AUTO_MONTECALO_RUBBLE_MOUND_BRUSHES ==='
B_ENTS = '// === BEGIN_AUTO_MONTECALO_RUBBLE_MOUND_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_RUBBLE_MOUND_ENTS ==='

Z_CONCRETE_LIFT = 0.85   # cota de mc_env_infield_concrete sobre 01_Suelo_Jugable
SEED = 3012

# Altura desde el origen local hasta la base real (para modelos con origen centrado)
SCATTER_BASE_OFFSET = {
    'p7_boulder_rock_01': 3.2,
    'p7_boulder_rock_02': 3.6,
    'p7_boulder_rock_03': 3.8,
    'p7_boulder_rock_04': 3.5,
    'p7_boulder_rock_05': 2.2,
    'p7_debris_rockychunks_small_07': 2.0,
    'p7_debris_rockychunks_small_08': 2.2,
    'p7_debris_rockychunks_small_10': 2.2,
    'p7_debris_concrete_rubble_sm_00': 4.0,
    'p7_debris_concrete_rubble_sm_03': 5.5,
    'p7_debris_concrete_rubble_sm_06': 2.2,
    'p7_debris_concrete_rubble_sm_14': 4.4,
    'p7_debris_brick_chunk_01': 0.9,
    'p7_debris_brick_chunk_02': 0.9,
    'p7_debris_brick_chunk_03': 0.9,
    'p7_debris_brick_chunk_hlf_01': 0.9,
    'p7_debris_brick_chunk_hlf_02': 0.9,
    'p7_cinder_block': 3.2,
}

# Paleta de piedras/ladrillos sueltos del faldon (col=False, 100 % pisable)
SCATTER_PALETTE = [
    ('p7_boulder_rock_01', 0.85, 1.35),
    ('p7_boulder_rock_02', 0.85, 1.35),
    ('p7_boulder_rock_03', 0.80, 1.30),
    ('p7_boulder_rock_04', 0.85, 1.35),
    ('p7_boulder_rock_05', 0.85, 1.40),
    ('p7_debris_rockychunks_small_07', 0.90, 1.40),
    ('p7_debris_rockychunks_small_08', 0.90, 1.40),
    ('p7_debris_rockychunks_small_10', 0.90, 1.40),
    ('p7_debris_concrete_rubble_sm_00', 0.70, 1.15),
    ('p7_debris_concrete_rubble_sm_03', 0.65, 1.05),
    ('p7_debris_concrete_rubble_sm_06', 0.85, 1.35),
    ('p7_debris_concrete_rubble_sm_14', 0.70, 1.10),
    ('p7_debris_brick_chunk_01', 1.10, 1.65),
    ('p7_debris_brick_chunk_02', 1.10, 1.65),
    ('p7_debris_brick_chunk_03', 1.10, 1.65),
    ('p7_debris_brick_chunk_hlf_01', 1.10, 1.65),
    ('p7_debris_brick_chunk_hlf_02', 1.10, 1.65),
    ('p7_cinder_block', 0.80, 1.15),
]

_gid = [0]


def make_guid():
    _gid[0] += 1
    return '{F4A7%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


def fm(v):
    s = ('%.2f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


class WallFrame:
    """Marco local (s, d) alineado con mc_env_tyre_wall_oeste_medio."""

    def __init__(self, wall_bin, conc_bin):
        vs_m, _ = parse(wall_bin)
        pts_m = np.array(vs_m)
        self.mean_xy = pts_m[:, :2].mean(axis=0)
        centered = pts_m[:, :2] - self.mean_xy
        _, eigvecs = np.linalg.eigh(np.cov(centered.T))
        u_dir = eigvecs[:, 1]
        if u_dir[0] > 0:
            u_dir = -u_dir  # SE -> NW
        n_dir = np.array([-u_dir[1], u_dir[0]])
        if np.dot(n_dir, np.array([-1200.0, -1100.0]) - self.mean_xy) < 0:
            n_dir = -n_dir  # hacia el hormigon interior (circulo rojo)
        self.u_dir = u_dir
        self.n_dir = n_dir
        self.yaw_deg = math.degrees(math.atan2(float(u_dir[1]), float(u_dir[0])))

        self.s_m = np.dot(centered, u_dir)
        self.d_m = np.dot(centered, n_dir)
        self.z_m = pts_m[:, 2]

        vs_c, _ = parse(conc_bin)
        pts_c = np.array(vs_c)
        mask_c = (
            (pts_c[:, 0] > -1650.0) & (pts_c[:, 0] < -950.0) &
            (pts_c[:, 1] > -1550.0) & (pts_c[:, 1] < -850.0)
        )
        pc = pts_c[mask_c]
        self.s_c = np.dot(pc[:, :2] - self.mean_xy, u_dir)
        self.d_c = np.dot(pc[:, :2] - self.mean_xy, n_dir)

    def world(self, s, d):
        p = self.mean_xy + s * self.u_dir + d * self.n_dir
        return float(p[0]), float(p[1])

    def wall_inner_d(self, s, half_w=18.0):
        mm = (self.s_m >= s - half_w) & (self.s_m <= s + half_w)
        if not mm.any():
            raise RuntimeError('Sin vertices de muro en s=%.1f' % s)
        return float(self.d_m[mm].max())

    def wall_top_z(self, s, half_w=18.0):
        mm = (self.s_m >= s - half_w) & (self.s_m <= s + half_w)
        if not mm.any():
            raise RuntimeError('Sin vertices de muro en s=%.1f' % s)
        return float(self.z_m[mm].max())

    def conc_depth(self, s, half_w=18.0):
        d_in = self.wall_inner_d(s, half_w)
        mc = (self.s_c >= s - half_w) & (self.s_c <= s + half_w) & (self.d_c >= d_in - 5.0) & (self.d_c <= d_in + 400.0)
        if not mc.any():
            return 0.0
        return float(self.d_c[mc].max() - d_in)


def ground_z_min(tg, x, y, radius):
    zs = [float(ground_z(*tg, x, y))]
    for i in range(8):
        ang = i * (math.pi / 4.0)
        zs.append(float(ground_z(*tg, x + radius * math.cos(ang), y + radius * math.sin(ang))))
    return min(zs)


def emit_ground_decal(tg, mat, cx, cy, length_u, width_v, yaw_deg,
                      z_delta=1.14, grid_n=5, peak_alpha=215,
                      tile_uv=False, sort_layer='Grunge', editor_sort=-1,
                      rng=None, label=''):
    rad = math.radians(yaw_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    vx, vy = -math.sin(rad), math.cos(rad)
    half_u, half_v = length_u * 0.5, width_v * 0.5
    p1 = rng.uniform(0.0, 2.0 * math.pi) if rng else 0.0
    p2 = rng.uniform(0.0, 2.0 * math.pi) if rng else 1.1
    uv_off_u = rng.uniform(0.0, 512.0) if (tile_uv and rng) else 0.0
    uv_off_v = rng.uniform(0.0, 512.0) if (tile_uv and rng) else 0.0

    lines = [
        '// rubble_mound_decal (%s)' % label,
        '{',
        ' guid "%s"' % make_guid(),
        ' mesh',
        ' {',
        ' layer "%s"' % LAYER,
        ' contents nonColliding;',
        ' toolFlags;',
        '  %s' % mat,
        '  lightmap_gray',
        '  %d %d 0 8' % (grid_n, grid_n),
    ]
    for r in range(grid_n):
        tv = 1.0 - 2.0 * (r / float(grid_n - 1))
        lv = tv * half_v
        lines.append('  (')
        for c in range(grid_n):
            tu = -1.0 + 2.0 * (c / float(grid_n - 1))
            lu = tu * half_u
            wx = cx + lu * ux + lv * vx
            wy = cy + lu * uy + lv * vy
            wz = float(ground_z(*tg, wx, wy)) + z_delta
            if r == 0 or r == grid_n - 1 or c == 0 or c == grid_n - 1:
                alpha = 0
            else:
                dist = math.hypot(tu, tv)
                ang = math.atan2(tv, tu)
                rad_mod = 1.0 + 0.14 * math.sin(2.0 * ang + p1) + 0.09 * math.cos(3.0 * ang + p2)
                d_eff = dist / max(0.55, rad_mod)
                falloff = max(0.0, 1.0 - d_eff * d_eff) ** 0.72
                alpha = int(round(max(24, min(255, peak_alpha * falloff))))
            if tile_uv:
                u_tex = (lu + half_u) * 8.0 + uv_off_u
                v_tex = -(lv + half_v) * 8.0 - uv_off_v
                lmu, lmv = u_tex / 1024.0, v_tex / 1024.0
            else:
                u_tex = (c / float(grid_n - 1)) * 1024.0
                v_tex = -(r / float(grid_n - 1)) * 1024.0
                lmu = (c / float(grid_n - 1)) * 8.0
                lmv = -(r / float(grid_n - 1)) * 8.0
            lines.append(
                '\tv %s %s %s c 255 255 255 %d t %s %s %s %s'
                % (fm(wx), fm(wy), fm(wz), alpha, fm(u_tex), fm(v_tex), fm(lmu), fm(lmv))
            )
        lines.append('  )')
    lines.extend([
        '  decalLayerSort "%s"' % sort_layer,
        '  decalEditorSort %d' % editor_sort,
        ' }',
        '}',
    ])
    return '\n'.join(lines)


def emit_model(model, x, y, z, pitch, yaw, roll, scale, label=''):
    lines = []
    if label:
        lines.append('// rubble_mound (%s)' % label)
    lines.extend([
        '{',
        'guid "%s"' % make_guid(),
        'layer "%s"' % LAYER,
        '"classname" "misc_model"',
        '"model" "%s"' % model,
        '"origin" "%s %s %s"' % (fm(x), fm(y), fm(z)),
        '"angles" "%s %s %s"' % (fm(pitch), fm(yaw), fm(roll)),
        '"modelscale" "%s"' % fm(scale),
        '"lightingstate1" "1"',
        '"lightingstate2" "1"',
        '"lightingstate3" "1"',
        '"lightingstate4" "1"',
        '}',
    ])
    return '\n'.join(lines)


def build_all(wf, tg):
    rng = random.Random(SEED)
    F2.guid = make_guid
    brushes = []
    ents = []
    audit_props = []  # (label, s, d_off, conc_d, is_skirt)

    def place(model, s, d_off, yaw, scale, z_sink=0.0, z_extra=0.0,
              pitch=0.0, roll=0.0, foot_r=0.0, use_base_off=False,
              label='', is_skirt=False):
        d_in = wf.wall_inner_d(s)
        d = d_in + d_off
        x, y = wf.world(s, d)
        if foot_r > 0.0:
            zg = ground_z_min(tg, x, y, foot_r * scale)
        else:
            zg = float(ground_z(*tg, x, y))
        base = (SCATTER_BASE_OFFSET.get(model, 0.0) * scale) if use_base_off else 0.0
        z = zg + Z_CONCRETE_LIFT + base + z_extra - z_sink
        ents.append(emit_model(model, x, y, z, pitch, yaw, roll, scale, label=label))
        cd = wf.conc_depth(s)
        audit_props.append((label or model, s, d_off, cd, is_skirt))
        return (x, y, z)

    # --- Capa 0: 3 decals mesh feathered 5x5 sobre el hormigon ---
    decal_specs = [
        ('t7_rubble_concrete_md_blend', -10.0, 42.0, 145.0, 118.0, wf.yaw_deg, 1.12, 225, True, 'base_se'),
        ('t7_stone_pebbles_01_warm_blend', 65.0, 56.0, 168.0, 138.0, wf.yaw_deg + 4.0, 1.14, 215, True, 'base_mid'),
        ('t7_decal_grunge_dirt_erosion', 135.0, 62.0, 160.0, 132.0, wf.yaw_deg - 5.0, 1.16, 195, False, 'base_nw'),
    ]
    for mat, s, d_off, lu, wv, yaw, zd, al, tile, lbl in decal_specs:
        d = wf.wall_inner_d(s) + d_off
        cx, cy = wf.world(s, d)
        brushes.append(emit_ground_decal(
            tg, mat, cx, cy, lu, wv, yaw, z_delta=zd, grid_n=5,
            peak_alpha=al, tile_uv=tile, sort_layer='Grunge',
            editor_sort=-1, rng=rng, label=lbl,
        ))

    # --- Capa 1: Nucleo principal pegado al muro de ruedas ---
    # pile_02: local +Y (y=+4.6) es la cara trasera alta -> con yaw ~135.6 queda contra el muro.
    core_piles = [
        ('p7_debris_concrete_rubble_pile_02', -25.0, 6.0, 132.0, 0.88, 3.5, 40.0, 'core_se'),
        ('p7_debris_concrete_rubble_pile_02', 45.0, 6.0, 136.0, 1.24, 4.0, 46.0, 'core_center'),
        ('p7_debris_concrete_rubble_pile_02', 120.0, 6.0, 140.0, 1.15, 3.8, 44.0, 'core_nw'),
        ('p7_debris_concrete_rubble_pile_01', 15.0, 34.0, 115.0, 0.88, 4.5, 42.0, 'core_front_se'),
        ('p7_debris_concrete_rubble_pile_01', 92.0, 38.0, 158.0, 0.92, 4.5, 42.0, 'core_front_nw'),
    ]
    for model, s, d_off, yaw, sc, sink, fr, lbl in core_piles:
        place(model, s, d_off, yaw, sc, z_sink=sink, foot_r=fr, label=lbl)

    # --- Capa 2a: 6 montones medianos de ladrillo oscuro/marron sobre ladera frontal y flancos ---
    brick_med = [
        ('p7_debris_brick_pile_01_med_brown', -18.0, 22.0, 128.0, 0.98, 2.0, 8.0, 'brick_med_1'),
        ('p7_debris_brick_pile_01_med_red', 18.0, 26.0, 165.0, 1.18, 2.0, 13.0, 'brick_med_2'),
        ('p7_debris_brick_pile_01_med_brown', 52.0, 30.0, 95.0, 1.24, 2.2, 16.0, 'brick_med_3'),
        ('p7_debris_brick_pile_01_med_red', 86.0, 28.0, 205.0, 1.16, 2.0, 14.0, 'brick_med_4'),
        ('p7_debris_brick_pile_01_med_brown', 118.0, 34.0, 142.0, 1.18, 2.2, 12.0, 'brick_med_5'),
        ('p7_debris_brick_pile_01_med_red', 148.0, 42.0, 180.0, 1.00, 2.0, 6.0, 'brick_med_6'),
    ]
    for model, s, d_off, yaw, sc, sink, z_ex, lbl in brick_med:
        place(model, s, d_off, yaw, sc, z_sink=sink, z_extra=z_ex, foot_r=26.0, label=lbl)

    # --- Capa 2b: 6 montones pequenos de ladrillo cubriendo el pie del talud (col=False) ---
    brick_sml = [
        ('p7_debris_brick_pile_01_sml_brown', -20.0, 42.0, 110.0, 0.92, 1.2, 'brick_sml_1'),
        ('p7_debris_brick_pile_01_sml_red', 14.0, 56.0, 152.0, 1.08, 1.2, 'brick_sml_2'),
        ('p7_debris_brick_pile_01_sml_brown', 48.0, 68.0, 200.0, 1.18, 1.2, 'brick_sml_3'),
        ('p7_debris_brick_pile_01_sml_red', 84.0, 72.0, 75.0, 1.14, 1.2, 'brick_sml_4'),
        ('p7_debris_brick_pile_01_sml_brown', 118.0, 76.0, 132.0, 1.12, 1.2, 'brick_sml_5'),
        ('p7_debris_brick_pile_01_sml_red', 152.0, 78.0, 240.0, 0.98, 1.2, 'brick_sml_6'),
    ]
    for model, s, d_off, yaw, sc, sink, lbl in brick_sml:
        place(model, s, d_off, yaw, sc, z_sink=sink, foot_r=22.0, label=lbl, is_skirt=True)

    # --- Capa 2c: 7 bloques angulosos de hormigon/piedra rota ---
    chunks = [
        ('p7_debris_concrete_rubble_lg_01_no_metal', 30.0, 20.0, 118.0, 0.72, 18.0, 14.0, -8.0, 'block_1'),
        ('p7_debris_concrete_rubble_lg_03_no_metal', 102.0, 22.0, 162.0, 0.68, 16.0, -12.0, 10.0, 'block_2'),
        ('p7_debris_concrete_rubble_med_00_no_metal', -8.0, 18.0, 72.0, 0.85, 11.0, 10.0, 6.0, 'block_3'),
        ('p7_debris_concrete_rubble_med_01_no_metal', 58.0, 18.0, 220.0, 0.88, 22.0, -14.0, 12.0, 'block_4'),
        ('p7_debris_concrete_rubble_med_02_no_metal', 78.0, 44.0, 45.0, 0.80, 9.0, 8.0, -10.0, 'block_5'),
        ('p7_debris_concrete_rubble_med_01_no_metal', 132.0, 26.0, 145.0, 0.82, 16.0, 12.0, 8.0, 'block_6'),
        ('p7_debris_concrete_rubble_med_00_no_metal', 36.0, 48.0, 290.0, 0.75, 7.0, -9.0, 7.0, 'block_7'),
    ]
    for model, s, d_off, yaw, sc, z_ex, pitch, roll, lbl in chunks:
        place(model, s, d_off, yaw, sc, z_extra=z_ex, pitch=pitch, roll=roll, foot_r=14.0, label=lbl)

    # --- Capa 3a: Faldon de escombros planos y flancos (col=False) ---
    skirts = [
        ('p7_debris_concrete_rubble_scattered_01', 35.0, 66.0, 128.0, 0.82, 0.6, 'skirt_sc_se'),
        ('p7_debris_concrete_rubble_scattered_01', 112.0, 76.0, 148.0, 0.90, 0.6, 'skirt_sc_nw'),
        ('p7_debris_concrete_rubble_pile_03', -44.0, 26.0, 124.0, 0.68, 2.2, 'flank_se'),
        ('p7_debris_concrete_rubble_pile_03', 162.0, 48.0, 146.0, 0.82, 2.0, 'flank_nw'),
    ]
    for model, s, d_off, yaw, sc, sink, lbl in skirts:
        place(model, s, d_off, yaw, sc, z_sink=sink, foot_r=28.0, label=lbl, is_skirt=True)

    # --- Capa 3b: 48 piedras/ladrillos sueltos sobre el hormigon (col=False, RNG fijo) ---
    placed_scatter = 0
    attempts = 0
    while placed_scatter < 48 and attempts < 400:
        attempts += 1
        s = rng.uniform(-62.0, 188.0)
        cd = wf.conc_depth(s)
        d_max = min(cd - 16.0, 126.0)
        if s < -10.0:
            d_min = max(32.0, d_max - 28.0)
        elif s < 40.0:
            d_min = 48.0
        else:
            d_min = 56.0
        if d_max <= d_min + 4.0:
            continue
        d_off = rng.uniform(d_min, d_max)
        model, smin, smax = rng.choice(SCATTER_PALETTE)
        sc = rng.uniform(smin, smax)
        yaw = rng.uniform(0.0, 360.0)
        pitch = rng.uniform(-12.0, 12.0)
        roll = rng.uniform(-12.0, 12.0)
        place(
            model, s, d_off, yaw, sc, z_sink=0.7, pitch=pitch, roll=roll,
            use_base_off=True, label='scatter_%02d' % (placed_scatter + 1), is_skirt=True,
        )
        placed_scatter += 1

    # --- Capa 4: 2 brushes clip altos sobre el nucleo pegado al muro ---
    # Evitan que el jugador escale el monton y salte el muro hacia curva_sur_zone.
    clip_specs = [
        (-42.0, 52.0, -6.0, 46.0, 'rubble_mound_clip_se'),
        (48.0, 160.0, -6.0, 62.0, 'rubble_mound_clip_nw'),
    ]
    min_walk_clearance = 1e9
    for s0, s1, do0, do1, lbl in clip_specs:
        d_ref = max(wf.wall_inner_d(sv) for sv in np.linspace(s0, s1, 7))
        d_lo = min(wf.wall_inner_d(sv) for sv in np.linspace(s0, s1, 7)) + do0
        d_hi = d_ref + do1
        # Verificar paso libre hasta el borde exterior del hormigon en el tramo principal
        for sv in np.linspace(max(s0, 0.0), s1, 7):
            cd_here = wf.conc_depth(sv)
            clearance = (wf.wall_inner_d(sv) + cd_here) - d_hi
            min_walk_clearance = min(min_walk_clearance, clearance)
        # Centroide de los extremos en d_mid
        d_mid = 0.5 * (d_lo + d_hi)
        half_w = 0.5 * (d_hi - d_lo)
        p_a = wf.world(s0, d_mid)
        p_b = wf.world(s1, d_mid)
        zs = [float(ground_z(*tg, *wf.world(sv, dv))) for sv in (s0, 0.5 * (s0 + s1), s1) for dv in (d_lo, d_hi)]
        z_top_wall = max(wf.wall_top_z(sv) for sv in np.linspace(s0, s1, 7))
        z0 = min(zs) - 12.0
        z1 = max(max(zs), z_top_wall) + 96.0
        box = F2.oriented_box(p_a, p_b, half_w, z0, z1)
        brushes.append('\n'.join(F2.brush(box, 'clip', layer=LAYER, comment=lbl)))

    # --- Auditoria automatica ---
    bad_wall = [p for p in audit_props if p[2] < -6.0]
    bad_skirt = [p for p in audit_props if p[4] and p[2] > p[3] - 10.0 and p[3] > 20.0]
    bad_guids = [
        g for g in re.findall(r'guid "\{([^}]+)\}"', '\n'.join(brushes + ents))
        if not re.fullmatch(r'[0-9A-Fa-f-]+', g)
    ]
    print('[RUBBLE_MOUND] Decals mesh: %d | Clips: %d | Modelos: %d (scatter=%d)'
          % (len(decal_specs), len(clip_specs), len(ents), placed_scatter))
    print('[RUBBLE_MOUND] Clearance min clip -> borde hormigon (s>=0): %.1f u.' % min_walk_clearance)
    if bad_wall:
        raise RuntimeError('Piezas detras del muro: %s' % bad_wall[:5])
    if bad_skirt:
        raise RuntimeError('Piezas del faldon fuera del hormigon: %s' % bad_skirt[:5])
    if bad_guids:
        raise RuntimeError('GUIDs no hex: %s' % bad_guids[:5])
    return brushes, ents


def strip_block(text, begin_mark, end_mark):
    return re.sub(re.escape(begin_mark) + r'.*?' + re.escape(end_mark) + r'\n?', '', text, flags=re.S)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=MAP_DEFAULT)
    args = ap.parse_args()

    with open(args.map, encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    text = strip_block(text, B_BRUSHES, E_BRUSHES)
    text = strip_block(text, B_ENTS, E_ENTS)

    tg = terrain_grid(text)
    wf = WallFrame(TYRE_WALL_BIN, CONCRETE_BIN)
    print('[RUBBLE_MOUND] Muro oeste_medio: center=(%.1f, %.1f) yaw=%.1f deg'
          % (wf.mean_xy[0], wf.mean_xy[1], wf.yaw_deg))

    brushes, ents = build_all(wf, tg)
    if args.dry_run:
        print('[RUBBLE_MOUND] --dry-run: no se modifica %s' % args.map)
        return

    b_block = B_BRUSHES + '\n' + '\n'.join(brushes) + '\n' + E_BRUSHES + '\n'
    e_block = B_ENTS + '\n' + '\n'.join(ents) + '\n' + E_ENTS + '\n'
    ws_end = find_worldspawn_end(text)
    text = text[:ws_end] + b_block + text[ws_end:]
    if not text.endswith('\n'):
        text += '\n'
    text = text + e_block

    with open(args.map, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print('[RUBBLE_MOUND] Escrito correctamente en %s' % args.map)


if __name__ == '__main__':
    main()
