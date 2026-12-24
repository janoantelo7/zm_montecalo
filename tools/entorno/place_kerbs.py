"""Genera decals conformados al terreno para los 13 pianos azul/blanco, la linea de meta y la parrilla de salida.

Uso:
  uv run --offline --with numpy python tools/entorno/place_kerbs.py [ruta_map_entrada] [ruta_map_salida] [--dry-run] [--no-backup]
  py -I tools/entorno/place_kerbs.py [ruta_map_entrada] [ruta_map_salida] [--dry-run] [--no-backup]
  (por defecto lee y escribe map_source/zm/zm_montecalo.map del repo)

Que hace (100% idempotente):
  1. Retira el antiguo `misc_model` rigido `mc_graybox_kerbs` (que flotaba o quedaba enterrado por zonas
     y se veia plano sobre el asfalto humedo).
  2. Lee la geometria exacta y UVs de `mc_graybox_kerbs.XMODEL_BIN`:
       - `mat=0` (`mc_mat_kerb_retocado`): los 13 pianos del circuito, desenrollando sus UVs para cortar
         limpiamente cada franja azul (`U mod 1 < 0.5`) y blanca (`U mod 1 >= 0.5`) con bordes compartidos.
       - `mat=2` (`mc_mat_kerb_piano`): la linea de meta ajedrezada (16 cuadros blancos dejando el asfalto
         oscuro en los huecos, fiel al kartodromo real). La antigua parrilla generica de barras cruzadas
         se sustituye por el trazado real de 3 carriles: 2 lineas longitudinales continuas + 15 cajones
         escalonados en `⊓` (P1-P15) centrados sobre la recta de 15.81 grados.
  3. Proyecta cada vertice sobre la altura interpolada real de `01_Suelo_Jugable` (`ground_z`), aplicando
     en los pianos una rampa suave de holgura cuando rozan `mc_env_infield_concrete` (+0.85) o
     `mc_env_infield_grass` (+0.95) para evitar recortes sin levantar el borde sobre el asfalto.
  4. Inserta el bloque `BEGIN/END_AUTO_MONTECALO_KERBS_WORLD` dentro de `worldspawn` (capa
     `000_Global/01_Pianos`) con brushes `mesh` deferred decals nativos de BO3
     (`t7_decal_signage_street_lines_white`, `contents nonColliding;`, `decalLayerSort "Signage - Old"`),
     identicos en tecnica y aspecto pintado a las rayas de limites de pista de `gen_road_puddles_fx.py`.
  5. Guarda una auditoria visual en `tools/entorno/kerbs_preview.png`.

Exporta tambien `terrain_grid`, `ground_z` y `write_png` (importados por `place_infield_surfaces.py`
y `gen_road_puddles_fx.py`).
"""
import collections
import datetime
import math
import os
import re
import shutil
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
from xbin_dump import load as load_xbin_raw  # noqa: E402
from xbin_mesh import parse as parse_xbin    # noqa: E402

MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
KERBS_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', '01_graybox', 'mc_graybox_kerbs.XMODEL_BIN')
INFIELD_GRASS_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', '05_entorno', 'mc_env_infield_grass.XMODEL_BIN')
INFIELD_CONC_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', '05_entorno', 'mc_env_infield_concrete.XMODEL_BIN')

LAYER = '000_Global/01_Pianos'
B_MARK_OLD = '// === BEGIN_AUTO_MONTECALO_KERBS ==='
E_MARK_OLD = '// === END_AUTO_MONTECALO_KERBS ==='
B_WORLD = '// === BEGIN_AUTO_MONTECALO_KERBS_WORLD ==='
E_WORLD = '// === END_AUTO_MONTECALO_KERBS_WORLD ==='
PREVIEW = os.path.join(HERE, 'kerbs_preview.png')

# Material nativo de pintura vial desgastada (mismo que rayas de limites de pista)
MAT_PAINT = 't7_decal_signage_street_lines_white'

# Colores por vertice (R, G, B, A): mismo aspecto desgastado, tintado azul Montecalo para los pianos
RGBA_GRID_WHITE = (255, 255, 255, 202)
RGBA_FINISH_WHITE = (255, 255, 255, 204)
RGBA_KERB_WHITE = (255, 255, 255, 206)
RGBA_KERB_BLUE = (42, 124, 212, 218)

# Jerarquia Z sobre 01_Suelo_Jugable (charcos +0.25, limites pista +0.36, hormigon +0.85, cesped +0.95)
Z_LIFT_GRID_LINE = 0.38
Z_LIFT_GRID_BAR = 0.39
Z_LIFT_KERB_TRACK = 0.42
Z_LIFT_KERB_CONC = 1.12
Z_LIFT_KERB_GRASS = 1.42
INFIELD_INNER_MARGIN = 6.0   # <= 6 u. del infield: cota completa sobre hormigon/cesped
INFIELD_OUTER_MARGIN = 16.0  # 6..16 u.: transicion suave hasta cota de asfalto (+0.42)


def fm(v):
    s = f'{float(v):.3f}'.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def make_guid(prefix_hex, idx):
    assert re.fullmatch(r'[0-9A-Fa-f]{8}', prefix_hex), f'GUID prefix no hexadecimal: {prefix_hex}'
    return '{%s-%04X-11F1-9084-50BBB5EE4073}' % (prefix_hex.upper(), idx)


