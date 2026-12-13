"""
gen_fence_wood.py  (Entorno - valla de tablones de madera en todo el perimetro)
==============================================================================
Sustituye la valla de malla metalica del perimetro por una valla de tablones de
madera envejecida, con el estilo que aprobo Alvaro el 13-dic-2026 en Blender
(prueba sobre 1WALL2):

  - tablones HORIZONTALES de alto desigual hasta ~1,40 m, por el lado de fuera,
  - postes de madera algo torcidos que sobresalen (1,75-1,98 m),
  - un liston vertical en el centro de cada tramo y una "Z" (2 listones + diagonal)
    en tramos alternos, por el lado de la pista,
  - 2 hilos de espino entre las puntas de los postes, algo combados.

Los postes se colocan en el sitio de los postes metalicos de las vallas originales
(`mc_barr_fence_a/b/c`, se leen de Documentos\\zm_montecalo_backups\\model_originals),
asi que la valla nueva sigue exactamente el mismo trazado. Deja libres los huecos de
`cuts` con `breach` de tools/fase2/fase2_config.json (las 3 ventanas sur y las puertas
que atraviesan la valla).

No necesita Blender ni el addon pv_blender_cod: escribe los XMODEL_BIN con
tools/entorno/xbin_write.py (comprobado byte a byte contra modelos del addon).

Que hace (idempotente):
  1. Texturas TIF 512x512 (madera, madera oscura, alambre) en <BO3>\\texture_assets\\zm_montecalo\\
  2. 3 XModels `mc_env_fence_wood_a/b/c` (origen 0,0,0, como las barreras) en
     <BO3>\\model_export\\zm_montecalo\\05_entorno\\ y copia en el repo.
  3. Imagenes, materiales y xmodels en source_data\\zm_montecalo_assets.gdt (fusiona por nombre).
  4. 3 misc_model en el .map (bloque BEGIN/END_AUTO_MONTECALO_FENCE_WOOD, capa 03_Barreras)
     y copia el .map al repo. Con --no-map no toca el .map.

Despues (ver docs/ESTADO_MAPA_RADIANT.md): cut_barriers.py (quita malla y postes metalicos
con `strip_materials`), gen_window_fill.py (ya sin paneles), gen_fase1_clips.py (clips de la
valla nueva), gdtdb /update, compilar mapa con NavMesh, luz y Linker.

Uso:
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\entorno\\gen_fence_wood.py [--dry-run] [--no-map] [--obj carpeta]
"""
import os, sys, re, json, math, random, shutil, struct, argparse, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
sys.path.insert(0, HERE)
from xbin_mesh import parse                     # noqa: E402
from xbin_dump import load                      # noqa: E402
from xbin_write import write_xmodel_bin, material_names  # noqa: E402

M = 39.37                     # 1 m en unidades de BO3
FOLDER = '05_entorno'
ORIG_DIR = os.path.join(os.path.expanduser('~'), 'Documents', 'zm_montecalo_backups', 'model_originals')
MAP_BO3 = os.path.join(BO3, 'map_source', 'zm', 'zm_montecalo.map')
MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
GDT = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
TEX_DIR = os.path.join(BO3, 'texture_assets', 'zm_montecalo')
B_MARK = '// === BEGIN_AUTO_MONTECALO_FENCE_WOOD ==='
E_MARK = '// === END_AUTO_MONTECALO_FENCE_WOOD ==='

# --------------------------------------------------------------------------- vectores


def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    L = math.sqrt(dot(a, a))
    return (a[0] / L, a[1] / L, a[2] / L) if L > 1e-9 else (0.0, 0.0, 1.0)


