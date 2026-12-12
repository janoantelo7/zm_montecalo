"""
gen_fase2.py  (Fase 2 - loop basico: zonas, puertas, spawners y entidades estandar)
=================================================================================
Edita `<BO3_ROOT>/map_source/zm/zm_montecalo.map` de forma idempotente. Todo sale de
`tools/fase2/fase2_config.json`.

Orden completo (ver docs/ESTADO_MAPA_RADIANT.md):
  1. tools/fase2/cut_barriers.py   -> huecos en la valla norte y el muro de neumaticos
  2. tools/fase1/gen_fase1_clips.py -> regenera los clips (sin clip en esos huecos)
  3. tools/fase2/gen_fase2.py       -> este script

Que hace este script:
  a) Bar: abre una puerta en la pared sur (la del noroeste da contra la valla).
  b) Comprueba con zonelib que las 5 zonas no se tocan sin puerta y que cada puerta
     une sus dos zonas. Si hay fugas, se para sin escribir nada.
  c) Volumenes de zona (info_volume, uno por zona con muchos brushes en caja que
     cubren su area) + sellos de clip invisibles en los bordes entre zonas.
  d) 7 escombros comprables (zombie_debris): trigger + clip + barricadas que salen
     volando. La 7 esta arriba de la rampa oeste del puente (Bar -> Paddock).
  e) Puntos de aparicion de zombis (riser) y de perros por zona, y el spawner de perros.
  f) Perks (Quick Revive, Jugg, Speed, Double Tap 2, Stamin-Up nueva), PaP,
     3 cajas misteriosas (start_chest en el Paddock), wallbuys de subfusil y fusil
     y escopeta movida en la pared sur del Bar.

Uso:
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase2\\gen_fase2.py [--dry-run]
"""
import os, sys, re, math, json, random, argparse, collections
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase1'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
import zonelib as ZL                     # noqa: E402
import gen_bar_interior as BAR           # noqa: E402

CFG = ZL.CFG
MAP_PATH = ZL.MAP_PATH
LAYER = '000_Global/06_Fase2_Zonas'
B_SEALS = '// === BEGIN_AUTO_MONTECALO_FASE2_SEALS ==='
E_SEALS = '// === END_AUTO_MONTECALO_FASE2_SEALS ==='
B_ENTS = '// === BEGIN_AUTO_MONTECALO_FASE2_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_FASE2_ENTS ==='
B_F1 = '// === BEGIN_AUTO_MONTECALO_FASE1_ENTS ==='
E_F1 = '// === END_AUTO_MONTECALO_FASE1_ENTS ==='

G_WORLD = '{63796985-F5B1-11F1-9084-50BBB5EE4073}'
G_OLD_ZONE = '{CAAD60D3-C7A9-45D3-8667-F3A09D06530E}'
G_OLD_STRUCTS = ['{C568EE3B-A898-4679-98BF-E7B1777BD9BB}', '{F2E1084E-7959-4D2B-9172-52811C47A53C}',
                 '{471A2013-2994-4F17-B4E6-90D5F613FE87}', '{1B2A5C7F-822D-4588-9CC9-4E9E3C742D28}']
G_BOX_PREFAB = '{E7DD248F-D4E2-495B-9B61-754A7209105C}'      # bloques de hormigon bajo la caja inicial
G_WALLBUY_SHOTGUN = '{CB6324B4-1C5C-4D35-B839-4FD6490D111F}'
G_POWER = '{03FC8C4D-0512-4201-97AA-1B07B23EC1DC}'
G_PLAYER_START = '{A461D6F4-EB4F-41A1-96E0-12917846D930}'
BAR_SOUTH_FACE = ((1839.783, -1130.655), (2355.548, -1238.762))

BRIDGE_AXIS = (1365.6, -1160.0, -5.08)
BRIDGE_DECK_Z = 289.0
BRIDGE_DECK_U = (-300.0, 495.0)          # tramo del puente que pertenece a start_zone (tablero + rampa este)

