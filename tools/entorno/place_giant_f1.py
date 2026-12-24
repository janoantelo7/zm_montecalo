"""place_giant_f1.py - Fase 1 de ambientacion inspirada en The Giant (zm_giant).

Que anade en el .map (100% idempotente, bloques BEGIN/END_AUTO_MONTECALO_GIANT_F1_WORLD y ENTS
en la capa `000_Global/14_Ambientacion`, sin colision y sin tocar zonas, clips ni spawns):
  1. Marcas de frenada / goma (`t7_decal_tire_marks_01..03`) siguiendo la tangente real de las
     13 curvas/pianos del circuito, la recta de meta y frenazos en la Carretera Norte.
  2. Grietas de asfalto/hormigon (`t7_decal_damage_concrete_cracks_01`, `concrete_tile_01`) y
     manchas de quemado bajo karts destruidos y vehiculos siniestrados.
  3. Parches organicos `_blend` con vertex alpha suave en margenes y escapatorias
     (`t7_rubble_concrete_md_blend`, `t7_mud_footprints_blend`, `t7_stone_pebbles_01_warm_blend`,
     `t7_rubble_wood_flood_blend`, `t7_decal_grunge_papers_01`).
  4. Rejillas de drenaje (`t7_decal_metal_grid_2x2` / `2x1`) y franjas de precaucion gastadas
     (`t7_decal_signage_caution_stripes_yellow` / `caution_strip`) en boxes, puente y accesos.
  5. Transicion suelo-pared en fachadas exteriores del Bar (zocalos `grunge_bottom_01/02`,
     `wall_stain_01_blend`, `damage_mold_02`, escorrentias `leaking_01/03`, `calcium_drip_02`,
     oxido `rust_04/05`) y en las 3 casetas de perks (`juggernog`, `speed_cola`, `stamin_up`).
  6. Decals volumetricos (`misc_volume_decal` + `vol_decal_cube`, tecnica oficial de zm_giant)
     en esquinas del Bar, pilares/rampas del puente, bidones ardiendo, hoguera y barricadas sur.
  7. Narrativa sangrienta comedida (`t7_decal_blood_footprints`, `blood_smear`, `blood_hand`,
     `blood_spray_01_dry`, `blood_drips_02`) en 4 micro-historias coherentes con el mapa.

Uso (con el .map cerrado en Radiant):
  uv run --offline --with numpy python tools/entorno/place_giant_f1.py [--dry-run] [--map RUTA]
"""
import argparse
import collections
import json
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
    os.path.join(REPO, 'tools', 'fase1'),
]

from place_kerbs import (  # noqa: E402
    terrain_grid,
    ground_z,
    parse_xbin_with_uv,
    KERBS_BIN,
    INFIELD_GRASS_BIN,
    INFIELD_CONC_BIN,
)
from xbin_mesh import parse as parse_xbin  # noqa: E402
import gen_bridge as BR  # noqa: E402
import north_road_geom as NRG  # noqa: E402
import gen_bar_interior as BAR  # noqa: E402
import place_perk_nooks as NOOK  # noqa: E402
from mapground import Ground  # noqa: E402

MAP_DEFAULT = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
ROAD_MAIN_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', '01_graybox', 'mc_graybox_road_main.XMODEL_BIN')
FASE2_CFG = os.path.join(REPO, 'tools', 'fase2', 'fase2_config.json')
AMB_CFG = os.path.join(HERE, 'ambientacion_config.json')

LAYER = '000_Global/14_Ambientacion'
B_WORLD = '// === BEGIN_AUTO_MONTECALO_GIANT_F1_WORLD ==='
E_WORLD = '// === END_AUTO_MONTECALO_GIANT_F1_WORLD ==='
B_ENTS = '// === BEGIN_AUTO_MONTECALO_GIANT_F1_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_GIANT_F1_ENTS ==='

# Decal sort enums oficiales verificados en zm_giant
SORT_ENUM = {
    'Damage - New': '1',
    'Water': '3',
    'Snow': '4',
    'Sand': '9',
    'Grunge': '14',
    'Signage - Old': '16',
}

# Materiales verificados en gdt.db (100% nativos de BO3 / zm_giant)
TIRE_MATS = ['t7_decal_tire_marks_01', 't7_decal_tire_marks_02', 't7_decal_tire_marks_03']
CRACK_MATS = ['t7_decal_damage_concrete_cracks_01', 't7_decal_damage_concrete_tile_01']
BURNT_MATS = ['t7_decal_grunge_burnt_stain_03', 't7_decal_grunge_burnt_stain_01']

_gid = [0]


def make_guid(prefix_hex='F1A00001'):
    _gid[0] += 1
    assert re.fullmatch(r'[0-9A-Fa-f]{8}', prefix_hex)
    return '{%s-%04X-11F1-9084-50BBB5EE4073}' % (prefix_hex.upper(), _gid[0])


def fm(v):
    s = f'{float(v):.3f}'.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


# --------------------------------------------------------------------------- aceleracion 2D para superficies
class TriMask2D:
    """Test rapido punto-en-malla 2D mediante grilla espacial."""

    def __init__(self, verts, tris, cell=128.0):
        self.cell = cell
        self.tris = []
        self.grid = collections.defaultdict(list)
        for ti, tri in enumerate(tris):
            idx = tri[0] if isinstance(tri[0], (list, tuple)) else tri
            ax, ay = verts[idx[0]][0], verts[idx[0]][1]
            bx, by = verts[idx[1]][0], verts[idx[1]][1]
            cx, cy = verts[idx[2]][0], verts[idx[2]][1]
            self.tris.append((ax, ay, bx, by, cx, cy))
            x0, x1 = int(math.floor(min(ax, bx, cx) / cell)), int(math.floor(max(ax, bx, cx) / cell))
            y0, y1 = int(math.floor(min(ay, by, cy) / cell)), int(math.floor(max(ay, by, cy) / cell))
            for gx in range(x0, x1 + 1):
                for gy in range(y0, y1 + 1):
                    self.grid[(gx, gy)].append(ti)

    def contains(self, px, py):
        gx, gy = int(math.floor(px / self.cell)), int(math.floor(py / self.cell))
        for ti in self.grid.get((gx, gy), ()):
            ax, ay, bx, by, cx, cy = self.tris[ti]
            d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
            d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
            d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
            if not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0)):
                return True
        return False


