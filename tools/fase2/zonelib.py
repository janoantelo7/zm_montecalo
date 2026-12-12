"""
zonelib.py  (Fase 2 - analisis 2D de zonas)
==========================================
Convierte el .map en una rejilla de 8 u. (libre / bloqueado a la altura del jugador)
a partir de TODOS los brushes solidos del worldspawn (clips de barreras, paredes del
Bar...), y con los cortes de fase2_config.json (puertas cerradas + sellos):

  - rellena cada zona desde su semilla (flood fill);
  - avisa si dos zonas se tocan sin puerta (FUGA) y da el camino de la fuga;
  - comprueba que cada puerta, al abrirse, une exactamente sus dos zonas.

Es la herramienta con la que se decidieron las posiciones de puertas y sellos.
Uso directo (informe + imagen tools/fase2/fase2_zonas.png):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase2\\zonelib.py
"""
import os, sys, re, math, json, itertools, collections, struct, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase1'))
from mapground import Ground  # noqa: E402

MAP_PATH = os.path.join(BO3, 'map_source', 'zm', 'zm_montecalo.map')
CFG = json.load(open(os.path.join(HERE, 'fase2_config.json'), encoding='utf-8-sig'))

C = 8.0
X0, X1, Y0, Y1 = -2048, 2944, -2432, -128
NX = int((X1 - X0) / C); NY = int((Y1 - Y0) / C)
XS = X0 + (np.arange(NX) + .5) * C; YS = Y0 + (np.arange(NY) + .5) * C
GX, GY = np.meshgrid(XS, YS)
MARGIN = 12.0
SKIP = ('sky', 'trigger', 'hint', 'skip', 'portal', 'umbra', 'volume', 'mantle', 'ladder')
PL = re.compile(r'^\s*\( ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) \) \( ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) \) \( ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) \) (\S+)')
COL = {'start_zone': (70, 150, 255), 'recta_meta_zone': (255, 170, 40), 'curva_sur_zone': (90, 220, 90),
       'paddock_central_zone': (230, 80, 230), 'carretera_heli_zone': (240, 240, 80)}


def cell(x, y):
    return int((y - Y0) / C), int((x - X0) / C)


def world_brushes(text):
    out = []; depth = 0; started = False; cur = None; layer = None
    for l in text.split('\n'):
        s = l.strip()
        if s == '{':
            depth += 1
            if depth == 1:
                if started:
                    break
                started = True
            elif depth == 2:
                cur = []; layer = None
            continue
        if s == '}':
            if depth == 2 and cur:
                out.append((layer, cur))
            depth -= 1; cur = None
            if depth == 0 and started:
                break
            continue
        if depth == 2 and cur is not None:
            m = PL.match(l)
            if m:
                v = [float(m.group(i)) for i in range(1, 10)]
                cur.append((np.array(v[0:3]), np.array(v[3:6]), np.array(v[6:9]), m.group(10)))
            elif s.startswith('layer '):
                layer = s[7:-1]
            elif s == 'mesh' or s.startswith('curve'):
                cur = None
    return out


def brush_verts(faces):
    pts = np.array([f[i] for f in faces for i in range(3)]); cen = pts.mean(0)
    pl = []
    for a, b, c, tex in faces:
        n = np.cross(b - a, c - a); L = np.linalg.norm(n)
        if L < 1e-9:
            continue
        n = n / L; d = float(n @ a)
        if n @ cen - d > 0:
            n, d = -n, -d
        pl.append((n, d))
    V = []
    for (n1, d1), (n2, d2), (n3, d3) in itertools.combinations(pl, 3):
        A = np.array([n1, n2, n3])
        if abs(np.linalg.det(A)) < 1e-6:
            continue
        p = np.linalg.solve(A, np.array([d1, d2, d3]))
        if all(n @ p - d <= 0.05 for n, d in pl):
            V.append(p)
    return np.array(V) if V else None