DEBRIS_MODEL = 'p7_zm_der_barricade_wall_main'   # barricada de madera de Der Riese (~170 u de ancho)
DEBRIS_STEP = 150.0
TEX = '64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'
ZBARRIER_KV = [
    ('classname', 'zbarrier_zmcore_MagicBox'), ('barrieranimtime', '0'), ('showalternatemodel', '0'), ('showupgradedmodel', '0'),
    ('type', 'zmcore_MagicBox'),
    ('zbarrierboardanim1', 'o_zombie_magic_box_fake_idle_twitch_a'), ('zbarrierboardanim2', 'o_zombie_magic_box_leave'),
    ('zbarrierboardanim3', 'o_zombie_magic_box_close'), ('zbarrierboardanim4', 'o_zombie_magic_box_teddy_rise'),
    ('zbarrierboardanim5', 'o_zombie_magic_box_teddy_rise'),
    ('zbarrierboardmodel1', 'p6_anim_zm_magic_box_fake'), ('zbarrierboardmodel2', 'p6_anim_zm_magic_box'),
    ('zbarrierboardmodel3', 'p6_anim_zm_magic_box'), ('zbarrierboardmodel4', 'tag_origin'), ('zbarrierboardmodel5', 'tag_origin'),
    ('zbarriernumboards', '5'),
    ('zbarriertearanim1', 'o_zombie_magic_box_fake_idle_twitch_b'), ('zbarriertearanim2', 'o_zombie_magic_box_arrive'),
    ('zbarriertearanim3', 'o_zombie_magic_box_open'), ('zbarriertearanim4', 'o_zombie_magic_box_weapon_rise'),
    ('zbarriertearanim5', 'o_zombie_magic_box_weapon_dual_rise'),
]
DOG_SPAWNER_KV = [
    ('classname', 'actor_spawner_zm_factory_zombie_dog'), ('ALERTONSPAWN', '0'), ('MAKEROOM', '1'), ('export', '3'),
    ('script_forcespawn', '1'), ('script_noteworthy', 'zombie_dog_spawner'), ('targetname', 'special_dog_spawner'),
    ('SPAWNER', '1'), ('_color', '1 0.25 0'), ('count', '1'), ('engageMaxDist', '768'), ('engageMinDist', '256'),
    ('model', 'zombie_wolf'), ('script_dropammo', '1'), ('sm_active_count_max', '3'), ('sm_active_count_min', '3'),
    ('spawnflags', '3'),
]


# ------------------------------------------------------------------ util
def fm(x):
    return ('%.2f' % x).rstrip('0').rstrip('.')


_gid = [0]


def guid():
    _gid[0] += 1
    return '{F2E0%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


def brush(verts, tex, layer=LAYER, comment=None):
    """Prisma convexo de 8 vertices (4 abajo + 4 arriba). Normales hacia dentro."""
    b = verts[:4]; tp = verts[4:]
    cen = [sum(p[k] for p in verts) / 8.0 for k in range(3)]
    quads = [b, tp] + [[b[k], b[(k + 1) % 4], tp[(k + 1) % 4], tp[k]] for k in range(4)]
    out = []
    if comment:
        out.append('// ' + comment)
    out += ['{', ' guid "%s"' % guid()]
    if layer:
        out.append(' layer "%s"' % layer)
    for q in quads:
        p1, p2, p3 = q[0], q[1], q[2]
        u = [p2[k] - p1[k] for k in range(3)]; w = [p3[k] - p1[k] for k in range(3)]
        n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
        if sum(n[k] * (cen[k] - p1[k]) for k in range(3)) < 0:
            p2, p3 = p3, p2
        out.append(' ( %s ) ( %s ) ( %s ) %s %s' % tuple([' '.join(fm(c) for c in p) for p in (p1, p2, p3)] + [tex, TEX]))
    out.append('}')
    return out


def oriented_box(a, b, half_w, z0, z1):
    ux, uy = b[0] - a[0], b[1] - a[1]; L = math.hypot(ux, uy); ux, uy = ux / L, uy / L
    nx, ny = -uy * half_w, ux * half_w
    q = [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]
    return [(p[0], p[1], z0) for p in q] + [(p[0], p[1], z1) for p in q]


def aabb(x0, y0, x1, y1, z0, z1):
    q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(p[0], p[1], z0) for p in q] + [(p[0], p[1], z1) for p in q]