class Mesh:
    def __init__(self, uv_tile):
        self.verts = []
        self.tris = []
        self.uv_tile = float(uv_tile)

    def box(self, corners, long_axis, mi, uv_off):
        """corners: 8 puntos (4 abajo + 4 arriba en el mismo orden). Caras planas, normales hacia fuera."""
        c = [sum(p[k] for p in corners) / 8.0 for k in range(3)]
        b, t = corners[:4], corners[4:]
        quads = [b[::-1], t] + [[b[k], b[(k + 1) % 4], t[(k + 1) % 4], t[k]] for k in range(4)]
        la = norm(long_axis)
        for q in quads:
            n = norm(cross(sub(q[1], q[0]), sub(q[2], q[0])))
            if dot(n, sub(q[0], c)) < 0:
                q = q[::-1]
                n = mul(n, -1)
            if abs(dot(n, sub(q[0], q[2]))) < 1e-9 and dot(sub(q[0], q[2]), sub(q[0], q[2])) < 1e-9:
                continue
            a1 = sub(la, mul(n, dot(la, n)))
            if dot(a1, a1) < 1e-6:
                a1 = norm(sub(q[1], q[0]))
            a1 = norm(a1)
            a2 = cross(n, a1)
            base = len(self.verts)
            uvs = []
            for p in q:
                self.verts.append(p)
                uvs.append((dot(p, a1) / self.uv_tile + uv_off[0], dot(p, a2) / self.uv_tile + uv_off[1]))
            for (i0, i1, i2) in ((0, 1, 2), (0, 2, 3)):
                # orden de la cara como lo escribe el addon (horario visto desde fuera)
                self.tris.append((mi, [(base + i0, n, uvs[i0]), (base + i2, n, uvs[i2]), (base + i1, n, uvs[i1])]))


def slab(mesh, a, b, za, zb, h0, h1, off, th, mi, rnd):
    """Tablon entre los puntos de planta a y b; base sobre z del suelo (za en a, zb en b)."""
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(ux, uy)
    ux, uy = ux / L, uy / L
    nx, ny = -uy, ux
    pts = []
    for hh in (h0, h1):
        for (p, z), s in (((a, za), -1), ((b, zb), -1), ((b, zb), 1), ((a, za), 1)):
            o = off + s * th / 2.0
            pts.append((p[0] + nx * o, p[1] + ny * o, z + hh))
    corners = [pts[0], pts[1], pts[2], pts[3], pts[4], pts[5], pts[6], pts[7]]
    long_axis = (ux, uy, 0.0) if L >= (h1 - h0) else (0.0, 0.0, 1.0)
    mesh.box(corners, long_axis, mi, (rnd.random(), rnd.random()))


def stick(mesh, p0, p1, w, th, mi, rnd):
    """Liston de seccion w x th entre dos puntos 3D (w en horizontal, th en el otro eje)."""
    d = norm(sub(p1, p0))
    up = (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)
    s1 = norm(cross(d, up))
    s2 = norm(cross(d, s1))
    sq = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    corners = [add(add(p, mul(s1, a * w / 2.0)), mul(s2, bb * th / 2.0)) for p in (p0, p1) for a, bb in sq]
    mesh.box(corners, d, mi, (rnd.random(), rnd.random()))

# --------------------------------------------------------------------------- postes y huecos


def load_posts(source):
    path = os.path.join(ORIG_DIR, source + '.XMODEL_BIN')
    if not os.path.exists(path):
        raise SystemExit('Falta el original %s (lo guarda cut_barriers.py la primera vez)' % path)
    mats = material_names(load(path))
    pi = mats.index('mc_mat_fence_poles')
    v, t = parse(path)
    cells = {}
    for idx, o, m in t:
        if m != pi:
            continue
        for i in idx:
            x, y, z = v[i]
            cells.setdefault((round(x / M), round(y / M)), []).append((x, y, z))
    raw = [(sum(p[0] for p in ps) / len(ps), sum(p[1] for p in ps) / len(ps), min(p[2] for p in ps), len(ps)) for ps in cells.values()]
    raw.sort(key=lambda r: -r[3])
    posts = []
    for r in raw:
        if all(math.hypot(r[0] - q[0], r[1] - q[1]) > M for q in posts):
            posts.append(r)
    mx = sum(p[0] for p in posts) / len(posts)
    my = sum(p[1] for p in posts) / len(posts)
    cur = max(posts, key=lambda r: math.hypot(r[0] - mx, r[1] - my))
    order = [cur]
    rest = [p for p in posts if p is not cur]
    while rest:
        nxt = min(rest, key=lambda r: math.hypot(r[0] - cur[0], r[1] - cur[1]))
        order.append(nxt)
        rest.remove(nxt)
        cur = nxt
    return [((p[0], p[1]), p[2]) for p in order]