def terrain_grid(text):
    import numpy as np
    a = text.index('// === BEGIN_AUTO_MONTECALO_GROUND_AND_CLIPS ===')
    b = text.index('// === END_AUTO_MONTECALO_GROUND_AND_CLIPS ===')
    pts = np.array([[float(x), float(y), float(z)] for x, y, z in
                    re.findall(r'\tv ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) t', text[a:b])])
    xs = np.unique(np.round(pts[:, 0], 2))
    ys = np.unique(np.round(pts[:, 1], 2))
    g = np.full((len(ys), len(xs)), np.nan)
    g[np.searchsorted(ys, np.round(pts[:, 1], 2)), np.searchsorted(xs, np.round(pts[:, 0], 2))] = pts[:, 2]
    assert not np.isnan(g).any(), 'los Terrain Patches no forman una malla regular'
    return xs, ys, g


def ground_z(xs, ys, g, x, y):
    import numpy as np
    fx = np.interp(x, xs, np.arange(len(xs)))
    fy = np.interp(y, ys, np.arange(len(ys)))
    x0 = np.clip(np.floor(fx).astype(int), 0, len(xs) - 2)
    y0 = np.clip(np.floor(fy).astype(int), 0, len(ys) - 2)
    ax, ay = fx - x0, fy - y0
    return (g[y0, x0] * (1 - ax) * (1 - ay) + g[y0, x0 + 1] * ax * (1 - ay)
            + g[y0 + 1, x0] * (1 - ax) * ay + g[y0 + 1, x0 + 1] * ax * ay)


def write_png(path, rgb):
    import zlib
    h, w, _ = rgb.shape
    raw = b''.join(b'\x00' + rgb[y].tobytes() for y in range(h))

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)

    with open(path, 'wb') as fh:
        fh.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                 + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def parse_xbin_with_uv(path):
    """Parsea un XMODEL_BIN devolviendo vertices XYZ y triangulos con UVs por esquina."""
    d = load_xbin_raw(path)
    verts = []
    tris = []
    i = 0
    n = len(d)
    while i < n - 4:
        t, p = struct.unpack_from('<HH', d, i)
        if t == 0x9383 and p == 0:
            verts.append(struct.unpack_from('<3f', d, i + 4))
            i += 16
            continue
        if t == 0x562f and struct.unpack_from('<H', d, i + 4)[0] == 0x8f03:
            obj, mat = d[i + 2], d[i + 3]
            j = i + 4
            idx = []
            uvs = []
            for _ in range(3):
                t2, v = struct.unpack_from('<HH', d, j)
                assert t2 == 0x8f03, hex(t2)
                u, vv = struct.unpack_from('<2f', d, j + 24)
                idx.append(v)
                uvs.append((u, vv))
                j += 32
            tris.append((idx, uvs, obj, mat))
            i = j
            continue
        i += 4
    return verts[1:], tris