def ent(kv, brushes=None):
    out = ['{', 'guid "%s"' % guid()]
    out += ['"%s" "%s"' % (k, v) for k, v in kv]
    for i, br in enumerate(brushes or []):
        out.append('// brush %d' % i)
        out += br
    out.append('}')
    return out


def extend(a, b, d):
    ux, uy = b[0] - a[0], b[1] - a[1]; L = math.hypot(ux, uy); ux, uy = ux / L, uy / L
    return (a[0] - ux * d, a[1] - uy * d), (b[0] + ux * d, b[1] + uy * d)


def yaw_of(dx, dy):
    return math.degrees(math.atan2(dy, dx)) % 360


# ------------------------------------------------------------------ .map helpers
class MapDoc:
    def __init__(self, text):
        self.lines = text.split('\n')

    def text(self):
        return '\n'.join(self.lines)

    def _end(self, start):
        d = 0
        for i in range(start, len(self.lines)):
            s = self.lines[i].strip()
            if s == '{':
                d += 1
            elif s == '}':
                d -= 1
                if d == 0:
                    return i
        raise RuntimeError('bloque sin cerrar')

    def find(self, g):
        for i, l in enumerate(self.lines):
            if l == 'guid "%s"' % g and i > 0 and self.lines[i - 1].strip() == '{':
                return i - 1, self._end(i - 1)
        return None

    def remove(self, g):
        r = self.find(g)
        if r:
            a, b = r
            if a > 0 and self.lines[a - 1].startswith('// entity'):
                a -= 1
            del self.lines[a:b + 1]
            return True
        return False

    def set_kv(self, g, key, value):
        a, b = self.find(g)
        d = 0; cls = None
        for i in range(a, b + 1):
            s = self.lines[i].strip()
            if s == '{':
                d += 1; continue
            if s == '}':
                d -= 1; continue
            if d == 1:
                m = re.match(r'^"([^"]+)" ', s)
                if m and m.group(1) == key:
                    if value is None:
                        del self.lines[i]
                    else:
                        self.lines[i] = '"%s" "%s"' % (key, value)
                    return
                if m and m.group(1) == 'classname':
                    cls = i
        if value is not None:
            self.lines.insert(cls + 1, '"%s" "%s"' % (key, value))

    def get_kv(self, g, key):
        a, b = self.find(g)
        for i in range(a, b + 1):
            m = re.match(r'^"%s" "(.*)"$' % re.escape(key), self.lines[i])
            if m:
                return m.group(1)
        return None


# ------------------------------------------------------------------ a) Bar
def bar_south_door(text):
    if '(pared_sur_puerta_a)' in text:
        return text, 'puerta sur del Bar: ya estaba'
    s0, s1 = CFG['bar_south_door']['s0'], CFG['bar_south_door']['s1']
    a, b = BAR.OUTLINE[0], BAR.OUTLINE[1]
    L = math.hypot(b[0] - a[0], b[1] - a[1]); fa, fb = s0 / L, s1 / L
    fz = BAR.FLOOR_Z; top = fz + 96
    wall = [BAR.wall_piece(0, 0.0, fa, BAR.WALL_Z0, BAR.CEIL_Z, 'pared_sur_puerta_a', end=BAR.MAT_ZOC),
            BAR.wall_piece(0, fb, 1.0, BAR.WALL_Z0, BAR.CEIL_Z, 'pared_sur_puerta_b', end=BAR.MAT_ZOC),
            BAR.wall_piece(0, fa, fb, top, BAR.CEIL_Z, 'dintel_puerta_sur', ext=BAR.MAT_EXT, inn=BAR.MAT_INT, end=BAR.MAT_ZOC, bottom=BAR.MAT_ZOC),
            BAR.wall_piece(0, fa, fb, BAR.WALL_Z0, fz, 'umbral_puerta_sur', ext=BAR.MAT_ZOC, inn=BAR.MAT_ZOC, end=BAR.MAT_ZOC, top=BAR.MAT_ZOC)]
    zoc = [BAR.inner_strip(0, 0.0, fa, fz, fz + 8, 1.5, BAR.MAT_ZOC, 'zocalo_sur_a'),
           BAR.inner_strip(0, fb, 1.0, fz, fz + 8, 1.5, BAR.MAT_ZOC, 'zocalo_sur_b')]
    n1 = n2 = 0
    text, n1 = re.subn(r'// bar_brush \(pared_sur\)\n\{.*?\n\}\n', lambda m: '\n'.join(wall) + '\n', text, count=1, flags=re.S)
    text, n2 = re.subn(r'// bar_brush \(zocalo_sur\)\n\{.*?\n\}\n', lambda m: '\n'.join(zoc) + '\n', text, count=1, flags=re.S)
    if n1 != 1 or n2 != 1:
        raise RuntimeError('No encuentro pared_sur / zocalo_sur del Bar (%d, %d)' % (n1, n2))
    return text, 'puerta sur del Bar abierta (s %s-%s)' % (s0, s1)