def openings(cfg):
    f2 = json.load(open(os.path.join(REPO, 'tools', 'fase2', 'fase2_config.json'), encoding='utf-8-sig'))
    out = []
    if not cfg['openings']['use_fase2_breach_cuts']:
        return out
    for c in f2['cuts']:
        if not c.get('breach'):
            continue
        (ax, ay), (bx, by) = c['a'], c['b']
        L = math.hypot(bx - ax, by - ay)
        out.append(dict(label=c['label'], a=(ax, ay), u=((bx - ax) / L, (by - ay) / L), L=L, d=float(c['breach']),
                        window=c['label'].startswith(cfg['openings']['windows_prefix'])))
    return out


def blocked(x, y, ops, extra):
    for o in ops:
        dx, dy = x - o['a'][0], y - o['a'][1]
        s = dx * o['u'][0] + dy * o['u'][1]
        n = -dx * o['u'][1] + dy * o['u'][0]
        if -extra <= s <= o['L'] + extra and abs(n) <= o['d'] + 8.0:
            return o
    return None


def free_spans(a, b, ops, extra, step=2.0):
    """Tramos [t0,t1] del segmento a-b que no caen en un hueco, y si cada extremo toca una puerta/ventana."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    n = max(2, int(L / step))
    flags = []
    for k in range(n + 1):
        t = k / float(n)
        flags.append(blocked(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, ops, extra))
    spans = []
    k = 0
    while k <= n:
        if flags[k] is None:
            k0 = k
            while k + 1 <= n and flags[k + 1] is None:
                k += 1
            spans.append((k0 / float(n), k / float(n), flags[k0 - 1] if k0 > 0 else None, flags[k + 1] if k < n else None))
        k += 1
    hits = set(f['label'] for f in flags if f is not None)
    return spans, hits

# --------------------------------------------------------------------------- valla


def build_fence(posts, cfg, ops, rnd):
    B, P, BT, Z, W = cfg['boards'], cfg['posts'], cfg['battens'], cfg['z_brace'], cfg['wire']
    mesh = Mesh(cfg['uv_tile_units'])
    cen = cfg['track_center']
    extra = cfg['openings']['extra_m'] * M
    tops = []
    hits = set()
    for (p, z) in posts:
        top = z + rnd.uniform(P['top_min_m'], P['top_max_m']) * M
        tops.append(top)
        lean = (rnd.uniform(-1, 1) * P['lean_m'] * M, rnd.uniform(-1, 1) * P['lean_m'] * M, 0.0)
        if blocked(p[0], p[1], ops, extra) is not None:
            continue
        stick(mesh, (p[0], p[1], z - P['bury_m'] * M), add((p[0], p[1], top), lean), P['size_m'] * M, P['size_m'] * M, 1, rnd)
    nbays = 0
    for i in range(len(posts) - 1):
        (a, za), (b, zb) = posts[i], posts[i + 1]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L > cfg['max_bay_m'] * M:
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        n0 = (-uy, ux)
        mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        sgn = 1.0 if n0[0] * (cen[0] - mid[0]) + n0[1] * (cen[1] - mid[1]) > 0 else -1.0
        spans, h = free_spans(a, b, ops, extra)
        hits |= h
        whole = (len(spans) == 1 and spans[0][0] == 0.0 and spans[0][1] == 1.0)

        def P2(t):
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

        def Zt(t):
            return za + (zb - za) * t

        def T(t):
            return tops[i] + (tops[i + 1] - tops[i]) * t
        nbays += 1
        for (t0, t1, op0, op1) in spans:
            if (t1 - t0) * L < 6.0:
                continue
            # tablones horizontales (lado de fuera)
            zz = B['bottom_m'] * M
            while zz < B['top_m'] * M:
                hgt = rnd.uniform(B['h_min_m'], B['h_max_m']) * M
                e0 = rnd.uniform(-0.12, 0.05) * M if (t0 == 0.0) else 0.0
                e1 = rnd.uniform(-0.12, 0.05) * M if (t1 == 1.0) else 0.0
                tilt = rnd.uniform(-0.03, 0.03) * M
                pa, pb = P2(t0), P2(t1)
                pa = (pa[0] - ux * e0, pa[1] - uy * e0)
                pb = (pb[0] + ux * e1, pb[1] + uy * e1)
                mi = 1 if rnd.random() < B['dark_ratio'] else 0
                slab(mesh, pa, pb, Zt(t0) + tilt, Zt(t1) - tilt, zz, zz + hgt,
                     (-B['offset_m'] * M + rnd.uniform(-0.01, 0.01) * M) * sgn, B['thick_m'] * M, mi, rnd)
                zz += hgt + rnd.uniform(B['gap_min_m'], B['gap_max_m']) * M
            # poste de remate junto a una puerta (las ventanas ya tienen su marco)
            for (tt, op) in ((t0, op0), (t1, op1)):
                if op is not None and not op['window']:
                    q = P2(tt)
                    stick(mesh, (q[0], q[1], Zt(tt) - P['bury_m'] * M), (q[0], q[1], T(tt)), P['size_m'] * M, P['size_m'] * M, 1, rnd)
            # hilos de espino (solo por encima de tablones)
            for dz in W['strands_below_top_m']:
                N = W['segments']
                for s in range(N):
                    ta = t0 + (t1 - t0) * s / N
                    tb = t0 + (t1 - t0) * (s + 1) / N
                    qa, qb = P2(ta), P2(tb)
                    sa = W['sag_m'] * M * math.sin(math.pi * ta)
                    sb = W['sag_m'] * M * math.sin(math.pi * tb)
                    stick(mesh, (qa[0], qa[1], T(ta) - dz * M - sa), (qb[0], qb[1], T(tb) - dz * M - sb),
                          W['size_m'] * M, W['size_m'] * M, 2, rnd)
        if not whole:
            continue
        # liston central y Z (lado de la pista, por delante de los tablones)
        bo = -(B['offset_m'] - B['thick_m'] / 2.0 - BT['thick_m'] / 2.0) * M * sgn
        hw = BT['width_m'] * M / 2.0
        c = P2(0.5)
        slab(mesh, (c[0] - ux * hw, c[1] - uy * hw), (c[0] + ux * hw, c[1] + uy * hw), Zt(0.5), Zt(0.5),
             0.05 * M, (BT['top_m'] + rnd.uniform(-0.05, 0.05)) * M, bo, BT['thick_m'] * M, 0, rnd)
        if i % Z['every'] == 0:
            for t in (0.06, 0.94):
                c = P2(t)
                slab(mesh, (c[0] - ux * hw, c[1] - uy * hw), (c[0] + ux * hw, c[1] + uy * hw), Zt(t), Zt(t),
                     0.05 * M, (BT['top_m'] + 0.03) * M, bo, BT['thick_m'] * M, 0, rnd)
            do = bo + (BT['thick_m'] + Z['thick_m']) / 2.0 * M * sgn
            pa, pb = P2(0.10), P2(0.90)
            pa = (pa[0] - uy * do, pa[1] + ux * do)
            pb = (pb[0] - uy * do, pb[1] + ux * do)
            if rnd.random() < 0.5:
                z0, z1 = Zt(0.10) + Z['low_m'] * M, Zt(0.90) + Z['high_m'] * M
            else:
                z0, z1 = Zt(0.10) + Z['high_m'] * M, Zt(0.90) + Z['low_m'] * M
            stick(mesh, (pa[0], pa[1], z0), (pb[0], pb[1], z1), Z['thick_m'] * M, Z['width_m'] * M, 1, rnd)
    return mesh, nbays, hits

# --------------------------------------------------------------------------- texturas


def write_tif(path, rgb):
    """TIFF RGB 8 bits sin comprimir (el Linker no acepta .tga; el resto de texturas del mapa son .tif)."""
    import numpy as np
    h, w, _ = rgb.shape
    data = np.ascontiguousarray(rgb).astype('uint8').tobytes()
    entries = [(256, 4, 1, w), (257, 4, 1, h), (258, 3, 3, None), (259, 3, 1, 1), (262, 3, 1, 2),
               (273, 4, 1, None), (277, 3, 1, 3), (278, 4, 1, h), (279, 4, 1, len(data)),
               (282, 5, 1, None), (283, 5, 1, None), (284, 3, 1, 1), (296, 3, 1, 2)]
    ifd_off = 8
    ifd_len = 2 + 12 * len(entries) + 4
    bps_off = ifd_off + ifd_len
    res_off = bps_off + 8
    data_off = res_off + 16
    out = bytearray(b'II*\x00' + struct.pack('<I', ifd_off))
    out += struct.pack('<H', len(entries))
    for tag, typ, cnt, val in entries:
        if tag == 258:
            val = bps_off
        elif tag == 273:
            val = data_off
        elif tag == 282:
            val = res_off
        elif tag == 283:
            val = res_off + 8
        if typ == 3 and cnt == 1:
            out += struct.pack('<HHIHH', tag, typ, cnt, val, 0)
        else:
            out += struct.pack('<HHII', tag, typ, cnt, val)
    out += struct.pack('<I', 0)
    out += struct.pack('<4H', 8, 8, 8, 0)
    out += struct.pack('<4I', 72, 1, 72, 1)
    out += data
    with open(path, 'wb') as fh:
        fh.write(bytes(out))


def make_textures(dry):
    import numpy as np
    rs = np.random.RandomState(7)
    S = 512
    y, x = np.mgrid[0:S, 0:S].astype('float32') / S

    def smooth_noise(shape_y, shape_x, cells_y, cells_x):
        g = rs.rand(cells_y + 1, cells_x + 1).astype('float32')
        gy = np.linspace(0, cells_y, shape_y, endpoint=False)
        gx = np.linspace(0, cells_x, shape_x, endpoint=False)
        iy, ix = gy.astype(int), gx.astype(int)
        fy, fx = (gy - iy)[:, None], (gx - ix)[None, :]
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        a = g[iy][:, ix]; b = g[iy][:, ix + 1]; c = g[iy + 1][:, ix]; d = g[iy + 1][:, ix + 1]
        return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy

    def tile(n):  # hace el ruido repetible (mismo valor en los bordes)
        n[:, -1] = n[:, 0]
        return n

    # veta: bandas a lo largo de U (horizontal), deformadas
    warp = smooth_noise(S, S, 6, 3) * 0.08
    grain = np.sin((y + warp) * math.pi * 2 * 22) * 0.5 + 0.5
    fine = np.sin((y + warp * 2.5) * math.pi * 2 * 90 + smooth_noise(S, S, 40, 4) * 6) * 0.5 + 0.5
    blotch = smooth_noise(S, S, 8, 8)
    dirt = smooth_noise(S, S, 24, 24)
    lum = 0.55 + 0.18 * grain + 0.10 * fine + 0.20 * (blotch - 0.5) - 0.12 * np.clip(dirt - 0.6, 0, 1) * 3
    # grietas finas longitudinales
    cracks = (np.abs(np.sin((y + warp) * math.pi * 2 * 7 + 1.3)) < 0.02).astype('float32') * (smooth_noise(S, S, 3, 10) > 0.55)
    lum = np.clip(lum - 0.35 * cracks, 0, 1)
    grey = smooth_noise(S, S, 5, 5)   # zonas mas grises (madera vieja al sol)

    def colorize(base, greyish, k):
        base = np.array(base, 'float32')[None, None, :]
        gcol = np.array(greyish, 'float32')[None, None, :]
        mix = np.clip((grey - 0.45) * 2.0, 0, 1)[..., None] * k
        col = base * (1 - mix) + gcol * mix
        return np.clip(col * lum[..., None] * 1.15, 0, 255)

    out = {
        'mc_img_fence_wood_c': colorize((150, 112, 78), (128, 120, 108), 0.75),
        'mc_img_fence_wood_dark_c': colorize((98, 70, 48), (92, 84, 74), 0.5),
    }
    wn = smooth_noise(S, S, 16, 16)
    rust = np.clip((smooth_noise(S, S, 10, 10) - 0.5) * 3, 0, 1)[..., None]
    out['mc_img_fence_wire_c'] = np.clip((np.array((120, 118, 114), 'float32') * (1 - rust) + np.array((110, 62, 34), 'float32') * rust)
                                         * (0.75 + 0.35 * wn[..., None]), 0, 255)
    if not dry:
        os.makedirs(TEX_DIR, exist_ok=True)
        for name, img in out.items():
            write_tif(os.path.join(TEX_DIR, name + '.tif'), img)
    return list(out)

# --------------------------------------------------------------------------- GDT


IMG_BLOCK = '''\t"{name}" ( "image.gdf" )
\t{{
\t\t"arabicUnsafe" "0"
\t\t"baseImage" "texture_assets\\\\zm_montecalo\\\\{name}.tif"
\t\t"clampU" "0"
\t\t"clampV" "0"
\t\t"colorSRGB" "0"
\t\t"compressionMethod" "compressed no alpha"
\t\t"coreSemantic" "sRGB3chAlpha"
\t\t"doNotResize" "0"
\t\t"forceStreaming" "0"
\t\t"fromAlpha" "0"
\t\t"germanUnsafe" "0"
\t\t"glossVarianceScale" "1"
\t\t"himipStreaming" "0"
\t\t"imageType" "Texture"
\t\t"japaneseUnsafe" "0"
\t\t"legallyApproved" "0"
\t\t"matureContent" "0"
\t\t"mipBase" "1/1"
\t\t"mipMask" ""
\t\t"mipMode" "Average"
\t\t"mipNorm" "0"
\t\t"noMipMaps" "0"
\t\t"noPicMip" "0"
\t\t"premulAlpha" "0"
\t\t"semantic" "diffuseMap"
\t\t"streamable" "1"
\t\t"textureAtlasColumnCount" "1"
\t\t"textureAtlasRowCount" "1"
\t\t"type" "image"
\t}}'''

MAT_BLOCK = '''\t"{name}" ( "material.gdf" )
\t{{
\t\t"colorMap" "{img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit"
\t\t"surfaceType" "{surf}"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''

XM_BLOCK = '''\t"{name}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "None"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\{folder}\\\\{name}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats}"
\t\t"noCastShadow" "0"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''


def update_gdt(models, mats):
    raw = open(GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'          # respeta los finales de linea del GDT
    text = raw.replace('\r\n', '\n')
    blocks = [(m.group(2), m.group(1)) for m in re.finditer(r'(\t"([^"]+)"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\})', text, re.S)]
    new = {}
    surf = {'mc_mat_fence_wood': 'wood', 'mc_mat_fence_wood_dark': 'wood', 'mc_mat_fence_wire': 'metal'}
    for mt in mats:
        img = mt.replace('mc_mat_', 'mc_img_') + '_c'
        new[img] = IMG_BLOCK.format(name=img)
        new[mt] = MAT_BLOCK.format(name=mt, img=img, surf=surf[mt])
    for m in models:
        new[m] = XM_BLOCK.format(name=m, folder=FOLDER, mats='\\r\\n'.join(mats) + '\\r\\n')
    seen = set()
    out = []
    for name, blk in blocks:
        out.append(new.get(name, blk))
        seen.add(name)
    for name, blk in new.items():
        if name not in seen:
            out.append(blk)
    with open(GDT, 'w', encoding='utf-8', newline=nl) as fh:
        fh.write('{\n' + '\n'.join(out) + '\n}\n')
    return len(out)

# --------------------------------------------------------------------------- .map


def update_map(models, layer):
    text = open(MAP_BO3, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    text = re.sub(re.escape(B_MARK) + r'.*?' + re.escape(E_MARK) + r'\r?\n', '', text, flags=re.S)
    lines = [B_MARK]
    for k, m in enumerate(models):
        lines += ['// fence_wood %s' % m, '{', 'guid "{%s}"' % str(uuid.uuid5(uuid.NAMESPACE_DNS, 'zm_montecalo.' + m)).upper(),
                  'layer "%s"' % layer, '"classname" "misc_model"', '"model" "%s"' % m,
                  '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"', '"lightingstate4" "1"',
                  '"modelscale" "1"', '"origin" "0 0 0"', '"static" "1"', '}']
    lines.append(E_MARK)
    text = text.rstrip('\r\n') + nl + nl.join(lines) + nl
    with open(MAP_BO3, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)
    shutil.copy2(MAP_BO3, MAP_REPO)

# --------------------------------------------------------------------------- main


def write_obj(path, mesh):
    with open(path, 'w') as fh:
        for v in mesh.verts:
            fh.write('v %.3f %.3f %.3f\n' % (v[0] / M, v[1] / M, v[2] / M))
        cur = None
        for mi, fv in mesh.tris:
            if mi != cur:
                fh.write('usemtl m%d\n' % mi)
                cur = mi
            fh.write('f %d %d %d\n' % tuple(f[0] + 1 for f in fv))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-map', action='store_true')
    ap.add_argument('--only-textures', action='store_true',
                    help='genera solo las texturas .tif en texture_assets sin tocar modelos, GDT ni .map')
    ap.add_argument('--obj', help='carpeta donde dejar .obj de vista previa (metros)')
    a = ap.parse_args()
    if a.only_textures:
        texs = make_textures(a.dry_run)
        print('[TEX] %s' % ', '.join(t + '.tif' for t in texs))
        if a.dry_run:
            print('dry-run: no escribo nada')
        return
    cfg = json.load(open(os.path.join(HERE, 'fence_wood_config.json'), encoding='utf-8-sig'))
    ops = openings(cfg)
    mats = cfg['materials']
    models = []
    for k, f in enumerate(cfg['fences']):
        rnd = random.Random(cfg['seed'] + k)
        posts = load_posts(f['source'])
        mesh, nbays, hits = build_fence(posts, cfg, ops, rnd)
        print('[VALLA] %s <- %s: %d postes, %d tramos, %d verts, %d tris, huecos: %s'
              % (f['model'], f['source'], len(posts), nbays, len(mesh.verts), len(mesh.tris), ', '.join(sorted(hits)) or '-'))
        if a.obj:
            os.makedirs(a.obj, exist_ok=True)
            write_obj(os.path.join(a.obj, f['model'] + '.obj'), mesh)
        if not a.dry_run:
            for root in (BO3, REPO):
                d = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER)
                os.makedirs(d, exist_ok=True)
                write_xmodel_bin(os.path.join(d, f['model'] + '.XMODEL_BIN'), mesh.verts, mesh.tris, mats, f['model'],
                                 'Generated by tools/entorno/gen_fence_wood.py (zm_montecalo)')
        models.append(f['model'])
    texs = make_textures(a.dry_run)
    print('[TEX] %s' % ', '.join(t + '.tif' for t in texs))
    if a.dry_run:
        print('dry-run: no escribo nada')
        return
    print('[GDT] %d assets en %s' % (update_gdt(models, mats), GDT))
    if not a.no_map:
        update_map(models, cfg['map_layer'])
        print('[MAP] misc_model de %s en %s (copiado al repo)' % (', '.join(models), MAP_BO3))


if __name__ == '__main__':
    main()