def _pt_seg_dist2(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    if l2 < 1e-12:
        return (px - ax) ** 2 + (py - ay) ** 2
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
    dx = px - (ax + t * vx)
    dy = py - (ay + t * vy)
    return dx * dx + dy * dy


def _pt_tri_dist_2d(px, py, ax, ay, bx, by, cx, cy):
    d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
    d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
    d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
    has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
    has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
    if not (has_neg and has_pos):
        return 0.0
    return math.sqrt(min(
        _pt_seg_dist2(px, py, ax, ay, bx, by),
        _pt_seg_dist2(px, py, bx, by, cx, cy),
        _pt_seg_dist2(px, py, cx, cy, ax, ay),
    ))


class InfieldClearance:
    """Consulta la distancia 2D al cesped y hormigon del infield para elevar suavemente los pianos."""

    def __init__(self):
        import numpy as np
        self.layers = []
        for path, target_lift in (
            (INFIELD_CONC_BIN, Z_LIFT_KERB_CONC),
            (INFIELD_GRASS_BIN, Z_LIFT_KERB_GRASS),
        ):
            if not os.path.exists(path):
                continue
            verts, tris = parse_xbin(path)
            v = np.asarray(verts, dtype=np.float64)[:, :2]
            t = np.asarray([tr[0] for tr in tris], dtype=np.int64)
            p0, p1, p2 = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
            xmin = np.minimum(np.minimum(p0[:, 0], p1[:, 0]), p2[:, 0])
            xmax = np.maximum(np.maximum(p0[:, 0], p1[:, 0]), p2[:, 0])
            ymin = np.minimum(np.minimum(p0[:, 1], p1[:, 1]), p2[:, 1])
            ymax = np.maximum(np.maximum(p0[:, 1], p1[:, 1]), p2[:, 1])
            self.layers.append((p0, p1, p2, xmin, xmax, ymin, ymax, target_lift))

    def lift_at(self, px, py):
        import numpy as np
        lift = Z_LIFT_KERB_TRACK
        for p0, p1, p2, xmin, xmax, ymin, ymax, target_lift in self.layers:
            cand = np.where(
                (px >= xmin - INFIELD_OUTER_MARGIN) & (px <= xmax + INFIELD_OUTER_MARGIN) &
                (py >= ymin - INFIELD_OUTER_MARGIN) & (py <= ymax + INFIELD_OUTER_MARGIN)
            )[0]
            if len(cand) == 0:
                continue
            dmin = INFIELD_OUTER_MARGIN + 1.0
            for ci in cand:
                d = _pt_tri_dist_2d(
                    px, py,
                    float(p0[ci, 0]), float(p0[ci, 1]),
                    float(p1[ci, 0]), float(p1[ci, 1]),
                    float(p2[ci, 0]), float(p2[ci, 1]),
                )
                if d < dmin:
                    dmin = d
                    if dmin == 0.0:
                        break
            if dmin <= INFIELD_INNER_MARGIN:
                lift = max(lift, target_lift)
            elif dmin < INFIELD_OUTER_MARGIN:
                u = (dmin - INFIELD_INNER_MARGIN) / (INFIELD_OUTER_MARGIN - INFIELD_INNER_MARGIN)
                # Smoothstep inverso: 1 en dmin=INNER, 0 en dmin=OUTER
                s = 1.0 - (u * u * (3.0 - 2.0 * u))
                lift = max(lift, Z_LIFT_KERB_TRACK + s * (target_lift - Z_LIFT_KERB_TRACK))
        return lift


def emit_decal_mesh(comment, guid, mat, grid_rows, rgba, sort_layer='Signage - Old'):
    """Emite un brush `mesh` deferred decal garantizando normal hacia arriba (+Z).

    `grid_rows`: lista de R filas, cada fila con C tuplas `(x, y, z, u_tex, v_tex)`.
    En Radiant, la normal del patch sigue `(dR) x (dC)`: si resulta < 0 en Z, se invierten
    las filas automaticamente para garantizar orientacion +Z.
    """
    n_rows = len(grid_rows)
    n_cols = len(grid_rows[0])
    assert n_rows >= 2 and n_cols >= 2

    # Verificar orientacion promedio dR x dC en XY (debe ser > 0 para normal +Z)
    cross_sum = 0.0
    for r in range(n_rows - 1):
        for c in range(n_cols - 1):
            p00 = grid_rows[r][c]
            p10 = grid_rows[r + 1][c]
            p01 = grid_rows[r][c + 1]
            drx, dry = p10[0] - p00[0], p10[1] - p00[1]
            dcx, dcy = p01[0] - p00[0], p01[1] - p00[1]
            cross_sum += drx * dcy - dry * dcx
    rows = list(reversed(grid_rows)) if cross_sum < 0.0 else grid_rows

    cr, cg, cb, ca = rgba
    lines = [
        f'// {comment}',
        '{',
        f' guid "{guid}"',
        ' mesh',
        ' {',
        f' layer "{LAYER}"',
        ' contents nonColliding;',
        ' toolFlags;',
        f'  {mat}',
        '  lightmap_gray',
        f'  {n_rows} {n_cols} 0 8',
    ]
    for row in rows:
        lines.append('  (')
        for x, y, z, ut, vt in row:
            lines.append(
                f'\tv {fm(x)} {fm(y)} {fm(z)} c {cr} {cg} {cb} {ca} '
                f't {fm(ut)} {fm(vt)} {fm(ut / 1024.0)} {fm(vt / 1024.0)}'
            )
        lines.append('  )')
    lines.extend([
        f'  decalLayerSort "{sort_layer}"',
        '  decalEditorSort -1',
        ' }',
        '}',
    ])
    return '\n'.join(lines)


def _eval_uv_to_xy(u, v, uv_tris):
    """Interpola (x, y) en la triangulacion UV desenrollada, con respaldo al triangulo mas cercano."""
    best = None
    best_err = 1e9
    for (u0, v0), (u1, v1), (u2, v2), p0, p1, p2, umin, umax, vmin, vmax in uv_tris:
        if u < umin - 0.02 or u > umax + 0.02 or v < vmin - 0.02 or v > vmax + 0.02:
            continue
        det = (u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0)
        if abs(det) < 1e-10:
            continue
        l1 = ((v2 - v0) * (u - u0) - (u2 - u0) * (v - v0)) / det
        l2 = (-(v1 - v0) * (u - u0) + (u1 - u0) * (v - v0)) / det
        l0 = 1.0 - l1 - l2
        if l0 >= -1e-4 and l1 >= -1e-4 and l2 >= -1e-4:
            return (
                l0 * p0[0] + l1 * p1[0] + l2 * p2[0],
                l0 * p0[1] + l1 * p1[1] + l2 * p2[1],
                True,
            )
        err = max(0.0, -l0) + max(0.0, -l1) + max(0.0, -l2)
        if err < best_err:
            best_err = err
            # Proyectar pesos baricentricos al simplex
            w0, w1, w2 = max(0.0, l0), max(0.0, l1), max(0.0, l2)
            ws = w0 + w1 + w2
            if ws > 1e-9:
                w0, w1, w2 = w0 / ws, w1 / ws, w2 / ws
                best = (w0 * p0[0] + w1 * p1[0] + w2 * p2[0], w0 * p0[1] + w1 * p1[1] + w2 * p2[1])
    if best is not None:
        return best[0], best[1], False
    # Ultimo recurso (no deberia ocurrir): vertice UV mas cercano
    best_d2 = 1e18
    bx, by = 0.0, 0.0
    for (u0, v0), (u1, v1), (u2, v2), p0, p1, p2, *_ in uv_tris:
        for (uu, vv), pp in (((u0, v0), p0), ((u1, v1), p1), ((u2, v2), p2)):
            d2 = (uu - u) ** 2 + (vv - v) ** 2
            if d2 < best_d2:
                best_d2 = d2
                bx, by = pp[0], pp[1]
    return bx, by, False


def _v_bounds_at_u(u, uv_tris):
    """Calcula el intervalo exacto [v_lo, v_hi] de la malla del piano en el corte vertical U = u."""
    vs = []
    for (u0, v0), (u1, v1), (u2, v2), _, _, _, umin, umax, _, _ in uv_tris:
        if u < umin - 1e-6 or u > umax + 1e-6:
            continue
        for (ua, va), (ub, vb) in (((u0, v0), (u1, v1)), ((u1, v1), (u2, v2)), ((u2, v2), (u0, v0))):
            if abs(ub - ua) < 1e-9:
                if abs(u - ua) < 1e-5:
                    vs.append(va)
                    vs.append(vb)
            elif (ua - 1e-6 <= u <= ub + 1e-6) or (ub - 1e-6 <= u <= ua + 1e-6):
                t = max(0.0, min(1.0, (u - ua) / (ub - ua)))
                vs.append(va + t * (vb - va))
    if not vs:
        return None
    return min(vs), max(vs)


def build_kerb_decal_meshes(verts, tris, xs, ys, g, infield):
    """Convierte los 13 pianos (`mat=0`) en meshes deferred decals alternos azul/blanco."""
    import numpy as np

    mat0 = [(idx, uvs) for idx, uvs, _, m in tris if m == 0]
    adj = collections.defaultdict(set)
    for (a, b, c), _ in mat0:
        adj[a].update((b, c))
        adj[b].update((a, c))
        adj[c].update((a, b))

    seen = set()
    comps = []
    for v in adj:
        if v in seen:
            continue
        q = [v]
        seen.add(v)
        comp = set()
        while q:
            u = q.pop()
            comp.add(u)
            for w in adj[u]:
                if w not in seen:
                    seen.add(w)
                    q.append(w)
        ctris = [(idx, uvs) for idx, uvs in mat0 if idx[0] in comp]
        comps.append((comp, ctris))
    comps.sort(key=lambda x: -len(x[1]))

    meshes = []
    preview_pts = []  # (x, y, kind) kind: 'blue' | 'white'
    mesh_idx = 0
    exact_hits = 0
    fallback_hits = 0

    for ci, (comp, ctris) in enumerate(comps):
        # 1) Soldar por XY (0.2 u.) y desenrollar U por BFS
        wmap = {}
        remap = {}
        wpts = []
        for v in comp:
            key = (round(verts[v][0] * 5.0), round(verts[v][1] * 5.0))
            if key not in wmap:
                wmap[key] = len(wpts)
                wpts.append((float(verts[v][0]), float(verts[v][1])))
            remap[v] = wmap[key]
        wtris = [((remap[a], remap[b], remap[c]), uvs) for (a, b, c), uvs in ctris]

        e2t = collections.defaultdict(list)
        for ti, ((a, b, c), _) in enumerate(wtris):
            for e in ((min(a, b), max(a, b)), (min(b, c), max(b, c)), (min(c, a), max(c, a))):
                e2t[e].append(ti)

        # Desenrollar U en cartas UV continuas (cortar si hay un salto no entero en U, p.ej. remate de piano #5)
        visited_t = set()
        charts = []
        for seed in range(len(wtris)):
            if seed in visited_t:
                continue
            shift = {seed: 0}
            visited_t.add(seed)
            q = collections.deque([seed])
            while q:
                t0 = q.popleft()
                idx0, uvs0 = wtris[t0]
                s0 = shift[t0]
                u0_map = {idx0[k]: uvs0[k][0] + s0 for k in range(3)}
                for k in range(3):
                    a, b = idx0[k], idx0[(k + 1) % 3]
                    for t1 in e2t[(min(a, b), max(a, b))]:
                        if t1 in visited_t:
                            continue
                        idx1, uvs1 = wtris[t1]
                        u1_map = {idx1[j]: uvs1[j][0] for j in range(3)}
                        du = 0.5 * ((u0_map[a] - u1_map[a]) + (u0_map[b] - u1_map[b]))
                        if abs(du - round(du)) > 0.15:
                            continue
                        shift[t1] = int(round(du))
                        visited_t.add(t1)
                        q.append(t1)
            charts.append(shift)

        s_arc_cur = 0.0
        for chart_i, shift in enumerate(charts):
            uv_tris = []
            for ti, sh in shift.items():
                idx, uvs = wtris[ti]
                uv0 = (uvs[0][0] + sh, uvs[0][1])
                uv1 = (uvs[1][0] + sh, uvs[1][1])
                uv2 = (uvs[2][0] + sh, uvs[2][1])
                us = (uv0[0], uv1[0], uv2[0])
                vs = (uv0[1], uv1[1], uv2[1])
                uv_tris.append((
                    uv0, uv1, uv2,
                    wpts[idx[0]], wpts[idx[1]], wpts[idx[2]],
                    min(us), max(us), min(vs), max(vs),
                ))

            u_min = min(t[6] for t in uv_tris)
            u_max = max(t[7] for t in uv_tris)

            # Estimar ancho maximo de la carta para fijar un numero constante de filas (costura exacta entre franjas)
            max_width = 0.0
            for u_probe in np.linspace(u_min + 0.02, u_max - 0.02, 12):
                vb = _v_bounds_at_u(float(u_probe), uv_tris)
                if vb is None or vb[1] - vb[0] < 1e-4:
                    continue
                xa, ya, _ = _eval_uv_to_xy(float(u_probe), vb[0], uv_tris)
                xb, yb, _ = _eval_uv_to_xy(float(u_probe), vb[1], uv_tris)
                max_width = max(max_width, math.hypot(xb - xa, yb - ya))
            n_rows = max(4, min(7, int(math.ceil(max_width / 12.0)) + 1))

            # 2) Dividir [u_min, u_max] en intervalos exactos de 0.5 (azul = k par, blanco = k impar)
            k_start = int(math.floor(u_min * 2.0))
            k_end = int(math.ceil(u_max * 2.0))
            stripes = []
            for k in range(k_start, k_end):
                a = max(u_min, k * 0.5)
                b = min(u_max, (k + 1) * 0.5)
                if b - a < 0.03:
                    continue
                is_blue = (k % 2 == 0)
                stripes.append((a, b, is_blue))

            # 3) Muestrear cada franja con s_arc continuo a lo largo del piano
            for si, (ua, ub, is_blue) in enumerate(stripes):
                probe_us = np.linspace(ua, ub, 5)
                mid_pts = []
                for up in probe_us:
                    u_cl = max(u_min + 1e-5, min(u_max - 1e-5, float(up)))
                    vb = _v_bounds_at_u(u_cl, uv_tris)
                    if vb is None:
                        continue
                    xm, ym, _ = _eval_uv_to_xy(u_cl, 0.5 * (vb[0] + vb[1]), uv_tris)
                    mid_pts.append((xm, ym))
                stripe_len = sum(
                    math.hypot(mid_pts[j + 1][0] - mid_pts[j][0], mid_pts[j + 1][1] - mid_pts[j][1])
                    for j in range(len(mid_pts) - 1)
                )
                n_cols = max(3, min(16, int(math.ceil(stripe_len / 14.0)) + 1))

                u_samples = np.linspace(ua, ub, n_cols)
                cols_xy = []
                col_s = []
                prev_mid = None
                for up in u_samples:
                    u_cl = max(u_min + 1e-4, min(u_max - 1e-4, float(up)))
                    vb = _v_bounds_at_u(u_cl, uv_tris)
                    if vb is None:
                        vb = (0.0, 1.0)
                    v_lo, v_hi = vb
                    v_samples = np.linspace(v_lo, v_hi, n_rows)
                    col_pts = []
                    for vp in v_samples:
                        x, y, ok = _eval_uv_to_xy(u_cl, float(vp), uv_tris)
                        if ok:
                            exact_hits += 1
                        else:
                            fallback_hits += 1
                        col_pts.append((x, y))
                    mid = col_pts[n_rows // 2]
                    if prev_mid is not None:
                        s_arc_cur += math.hypot(mid[0] - prev_mid[0], mid[1] - prev_mid[1])
                    prev_mid = mid
                    col_s.append(s_arc_cur)
                    cols_xy.append(col_pts)

                grid_rows = []
                kind = 'blue' if is_blue else 'white'
                for r in range(n_rows):
                    frac_v = r / float(n_rows - 1)
                    v_tex = -150.0 + frac_v * (-880.0 - (-150.0))
                    row = []
                    for c in range(n_cols):
                        x, y = cols_xy[c][r]
                        lift = infield.lift_at(x, y)
                        z = float(ground_z(xs, ys, g, x, y)) + lift
                        u_tex = col_s[c] * 4.5
                        row.append((x, y, z, u_tex, v_tex))
                        preview_pts.append((x, y, kind))
                    grid_rows.append(row)

                mesh_idx += 1
                guid = make_guid('D4010001', mesh_idx)
                rgba = RGBA_KERB_BLUE if is_blue else RGBA_KERB_WHITE
                meshes.append(emit_decal_mesh(
                    f'auto_kerb_{ci:02d}_c{chart_i}_s{si:02d}_{kind}',
                    guid, MAT_PAINT, grid_rows, rgba,
                ))

    print(f'[PIANOS]  {len(comps)} pianos -> {len(meshes)} franjas decal (exact_uv={exact_hits}, fallback={fallback_hits})')
    return meshes, preview_pts


def _sample_polyline(pts, n):
    """Muestrea n puntos uniformemente por longitud de arco sobre una polilinea 2D."""
    import numpy as np
    cum = [0.0]
    for i in range(len(pts) - 1):
        cum.append(cum[-1] + math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
    total = cum[-1]
    if total < 1e-6:
        return [pts[0]] * n
    out = []
    for k in range(n):
        target = total * (k / float(n - 1))
        idx = 0
        while idx < len(cum) - 2 and cum[idx + 1] < target:
            idx += 1
        seg = cum[idx + 1] - cum[idx]
        t = 0.0 if seg < 1e-9 else max(0.0, min(1.0, (target - cum[idx]) / seg))
        x = pts[idx][0] + t * (pts[idx + 1][0] - pts[idx][0])
        y = pts[idx][1] + t * (pts[idx + 1][1] - pts[idx][1])
        out.append((x, y))
    return out


def _polyline_len(pts):
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


# Parametros de la parrilla real de 3 carriles (medida sobre mc_graybox_road_main.XMODEL_BIN)
GRID_STRAIGHT_YAW_DEG = 15.81   # alineacion exacta del borde sur (residuo max 1.78 u.)
GRID_SOUTH_EDGE_T = -141.2      # borde exterior sur del asfalto en frame centrado en meta
GRID_NORTH_EDGE_T = 134.6       # borde exterior norte del asfalto
GRID_LIMIT_INSET = 9.5          # borde interior de las lineas blancas de limite de pista
GRID_S_BACK = -720.0            # final de las 2 lineas longitudinales de carril
GRID_STROKE_W = 5.2             # grosor de lineas de carril y cajones (~13 cm)
GRID_BOX_W = 54.0               # ancho de cada cajon en U (~63 % del carril de 85.6 u.)
GRID_BOX_D = 26.0               # profundidad de las patas laterales hacia atras (-fwd)
GRID_ROW_PITCH = 132.0          # separacion entre filas del mismo carril (~3.35 m)
GRID_LANE_STAGGER = 44.0        # desfase diagonal (1/3 de fila) entre carriles contiguos
GRID_FRONT_START_S = -60.0      # barra delantera de la primera posicion (detras del damero)
GRID_ROWS_PER_LANE = 5          # 5 posiciones x 3 carriles = 15 cajones (P1..P15)


def _emit_straight_strip(comment, guid, origin, fwd, side, s0, s1, t0, t1,
                         xs, ys, g, z_lift, rgba, u_off=0.0, max_seg=16.0):
    """Emite una cinta decal rectangular en el frame (fwd, side) con UV orientada a lo largo."""
    len_s = abs(s1 - s0)
    len_t = abs(t1 - t0)
    along_s = len_s >= len_t
    long_len = len_s if along_s else len_t
    n_long = max(2, min(32, int(math.ceil(long_len / max_seg)) + 1))

    grid_rows = []
    if along_s:
        for r, tv in enumerate((t0, t1)):
            v_tex = -131.072 if r == 0 else -900.098
            row = []
            for c in range(n_long):
                fu = c / float(n_long - 1)
                sv = s0 + fu * (s1 - s0)
                wx = origin[0] + sv * fwd[0] + tv * side[0]
                wy = origin[1] + sv * fwd[1] + tv * side[1]
                wz = float(ground_z(xs, ys, g, wx, wy)) + z_lift
                row.append((wx, wy, wz, u_off + fu * len_s * 6.0, v_tex))
            grid_rows.append(row)
    else:
        for r, sv in enumerate((s0, s1)):
            v_tex = -131.072 if r == 0 else -900.098
            row = []
            for c in range(n_long):
                fu = c / float(n_long - 1)
                tv = t0 + fu * (t1 - t0)
                wx = origin[0] + sv * fwd[0] + tv * side[0]
                wy = origin[1] + sv * fwd[1] + tv * side[1]
                wz = float(ground_z(xs, ys, g, wx, wy)) + z_lift
                row.append((wx, wy, wz, u_off + fu * len_t * 6.0, v_tex))
            grid_rows.append(row)

    return emit_decal_mesh(comment, guid, MAT_PAINT, grid_rows, rgba)


def build_starting_grid_decals(origin, xs, ys, g, start_idx=1):
    """Genera las 2 lineas longitudinales continuas de carril y los 15 cajones `⊓` escalonados."""
    yaw = math.radians(GRID_STRAIGHT_YAW_DEG)
    fwd = (math.cos(yaw), math.sin(yaw))
    side = (-math.sin(yaw), math.cos(yaw))

    u_lo = GRID_SOUTH_EDGE_T + GRID_LIMIT_INSET
    u_hi = GRID_NORTH_EDGE_T - GRID_LIMIT_INSET
    lane_w = (u_hi - u_lo) / 3.0
    hw = GRID_STROKE_W * 0.5

    meshes = []
    preview_pts = []
    mesh_idx = start_idx - 1

    # 1) 2 lineas divisorias longitudinales continuas (llegan al borde trasero del damero)
    dividers = [
        ('div1', u_lo + lane_w, -28.0),
        ('div2', u_lo + 2.0 * lane_w, -34.0),
    ]
    for di, (dname, td, s_front) in enumerate(dividers):
        # Trocear en 2 tramos para mantener <= 26 columnas por mesh con alta resolucion Z
        s_mid = 0.5 * (GRID_S_BACK + s_front)
        for seg_i, (sa, sb) in enumerate(((GRID_S_BACK, s_mid), (s_mid, s_front)), 1):
            mesh_idx += 1
            guid = make_guid('D4020001', mesh_idx)
            u_off = di * 431.0 + (sa - GRID_S_BACK) * 6.0
            meshes.append(_emit_straight_strip(
                f'auto_grid_{dname}_{seg_i}', guid, origin, fwd, side,
                sa, sb, td - hw, td + hw, xs, ys, g, Z_LIFT_GRID_LINE,
                RGBA_GRID_WHITE, u_off=u_off, max_seg=16.0,
            ))
            for k in range(12):
                sv = sa + (sb - sa) * (k / 11.0)
                preview_pts.append((origin[0] + sv * fwd[0] + td * side[0],
                                    origin[1] + sv * fwd[1] + td * side[1], 'grid'))

    # 2) 15 cajones escalonados en `⊓` (5 por carril, ordenados sur -> centro -> norte)
    n_boxes = 0
    for lane_i in range(3):
        tc = u_lo + (lane_i + 0.5) * lane_w
        t_left = tc - GRID_BOX_W * 0.5
        t_right = tc + GRID_BOX_W * 0.5
        for row_i in range(GRID_ROWS_PER_LANE):
            n_boxes += 1
            s_front = GRID_FRONT_START_S - row_i * GRID_ROW_PITCH - lane_i * GRID_LANE_STAGGER
            s_bar_back = s_front - GRID_STROKE_W
            s_wing_back = s_front - GRID_BOX_D

            # Barra delantera transversal
            mesh_idx += 1
            meshes.append(_emit_straight_strip(
                f'auto_grid_box_{n_boxes:02d}_front', make_guid('D4020001', mesh_idx),
                origin, fwd, side, s_bar_back, s_front, t_left, t_right,
                xs, ys, g, Z_LIFT_GRID_LINE, RGBA_GRID_WHITE,
                u_off=n_boxes * 197.0, max_seg=14.0,
            ))
            # Ala lateral sur (sin solapar la barra delantera -> cero z-fighting)
            mesh_idx += 1
            meshes.append(_emit_straight_strip(
                f'auto_grid_box_{n_boxes:02d}_wing_s', make_guid('D4020001', mesh_idx),
                origin, fwd, side, s_wing_back, s_bar_back, t_left, t_left + GRID_STROKE_W,
                xs, ys, g, Z_LIFT_GRID_LINE, RGBA_GRID_WHITE,
                u_off=n_boxes * 251.0 + 37.0, max_seg=12.0,
            ))
            # Ala lateral norte
            mesh_idx += 1
            meshes.append(_emit_straight_strip(
                f'auto_grid_box_{n_boxes:02d}_wing_n', make_guid('D4020001', mesh_idx),
                origin, fwd, side, s_wing_back, s_bar_back, t_right - GRID_STROKE_W, t_right,
                xs, ys, g, Z_LIFT_GRID_LINE, RGBA_GRID_WHITE,
                u_off=n_boxes * 283.0 + 83.0, max_seg=12.0,
            ))
            for sv, tv in (
                (s_front, t_left), (s_front, tc), (s_front, t_right),
                (s_wing_back, t_left), (s_wing_back, t_right),
            ):
                preview_pts.append((origin[0] + sv * fwd[0] + tv * side[0],
                                    origin[1] + sv * fwd[1] + tv * side[1], 'grid'))

    return meshes, preview_pts, n_boxes


def build_grid_and_finish_meshes(verts, tris, xs, ys, g):
    """Convierte los 16 cuadros blancos de meta (`mat=2`) y genera la parrilla real de 3 carriles."""
    mat2 = [idx for idx, _, _, m in tris if m == 2]
    e2t = collections.defaultdict(list)
    for ti, (a, b, c) in enumerate(mat2):
        for e in ((min(a, b), max(a, b)), (min(b, c), max(b, c)), (min(c, a), max(c, a))):
            e2t[e].append(ti)

    seen = set()
    islands = []
    for ti in range(len(mat2)):
        if ti in seen:
            continue
        q = [ti]
        seen.add(ti)
        isl = []
        while q:
            u = q.pop()
            isl.append(u)
            a, b, c = mat2[u]
            for e in ((min(a, b), max(a, b)), (min(b, c), max(b, c)), (min(c, a), max(c, a))):
                for w in e2t[e]:
                    if w not in seen:
                        seen.add(w)
                        q.append(w)
        islands.append(isl)

    meshes = []
    preview_pts = []
    sq_centers = []
    mesh_idx = 0
    n_squares = 0

    for ii, isl in enumerate(islands):
        # Extraer contorno cerrado y sus 4 esquinas (> 45 deg)
        ec = collections.Counter()
        for ti in isl:
            a, b, c = mat2[ti]
            for e in ((min(a, b), max(a, b)), (min(b, c), max(b, c)), (min(c, a), max(c, a))):
                ec[e] += 1
        badj = collections.defaultdict(list)
        for a, b in [e for e, cnt in ec.items() if cnt == 1]:
            badj[a].append(b)
            badj[b].append(a)
        start = next(iter(badj))
        lp = [start]
        prev = None
        cur = start
        while True:
            nxts = [x for x in badj[cur] if x != prev]
            if not nxts:
                break
            nxt = nxts[0]
            if nxt == start:
                break
            lp.append(nxt)
            prev, cur = cur, nxt

        pts = [(float(verts[k][0]), float(verts[k][1])) for k in lp]
        n = len(pts)
        corners = []
        for k in range(n):
            p_prev = pts[(k - 1) % n]
            p_cur = pts[k]
            p_next = pts[(k + 1) % n]
            d1x, d1y = p_cur[0] - p_prev[0], p_cur[1] - p_prev[1]
            d2x, d2y = p_next[0] - p_cur[0], p_next[1] - p_cur[1]
            l1, l2 = math.hypot(d1x, d1y), math.hypot(d2x, d2y)
            if l1 < 1e-4 or l2 < 1e-4:
                continue
            ang = math.degrees(math.acos(max(-1.0, min(1.0, (d1x * d2x + d1y * d2y) / (l1 * l2)))))
            if ang > 45.0:
                corners.append(k)
        assert len(corners) == 4, f'Isla mat=2 #{ii} tiene {len(corners)} esquinas (esperadas 4)'

        sides = []
        for ic in range(4):
            k0 = corners[ic]
            k1 = corners[(ic + 1) % 4]
            s_pts = [pts[k0]]
            kk = k0
            while kk != k1:
                kk = (kk + 1) % n
                s_pts.append(pts[kk])
            sides.append(s_pts)

        len02 = 0.5 * (_polyline_len(sides[0]) + _polyline_len(sides[2]))
        len13 = 0.5 * (_polyline_len(sides[1]) + _polyline_len(sides[3]))
        if len02 >= len13:
            rail_a = sides[0]
            rail_b = list(reversed(sides[2]))
            cap_0 = list(reversed(sides[3]))
            cap_1 = sides[1]
            long_len = len02
        else:
            rail_a = sides[1]
            rail_b = list(reversed(sides[3]))
            cap_0 = list(reversed(sides[0]))
            cap_1 = sides[2]
            long_len = len13

        # Ignorar las antiguas barras transversales y lineas dobles (sustituidas por la parrilla real)
        if long_len >= 40.0:
            continue

        n_squares += 1
        sq_centers.extend(pts)
        n_rows, n_cols = 3, 3
        v_lo_t, v_hi_t = -175.0, -855.0
        u_off = ii * 173.0

        ra = _sample_polyline(rail_a, n_cols)
        rb = _sample_polyline(rail_b, n_cols)
        c0 = _sample_polyline(cap_0, n_rows)
        c1 = _sample_polyline(cap_1, n_rows)

        s_arc = [0.0]
        for c in range(1, n_cols):
            mx0 = 0.5 * (ra[c - 1][0] + rb[c - 1][0])
            my0 = 0.5 * (ra[c - 1][1] + rb[c - 1][1])
            mx1 = 0.5 * (ra[c][0] + rb[c][0])
            my1 = 0.5 * (ra[c][1] + rb[c][1])
            s_arc.append(s_arc[-1] + math.hypot(mx1 - mx0, my1 - my0))

        grid_rows = []
        for r in range(n_rows):
            fv = r / float(n_rows - 1)
            v_tex = v_lo_t + fv * (v_hi_t - v_lo_t)
            row = []
            for c in range(n_cols):
                fu = c / float(n_cols - 1)
                x = ((1 - fv) * ra[c][0] + fv * rb[c][0]
                     + (1 - fu) * c0[r][0] + fu * c1[r][0]
                     - (1 - fu) * (1 - fv) * ra[0][0] - fu * (1 - fv) * ra[-1][0]
                     - (1 - fu) * fv * rb[0][0] - fu * fv * rb[-1][0])
                y = ((1 - fv) * ra[c][1] + fv * rb[c][1]
                     + (1 - fu) * c0[r][1] + fu * c1[r][1]
                     - (1 - fu) * (1 - fv) * ra[0][1] - fu * (1 - fv) * ra[-1][1]
                     - (1 - fu) * fv * rb[0][1] - fu * fv * rb[-1][1])
                z = float(ground_z(xs, ys, g, x, y)) + Z_LIFT_GRID_LINE
                u_tex = u_off + s_arc[c] * 6.0
                row.append((x, y, z, u_tex, v_tex))
                preview_pts.append((x, y, 'grid'))
            grid_rows.append(row)

        mesh_idx += 1
        guid = make_guid('D4020001', mesh_idx)
        meshes.append(emit_decal_mesh(f'auto_finish_sq_{n_squares:02d}', guid, MAT_PAINT, grid_rows, RGBA_FINISH_WHITE))

    finish_origin = (
        sum(p[0] for p in sq_centers) / len(sq_centers),
        sum(p[1] for p in sq_centers) / len(sq_centers),
    )
    grid_meshes, grid_pts, n_boxes = build_starting_grid_decals(finish_origin, xs, ys, g, start_idx=mesh_idx + 1)
    meshes.extend(grid_meshes)
    preview_pts.extend(grid_pts)

    print(f'[META]    {n_squares} cuadros blancos de meta + 2 lineas de carril + {n_boxes} cajones en `⊓` -> {len(meshes)} meshes decal')
    return meshes, preview_pts


def write_preview(pts_all, xs, ys, scale=0.25):
    """Planta: gris = suelo, azul = franja azul piano, blanco = franja blanca piano, amarillo = meta/parrilla."""
    import numpy as np
    w = int((xs[-1] - xs[0]) * scale) + 1
    h = int((ys[-1] - ys[0]) * scale) + 1
    img = np.full((h, w, 3), 55, 'uint8')
    colors = {
        'blue': (45, 130, 235),
        'white': (235, 235, 235),
        'grid': (255, 220, 70),
    }
    for x, y, kind in pts_all:
        px = max(0, min(w - 1, int((x - xs[0]) * scale)))
        py = max(0, min(h - 1, int(h - 1 - (y - ys[0]) * scale)))
        col = colors[kind]
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                img[max(0, min(h - 1, py + dy)), max(0, min(w - 1, px + dx))] = col
    write_png(PREVIEW, img)
    print('vista previa', PREVIEW)


def insert_world_block(text, world_block):
    """Reemplaza o inserta el bloque de decals de pianos/meta dentro de worldspawn (entity 0)."""
    text = re.sub(re.escape(B_WORLD) + r'.*?' + re.escape(E_WORLD) + r'\n?', '', text, flags=re.S)
    m = re.search(r'\n\}\n// entity 1\b', text)
    assert m is not None, 'No se encontro el cierre de worldspawn antes de // entity 1'
    pos = m.start()
    return text[:pos] + '\n' + world_block + text[pos:]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv
    src = args[0] if args else MAP_REPO
    dst = args[1] if len(args) > 1 else src

    raw = open(src, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    xs, ys, g = terrain_grid(text)
    verts, tris = parse_xbin_with_uv(KERBS_BIN)
    infield = InfieldClearance()

    kerb_meshes, kerb_pts = build_kerb_decal_meshes(verts, tris, xs, ys, g, infield)
    grid_meshes, grid_pts = build_grid_and_finish_meshes(verts, tris, xs, ys, g)

    # 1) Retirar el bloque antiguo de entidad y cualquier misc_model mc_graybox_kerbs
    text = re.sub(re.escape(B_MARK_OLD) + r'.*?' + re.escape(E_MARK_OLD) + r'\n?', '', text, flags=re.S)
    ent_re = re.compile(r'// entity \d+\n\{\n(?:(?!\n\}\n).)*?"model" "mc_graybox_kerbs"\n.*?\n\}\n', re.S)
    text, n_removed = ent_re.subn('', text)
    if n_removed:
        print(f'[RETIRO]  Eliminado(s) {n_removed} misc_model rigido mc_graybox_kerbs')

    # 2) Insertar bloque de decals dentro de worldspawn
    world_block = '\n'.join([B_WORLD, *kerb_meshes, *grid_meshes, E_WORLD])
    text = insert_world_block(text, world_block)

    if f'"{LAYER}" flags' not in text:
        anchor = '"000_Global/01_Suelo_Jugable" flags \n'
        assert anchor in text, 'no encuentro la capa 01_Suelo_Jugable en la cabecera'
        text = text.replace(anchor, anchor + f'"{LAYER}" flags \n', 1)

    write_preview(kerb_pts + grid_pts, xs, ys)
    print(f'[TOTAL]   {len(kerb_meshes) + len(grid_meshes)} brushes mesh decal en {LAYER}')

    if dry:
        print('--dry-run: no se escribe nada')
        return
    if '--no-backup' not in sys.argv:
        bdir = os.path.join(os.path.expanduser('~'), 'Documents', 'zm_montecalo_backups')
        os.makedirs(bdir, exist_ok=True)
        bk = os.path.join(bdir, 'zm_montecalo_pre_kerbs_%s.map' % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(src, bk)
        print('backup', bk)
    open(dst, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print('escrito', dst)


if __name__ == '__main__':
    main()