# ------------------------------------------------------------------ helpers rejilla
def free_spots(grid, mask, clear):
    """Celdas de la mascara con al menos `clear` u. libres alrededor."""
    r = int(math.ceil(clear / ZL.C))
    f = mask & ~grid.blk
    out = f.copy()
    for dj in range(-r, r + 1):
        for di in range(-r, r + 1):
            if dj * dj + di * di > r * r:
                continue
            out &= np.roll(np.roll(f, dj, 0), di, 1)
    return out


def nearest_cell(ok, x, y):
    js, is_ = np.nonzero(ok)
    if len(js) == 0:
        raise RuntimeError('sin sitio libre')
    px = ZL.X0 + (is_ + .5) * ZL.C; py = ZL.Y0 + (js + .5) * ZL.C
    k = int(np.argmin((px - x) ** 2 + (py - y) ** 2))
    return float(px[k]), float(py[k])


def away_from_wall(grid, x, y, rmax=200.0):
    """Direccion (yaw) que da la espalda a la barrera mas cercana."""
    j, i = ZL.cell(x, y); r = int(rmax / ZL.C)
    sub = grid.blk[max(0, j - r):j + r + 1, max(0, i - r):i + r + 1]
    js, is_ = np.nonzero(sub)
    if len(js) == 0:
        return None
    js = js + max(0, j - r); is_ = is_ + max(0, i - r)
    bx = ZL.X0 + (is_ + .5) * ZL.C; by = ZL.Y0 + (js + .5) * ZL.C
    d = (bx - x) ** 2 + (by - y) ** 2
    near = d <= d.min() + 24 ** 2
    cx, cy = bx[near].mean(), by[near].mean()
    return yaw_of(x - cx, y - cy)


def zgr(grid, x, y):
    z = grid.ground.z(x, y)
    return 0.0 if z is None else z