def hull2(P):
    P = sorted(set(map(tuple, np.round(P, 2))))
    if len(P) < 3:
        return P
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []; up = []
    for p in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def rasterize(blk, H, margin, value=True):
    xs = [p[0] for p in H]; ys = [p[1] for p in H]
    i0 = max(0, int((min(xs) - margin - X0) / C)); i1 = min(NX, int((max(xs) + margin - X0) / C) + 1)
    j0 = max(0, int((min(ys) - margin - Y0) / C)); j1 = min(NY, int((max(ys) + margin - Y0) / C) + 1)
    if i1 <= i0 or j1 <= j0:
        return
    gx = GX[j0:j1, i0:i1]; gy = GY[j0:j1, i0:i1]
    ins = np.ones(gx.shape, bool); n = len(H)
    for k in range(n):
        a = H[k]; b = H[(k + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]; L = math.hypot(ex, ey) or 1
        ins &= (ex * (gy - a[1]) - ey * (gx - a[0])) / L >= -margin
    if value:
        blk[j0:j1, i0:i1] |= ins
    else:
        blk[j0:j1, i0:i1] &= ~ins


class Grid:
    """Rejilla del mapa: bloqueos, altura del suelo y zonas."""

    def __init__(self, text, ignore_layers=()):
        self.text = text
        self.ground = Ground(text)
        self.gz = np.full((NY, NX), np.nan)
        for j in range(NY):
            for i in range(NX):
                z = self.ground.z(XS[i], YS[j])
                if z is not None:
                    self.gz[j, i] = z
        self.blk = np.zeros((NY, NX), bool)
        for layer, faces in world_brushes(text):
            if layer in ignore_layers:
                continue
            tex = faces[0][3].lower()
            if any(k in tex for k in SKIP):
                continue
            V = brush_verts(faces)
            if V is None or len(V) < 4:
                continue
            j, i = cell(min(max(V[:, 0].mean(), X0), X1 - 1), min(max(V[:, 1].mean(), Y0), Y1 - 1))
            g = self.gz[j, i] if not np.isnan(self.gz[j, i]) else 0
            if V[:, 2].max() < g + 20 or V[:, 2].min() > g + 60:
                continue
            H = hull2(V[:, :2])
            if len(H) >= 3:
                rasterize(self.blk, H, MARGIN)

    def seg_cells(self, a, b, w=8.0):
        L = math.hypot(b[0] - a[0], b[1] - a[1]); n = max(2, int(L / 4)); out = set()
        r = int(math.ceil(w / 2 / C))
        for k in range(n + 1):
            t = k / n; j, i = cell(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            for dj in range(-r, r + 1):
                for di in range(-r, r + 1):
                    if 0 <= j + dj < NY and 0 <= i + di < NX:
                        out.add((j + dj, i + di))
        return out


def flood(blk, seed):
    j, i = cell(*seed)
    if blk[j, i]:
        return None
    m = np.zeros(blk.shape, bool); m[j, i] = True; q = collections.deque([(j, i)])
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < NY and 0 <= xx < NX and not blk[yy, xx] and not m[yy, xx]:
                m[yy, xx] = True; q.append((yy, xx))
    return m


def path_pts(blk, a, b):
    s = cell(*a); t = cell(*b); prev = {s: None}; q = collections.deque([s])
    while q:
        c = q.popleft()
        if c == t:
            break
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (c[0] + dy, c[1] + dx)
            if 0 <= n[0] < NY and 0 <= n[1] < NX and not blk[n] and n not in prev:
                prev[n] = c; q.append(n)
    p = []; c = t
    while c is not None:
        p.append(c); c = prev.get(c)
    return [(int(X0 + (i + .5) * C), int(Y0 + (j + .5) * C)) for (j, i) in p[::-1][::25]]


def analyse(grid, cuts=None, seeds=None):
    """Devuelve (informe, mascaras por zona, rejilla con puertas cerradas)."""
    cuts = cuts if cuts is not None else CFG['cuts']
    cuts = [c for c in cuts if c['kind'] != 'open']   # 'open' = solo hueco en el modelo, no bloquea
    seeds = seeds or CFG['seeds']
    base = grid.blk
    blk = base.copy(); cc = {}
    for c in cuts:
        cc[c['label']] = grid.seg_cells(c['a'], c['b'])
        for k in cc[c['label']]:
            blk[k] = True
    masks = {z: flood(blk, s) for z, s in seeds.items()}
    rep = []; ok = True
    zs = list(seeds)
    for a_, b_ in itertools.combinations(zs, 2):
        if masks[a_] is None or masks[b_] is None:
            continue
        if (masks[a_] & masks[b_]).any():
            ok = False
            rep.append('FUGA: %s y %s se tocan sin puerta: %s' % (a_, b_, path_pts(blk, seeds[a_], seeds[b_])))
    for z, m in masks.items():
        if m is None:
            ok = False; rep.append('SEMILLA BLOQUEADA: %s' % z)
    for c in cuts:
        if c['kind'] != 'door':
            continue
        b2 = blk.copy()
        for k in cc[c['label']]:
            b2[k] = base[k]
        za, zb = c['zones']; m = flood(b2, seeds[za])
        good = m is not None and m[cell(*seeds[zb])]
        extra = [z for z in zs if z not in (za, zb) and m is not None and m[cell(*seeds[z])]]
        if not good or extra:
            ok = False
        rep.append('puerta %s (%s <-> %s): %s%s' % (c['label'], za, zb, 'OK' if good else 'NO CONECTA', (' pero tambien une %s' % extra) if extra else ''))
    rep.insert(0, 'RESULTADO: %s' % ('sin fugas, todas las puertas correctas' if ok else 'HAY PROBLEMAS'))
    return rep, masks, blk, ok


def png(path, a):
    h, w, _ = a.shape
    raw = b''.join(b'\x00' + a[i].tobytes() for i in range(h))
    ch = lambda tp, d: struct.pack('>I', len(d)) + tp + d + struct.pack('>I', zlib.crc32(tp + d) & 0xffffffff)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw, 6)) + ch(b'IEND', b''))


def render(grid, masks, cuts, out):
    img = np.full((NY, NX, 3), 25, np.uint8)
    img[~grid.blk] = (70, 70, 70)
    for z, m in masks.items():
        if m is not None:
            img[m] = COL[z]
    for c in cuts:
        if c['kind'] == 'open':
            continue
        for k in grid.seg_cells(c['a'], c['b']):
            img[k] = (255, 255, 255) if c['kind'] == 'door' else (255, 30, 30)
    png(out, img[::-1].repeat(2, 0).repeat(2, 1).copy())


if __name__ == '__main__':
    text = open(MAP_PATH, encoding='utf-8').read().replace('\r\n', '\n')
    g = Grid(text)
    rep, masks, blk, ok = analyse(g)
    print('\n'.join(rep))
    render(g, masks, CFG['cuts'], os.path.join(HERE, 'fase2_zonas.png'))
