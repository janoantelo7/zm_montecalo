"""
gen_fence_wood.py  (Entorno - valla de tablones de madera en todo el perimetro)
==============================================================================
Sustituye la valla de malla metalica del perimetro por una valla de tablones de
madera envejecida, con el estilo que aprobo Alvaro el 13-dic-2026 en Blender
(prueba sobre 1WALL2):

  - tablones HORIZONTALES de alto desigual, por el lado de fuera, hasta 112 u. (2,84 m) sobre el suelo,
  - postes de madera algo torcidos que sobresalen (126-138 u.),
  - un liston vertical en el centro de cada tramo y una "Z" (2 listones + diagonal)
    en tramos alternos, por el lado de la pista,
  - 2 hilos de espino entre las puntas de los postes, algo combados.

Los postes se colocan en el sitio de los postes metalicos de las vallas originales
(`mc_barr_fence_a/b/c`, se leen de Documentos\\zm_montecalo_backups\\model_originals),
asi que la valla nueva sigue exactamente el mismo trazado. Deja libres los huecos de
`cuts` con `breach` de tools/fase2/fase2_config.json (las 3 ventanas sur y las puertas
que atraviesan la valla).

Alturas (24-dic-2026): se miden desde el SUELO JUGABLE (Terrain Patches del .map), no desde el pie del
poste original. Asi el norte (que arranca encima del muro azul y blanco) y el sur y el oeste (cuyo muro
esta enterrado) acaban a la misma altura. Si cambia el terreno, hay que volver a lanzar este script.

Entradas de zombis: `mc_env_fence_window` es el marco de las ventanas (postes, alfeizar de tablones,
dintel, tablas rotas y espino), en el plano de la valla. Los clips y el prefab de los tablones que se
reparan los coloca tools/fase2/place_fence_windows.py.

No necesita Blender ni el addon pv_blender_cod: escribe los XMODEL_BIN con
tools/entorno/xbin_write.py (comprobado byte a byte contra modelos del addon).

Que hace (idempotente):
  1. Texturas TIF 512x512 (madera, madera oscura, alambre) en <BO3>\\texture_assets\\zm_montecalo\\
  2. 3 XModels `mc_env_fence_wood_a/b/c` (origen 0,0,0, como las barreras) y `mc_env_fence_window` en
     <BO3>\\model_export\\zm_montecalo\\05_entorno\\ y copia en el repo.
  3. Imagenes, materiales y xmodels en source_data\\zm_montecalo_assets.gdt (fusiona por nombre).
  4. 3 misc_model de valla + 1 por ventana en el .map (bloque BEGIN/END_AUTO_MONTECALO_FENCE_WOOD, capa 03_Barreras)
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
from place_kerbs import terrain_grid, ground_z         # noqa: E402
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase2'))
import place_fence_windows as FW                       # noqa: E402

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
                        window=c['label'].startswith(cfg['openings']['windows_prefix']),
                        own_rnd=bool(c.get('keep_walls'))))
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


def build_fence(posts, cfg, ops, rnd, ground):
    H = cfg['heights']
    B, P, BT, Z, W = cfg['boards'], cfg['posts'], cfg['battens'], cfg['z_brace'], cfg['wire']
    mesh = out = Mesh(cfg['uv_tile_units'])
    cen = cfg['track_center']
    extra = cfg['openings']['extra_m'] * M
    tops = []
    hits = set()
    gs = [ground(p[0], p[1]) for p, _ in posts]      # suelo jugable en cada poste
    for (p, z), g in zip(posts, gs):
        top = g + rnd.uniform(H['posts_top_min_u'], H['posts_top_max_u'])
        tops.append(top)
        lean = (rnd.uniform(-1, 1) * P['lean_m'] * M, rnd.uniform(-1, 1) * P['lean_m'] * M, 0.0)
        if blocked(p[0], p[1], ops, extra) is not None:
            continue
        stick(mesh, (p[0], p[1], min(z, g) - P['bury_m'] * M), add((p[0], p[1], top), lean), P['size_m'] * M, P['size_m'] * M, 1, rnd)
    nbays = 0
    # Las ventanas `keep_walls` llegaron despues: sus tramos usan su propio azar para que abrir una no
    # cambie los tablones (ni los clips) del resto de la valla.
    old_ops = [o for o in ops if not o['own_rnd']]
    jobs = []
    for i in range(len(posts) - 1):
        a, b = posts[i][0], posts[i + 1][0]
        if free_spans(a, b, ops, extra)[0] != free_spans(a, b, old_ops, extra)[0]:
            jobs.append((i, old_ops, Mesh(cfg['uv_tile_units']), rnd))      # solo gasta el azar de siempre
            jobs.append((i, ops, mesh, random.Random(cfg['seed'] * 1000 + i)))
        else:
            jobs.append((i, ops, mesh, rnd))
    for i, ops, mesh, rnd in jobs:
        (a, ba), (b, bb) = posts[i], posts[i + 1]    # ba, bb = pie del poste original (tope del muro)
        za, zb = gs[i], gs[i + 1]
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
        # borde de abajo respecto al suelo: el muro donde asoma (norte); si no, un poco enterrado
        dips = [ground(*P2(k / 8.0)) - Zt(k / 8.0) for k in range(9)]
        low = min(ba - za, bb - zb)
        if low < 8.0:
            low = min(dips) + H['bottom_u']
        high = H['boards_top_u']
        nbays += out is mesh
        for (t0, t1, op0, op1) in spans:
            if (t1 - t0) * L < 6.0:
                continue
            # tablones horizontales (lado de fuera)
            # (de arriba abajo, para que el borde de arriba quede a la misma altura en todo el perimetro)
            zt = high + rnd.uniform(-0.03, 0.03) * M
            while zt > low + 1.0:
                hgt = rnd.uniform(B['h_min_m'], B['h_max_m']) * M
                zz = zt - hgt
                e0 = rnd.uniform(-0.12, 0.05) * M if (t0 == 0.0) else 0.0
                e1 = rnd.uniform(-0.12, 0.05) * M if (t1 == 1.0) else 0.0
                tilt = rnd.uniform(-0.03, 0.03) * M
                pa, pb = P2(t0), P2(t1)
                pa = (pa[0] - ux * e0, pa[1] - uy * e0)
                pb = (pb[0] + ux * e1, pb[1] + uy * e1)
                mi = 1 if rnd.random() < B['dark_ratio'] else 0
                slab(mesh, pa, pb, Zt(t0) + tilt, Zt(t1) - tilt, zz, zz + hgt,
                     (-B['offset_m'] * M + rnd.uniform(-0.01, 0.01) * M) * sgn, B['thick_m'] * M, mi, rnd)
                zt = zz - rnd.uniform(B['gap_min_m'], B['gap_max_m']) * M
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
             low, high + (BT['over_top_m'] + rnd.uniform(-0.05, 0.05)) * M, bo, BT['thick_m'] * M, 0, rnd)
        if i % Z['every'] == 0:
            for t in (0.06, 0.94):
                c = P2(t)
                slab(mesh, (c[0] - ux * hw, c[1] - uy * hw), (c[0] + ux * hw, c[1] + uy * hw), Zt(t), Zt(t),
                     low, high + (BT['over_top_m'] + 0.03) * M, bo, BT['thick_m'] * M, 0, rnd)
            do = bo + (BT['thick_m'] + Z['thick_m']) / 2.0 * M * sgn
            pa, pb = P2(0.10), P2(0.90)
            pa = (pa[0] - uy * do, pa[1] + ux * do)
            pb = (pb[0] - uy * do, pb[1] + ux * do)
            zl, zh = low + Z['from_bottom_m'] * M, high - Z['from_top_m'] * M
            if rnd.random() < 0.5:
                zl, zh = zh, zl
            z0, z1 = Zt(0.10) + zl, Zt(0.90) + zh
            stick(mesh, (pa[0], pa[1], z0), (pb[0], pb[1], z1), Z['thick_m'] * M, Z['width_m'] * M, 1, rnd)
    return out, nbays, hits

# --------------------------------------------------------------------------- entrada de zombis


def build_window(cfg, rnd):
    """Marco de una entrada de zombis en el sistema del prefab (+X valla, +Y fuera, z=0 suelo).
    Nada invade el hueco util (x -32..32, z 34..98) ni el sitio de los tablones reparables (y > 13)."""
    W = cfg['wire']
    mesh = Mesh(cfg['uv_tile_units'])
    y, oh, po = FW.WALL_Y, FW.OPEN_HALF, FW.POST_OUT
    top = cfg['heights']['boards_top_u']
    ptop = {}

    def plank(x0, x1, z0, z1, yy, th, mi, tilt=0.0):
        slab(mesh, (x0, 0.0), (x1, 0.0), tilt, -tilt, z0, z1, yy, th, mi, rnd)
    for sg in (-1, 1):                                   # postes dobles, mas gruesos que los de la valla
        xc = sg * (oh + po) / 2.0
        ptop[sg] = cfg['heights']['posts_top_max_u'] + rnd.uniform(-2, 4)
        stick(mesh, (xc, y, -16.0), (xc + sg * 1.0, y, ptop[sg]), po - oh, 10.0, 1, rnd)
        plank(xc - 3.5, xc + 3.5, 2.0, top + 6.0, y - 5.6, 1.2, 0)
    z = -6.0                                             # alfeizar: los mismos tablones de la valla
    k = 0
    while z < FW.SILL_H - 4.0:
        h = min(rnd.uniform(6.2, 7.6), FW.SILL_H - 3.0 - z)
        plank(-oh - 2, oh + 2, z, z + h, y + 1.5 + rnd.uniform(-0.3, 0.3), 1.2, k % 2, rnd.uniform(-0.4, 0.4))
        z += h + rnd.uniform(0.5, 1.4)
        k += 1
    plank(-oh - 1, oh + 1, FW.SILL_H - 3.0, FW.SILL_H, y, 9.0, 1)
    plank(-oh - 6, oh + 6, FW.LINTEL_Z, top - 1.0, y, 8.0, 1)      # dintel
    plank(-po - 3, po + 2, top - 9.5, top - 2.0, y - 6.4, 1.2, 0, 0.8)
    for sg in (-1, 1):                                   # jabalcones en las esquinas de arriba
        stick(mesh, (sg * (oh + 1), y - 1, 84.0), (sg * 27.0, y - 1, FW.LINTEL_Z + 1), 3.0, 4.0, 1, rnd)
    for sg, zz, ln, h in ((-1, 44, 6, 6.5), (-1, 61, 4, 5.5), (1, 39, 5, 6), (1, 55, 7, 6.8), (1, 74, 3.5, 5)):
        # tablas rotas: el hueco parece abierto a golpes en la propia valla (terminan en pico)
        x0, x1 = sg * (oh + 2), sg * (oh - ln)
        c = [(x0, y - 2, zz), (x1, y - 2, zz + h * 0.55), (x1, y - 0.8, zz + h * 0.55), (x0, y - 0.8, zz),
             (x0, y - 2, zz + h), (x1, y - 2, zz + h * 0.9), (x1, y - 0.8, zz + h * 0.9), (x0, y - 0.8, zz + h)]
        mesh.box(c, (1.0, 0.0, 0.0), 0, (rnd.random(), rnd.random()))
    for dz in W['strands_below_top_m']:                  # el espino sigue por encima de la entrada
        N, xl = W['segments'], (oh + po) / 2.0
        pts = []
        for s in range(N + 1):
            t = s / float(N)
            pts.append((-xl + 2 * xl * t, y, ptop[-1] + (ptop[1] - ptop[-1]) * t - dz * M - W['sag_m'] * M * math.sin(math.pi * t)))
        for p0, p1 in zip(pts, pts[1:]):
            stick(mesh, p0, p1, W['size_m'] * M, W['size_m'] * M, 2, rnd)
    return mesh


def windows():
    f2 = json.load(open(os.path.join(REPO, 'tools', 'fase2', 'fase2_config.json'), encoding='utf-8-sig'))
    return [c for c in f2['cuts'] if c['kind'] == 'barricade']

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


def update_map(models, layer, win_model, ground):
    text = open(MAP_BO3, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    items = [(m, m, '0 0 0', None) for m in models]
    for c in windows():
        x, y, yaw = FW.pose(c)
        items.append((win_model, c['label'], '%.2f %.2f %.2f' % (x, y, ground(x, y)), '0 %s 0' % yaw))
    lines = [B_MARK]
    for m, key, origin, angles in items:
        lines += ['// fence_wood %s' % key, '{', 'guid "{%s}"' % str(uuid.uuid5(uuid.NAMESPACE_DNS, 'zm_montecalo.' + key)).upper(),
                  'layer "%s"' % layer, '"classname" "misc_model"', '"model" "%s"' % m,
                  '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"', '"lightingstate4" "1"',
                  '"modelscale" "1"', '"origin" "%s"' % origin] + (['"angles" "%s"' % angles] if angles else []) + ['"static" "1"', '}']
    lines.append(E_MARK)
    # se queda en su sitio del archivo (diff pequeno); si no estaba, al final
    pat = re.compile(re.escape(B_MARK) + r'.*?' + re.escape(E_MARK), re.S)
    if pat.search(text):
        text = pat.sub(lambda _: nl.join(lines), text, count=1)
    else:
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
    tg = terrain_grid(open(MAP_BO3, encoding='utf-8').read())

    def ground(x, y):
        return float(ground_z(tg[0], tg[1], tg[2], x, y))

    def save(name, mesh):
        for root in (BO3, REPO):
            d = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER)
            os.makedirs(d, exist_ok=True)
            write_xmodel_bin(os.path.join(d, name + '.XMODEL_BIN'), mesh.verts, mesh.tris, mats, name,
                             'Generated by tools/entorno/gen_fence_wood.py (zm_montecalo)')
    models = []
    for k, f in enumerate(cfg['fences']):
        rnd = random.Random(cfg['seed'] + k)
        posts = load_posts(f['source'])
        mesh, nbays, hits = build_fence(posts, cfg, ops, rnd, ground)
        print('[VALLA] %s <- %s: %d postes, %d tramos, %d verts, %d tris, huecos: %s'
              % (f['model'], f['source'], len(posts), nbays, len(mesh.verts), len(mesh.tris), ', '.join(sorted(hits)) or '-'))
        if a.obj:
            os.makedirs(a.obj, exist_ok=True)
            write_obj(os.path.join(a.obj, f['model'] + '.obj'), mesh)
        if not a.dry_run:
            save(f['model'], mesh)
        models.append(f['model'])
    win = cfg['window']['model']
    wmesh = build_window(cfg, random.Random(cfg['seed'] + 100))
    print('[VENTANA] %s: %d verts, %d tris' % (win, len(wmesh.verts), len(wmesh.tris)))
    if not a.dry_run:
        save(win, wmesh)
    texs = make_textures(a.dry_run)
    print('[TEX] %s' % ', '.join(t + '.tif' for t in texs))
    if a.dry_run:
        print('dry-run: no escribo nada')
        return
    print('[GDT] %d assets en %s' % (update_gdt(models + [win], mats), GDT))
    if not a.no_map:
        update_map(models, cfg['map_layer'], win, ground)
        print('[MAP] misc_model de %s en %s (copiado al repo)' % (', '.join(models + [win]), MAP_BO3))


if __name__ == '__main__':
    main()