def farthest_points(cands, n, avoid, min_avoid, start):
    """cands: array (k,2). Elige n puntos repartidos (farthest point sampling)."""
    if len(cands) == 0:
        return []
    keep = np.ones(len(cands), bool)
    for (ax, ay, r) in avoid:
        keep &= (cands[:, 0] - ax) ** 2 + (cands[:, 1] - ay) ** 2 > r * r
    c = cands[keep]
    if len(c) == 0:
        return []
    d = (c[:, 0] - start[0]) ** 2 + (c[:, 1] - start[1]) ** 2
    pts = [c[int(np.argmax(d))]]
    dmin = (c[:, 0] - pts[0][0]) ** 2 + (c[:, 1] - pts[0][1]) ** 2
    while len(pts) < n:
        k = int(np.argmax(dmin))
        if dmin[k] < min_avoid ** 2:
            break
        pts.append(c[k]); dmin = np.minimum(dmin, (c[:, 0] - c[k][0]) ** 2 + (c[:, 1] - c[k][1]) ** 2)
    return [(float(p[0]), float(p[1])) for p in pts]


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    random.seed(935)
    with open(MAP_PATH, 'r', encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    rep = []

    # limpiar generaciones anteriores de la Fase 2
    text = re.sub(re.escape(B_SEALS) + r'.*?' + re.escape(E_SEALS) + r'\n', '', text, flags=re.S)
    text = re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS) + r'\n?', '', text, flags=re.S)
    if '"%s" flags' % LAYER not in text:
        text = text.replace('"000_Global/05_Interior_Bar" flags \n', '"000_Global/05_Interior_Bar" flags \n"%s" flags \n' % LAYER, 1)

    # a) Bar
    text, msg = bar_south_door(text); rep.append(msg)

    # b) analisis de zonas
    grid = ZL.Grid(text)
    zrep, masks, blk_closed, ok = ZL.analyse(grid)
    rep += zrep
    ZL.render(grid, masks, CFG['cuts'], os.path.join(HERE, 'fase2_zonas.png'))
    # sitios que tienen que quedar dentro de su zona (p. ej. el interior del Bar)
    for z, pts in CFG.get('reach', {}).items():
        for p in pts:
            if not masks[z][ZL.cell(*p)]:
                ok = False; rep.append('INALCANZABLE: %s no llega a %s' % (z, p))
    if not ok:
        print('\n'.join(rep)); print('[FASE2] Hay fugas o puertas mal: no escribo el .map'); sys.exit(1)
    zones = list(CFG['seeds'])

    # etiqueta de zona para TODAS las celdas (las bloqueadas, la de la zona mas cercana)
    lab = -np.ones((ZL.NY, ZL.NX), int); q = collections.deque()
    for k, z in enumerate(zones):
        js, is_ = np.nonzero(masks[z]); lab[js, is_] = k; q.extend(zip(js, is_))
    while q:
        j, i = q.popleft()
        for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            jj, ii = j + dj, i + di
            if 0 <= jj < ZL.NY and 0 <= ii < ZL.NX and lab[jj, ii] < 0:
                lab[jj, ii] = lab[j, i]; q.append((jj, ii))

    doc = MapDoc(text)

    # c1) volumenes de zona: bloques de 32 u fusionados en rectangulos
    bx, by = cx_, cy_ = math.cos(math.radians(BRIDGE_AXIS[2])), math.sin(math.radians(BRIDGE_AXIS[2]))

    def under_deck(x, y, pad=48.0):
        dx, dy = x - BRIDGE_AXIS[0], y - BRIDGE_AXIS[1]
        u = dx * bx + dy * by; w = -dx * by + dy * bx
        return BRIDGE_DECK_U[0] - pad <= u <= BRIDGE_DECK_U[1] + pad and abs(w) <= 34 + pad

    S = 4
    NBY, NBX = ZL.NY // S, ZL.NX // S
    blab = np.zeros((NBY, NBX), int)
    for j in range(NBY):
        for i in range(NBX):
            v = lab[j * S:(j + 1) * S, i * S:(i + 1) * S].ravel()
            blab[j, i] = np.bincount(v, minlength=len(zones)).argmax()
    rects = {z: [] for z in zones}
    open_runs = {}
    for j in range(NBY):
        runs = []; i = 0
        while i < NBX:
            k = blab[j, i]; i0 = i
            while i < NBX and blab[j, i] == k:
                i += 1
            runs.append((i0, i, k))
        new_open = {}
        for r in runs:
            if r in open_runs:
                new_open[r] = open_runs[r]
            else:
                new_open[r] = j
        for r, j0 in open_runs.items():
            if r not in new_open:
                rects[zones[r[2]]].append((r[0], j0, r[1], j))
        open_runs = new_open
    for r, j0 in open_runs.items():
        rects[zones[r[2]]].append((r[0], j0, r[1], NBY))
    vol_brushes = {z: [] for z in zones}
    for z in zones:
        for (i0, j0, i1, j1) in rects[z]:
            x0 = ZL.X0 + i0 * S * ZL.C; x1 = ZL.X0 + i1 * S * ZL.C
            y0 = ZL.Y0 + j0 * S * ZL.C; y1 = ZL.Y0 + j1 * S * ZL.C
            if i0 == 0: x0 -= 64
            if i1 == NBX: x1 += 64
            if j0 == 0: y0 -= 64
            if j1 == NBY: y1 += 64
            g = grid.gz[max(0, j0 * S):j1 * S, max(0, i0 * S):i1 * S]
            zlo = np.nanmin(g) - 64; zhi = np.nanmax(g) + 320
            # bajo el tablero del puente, la zona de abajo termina antes del tablero
            deck = any(under_deck(x, y) for x in np.linspace(x0, x1, 5) for y in np.linspace(y0, y1, 5))
            if deck:
                zhi = min(zhi, BRIDGE_DECK_Z - 24)
            vol_brushes[z].append(brush(aabb(x0, y0, x1, y1, round(zlo), round(zhi)), 'volume', layer=LAYER))
    # tablero del puente -> start_zone (rodajas en caja a lo largo del eje)
    u = BRIDGE_DECK_U[0]
    while u < BRIDGE_DECK_U[1]:
        u2 = min(u + 64, BRIDGE_DECK_U[1]); pts = []
        for uu in (u, u2):
            for ww in (-42, 42):
                pts.append((BRIDGE_AXIS[0] + uu * bx - ww * by, BRIDGE_AXIS[1] + uu * by + ww * bx))
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        vol_brushes['start_zone'].append(brush(aabb(min(xs), min(ys), max(xs), max(ys), BRIDGE_DECK_Z - 23, BRIDGE_DECK_Z + 200), 'volume', layer=LAYER))
        u = u2
    rep.append('volumenes: ' + ', '.join('%s %d' % (z, len(vol_brushes[z])) for z in zones))

    # c2) sellos (clip invisible en el worldspawn)
    seal_lines = [B_SEALS]
    for c in CFG['cuts']:
        if c['kind'] != 'seal':
            continue
        A, B = extend(c['a'], c['b'], 20)
        zs = [zgr(grid, A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t) for t in np.linspace(0, 1, 9)]
        seal_lines += brush(oriented_box(A, B, 8, min(zs) - 32, max(zs) + 320), 'clip', comment='fase2_sello %s' % c['label'])
    seal_lines.append(E_SEALS)
    wa, wb = doc.find(G_WORLD)
    doc.lines[wb:wb] = seal_lines

    # quitar lo viejo
    doc.remove(G_OLD_ZONE)
    for g in G_OLD_STRUCTS:
        doc.remove(g)
    t2 = doc.text()
    t2 = re.sub(re.escape(B_F1) + r'.*?' + re.escape(E_F1) + r'\n?', '', t2, flags=re.S)
    doc = MapDoc(t2)

    new = [B_ENTS]
    for z in zones:
        new += ent([('classname', 'info_volume'), ('script_noteworthy', 'player_volume'), ('target', z + '_spawners'),
                    ('targetname', z), ('layer_note', 'fase2')], vol_brushes[z])
    # quitar el kv inventado (Radiant no lo necesita)
    new = [l for l in new if not l.startswith('"layer_note"')]

    # d) escombros comprables
    door_pts = []

    def add_debris(label, A, B, zbase_fn, flag, cost):
        name = 'debris_%s' % label
        L = math.hypot(B[0] - A[0], B[1] - A[1])
        ux, uy = (B[0] - A[0]) / L, (B[1] - A[1]) / L
        zs = [zbase_fn(A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t) for t in np.linspace(0, 1, 9)]
        z0, z1 = min(zs), max(zs)
        mx, my = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2
        door_pts.append((mx, my))
        out = []
        out += ent([('classname', 'trigger_use'), ('targetname', 'zombie_debris'), ('target', name), ('script_flag', flag),
                    ('zombie_cost', str(cost)), ('cursorhint', 'HINT_ACTIVATE')],
                   [brush(oriented_box(A, B, 72, z0 - 8, z1 + 128), 'trigger', layer=LAYER)])
        out += ent([('classname', 'script_brushmodel'), ('DYNAMICPATH', '1'), ('script_noteworthy', 'clip'), ('targetname', name),
                    ('spawnflags', '1')],
                   [brush(oriented_box(A, B, 12, z0 - 16, z1 + 220), 'clip', layer=LAYER)])
        n = max(1, int(math.ceil(L / DEBRIS_STEP)))
        yaw = yaw_of(ux, uy)
        for k in range(n):
            t = (k + .5) / n; px, py = A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t
            pz = zbase_fn(px, py)
            fly = '%s_fly_%d' % (name, k)
            out += ent([('classname', 'script_model'), ('DYNAMICPATH', '1'), ('model', DEBRIS_MODEL),
                        ('origin', '%s %s %s' % (fm(px), fm(py), fm(pz))), ('angles', '0 %s 0' % fm(yaw)),
                        ('targetname', name), ('target', fly), ('client_server', 'ServerSide'), ('modelscale', '1'),
                        ('shadow_casting', '1'), ('spawnflags', '1')])
            out += ent([('classname', 'script_struct'), ('targetname', fly),
                        ('origin', '%s %s %s' % (fm(px + random.uniform(-60, 60)), fm(py + random.uniform(-60, 60)), fm(pz + 700))),
                        ('angles', '%d %d %d' % (random.randint(-60, 60), random.randint(0, 359), random.randint(-60, 60)))])
        return out

    for c in CFG['cuts']:
        if c['kind'] != 'door':
            continue
        A, B = extend(c['a'], c['b'], 24 if c.get('breach') else 20)
        new += add_debris(c['label'], A, B, lambda x, y: zgr(grid, x, y), c['flag'], c['cost'])
        rep.append('puerta %s: %s %s pts (%d u)' % (c['label'], c['flag'], c['cost'], math.hypot(B[0] - A[0], B[1] - A[1])))
    bd = CFG['bridge_door']
    cu = bd['u']; px0, py0 = BRIDGE_AXIS[0] + cu * bx, BRIDGE_AXIS[1] + cu * by
    A = (px0 + 52 * by, py0 - 52 * bx); B = (px0 - 52 * by, py0 + 52 * bx)
    new += add_debris(bd['label'], A, B, lambda x, y: BRIDGE_DECK_Z, bd['flag'], bd['cost'])
    rep.append('puerta %s (puente): %s %s pts' % (bd['label'], bd['flag'], bd['cost']))

    # f) perks y PaP
    placed = []
    for g, p in CFG['perks'].items():
        zmask = masks[p['zone']]
        ok_cells = free_spots(grid, zmask, 40)
        x, y = nearest_cell(ok_cells, *p['target'])
        face = away_from_wall(grid, x, y)
        if face is None:
            sx, sy = CFG['seeds'][p['zone']]; face = yaw_of(sx - x, sy - y)
        yaw = (face + p.get('yaw_off', 90)) % 360
        z = zgr(grid, x, y)
        placed.append((x, y))
        if g.startswith('new_'):
            new += ent([('classname', 'misc_prefab'), ('model', p['prefab']), ('origin', '%s %s %s' % (fm(x), fm(y), fm(z))),
                        ('angles', '0 %s 0' % fm(yaw))])
        else:
            doc.set_kv(g, 'origin', '%s %s %s' % (fm(x), fm(y), fm(z)))
            doc.set_kv(g, 'angles', '0 %s 0' % fm(yaw))
            doc.set_kv(g, 'script_string', None)
        rep.append('%s -> %s (%s,%s)' % (p['name'], p['zone'], fm(x), fm(y)))

    # cajas misteriosas
    for ch in CFG['chests']:
        ok_cells = free_spots(grid, masks[ch['zone']], 48)
        x, y = nearest_cell(ok_cells, *ch['target'])
        face = away_from_wall(grid, x, y)
        if face is None:
            sx, sy = CFG['seeds'][ch['zone']]; face = yaw_of(sx - x, sy - y)
        yaw = (face - 90) % 360; z = zgr(grid, x, y)
        placed.append((x, y))
        zb = z
        if ch['name'] == 'start_chest':
            doc.set_kv(G_BOX_PREFAB, 'origin', '%s %s %s' % (fm(x), fm(y), fm(z)))
            doc.set_kv(G_BOX_PREFAB, 'angles', '0 %s 0' % fm(yaw))
            zb = z + 15                          # encima de los bloques de hormigon del prefab
        org = '%s %s %s' % (fm(x), fm(y), fm(zb))
        new += ent(ZBARRIER_KV[:1] + [('origin', org), ('angles', '0 %s 0' % fm(yaw)), ('script_noteworthy', ch['name'] + '_zbarrier')] + ZBARRIER_KV[1:])
        new += ent([('classname', 'script_struct'), ('origin', org), ('angles', '0 %s 0' % fm(yaw)), ('script_noteworthy', ch['name']),
                    ('targetname', 'treasure_chest_use'), ('zombie_cost', '950')])
        rep.append('caja %s -> %s (%s,%s)' % (ch['name'], ch['zone'], fm(x), fm(y)))

    # wallbuys pegados a una barrera
    for w in CFG['wallbuys']:
        f = masks[w['zone']] & ~grid.blk
        near_wall = f & (np.roll(grid.blk, 2, 0) | np.roll(grid.blk, -2, 0) | np.roll(grid.blk, 2, 1) | np.roll(grid.blk, -2, 1))
        x, y = nearest_cell(near_wall, *w['target'])
        face = away_from_wall(grid, x, y)
        z = zgr(grid, x, y)
        placed.append((x, y))
        new += ent([('classname', 'misc_prefab'), ('model', w['prefab']), ('origin', '%s %s %s' % (fm(x), fm(y), fm(z))),
                    ('angles', '0 %s 0' % fm((face - 90) % 360))])
        rep.append('wallbuy %s -> %s (%s,%s)' % (w['name'], w['zone'], fm(x), fm(y)))
    # escopeta: pared sur del Bar, lejos de la puerta nueva
    (ax, ay), (bx2, by2) = BAR_SOUTH_FACE
    dx, dy = bx2 - ax, by2 - ay; Lw = math.hypot(dx, dy); nx, ny = dy / Lw, -dx / Lw
    t = CFG['shotgun_wall_t']
    px, py = ax + dx * t + nx * 1.5, ay + dy * t + ny * 1.5
    doc.set_kv(G_WALLBUY_SHOTGUN, 'origin', '%s %s %s' % (fm(px), fm(py), fm(zgr(grid, px + nx * 24, py + ny * 24))))
    doc.set_kv(G_WALLBUY_SHOTGUN, 'angles', '0 %s 0' % fm((yaw_of(nx, ny) - 90) % 360))
    placed.append((px, py))

    # comprobar interruptor
    pw = [float(v) for v in doc.get_kv(G_POWER, 'origin').split()]
    jz = lab[ZL.cell(pw[0], pw[1])]
    rep.append('interruptor en %s' % zones[jz])

    # e) spawners de zombis y perros
    spawn_c = [float(v) for v in doc.get_kv(G_PLAYER_START, 'origin').split()]
    for z in zones:
        nz, nd = CFG['spawners'][z]
        ok_cells = free_spots(grid, masks[z], 32)
        js, is_ = np.nonzero(ok_cells)
        cands = np.stack([ZL.X0 + (is_ + .5) * ZL.C, ZL.Y0 + (js + .5) * ZL.C], 1)
        cands = np.array([c for c in cands if not under_deck(c[0], c[1], 64)])
        avoid = [(x, y, 220) for (x, y) in door_pts] + [(x, y, 120) for (x, y) in placed] + [(spawn_c[0], spawn_c[1], 450)]
        risers = farthest_points(cands, nz, avoid, 150, CFG['seeds'][z])
        dogs = farthest_points(cands, nd, avoid + [(x, y, 120) for (x, y) in risers], 150, CFG['seeds'][z])
        for (x, y) in risers:
            new += ent([('classname', 'script_struct'), ('origin', '%s %s %s' % (fm(x), fm(y), fm(zgr(grid, x, y)))),
                        ('angles', '0 %d 0' % random.randint(0, 359)), ('script_noteworthy', 'riser_location'),
                        ('script_string', 'find_flesh'), ('targetname', z + '_spawners'), ('_color', '1 0 0')])
        for (x, y) in dogs:
            new += ent([('classname', 'script_struct'), ('origin', '%s %s %s' % (fm(x), fm(y), fm(zgr(grid, x, y)))),
                        ('script_noteworthy', 'dog_location'), ('targetname', z + '_spawners'), ('_color', '1 0.5 0')])
        rep.append('spawners %s: %d risers, %d perros' % (z, len(risers), len(dogs)))
    # spawner de perros (plantilla, uno para todo el mapa), junto al de zombis
    new += ent(DOG_SPAWNER_KV[:1] + [('origin', '%s %s %s' % (fm(spawn_c[0]), fm(spawn_c[1] - 120), fm(spawn_c[2] + 16))), ('angles', '0 90 0')] + DOG_SPAWNER_KV[1:])

    new.append(E_ENTS)
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += new + ['']

    for r in rep:
        print('[FASE2]', r)
    if not a.dry_run:
        with open(MAP_PATH, 'w', encoding='utf-8', newline='') as fh:
            fh.write(doc.text().replace('\n', nl))
        print('[MAP] actualizado: %s' % MAP_PATH)


if __name__ == '__main__':
    main()