def point_in_poly(px, py, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


class SurfaceResolver:
    """Determina la cota exacta del suelo visible en cualquier (x, y) del mapa."""

    def __init__(self, xs, ys, g):
        self.xs, self.ys, self.g = xs, ys, g
        gv, gt = parse_xbin(INFIELD_GRASS_BIN)
        cv, ct = parse_xbin(INFIELD_CONC_BIN)
        rv, rt = parse_xbin(ROAD_MAIN_BIN)
        self.grass = TriMask2D(gv, gt)
        self.conc = TriMask2D(cv, ct)
        self.road = TriMask2D(rv, rt)

        # Poligono de la terraza blanca exterior del Bar (en coords locales s=-20..540, t=-155..8)
        self.terrace_poly = [
            BAR.W2(-20.0, -155.0),
            BAR.W2(540.0, -155.0),
            BAR.W2(540.0, 8.0),
            BAR.W2(-20.0, 8.0),
        ]
        # Poligono interior del Bar (evitar meter decals exteriores dentro del salon)
        self.bar_interior_poly = BAR.OUTER

        # Poligono aproximado de carretera norte (muestreando la spline de NRG)
        self.nroad_pts = self._sample_north_road()

    def _sample_north_road(self):
        pts_arr, _, _, _ = NRG.sample_centerline(samples_per_seg=16)
        return [(float(p[0]), float(p[1])) for p in pts_arr]

    def is_on_north_road(self, x, y):
        if not self.nroad_pts:
            return False
        best2 = 1e18
        for rx, ry in self.nroad_pts:
            d2 = (x - rx) ** 2 + (y - ry) ** 2
            if d2 < best2:
                best2 = d2
        return best2 <= (165.0 ** 2)

    def in_bounds(self, x, y):
        return (self.xs[1] <= x <= self.xs[-2]) and (self.ys[1] <= y <= self.ys[-2])

    def base_z(self, x, y):
        """Devuelve la cota base de la superficie visible en (x, y)."""
        gz = float(ground_z(self.xs, self.ys, self.g, x, y))
        if point_in_poly(x, y, self.terrace_poly) and not point_in_poly(x, y, self.bar_interior_poly):
            return max(gz, BAR.TERRACE_Z)
        if self.grass.contains(x, y):
            return gz + 0.95
        if self.conc.contains(x, y):
            return gz + 0.85
        if self.is_on_north_road(x, y):
            return gz + 0.90
        return gz


# --------------------------------------------------------------------------- constructores de decals
def emit_ground_decal(surf, mat, cx, cy, length_u, width_v, yaw_deg,
                      z_delta=0.30, grid_n=5, peak_alpha=205,
                      tile_uv=False, sort_layer='Grunge', editor_sort=-1,
                      uv_repeat=(1.0, 1.0), edge_fade=True,
                      rgb=(255, 255, 255), rng=None, label=''):
    """Emite un brush `mesh` deferred decal conformado al suelo real con alpha suave en bordes."""
    rad = math.radians(yaw_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    vx, vy = -math.sin(rad), math.cos(rad)  # ux x v = +Z
    half_u, half_v = length_u * 0.5, width_v * 0.5

    p1 = rng.uniform(0, 2 * math.pi) if rng is not None else 0.0
    p2 = rng.uniform(0, 2 * math.pi) if rng is not None else 1.1
    uv_off_u = rng.uniform(0, 512.0) if (tile_uv and rng is not None) else 0.0
    uv_off_v = rng.uniform(0, 512.0) if (tile_uv and rng is not None) else 0.0

    # Validar que las 4 esquinas estan dentro del suelo jugable
    for su in (-1.0, 1.0):
        for sv in (-1.0, 1.0):
            wx = cx + su * half_u * ux + sv * half_v * vx
            wy = cy + su * half_u * uy + sv * half_v * vy
            if not surf.in_bounds(wx, wy):
                return None

    r_col, g_col, b_col = rgb
    lines = []
    if label:
        lines.append(f'// giant_f1_decal ({label})')
    lines.extend([
        '{',
        f' guid "{make_guid("F1D10001")}"',
        ' mesh',
        ' {',
        f' layer "{LAYER}"',
        ' contents nonColliding;',
        ' toolFlags;',
        f'  {mat}',
        '  lightmap_gray',
        f'  {grid_n} {grid_n} 0 8',
    ])

    for r in range(grid_n):
        tv = 1.0 - 2.0 * (r / float(grid_n - 1))  # +1 .. -1
        lv = tv * half_v
        lines.append('  (')
        for c in range(grid_n):
            tu = -1.0 + 2.0 * (c / float(grid_n - 1))  # -1 .. +1
            lu = tu * half_u

            wx = cx + lu * ux + lv * vx
            wy = cy + lu * uy + lv * vy
            wz = surf.base_z(wx, wy) + z_delta

            if edge_fade:
                if r == 0 or r == grid_n - 1 or c == 0 or c == grid_n - 1:
                    alpha = 0
                else:
                    dist = math.hypot(tu, tv)
                    ang = math.atan2(tv, tu)
                    rad_mod = 1.0 + 0.14 * math.sin(2.0 * ang + p1) + 0.09 * math.cos(3.0 * ang + p2)
                    d_eff = dist / max(0.55, rad_mod)
                    falloff = max(0.0, 1.0 - d_eff * d_eff) ** 0.72
                    alpha = int(round(max(22, min(255, peak_alpha * falloff))))
            else:
                # Borde definido (p. ej. rejilla de desague o banda de precaucion) con leve suavizado
                if r == 0 or r == grid_n - 1 or c == 0 or c == grid_n - 1:
                    alpha = int(round(peak_alpha * 0.75))
                else:
                    alpha = peak_alpha

            if tile_uv:
                u_tex = (lu + half_u) * 8.0 + uv_off_u
                v_tex = -(lv + half_v) * 8.0 - uv_off_v
                lmu, lmv = u_tex / 1024.0, v_tex / 1024.0
            else:
                u_tex = (c / float(grid_n - 1)) * 1024.0 * uv_repeat[0]
                v_tex = -(r / float(grid_n - 1)) * 1024.0 * uv_repeat[1]
                lmu = (c / float(grid_n - 1)) * 8.0
                lmv = -(r / float(grid_n - 1)) * 8.0

            lines.append(
                f'\tv {fm(wx)} {fm(wy)} {fm(wz)} c {r_col} {g_col} {b_col} {alpha} '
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


def emit_wall_decal_world(cx, cy, cz, size_h, size_v, ux, uy, nx, ny, mat, label,
                          alpha=200, sort_layer='Grunge', fade_bottom=False,
                          fade_top=True, offset=0.45):
    """Emite un deferred decal vertical 5x5 en coordenadas de mundo con normal saliente (nx, ny)."""
    # Asegurar vectores unitarios
    ul = math.hypot(ux, uy)
    ux, uy = ux / ul, uy / ul
    nl = math.hypot(nx, ny)
    nx, ny = nx / nl, ny / nl

    ox, oy = cx + nx * offset, cy + ny * offset
    hh, hv = size_h * 0.5, size_v * 0.5

    # Comprobar winding (dr x dc) frente a normal saliente (nx, ny, 0)
    dr = (0.0, 0.0, size_v)
    dc = (ux * size_h, uy * size_h, 0.0)
    crx = dr[1] * dc[2] - dr[2] * dc[1]
    cry = dr[2] * dc[0] - dr[0] * dc[2]
    flip_rows = (crx * nx + cry * ny) < 0.0

    gn = 5
    grid_rows = []
    for ri in range(gn):
        fv = ri / float(gn - 1)  # 0 = abajo, 1 = arriba
        pz = cz - hv + fv * size_v
        v_px = (1.0 - fv) * 1024.0
        if fade_bottom and fade_top:
            sv = math.sin(math.pi * fv)
        elif not fade_bottom and fade_top:
            # Zocalo pegado al suelo: opaco abajo, difumina a 0 arriba
            sv = math.sin(math.pi * (0.28 + 0.72 * fv))
        elif fade_bottom and not fade_top:
            # Escorrentia desde techo/alero: opaco arriba, difumina a 0 abajo
            sv = math.sin(math.pi * (0.72 * fv))
        else:
            sv = 1.0

        row = []
        for ci in range(gn):
            fu = ci / float(gn - 1)
            lh = -hh + fu * size_h
            wx = ox + ux * lh
            wy = oy + uy * lh
            su = math.sin(math.pi * fu)
            a_v = int(round(alpha * max(0.0, su * sv) ** 0.70))
            row.append((wx, wy, pz, fu * 1024.0, v_px, a_v))
        grid_rows.append(row)

    if flip_rows:
        grid_rows.reverse()

    lines = [
        f'// giant_f1_wall ({label})',
        '{',
        f' guid "{make_guid("F1D20001")}"',
        ' mesh',
        ' {',
        f' layer "{LAYER}"',
        ' contents nonColliding;',
        ' toolFlags;',
        f'  {mat}',
        '  lightmap_gray',
        f'  {gn} {gn} 0 8',
    ]
    for row in grid_rows:
        lines.append('  (')
        for wx, wy, pz, u_px, v_px, a_v in row:
            lines.append(
                f'\tv {fm(wx)} {fm(wy)} {fm(pz)} c 255 255 255 {a_v} '
                f't {fm(u_px)} {fm(v_px)} {fm(u_px / 128.0)} {fm(v_px / 128.0)}'
            )
        lines.append('  )')
    lines.extend([
        f'  decalLayerSort "{sort_layer}"',
        '  decalEditorSort -1',
        ' }',
        '}',
    ])
    return '\n'.join(lines)


def emit_volume_decal(ent_idx, mat, origin, angles, decalsize,
                      sort_layer='Grunge', editor_sort=-1,
                      feather=(0.20, 0.20, 0.20), label=''):
    """Emite una entidad `misc_volume_decal` con `vol_decal_cube` (formato oficial zm_giant)."""
    enum_val = SORT_ENUM.get(sort_layer, '14')
    lines = [
        f'// entity {ent_idx}' + (f' ({label})' if label else ''),
        '{',
        f'guid "{make_guid("F1E10001")}"',
        f'layer "{LAYER}"',
        '"classname" "misc_volume_decal"',
        f'"origin" "{fm(origin[0])} {fm(origin[1])} {fm(origin[2])}"',
        f'"angles" "{fm(angles[0])} {fm(angles[1])} {fm(angles[2])}"',
        f'"decalsize" "{fm(decalsize[0])} {fm(decalsize[1])} {fm(decalsize[2])}"',
        f'"decalLayerSort" "{sort_layer}"',
        f'"decalLayerSortEnum" "{enum_val}"',
        f'"decalEditorSortEnum" "{editor_sort}"',
        f'"modeloverridematerial" "{mat}"',
        '"model" "vol_decal_cube"',
        '"revealDataSize" "revealAll"',
        '"textureTiling" "1 1"',
        '"uvBaseAndScale" "0 0 1 1"',
    ]
    if feather:
        fx, fy, fz = feather
        if fx > 0:
            lines.append(f'"edgeFeatherX" "{fm(fx)}"')
        if fy > 0:
            lines.append(f'"edgeFeatherY" "{fm(fy)}"')
        if fz > 0:
            lines.append(f'"edgeFeatherZ" "{fm(fz)}"')
    lines.append('}')
    return '\n'.join(lines)


# --------------------------------------------------------------------------- 1) Frenadas sobre las 13 curvas reales
def extract_kerb_arcs():
    """Agrupa los triangulos de pianos (mat=0) en sus 13 curvas ordenadas a lo largo de su eje."""
    kv, kt = parse_xbin_with_uv(KERBS_BIN)
    kerb_tris = [(idx, uvs) for idx, uvs, obj, mat in kt if mat == 0]
    v2t = collections.defaultdict(list)
    for ti, (idx, _) in enumerate(kerb_tris):
        for v in idx:
            v2t[v].append(ti)
    adj = collections.defaultdict(set)
    for tis in v2t.values():
        for a in tis:
            for b in tis:
                if a != b:
                    adj[a].add(b)
    seen = set()
    arcs = []
    for ti in range(len(kerb_tris)):
        if ti in seen:
            continue
        q = collections.deque([ti])
        seen.add(ti)
        comp = []
        while q:
            cur = q.popleft()
            comp.append(cur)
            for nb in adj[cur]:
                if nb not in seen:
                    seen.add(nb)
                    q.append(nb)
        pts = np.array([kv[v][:2] for c in comp for v in kerb_tris[c][0]])
        center = pts.mean(axis=0)
        cov = np.cov((pts - center).T)
        _, vecs = np.linalg.eigh(cov)
        axis = vecs[:, 1]
        proj = (pts - center) @ axis
        # Construir centerline en 6 segmentos a lo largo del eje principal
        pmin, pmax = proj.min(), proj.max()
        bins = []
        nbins = 7
        for bi in range(nbins):
            lo = pmin + (pmax - pmin) * bi / nbins
            hi = pmin + (pmax - pmin) * (bi + 1) / nbins
            m = (proj >= lo) & (proj <= hi)
            if m.any():
                bins.append(pts[m].mean(axis=0))
        if len(bins) >= 3:
            arcs.append(np.array(bins))
    return arcs


def emit_tire_ribbon(surf, mat, spine_pts, width=12.0, z_delta=0.35, peak_alpha=245,
                     sort_layer='Grunge', editor_sort=0, label=''):
    """Emite una cinta curva continua de rodada de neumatico (formato oficial mp_combine).

    En BO3, `t7_decal_tire_marks_01..03` es una tira vertical:
      - U recorre 0..-1024 a lo ancho de UNA rueda (10..16 u.)
      - V avanza ~16 texels/unidad a lo largo del recorrido (rows = N, cols = 2)
      - Alpha = 0 en los extremos inicial y final, 245 en el cuerpo de la frenada.
    """
    n = len(spine_pts)
    if n < 3:
        return None
    half_w = width * 0.5
    rows = []
    acc_s = 0.0
    for i in range(n):
        p = spine_pts[i]
        if i > 0:
            acc_s += float(np.linalg.norm(p - spine_pts[i - 1]))
        p_prev = spine_pts[max(0, i - 1)]
        p_next = spine_pts[min(n - 1, i + 1)]
        tang = p_next - p_prev
        tl = float(np.linalg.norm(tang))
        if tl < 1e-6:
            return None
        tang = tang / tl
        # Derecha de la direccion de avance: (+ty, -tx) -> normal del patch (+tang) x (+right) = -Z
        # Asi que en cada fila ponemos [left, right] para que dr(tang) x dc(right-left) apunte hacia +Z:
        # tang x (right - left) = tang x (2 * right). Con right = (ty, -tx):
        # tang_x * (-tx) - tang_y * (ty) = -1 -> -Z!
        # Por tanto para obtener normal +Z: dc debe ir de derecha -> izquierda (left - right = (-ty, tx))!
        right = np.array([tang[1], -tang[0]])
        pr = p + right * half_w
        pl = p - right * half_w
        if not (surf.in_bounds(pr[0], pr[1]) and surf.in_bounds(pl[0], pl[1])):
            return None
        zr = surf.base_z(pr[0], pr[1]) + z_delta
        zl = surf.base_z(pl[0], pl[1]) + z_delta
        # Difuminado suave en los 2 extremos de la frenada
        frac = i / float(n - 1)
        if i == 0 or i == n - 1:
            al = 0
        elif i == 1 or i == n - 2:
            al = int(round(peak_alpha * 0.65))
        else:
            al = peak_alpha
        v_tex = -acc_s * 16.0
        lmv = acc_s / 16.0
        rows.append(((pr[0], pr[1], zr, 0.0, v_tex, 0.0, lmv, al),
                     (pl[0], pl[1], zl, -1024.0, v_tex, 1.0, lmv, al)))

    lines = [
        f'// giant_f1_tire ({label})',
        '{',
        f' guid "{make_guid("F1D10001")}"',
        ' mesh',
        ' {',
        f' layer "{LAYER}"',
        ' contents nonColliding;',
        ' toolFlags;',
        f'  {mat}',
        '  lightmap_gray',
        f'  {n} 2 0 8',
    ]
    for r_pt, l_pt in rows:
        lines.append('  (')
        for wx, wy, wz, ut, vt, lmu, lmv, al in (r_pt, l_pt):
            lines.append(
                f'\tv {fm(wx)} {fm(wy)} {fm(wz)} c 255 255 255 {al} '
                f't {fm(ut)} {fm(vt)} {fm(lmu)} {fm(lmv)}'
            )
        lines.append('  )')
    lines.extend([
        f'  decalLayerSort "{sort_layer}"',
        f'  decalEditorSort {editor_sort}',
        ' }',
        '}',
    ])
    return '\n'.join(lines)


def build_tire_marks(surf, rng):
    """Genera parejas de cintas curvas de goma/frenada (via de kart) en las 13 curvas, meta y carretera."""
    meshes = []
    arcs = extract_kerb_arcs()

    for ci, arc in enumerate(arcs):
        n = len(arc)
        if n < 3:
            continue
        # Decidir de que lado del piano esta el asfalto puro usando el punto medio del arco
        mid = n // 2
        t_mid = arc[min(n - 1, mid + 1)] - arc[max(0, mid - 1)]
        tl = float(np.linalg.norm(t_mid))
        if tl < 1e-3:
            continue
        t_mid /= tl
        p_mid = np.array([-t_mid[1], t_mid[0]])

        asphalt_sign = None
        for sign in (1.0, -1.0):
            cand = arc[mid] + p_mid * (sign * 60.0)
            cx, cy = float(cand[0]), float(cand[1])
            if (surf.in_bounds(cx, cy)
                    and surf.road.contains(cx, cy)
                    and not surf.grass.contains(cx, cy)
                    and not surf.conc.contains(cx, cy)):
                asphalt_sign = sign
                break
        if asphalt_sign is None:
            continue

        # Remuestrear el arco suavemente en 9 puntos y desplazarlo sobre el asfalto (2 pares de trazadas)
        ts = np.linspace(0.08, 0.92, 9)
        orig_t = np.linspace(0.0, 1.0, n)
        xs_a = np.interp(ts, orig_t, arc[:, 0])
        ys_a = np.interp(ts, orig_t, arc[:, 1])
        base_curve = np.stack([xs_a, ys_a], axis=1)

        # Calcular normal por punto hacia el lado asfalto
        norms = []
        for i in range(len(base_curve)):
            tg = base_curve[min(len(base_curve) - 1, i + 1)] - base_curve[max(0, i - 1)]
            tgl = max(1e-6, float(np.linalg.norm(tg)))
            tg /= tgl
            norms.append(np.array([-tg[1], tg[0]]) * asphalt_sign)
        norms = np.array(norms)

        # Par de ruedas de kart (via ~32 u.) cerca del apice + segundo par ligeramente abierto (multiple trazada)
        for pass_i, (base_off, w_band, al_val) in enumerate(((42.0, 13.0, 250), (66.0, 11.0, 215))):
            mat = TIRE_MATS[(ci + pass_i) % len(TIRE_MATS)]
            for wheel_i, w_off in enumerate((-16.0, 16.0)):
                # Perfil de apice: entra mas abierto, se pega al piano en el centro y abre al salir
                offs = np.array([
                    base_off + w_off + 22.0 * ((2.0 * k / (len(base_curve) - 1) - 1.0) ** 2)
                    for k in range(len(base_curve))
                ])
                spine = base_curve + norms * offs[:, None]
                # Verificar que el centro de la cinta cae en asfalto
                mc = spine[len(spine) // 2]
                if surf.grass.contains(mc[0], mc[1]) or surf.conc.contains(mc[0], mc[1]):
                    continue
                d = emit_tire_ribbon(
                    surf, mat, spine, width=w_band, z_delta=0.35, peak_alpha=al_val,
                    sort_layer='Grunge', editor_sort=0, label=f'tire_c{ci+1}_p{pass_i}_w{wheel_i}'
                )
                if d:
                    meshes.append(d)

    # Frenadas dobles rectas en Recta de Meta, Recta Norte y Carretera Norte delante de coches siniestrados
    straight_skids = [
        # (x0, y0, x1, y1, wheel_sep, width, mat, alpha, label)
        (1340.0, -1515.0, 1580.0, -1445.0, 32.0, 12.0, 't7_decal_tire_marks_01', 235, 'meta_launch'),
        (610.0, -1745.0, 860.0, -1675.0, 32.0, 12.0, 't7_decal_tire_marks_02', 230, 'recta_sur_brake'),
        (320.0, -445.0, 600.0, -495.0, 32.0, 12.0, 't7_decal_tire_marks_01', 235, 'recta_norte_1'),
        (-520.0, -330.0, -240.0, -355.0, 32.0, 12.0, 't7_decal_tire_marks_03', 230, 'recta_norte_2'),
        # Frenazos bruscos de coche (via ancha 58 u.) en la Carretera Norte
        (1140.0, -395.0, 1345.0, -448.0, 56.0, 15.0, 't7_decal_tire_marks_03', 245, 'nroad_car_brake_1'),
        (560.0, -295.0, 775.0, -332.0, 56.0, 15.0, 't7_decal_tire_marks_02', 240, 'nroad_car_brake_2'),
        (-710.0, -65.0, -500.0, -108.0, 56.0, 15.0, 't7_decal_tire_marks_01', 240, 'nroad_car_brake_3'),
    ]
    for x0, y0, x1, y1, sep, w_band, mat, al, lbl in straight_skids:
        p0, p1 = np.array([x0, y0]), np.array([x1, y1])
        tg = p1 - p0
        tg = tg / max(1e-6, float(np.linalg.norm(tg)))
        perp = np.array([-tg[1], tg[0]])
        ts = np.linspace(0.0, 1.0, 7)[:, None]
        for wi, sgn in enumerate((-0.5, 0.5)):
            spine = (1.0 - ts) * p0 + ts * p1 + perp * (sgn * sep)
            d = emit_tire_ribbon(
                surf, mat, spine, width=w_band, z_delta=0.35, peak_alpha=al,
                sort_layer='Grunge', editor_sort=0, label=f'{lbl}_w{wi}'
            )
            if d:
                meshes.append(d)

    return meshes


# --------------------------------------------------------------------------- 2) Grietas, quemados, blends, drenajes y precaucion
def build_ground_weathering(surf, rng):
    meshes = []

    # 2a) Grietas en asfalto y hormigon (distribuidas por todo el circuito + carretera)
    crack_spots = [
        # Zona inicio / salida Bar / recta meta
        (1650.0, -1385.0, 125.0, 95.0, 18.0, 185),
        (1340.0, -1515.0, 130.0, 90.0, 110.0, 180),
        (980.0, -1635.0, 140.0, 95.0, 24.0, 185),
        (1520.0, -1190.0, 115.0, 85.0, 62.0, 180),
        # Recta sur y curva sur
        (460.0, -1820.0, 135.0, 95.0, 15.0, 185),
        (-95.0, -1975.0, 140.0, 100.0, 102.0, 180),
        (-740.0, -2140.0, 145.0, 95.0, 14.0, 185),
        (-1380.0, -2190.0, 130.0, 95.0, 135.0, 185),
        # Curva oeste y tecnica
        (-1790.0, -1680.0, 130.0, 95.0, 82.0, 185),
        (-1780.0, -1160.0, 135.0, 95.0, 94.0, 185),
        (-1680.0, -540.0, 125.0, 90.0, 48.0, 180),
        (-940.0, -1340.0, 120.0, 85.0, 122.0, 180),
        (-520.0, -1120.0, 115.0, 85.0, 148.0, 180),
        # Recta norte
        (-1120.0, -310.0, 140.0, 95.0, 4.0, 185),
        (-540.0, -320.0, 135.0, 95.0, 178.0, 180),
        (140.0, -420.0, 140.0, 95.0, 168.0, 185),
        (820.0, -550.0, 130.0, 90.0, 164.0, 180),
        # Paddock / frente a boxes
        (260.0, -1180.0, 120.0, 90.0, -11.0, 190),
        (560.0, -1240.0, 125.0, 90.0, 78.0, 190),
        (860.0, -1290.0, 120.0, 85.0, -11.0, 185),
        (440.0, -820.0, 120.0, 90.0, -11.0, 180),
        # Carretera Norte
        (1650.0, -530.0, 135.0, 95.0, 166.0, 195),
        (1060.0, -390.0, 145.0, 100.0, 170.0, 195),
        (220.0, -245.0, 140.0, 95.0, 172.0, 190),
        (-820.0, -35.0, 140.0, 95.0, 168.0, 190),
        (-1920.0, -490.0, 135.0, 95.0, 240.0, 190),
    ]
    for i, (x, y, lu, wv, yaw, a) in enumerate(crack_spots):
        mat = CRACK_MATS[0] if i % 4 != 3 else CRACK_MATS[1]
        d = emit_ground_decal(
            surf, mat, x, y, lu, wv, yaw,
            z_delta=0.30, grid_n=5, peak_alpha=a,
            sort_layer='Damage - New', editor_sort=-1, rng=rng, label=f'crack_{i+1}'
        )
        if d:
            meshes.append(d)

    # 2b) Manchas de quemado/hollin bajo karts destruidos y coches de carretera
    burnt_spots = [
        (220.0, -1620.0, 115.0, 95.0, 35.0, 't7_decal_grunge_burnt_stain_03', 210, 'kart_burn_1'),
        (-880.0, -610.0, 115.0, 95.0, 145.0, 't7_decal_grunge_burnt_stain_01', 205, 'kart_burn_2'),
        (-1760.0, -780.0, 115.0, 95.0, -110.0, 't7_decal_grunge_burnt_stain_03', 210, 'kart_burn_3'),
        (-1645.0, -1655.0, 115.0, 95.0, 215.0, 't7_decal_grunge_burnt_stain_01', 205, 'kart_burn_4'),
        (-1920.0, -2300.0, 120.0, 100.0, -35.0, 't7_decal_grunge_burnt_stain_03', 215, 'kart_burn_5'),
        (1381.8, -457.1, 155.0, 110.0, 164.0, 't7_decal_grunge_burnt_stain_03', 195, 'car_burn_1'),
        (-460.4, -117.2, 155.0, 110.0, 164.0, 't7_decal_grunge_burnt_stain_01', 195, 'car_burn_2'),
    ]
    for x, y, lu, wv, yaw, mat, a, lbl in burnt_spots:
        d = emit_ground_decal(
            surf, mat, x, y, lu, wv, yaw,
            z_delta=0.31, grid_n=5, peak_alpha=a,
            sort_layer='Damage - New', editor_sort=0, rng=rng, label=lbl
        )
        if d:
            meshes.append(d)

    # 2c) Capas _blend organicas de escombros/grava/barro en escapatorias, bordes y cunetas
    blend_spots = [
        # (x, y, lu, wv, yaw, mat, alpha, tile_uv, label)
        # Escapatoria Curva Sur y Hoguera SO
        (-1690.0, -2350.0, 190.0, 140.0, 25.0, 't7_rubble_concrete_md_blend', 195, True, 'blend_sw_rubble'),
        (240.0, -1650.0, 180.0, 125.0, 18.0, 't7_stone_pebbles_01_warm_blend', 185, True, 'blend_csur_pebble'),
        (450.0, -1600.0, 175.0, 120.0, 15.0, 't7_mud_footprints_blend', 180, True, 'blend_csur_mud'),
        # Triangulo central y escapatoria oeste
        (-820.0, -590.0, 185.0, 130.0, 140.0, 't7_rubble_concrete_md_blend', 185, True, 'blend_tri_rubble'),
        (-1820.0, -570.0, 170.0, 125.0, 75.0, 't7_rubble_wood_flood_blend', 185, True, 'blend_cw_wood'),
        (-1880.0, -1380.0, 180.0, 120.0, 88.0, 't7_stone_pebbles_01_warm_blend', 180, True, 'blend_w_pebble'),
        # Borde de valla sur / barricadas sur
        (1255.0, -1695.0, 150.0, 95.0, 18.0, 't7_mud_footprints_blend', 195, True, 'blend_barricade1_mud'),
        (1710.0, -1550.0, 150.0, 95.0, 18.0, 't7_rubble_concrete_md_blend', 190, True, 'blend_barricade2_rubble'),
        (2170.0, -1405.0, 150.0, 95.0, 18.0, 't7_mud_footprints_blend', 195, True, 'blend_barricade3_mud'),
        # Zona Boxes / Paddock (barro de pisadas + escombros)
        (165.0, -1090.0, 165.0, 115.0, -11.4, 't7_mud_footprints_blend', 175, True, 'blend_box_w_mud'),
        (520.0, -1155.0, 170.0, 115.0, -11.4, 't7_stone_pebbles_01_warm_blend', 175, True, 'blend_box_mid_pebble'),
        (825.0, -1180.0, 155.0, 110.0, -11.4, 't7_rubble_concrete_md_blend', 180, True, 'blend_box_e_rubble'),
        # Borde de carretera norte (junto a muros de coches y Puerta 6/8)
        (1740.0, -640.0, 165.0, 110.0, 165.0, 't7_rubble_concrete_md_blend', 190, True, 'blend_door8_rubble'),
        (360.0, -320.0, 175.0, 115.0, 170.0, 't7_mud_footprints_blend', 185, True, 'blend_door6_mud'),
        (2640.0, -640.0, 190.0, 130.0, 95.0, 't7_rubble_wood_flood_blend', 195, True, 'blend_carpile_rubble'),
        (-1380.0, -180.0, 175.0, 115.0, 178.0, 't7_stone_pebbles_01_warm_blend', 180, True, 'blend_nw_pebble'),
        # Papeles planos esparcidos (coste geometrico cero, muy usado en zm_giant)
        (320.0, -1040.0, 130.0, 95.0, -11.0, 't7_decal_grunge_papers_01', 195, False, 'papers_box_w'),
        (650.0, -1090.0, 135.0, 95.0, 168.0, 't7_decal_grunge_papers_01', 195, False, 'papers_box_e'),
        (1950.0, -1240.0, 120.0, 90.0, 168.0, 't7_decal_grunge_papers_01', 190, False, 'papers_terrace_w'),
        (2250.0, -1290.0, 120.0, 90.0, 12.0, 't7_decal_grunge_papers_01', 190, False, 'papers_terrace_e'),
        (1460.0, -1580.0, 125.0, 90.0, 20.0, 't7_decal_grunge_papers_01', 185, False, 'papers_meta'),
        (-340.0, -2100.0, 125.0, 90.0, 105.0, 't7_decal_grunge_papers_01', 185, False, 'papers_recta_sur'),
        (1120.0, -430.0, 130.0, 95.0, 165.0, 't7_decal_grunge_papers_01', 185, False, 'papers_nroad'),
        (-1150.0, -230.0, 120.0, 90.0, 10.0, 't7_decal_grunge_papers_01', 185, False, 'papers_staminup'),
    ]
    for x, y, lu, wv, yaw, mat, a, tuv, lbl in blend_spots:
        d = emit_ground_decal(
            surf, mat, x, y, lu, wv, yaw,
            z_delta=0.27, grid_n=5, peak_alpha=a,
            tile_uv=tuv, sort_layer='Grunge', editor_sort=-1, rng=rng, label=lbl
        )
        if d:
            meshes.append(d)

    # 2d) Rejillas metalicas de drenaje (t7_decal_metal_grid_2x2 / 2x1)
    drains = [
        (360.0, -1145.0, 44.0, 44.0, -11.4, 't7_decal_metal_grid_2x2', 'drain_paddock_w'),
        (720.0, -1220.0, 44.0, 44.0, -11.4, 't7_decal_metal_grid_2x2', 'drain_paddock_e'),
        (1780.0, -1245.0, 42.0, 42.0, -12.0, 't7_decal_metal_grid_2x2', 'drain_bar_w'),
        (2140.0, -1325.0, 42.0, 42.0, -12.0, 't7_decal_metal_grid_2x2', 'drain_bar_se'),
        (920.0, -1115.0, 44.0, 26.0, -5.1, 't7_decal_metal_grid_2x1', 'drain_bridge_w'),
        (150.0, -355.0, 44.0, 26.0, 170.0, 't7_decal_metal_grid_2x1', 'drain_recta_n'),
        (1460.0, -510.0, 46.0, 46.0, 165.0, 't7_decal_metal_grid_2x2', 'drain_nroad_e'),
        (-620.0, -155.0, 46.0, 46.0, 170.0, 't7_decal_metal_grid_2x2', 'drain_nroad_w'),
    ]
    for x, y, lu, wv, yaw, mat, lbl in drains:
        d = emit_ground_decal(
            surf, mat, x, y, lu, wv, yaw,
            z_delta=0.34, grid_n=3, peak_alpha=235,
            edge_fade=False, sort_layer='Grunge', editor_sort=0, label=lbl
        )
        if d:
            meshes.append(d)

    # 2e) Franjas de precaucion gastadas en puntos clave (puente, boxes/electricidad, puertas 6/8)
    bw_x, bw_y, _ = BR.bridge_world(BR.BRIDGE_WEST_U - 26.0, 0.0, 0.0)
    be_x, be_y, _ = BR.bridge_world(BR.BRIDGE_EAST_U + 24.0, 0.0, 0.0)
    cautions = [
        (bw_x, bw_y, 72.0, 18.0, BR.BRIDGE_AXIS[2] + 90.0, 't7_decal_signage_caution_stripes_yellow', 190, 'caution_bridge_w'),
        (be_x, be_y, 72.0, 18.0, BR.BRIDGE_AXIS[2] + 90.0, 't7_decal_signage_caution_stripes_yellow', 190, 'caution_bridge_e'),
        (120.0, -985.0, 96.0, 18.0, -11.4 + 90.0, 't7_decal_signage_caution_strip', 180, 'caution_box_west_entry'),
        (650.0, -1135.0, 84.0, 16.0, -11.4, 't7_decal_signage_caution_stripes_yellow', 185, 'caution_power_dt'),
        (368.0, -355.0, 86.0, 16.0, 169.0, 't7_decal_signage_caution_strip', 175, 'caution_door6'),
        (1730.0, -690.0, 74.0, 16.0, 177.0, 't7_decal_signage_caution_strip', 180, 'caution_door8'),
    ]
    for x, y, lu, wv, yaw, mat, a, lbl in cautions:
        d = emit_ground_decal(
            surf, mat, x, y, lu, wv, yaw,
            z_delta=0.35, grid_n=3, peak_alpha=a,
            edge_fade=False, sort_layer='Signage - Old', editor_sort=0, label=lbl
        )
        if d:
            meshes.append(d)

    return meshes


# --------------------------------------------------------------------------- 3) Fachadas exteriores (Bar + Casetas de Perks)
def build_exterior_wall_grime(surf, cfg):
    """Aplica zocalos de humedad/moho, escorrentias y oxido a las paredes exteriores del Bar y casetas de perks."""
    meshes = []

    # 3a) Fachadas exteriores del Bar (OUTER de gen_bar_interior.py: aristas 0=Sur, 1=Este, 2=Norte, 3=NO, 4=Oeste)
    outer = BAR.OUTER
    z_bot = BAR.TERRACE_Z      # 219.0
    z_top = 368.0              # justo bajo el borde del tejado del Bar

    def edge_geom(ei):
        a = outer[ei]
        b = outer[(ei + 1) % len(outer)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ll = math.hypot(dx, dy)
        ux, uy = dx / ll, dy / ll
        # Contorno antihorario -> normal saliente = (uy, -ux)
        nx, ny = uy, -ux
        return a, b, ll, ux, uy, nx, ny

    # Arista 0: Fachada Sur hacia la terraza (s=0..525; puertas en s=32..104 y s=412..480)
    a, b, ll, ux, uy, nx, ny = edge_geom(0)
    south_spans = [
        # (s_center, w_h, z_center, w_v, mat, alpha, fade_bottom, fade_top, lbl)
        # Pano central grande entre las dos puertas (s=104..412)
        (175.0, 130.0, z_bot + 36.0, 74.0, 't7_decal_grunge_bottom_01', 215, False, True, 'bar_ext_s_bot1'),
        (315.0, 145.0, z_bot + 36.0, 74.0, 't7_decal_grunge_bottom_02', 210, False, True, 'bar_ext_s_bot2'),
        (245.0, 160.0, z_bot + 72.0, 115.0, 't7_decal_grunge_wall_stain_01_blend', 200, True, True, 'bar_ext_s_stain'),
        (145.0, 82.0, z_top - 48.0, 96.0, 't7_decal_grunge_leaking_03', 195, True, False, 'bar_ext_s_leak1'),
        (295.0, 88.0, z_top - 52.0, 102.0, 't7_decal_grunge_leaking_01', 190, True, False, 'bar_ext_s_leak2'),
        (385.0, 68.0, z_top - 45.0, 88.0, 't7_decal_grunge_rust_04', 195, True, False, 'bar_ext_s_rust'),
        (210.0, 105.0, z_bot + 42.0, 78.0, 't7_decal_damage_mold_02', 175, False, True, 'bar_ext_s_mold'),
        # Sobre puertas Sur 1 y Sur 2 (dintel)
        (68.0, 72.0, z_top - 26.0, 48.0, 't7_decal_grunge_leaking_03', 185, True, False, 'bar_ext_s_dintel1'),
        (446.0, 72.0, z_top - 26.0, 48.0, 't7_decal_grunge_leaking_01', 185, True, False, 'bar_ext_s_dintel2'),
        # Extremo SE (s=484..520)
        (502.0, 36.0, z_bot + 55.0, 105.0, 't7_decal_grunge_wall_stain_01_blend', 200, False, True, 'bar_ext_s_se'),
    ]
    for sc, wh, zc, wv, mat, al, fb, ft, lbl in south_spans:
        wx, wy = a[0] + ux * sc, a[1] + uy * sc
        meshes.append(emit_wall_decal_world(
            wx, wy, zc, wh, wv, ux, uy, nx, ny, mat, lbl,
            alpha=al, sort_layer='Grunge', fade_bottom=fb, fade_top=ft, offset=0.65
        ))

    # Arista 1: Fachada Este (P1 -> C, largo ~371 u.)
    a, b, ll, ux, uy, nx, ny = edge_geom(1)
    for k, frac in enumerate((0.22, 0.52, 0.80)):
        wx, wy = a[0] + ux * (ll * frac), a[1] + uy * (ll * frac)
        gz = float(ground_z(surf.xs, surf.ys, surf.g, wx, wy))
        zb = max(gz, z_bot)
        meshes.append(emit_wall_decal_world(
            wx, wy, zb + 40.0, 115.0, 82.0, ux, uy, nx, ny,
            't7_decal_grunge_bottom_01' if k % 2 == 0 else 't7_decal_damage_mold_02',
            f'bar_ext_e_bot_{k}', alpha=205, fade_bottom=False, fade_top=True, offset=0.65
        ))
        meshes.append(emit_wall_decal_world(
            wx, wy, z_top - 50.0, 86.0, 98.0, ux, uy, nx, ny,
            't7_decal_grunge_leaking_03' if k != 1 else 't7_decal_grunge_rust_05',
            f'bar_ext_e_top_{k}', alpha=190, fade_bottom=True, fade_top=False, offset=0.65
        ))

    # Arista 2: Fachada Norte (C -> D, hacia la carretera general, largo ~524 u.)
    a, b, ll, ux, uy, nx, ny = edge_geom(2)
    for k, frac in enumerate((0.18, 0.45, 0.72, 0.88)):
        wx, wy = a[0] + ux * (ll * frac), a[1] + uy * (ll * frac)
        gz = float(ground_z(surf.xs, surf.ys, surf.g, wx, wy))
        zb = max(gz, z_bot)
        meshes.append(emit_wall_decal_world(
            wx, wy, zb + 42.0, 125.0, 86.0, ux, uy, nx, ny,
            't7_decal_grunge_wall_stain_01_blend' if k % 2 == 0 else 't7_decal_grunge_bottom_02',
            f'bar_ext_n_bot_{k}', alpha=210, fade_bottom=False, fade_top=True, offset=0.65
        ))
        meshes.append(emit_wall_decal_world(
            wx, wy, z_top - 48.0, 92.0, 96.0, ux, uy, nx, ny,
            't7_decal_grunge_calcium_drip_02' if k % 2 == 0 else 't7_decal_grunge_leaking_03',
            f'bar_ext_n_top_{k}', alpha=185, fade_bottom=True, fade_top=False, offset=0.65
        ))

    # Arista 3: Fachada NO (D -> W, ~226 u., puerta NO cerca de W: evitar 0.65..0.98)
    a, b, ll, ux, uy, nx, ny = edge_geom(3)
    wx, wy = a[0] + ux * (ll * 0.30), a[1] + uy * (ll * 0.30)
    gz = float(ground_z(surf.xs, surf.ys, surf.g, wx, wy))
    zb = max(gz, z_bot)
    meshes.append(emit_wall_decal_world(
        wx, wy, zb + 42.0, 105.0, 84.0, ux, uy, nx, ny,
        't7_decal_grunge_bottom_01', 'bar_ext_nw_bot', alpha=210, fade_bottom=False, fade_top=True, offset=0.65
    ))
    meshes.append(emit_wall_decal_world(
        wx, wy, z_top - 44.0, 84.0, 88.0, ux, uy, nx, ny,
        't7_decal_grunge_leaking_03', 'bar_ext_nw_top', alpha=190, fade_bottom=True, fade_top=False, offset=0.65
    ))

    # Arista 4: Antepecho exterior bajo la cristalera Oeste (W -> P0, z = 219..254)
    a, b, ll, ux, uy, nx, ny = edge_geom(4)
    for k, frac in enumerate((0.25, 0.55, 0.82)):
        wx, wy = a[0] + ux * (ll * frac), a[1] + uy * (ll * frac)
        meshes.append(emit_wall_decal_world(
            wx, wy, z_bot + 19.0, 98.0, 36.0, ux, uy, nx, ny,
            't7_decal_grunge_bottom_01' if k != 1 else 't7_decal_grunge_rust_04',
            f'bar_ext_w_sill_{k}', alpha=205, fade_bottom=False, fade_top=True, offset=0.65
        ))

    # 3b) Casetas de perks (juggernog, speed_cola, stamin_up) - humedad/suciedad en laterales exteriores
    for pid, pinfo in cfg.get('perks', {}).items():
        nook = pinfo.get('nook')
        if not nook or not nook.get('booth'):
            continue
        pname = pinfo.get('name', pid)
        fr = NOOK.Frame(nook)
        v_back = nook['wall']
        v_mid = v_back + NOOK.PANEL + 26.0
        half_out = NOOK.HALF_IN + NOOK.POST
        gz = float(ground_z(surf.xs, surf.ys, surf.g, *fr.xy(0.0, v_mid)))
        zc = gz + 54.0
        # Dos caras exteriores laterales (+u y -u)
        for sgn, side_lbl in ((1.0, 'R'), (-1.0, 'L')):
            px, py = fr.xy(sgn * half_out, v_mid)
            # Tangente horizontal = direccion n (hacia el jugador), normal saliente = sgn * u
            meshes.append(emit_wall_decal_world(
                px, py, zc, 52.0, 82.0,
                fr.n[0], fr.n[1], sgn * fr.u[0], sgn * fr.u[1],
                't7_decal_grunge_wall_stain_01_blend', f'perk_{pname}_{side_lbl}',
                alpha=195, fade_bottom=False, fade_top=True, offset=0.55
            ))

    return meshes


# --------------------------------------------------------------------------- 4) Narrativa sangrienta (4 micro-historias)
def build_blood_storytelling(surf, rng):
    meshes = []

    def footprint_trail(pts, mat='t7_decal_blood_footprints', step=42.0, width=22.0,
                        alpha_start=215, alpha_end=110, label='trail'):
        # Recorre una polilinea dejando huellas que se desvanecen progresivamente
        total_len = sum(math.hypot(pts[i+1][0]-pts[i][0], pts[i+1][1]-pts[i][1]) for i in range(len(pts)-1))
        if total_len < 1e-3:
            return
        acc = 0.0
        idx = 0
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            seg = math.hypot(bx - ax, by - ay)
            yaw = math.degrees(math.atan2(by - ay, bx - ax))
            d = 0.0
            while d < seg:
                t = d / seg
                wx = ax + (bx - ax) * t
                wy = ay + (by - ay) * t
                frac = (acc + d) / total_len
                al = int(round(alpha_start + (alpha_end - alpha_start) * frac))
                m = emit_ground_decal(
                    surf, mat, wx, wy, step * 1.15, width, yaw,
                    z_delta=0.44, grid_n=5, peak_alpha=al,
                    sort_layer='Water', editor_sort=0, rng=rng, label=f'{label}_{idx}'
                )
                if m:
                    meshes.append(m)
                d += step
                idx += 1
            acc += seg

    # Historia 1: Terraza del Bar -> Puerta Sur 1 (entrada principal) y hacia Puerta Sur 2 (aseos)
    p_door1 = BAR.W2(68.0, -14.0)
    p_terr_mid = BAR.W2(115.0, -92.0)
    p_terr_out = BAR.W2(160.0, -150.0)
    footprint_trail([p_terr_out, p_terr_mid, p_door1], step=38.0, width=24.0, alpha_start=205, alpha_end=135, label='blood_bar_entry')

    p_door2 = BAR.W2(446.0, -16.0)
    p_door2_out = BAR.W2(430.0, -110.0)
    footprint_trail([p_door2_out, p_door2], step=36.0, width=22.0, alpha_start=190, alpha_end=140, label='blood_bath_entry')
    m = emit_ground_decal(
        surf, 't7_decal_blood_smear_01', p_terr_mid[0] - 18.0, p_terr_mid[1] + 10.0, 74.0, 34.0,
        BAR.WALL_YAW + 72.0, z_delta=0.44, grid_n=5, peak_alpha=195,
        sort_layer='Water', editor_sort=0, rng=rng, label='blood_terrace_smear'
    )
    if m:
        meshes.append(m)

    # Historia 2: Kart estrellado en Curva Sur (220, -1620) -> arrastre hacia escapatoria
    m = emit_ground_decal(
        surf, 't7_decal_blood_pool_01', 252.0, -1600.0, 56.0, 48.0, 40.0,
        z_delta=0.44, grid_n=5, peak_alpha=215, sort_layer='Water', editor_sort=0, rng=rng, label='blood_kart_pool'
    )
    if m:
        meshes.append(m)
    footprint_trail([(256.0, -1596.0), (330.0, -1545.0), (415.0, -1495.0)],
                    step=42.0, width=24.0, alpha_start=215, alpha_end=105, label='blood_kart_escape')

    # Historia 3: Acceso Oeste del puente (alguien atrapado contra la compuerta cerrada)
    bw_x, bw_y, _ = BR.bridge_world(BR.BRIDGE_WEST_U - 35.0, 0.0, 0.0)
    bw_x2, bw_y2, _ = BR.bridge_world(BR.BRIDGE_WEST_U - 145.0, -18.0, 0.0)
    m = emit_ground_decal(
        surf, 't7_decal_blood_smear_02', bw_x, bw_y, 76.0, 38.0, BR.BRIDGE_AXIS[2] + 15.0,
        z_delta=0.44, grid_n=5, peak_alpha=200, sort_layer='Water', editor_sort=0, rng=rng, label='blood_bridge_smear'
    )
    if m:
        meshes.append(m)
    footprint_trail([(bw_x2, bw_y2), (bw_x, bw_y)], step=40.0, width=22.0, alpha_start=125, alpha_end=210, label='blood_bridge_trail')

    # Historia 4: Carretera Norte -> huida desde el coche muerto (1381, -457) hacia la Puerta 8 (1730, -690)
    m = emit_ground_decal(
        surf, 't7_decal_blood_pool_01', 1438.0, -482.0, 62.0, 52.0, 15.0,
        z_delta=0.44, grid_n=5, peak_alpha=210, sort_layer='Water', editor_sort=0, rng=rng, label='blood_nroad_pool'
    )
    if m:
        meshes.append(m)
    footprint_trail([(1442.0, -486.0), (1565.0, -565.0), (1685.0, -650.0)],
                    step=44.0, width=24.0, alpha_start=210, alpha_end=105, label='blood_nroad_escape')

    return meshes


# --------------------------------------------------------------------------- 5) Decals volumetricos (misc_volume_decal)
def build_volume_decals(surf, amb_cfg, start_idx):
    """Genera entidades `misc_volume_decal` (`vol_decal_cube`) en esquinas, pilares, fuego y barricadas."""
    ents = []
    idx = start_idx

    def add_vd(mat, origin, angles, decalsize, sort_layer='Grunge', editor_sort=-1,
               feather=(0.20, 0.20, 0.20), label=''):
        nonlocal idx
        ents.append(emit_volume_decal(idx, mat, origin, angles, decalsize,
                                      sort_layer, editor_sort, feather, label))
        idx += 1

    # 5a) Esquinas exteriores del Bar (proyectando humedad/oxido en diagonal 45 deg para envolver las dos caras)
    outer = BAR.OUTER
    for ci, corner in enumerate(outer):
        prev_p = outer[ci - 1]
        next_p = outer[(ci + 1) % len(outer)]
        # Bisectriz saliente aproximada
        v1 = np.array([corner[0] - prev_p[0], corner[1] - prev_p[1]])
        v2 = np.array([corner[0] - next_p[0], corner[1] - next_p[1]])
        v1 /= max(1e-6, np.linalg.norm(v1))
        v2 /= max(1e-6, np.linalg.norm(v2))
        bis = v1 + v2
        if np.linalg.norm(bis) < 1e-3:
            bis = np.array([1.0, 0.0])
        else:
            bis /= np.linalg.norm(bis)
        yaw = math.degrees(math.atan2(bis[1], bis[0]))
        gz = max(BAR.TERRACE_Z, float(ground_z(surf.xs, surf.ys, surf.g, corner[0], corner[1])))
        add_vd(
            't7_decal_grunge_wall_stain_01_blend' if ci % 2 == 0 else 't7_decal_grunge_rust_04',
            (corner[0], corner[1], gz + 44.0),
            (0.0, yaw, 0.0),
            (22.0, 48.0, 84.0),
            sort_layer='Grunge', feather=(0.25, 0.20, 0.20),
            label=f'vd_bar_corner_{ci}'
        )

    # Mano sangrienta en el marco exterior de la Puerta Sur 2 (aseos) y Puerta Sur 1
    for sc, mat, lbl in (
        (408.0, 't7_decal_blood_hand_01', 'vd_bar_door2_hand'),
        (108.0, 't7_decal_blood_drips_02', 'vd_bar_door1_drips'),
    ):
        a, b = outer[0], outer[1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ll = math.hypot(dx, dy)
        ux, uy = dx / ll, dy / ll
        nx, ny = uy, -ux
        px, py = a[0] + ux * sc, a[1] + uy * sc
        yaw = math.degrees(math.atan2(ny, nx))
        add_vd(
            mat,
            (px, py, BAR.TERRACE_Z + 52.0),
            (0.0, yaw, 0.0),
            (10.0, 26.0, 34.0),
            sort_layer='Water', editor_sort=0, feather=(0.15, 0.10, 0.10),
            label=lbl
        )

    # 5b) Pilares y bases del Puente peatonal (oxido y hollin abrazando acero y asfalto)
    byaw = BR.BRIDGE_AXIS[2]
    for label, u, w, mat, sz in [
        ('vd_bridge_pillar_n', BR.BRIDGE_PILLAR_U, BR.BRIDGE_VIS_HW, 't7_decal_grunge_rust_07', (26.0, 56.0, 84.0)),
        ('vd_bridge_pillar_s', BR.BRIDGE_PILLAR_U, -BR.BRIDGE_VIS_HW, 't7_decal_grunge_rust_04', (26.0, 56.0, 84.0)),
        ('vd_bridge_west_base', BR.BRIDGE_WEST_U + 12.0, 0.0, 't7_decal_grunge_rust_04', (18.0, 74.0, 48.0)),
        ('vd_bridge_east_base', BR.BRIDGE_EAST_U - 12.0, 0.0, 't7_decal_grunge_rust_07', (18.0, 74.0, 48.0)),
    ]:
        wx, wy, _ = BR.bridge_world(u, w, 0.0)
        gz = float(ground_z(surf.xs, surf.ys, surf.g, wx, wy))
        add_vd(
            mat, (wx, wy, gz + sz[2] * 0.42), (0.0, byaw + (90.0 if w != 0 else 0.0), 0.0),
            sz, sort_layer='Grunge', feather=(0.25, 0.20, 0.20), label=label
        )

    # 5c) Bidones ardiendo + hoguera SO: chamuscado volumetrico proyectado hacia abajo (pitch=90)
    for bi, fb in enumerate(amb_cfg.get('fire_barrels', [])):
        fx, fy = fb['xy']
        gz = surf.base_z(fx, fy)
        add_vd(
            't7_decal_grunge_charred_stain_02',
            (fx, fy, gz + 8.0),
            (90.0, (bi * 55.0) % 360.0, 0.0),
            (28.0, 76.0, 76.0),
            sort_layer='Damage - New', editor_sort=0, feather=(0.25, 0.20, 0.20),
            label=f'vd_fire_barrel_{bi+1}'
        )
    bx, by = amb_cfg['bonfire']['xy']
    bgz = surf.base_z(bx, by)
    add_vd(
        't7_decal_grunge_charred_stain_01',
        (bx, by, bgz + 10.0),
        (90.0, 22.0, 0.0),
        (36.0, 128.0, 128.0),
        sort_layer='Damage - New', editor_sort=0, feather=(0.25, 0.20, 0.20),
        label='vd_bonfire_char'
    )

    # 5d) 3 barricadas sur (ventanas zombis): sangre seca + manos/salpicaduras en los marcos
    barricades = [
        (1257.03, -1729.67, 197.65, 't7_decal_blood_spray_01_dry', 'vd_barricade_1_blood'),
        (1715.88, -1582.05, 197.65, 't7_decal_blood_hand_01', 'vd_barricade_2_hand'),
        (2177.03, -1438.67, 197.65, 't7_decal_blood_drips_02', 'vd_barricade_3_drips'),
    ]
    for wx, wy, yaw, mat, lbl in barricades:
        gz = float(ground_z(surf.xs, surf.ys, surf.g, wx, wy))
        # Normal de la valla sur mirando hacia el interior de pista (~107.65 deg)
        nyaw = (yaw - 90.0) % 360.0
        add_vd(
            mat, (wx, wy, gz + 48.0), (0.0, nyaw, 0.0),
            (22.0, 56.0, 58.0),
            sort_layer='Water', editor_sort=0, feather=(0.20, 0.15, 0.15),
            label=lbl
        )

    # 5e) Interruptor de electricidad / Double Tap 2 en carpa este: oxido/mancha industrial en suelo
    add_vd(
        't7_decal_grunge_oil_stain_wet_03',
        (715.0, -1155.0, surf.base_z(715.0, -1155.0) + 4.0),
        (90.0, -11.4, 0.0),
        (16.0, 68.0, 54.0),
        sort_layer='Grunge', editor_sort=0, feather=(0.25, 0.20, 0.20),
        label='vd_power_oil'
    )

    return ents


# --------------------------------------------------------------------------- insercion en el .map
def find_worldspawn_end(text):
    """Encuentra el indice de la llave de cierre `}` del bloque worldspawn (entity 0).

    Cuenta unicamente llaves en lineas propias (strip() == '{' / '}') para ignorar
    las llaves dentro de cadenas como `guid "{...}"`.
    """
    m = re.search(r'^// entity 0\s*\n\{', text, re.M)
    assert m, 'No se encontro `// entity 0` en el .map'
    pos = m.end() - 1
    depth = 0
    for line in text[pos:].splitlines(keepends=True):
        s = line.strip()
        if s == '{':
            depth += 1
        elif s == '}':
            depth -= 1
            if depth == 0:
                return pos
        pos += len(line)
    raise RuntimeError('No se encontro cierre de worldspawn')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=MAP_DEFAULT)
    args = ap.parse_args()

    with open(args.map, encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    # Limpiar bloques previos para idempotencia 100%
    text = re.sub(re.escape(B_WORLD) + r'.*?' + re.escape(E_WORLD) + r'\n?', '', text, flags=re.S)
    text = re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS) + r'\n?', '', text, flags=re.S)

    # Asegurar capa en cabecera
    if f'"{LAYER}" flags' not in text:
        text, n = re.subn(
            r'^("000_Global/07_Iluminacion" flags[^\n]*\n)',
            r'\1"%s" flags \n' % LAYER,
            text, count=1, flags=re.M
        )
        assert n == 1, 'No se pudo registrar la capa en la cabecera del .map'

    xs, ys, g = terrain_grid(text)
    surf = SurfaceResolver(xs, ys, g)
    cfg = json.load(open(FASE2_CFG, encoding='utf-8'))
    amb_cfg = json.load(open(AMB_CFG, encoding='utf-8'))
    rng = random.Random(20261224)

    tire_meshes = build_tire_marks(surf, rng)
    ground_meshes = build_ground_weathering(surf, rng)
    wall_meshes = build_exterior_wall_grime(surf, cfg)
    blood_meshes = build_blood_storytelling(surf, rng)

    all_world = tire_meshes + ground_meshes + wall_meshes + blood_meshes

    # Contar entidades existentes para numerar las nuevas sin colision
    ent_nums = [int(m.group(1)) for m in re.finditer(r'^// entity (\d+)', text, re.M)]
    next_ent = (max(ent_nums) + 1) if ent_nums else 1000
    vol_ents = build_volume_decals(surf, amb_cfg, next_ent)

    print(f'[GIANT_F1] Marcas de frenada (curvas/meta/nroad): {len(tire_meshes)}')
    print(f'[GIANT_F1] Grietas, quemados, blends, drenajes y precaucion: {len(ground_meshes)}')
    print(f'[GIANT_F1] Fachadas exteriores (Bar + casetas perks): {len(wall_meshes)}')
    print(f'[GIANT_F1] Narrativa sangrienta (huellas/arrastres/charcos): {len(blood_meshes)}')
    print(f'[GIANT_F1] Total mesh decals worldspawn: {len(all_world)}')
    print(f'[GIANT_F1] Total misc_volume_decal (vol_decal_cube): {len(vol_ents)}')

    # Comprobar que todos los GUIDs generados son hexadecimales validos
    world_block = B_WORLD + '\n' + '\n'.join(all_world) + '\n' + E_WORLD + '\n'
    ents_block = B_ENTS + '\n' + '\n'.join(vol_ents) + '\n' + E_ENTS + '\n'
    bad_guids = [
        g_str for g_str in re.findall(r'guid "\{([^}]+)\}"', world_block + ents_block)
        if not re.fullmatch(r'[0-9A-Fa-f-]+', g_str)
    ]
    assert not bad_guids, f'GUIDs no hexadecimales detectados: {bad_guids[:5]}'

    if args.dry_run:
        print('[GIANT_F1] --dry-run completado sin escribir el .map.')
        return

    ws_end = find_worldspawn_end(text)
    text = text[:ws_end] + world_block + text[ws_end:]
    if not text.endswith('\n'):
        text += '\n'
    text = text + ents_block

    with open(args.map, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print(f'[GIANT_F1] Escrito correctamente en {args.map}')


if __name__ == '__main__':
    main()
