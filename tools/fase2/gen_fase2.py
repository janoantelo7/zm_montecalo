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
  f) Perks (Quick Revive, Jugg, Speed, Double Tap 2, Stamin-Up nueva) pegadas a paredes
     ("wall": true en fase2_config.json, ver wall_spot), PaP en abierto (compuerta Fase 3),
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
sys.path.insert(0, os.path.join(REPO, 'tools', 'entorno'))
import zonelib as ZL                     # noqa: E402
import gen_bar_interior as BAR           # noqa: E402
from gen_bridge import (                 # noqa: E402
    BRIDGE_AXIS,
    BRIDGE_DECK_U0,
    BRIDGE_DECK_U1,
    BRIDGE_WEST_U,
    BRIDGE_EAST_U,
    BRIDGE_DECK_THICK,
    deck_z as bridge_deck_z,
)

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

BRIDGE_DECK_U = (BRIDGE_DECK_U0, BRIDGE_EAST_U)  # tramo del puente que pertenece a start_zone (tablero + rampa este)
BRIDGE_DECK_Z = bridge_deck_z(BRIDGE_DECK_U0)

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


def wall_spot(grid, zmask, target, dmin=24.0, dmax=40.0, front=160.0, avoid=()):
    """Sitio pegado a una pared para una maquina (perk): a dmin..dmax u. de la barrera
    mas cercana, dentro de su zona, con al menos `front` u. libres delante (para no
    estrechar el paso ni el NavMesh) y lejos de los puntos `avoid` [(x, y, r)].
    Devuelve (x, y, face) con face = yaw que da la espalda a la pared."""
    allm = np.ones_like(grid.blk)
    ok = zmask & free_spots(grid, allm, dmin) & ~free_spots(grid, allm, dmax)
    js, is_ = np.nonzero(ok)
    if len(js) == 0:
        raise RuntimeError('sin sitio junto a pared')
    px = ZL.X0 + (is_ + .5) * ZL.C; py = ZL.Y0 + (js + .5) * ZL.C
    for k in np.argsort((px - target[0]) ** 2 + (py - target[1]) ** 2):
        x, y = float(px[k]), float(py[k])
        if any((x - ax) ** 2 + (y - ay) ** 2 < r * r for (ax, ay, r) in avoid):
            continue
        face = away_from_wall(grid, x, y)
        if face is None:
            continue
        fx, fy = math.cos(math.radians(face)), math.sin(math.radians(face))
        clear = True
        for s in range(8, int(front) + 1, 8):
            j, i = ZL.cell(x + fx * s, y + fy * s)
            if not (0 <= j < ZL.NY and 0 <= i < ZL.NX) or grid.blk[j, i]:
                clear = False; break
        if clear:
            return x, y, face
    raise RuntimeError('sin sitio junto a pared con %s u. libres delante' % front)


def perk_avoid(placed, door_pts):
    """Puntos a evitar al colocar una perk: otras maquinas (120 u.) y puertas (140 u.)."""
    return [(x, y, 120.0) for (x, y) in placed] + [(x, y, 140.0) for (x, y) in door_pts]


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
            deck_us = []
            for x in np.linspace(x0, x1, 5):
                for y in np.linspace(y0, y1, 5):
                    if under_deck(x, y):
                        dx_, dy_ = x - BRIDGE_AXIS[0], y - BRIDGE_AXIS[1]
                        deck_us.append(dx_ * bx + dy_ * by)
            if deck_us:
                zhi = min(zhi, bridge_deck_z(min(deck_us)) - 24)
            vol_brushes[z].append(brush(aabb(x0, y0, x1, y1, round(zlo), round(zhi)), 'volume', layer=LAYER))
    # tablero del puente -> start_zone (rodajas en caja siguiendo la pendiente real)
    u = BRIDGE_DECK_U[0]
    while u < BRIDGE_DECK_U[1]:
        u2 = min(u + 64, BRIDGE_DECK_U[1]); pts = []
        for uu in (u, u2):
            for ww in (-42, 42):
                pts.append((BRIDGE_AXIS[0] + uu * bx - ww * by, BRIDGE_AXIS[1] + uu * by + ww * bx))
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        zlo_s = min(bridge_deck_z(u), bridge_deck_z(u2)) - 23
        zhi_s = max(bridge_deck_z(u), bridge_deck_z(u2)) + 200
        vol_brushes['start_zone'].append(brush(aabb(min(xs), min(ys), max(xs), max(ys), round(zlo_s), round(zhi_s)), 'volume', layer=LAYER))
        u = u2
    rep.append('volumenes: ' + ', '.join('%s %d' % (z, len(vol_brushes[z])) for z in zones))

    # c2) sellos y clips de curvas nativas (en el worldspawn)
    seal_lines = [B_SEALS]
    seal_visuals = []
    for c in CFG['cuts']:
        if c['kind'] != 'seal':
            continue
        A, B = extend(c['a'], c['b'], 20)
        zs = [zgr(grid, A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t) for t in np.linspace(0, 1, 9)]
        z_top = max(zs) + 180
        # Fase 2.5: los sellos bajo el puente NUNCA pueden superar la cara inferior del tablero
        if c.get('under_bridge') or any(under_deck(p[0], p[1]) for p in (A, B, ((A[0]+B[0])/2, (A[1]+B[1])/2))):
            u_min = min(((p[0] - BRIDGE_AXIS[0]) * bx + (p[1] - BRIDGE_AXIS[1]) * by) for p in (A, B, ((A[0]+B[0])/2, (A[1]+B[1])/2)))
            z_top = min(z_top, bridge_deck_z(u_min) - BRIDGE_DECK_THICK)
        seal_lines += brush(oriented_box(A, B, 8, min(zs) - 32, z_top), 'clip', comment='fase2_sello %s' % c['label'])
        # Modelo visual real en el sello para que no sea un muro invisible
        if c.get('model'):
            sa, sb = c['a'], c['b']
            L = math.hypot(sb[0] - sa[0], sb[1] - sa[1])
            step = c.get('step', 96)
            n = max(1, int(math.ceil(L / step)))
            yaw = yaw_of(sb[0] - sa[0], sb[1] - sa[1])
            for k in range(n):
                t = (k + 0.5) / n
                px, py = sa[0] + (sb[0] - sa[0]) * t, sa[1] + (sb[1] - sa[1]) * t
                pz = zgr(grid, px, py)
                seal_visuals += ent([
                    ('classname', 'misc_model'), ('model', c['model']),
                    ('origin', '%s %s %s' % (fm(px), fm(py), fm(pz))),
                    ('angles', '0 %s 0' % fm(yaw)),
                    ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
                    ('modelscale', '1'), ('static', '1'),
                ])

    # Fase 2.5 (Opcion B): curvas de barreras de hormigon + pilas de neumaticos nativos BO3
    curve_visuals = []
    for cv in CFG.get('native_curves', []):
        pts = cv['points']
        b_model = cv.get('barrier_model', 'p7_barricade_concrete_modular_01')
        b_step = cv.get('barrier_step', 96)
        t_model = cv.get('tire_model', 'p7_tire_rubber_worn')
        t_step = cv.get('tire_step', 44)
        t_from = cv.get('tire_from_seg', 0)
        t_stacks = cv.get('tire_stacks', 3)
        for seg_i in range(len(pts) - 1):
            sa, sb = pts[seg_i], pts[seg_i + 1]
            L = math.hypot(sb[0] - sa[0], sb[1] - sa[1])
            if L < 4:
                continue
            ux, uy = (sb[0] - sa[0]) / L, (sb[1] - sa[1]) / L
            yaw = yaw_of(ux, uy)
            # Clip solido para el segmento de la curva (colision + NavMesh limpios)
            zs = [zgr(grid, sa[0] + (sb[0] - sa[0]) * t, sa[1] + (sb[1] - sa[1]) * t) for t in np.linspace(0, 1, 5)]
            ea, eb = extend(sa, sb, 12)
            seal_lines += brush(oriented_box(ea, eb, 18, min(zs) - 24, max(zs) + 96), 'clip',
                                comment='fase2_curva %s_%d' % (cv['label'], seg_i))
            # Barreras de hormigon a lo largo del segmento
            nb = max(1, int(math.ceil(L / b_step)))
            for k in range(nb):
                t = (k + 0.5) / nb
                px, py = sa[0] + (sb[0] - sa[0]) * t, sa[1] + (sb[1] - sa[1]) * t
                pz = zgr(grid, px, py)
                curve_visuals += ent([
                    ('classname', 'misc_model'), ('model', b_model),
                    ('origin', '%s %s %s' % (fm(px), fm(py), fm(pz))),
                    ('angles', '0 %s 0' % fm(yaw)),
                    ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
                    ('modelscale', '1'), ('static', '1'),
                ])
            # Pilas de neumaticos en el tramo curvo / vertice
            if seg_i >= t_from:
                nt = max(1, int(math.ceil(L / t_step)))
                # desplazar ligeramente hacia fuera de la pista interior (lado izquierdo del recorrido E->O)
                nx_, ny_ = -uy * 16.0, ux * 16.0
                for k in range(nt):
                    t = (k + 0.5) / nt
                    px, py = sa[0] + (sb[0] - sa[0]) * t + nx_, sa[1] + (sb[1] - sa[1]) * t + ny_
                    pz = zgr(grid, px, py)
                    for st in range(t_stacks):
                        curve_visuals += ent([
                            ('classname', 'misc_model'), ('model', t_model),
                            ('origin', '%s %s %s' % (fm(px), fm(py), fm(pz + st * 14.0))),
                            ('angles', '0 %d 0' % random.randint(0, 359)),
                            ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
                            ('modelscale', '1'), ('static', '1'),
                        ])
        rep.append('curva nativa %s: %d tramos' % (cv['label'], len(pts) - 1))

    # Marcos visuales de las 3 barricadas reparables (en worldspawn, contents detail para no interferir con traverse/NavMesh)
    for c in CFG['cuts']:
        if c['kind'] != 'barricade':
            continue
        sa, sb = c['a'], c['b']
        mx, my = (sa[0] + sb[0]) / 2.0, (sa[1] + sb[1]) / 2.0
        mz = zgr(grid, mx, my)
        L = math.hypot(sb[0] - sa[0], sb[1] - sa[1])
        ux, uy = (sb[0] - sa[0]) / L, (sb[1] - sa[1]) / L
        # Dos postes laterales (10 u ancho cada uno) + alfeizar bajo (0..34 u) + dintel (98..112 u)
        p_l0, p_l1 = (mx - ux * 52, my - uy * 52), (mx - ux * 40, my - uy * 40)
        p_r0, p_r1 = (mx + ux * 40, my + uy * 40), (mx + ux * 52, my + uy * 52)
        p_s0, p_s1 = (mx - ux * 42, my - uy * 42), (mx + ux * 42, my + uy * 42)
        for tag, qa, qb, bz0, bz1 in (
            ('poste_izq', p_l0, p_l1, mz - 16, mz + 112),
            ('poste_der', p_r0, p_r1, mz - 16, mz + 112),
            ('alfeizar', p_s0, p_s1, mz - 16, mz + 34),
            ('dintel', p_s0, p_s1, mz + 98, mz + 112),
        ):
            br = brush(oriented_box(qa, qb, 5, bz0, bz1), 'core_wood_dark',
                       comment='fase2_barricade_%s_%s' % (c['label'], tag))
            # Marcar como detail para que no interfiera con el traverse del prefab (despues de layer)
            br.insert(4, '  contents detail;')
            seal_lines += br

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
    new += seal_visuals
    new += curve_visuals
    for z in zones:
        new += ent([('classname', 'info_volume'), ('script_noteworthy', 'player_volume'), ('target', z + '_spawners'),
                    ('targetname', z), ('layer_note', 'fase2')], vol_brushes[z])
    # quitar el kv inventado (Radiant no lo necesita)
    new = [l for l in new if not l.startswith('"layer_note"')]

    # d0) ventanas / barricadas reparables (Fase 2.5)
    barricade_count = 0
    for c in CFG['cuts']:
        if c['kind'] != 'barricade':
            continue
        sa, sb = c['a'], c['b']
        mx, my = (sa[0] + sb[0]) / 2.0, (sa[1] + sb[1]) / 2.0
        mz = zgr(grid, mx, my)
        byaw = c['yaw']
        sstr = c.get('script_string', 'start_south_barricades')
        new += ent([
            ('classname', 'misc_prefab'),
            ('model', '_prefabs/zm/zm_core/barricade_reciever_wood.map'),
            ('origin', '%s %s %s' % (fm(mx), fm(my), fm(mz))),
            ('angles', '0 %s 0' % fm(byaw)),
            ('script_string', sstr),
        ])
        # Spawner exterior de zombis detras de la barricada (+Y local = exterior, cerca para terreno suave)
        ex = -math.sin(math.radians(byaw))
        ey = math.cos(math.radians(byaw))
        rx, ry = mx + ex * 90.0, my + ey * 90.0
        rz = zgr(grid, rx, ry)
        new += ent([
            ('classname', 'script_struct'),
            ('origin', '%s %s %s' % (fm(rx), fm(ry), fm(rz))),
            ('angles', '0 %s 0' % fm((byaw - 90) % 360)),
            ('script_noteworthy', 'riser_location'),
            ('script_string', sstr),
            ('targetname', 'start_zone_spawners'),
            ('_color', '0 1 0'),
        ])
        barricade_count += 1
    if barricade_count:
        rep.append('barricadas reparables: %d ventanas + %d risers exteriores' % (barricade_count, barricade_count))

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
        st = CFG.get('debris_style', {})
        model = st.get('model', DEBRIS_MODEL)
        step = st.get('step_by_label', {}).get(label, st.get('step', DEBRIS_STEP))   # puente: una sola pila
        layers = st.get('layers', 1); lh = st.get('layer_h', 0)
        n = max(1, int(math.ceil(L / step)))
        # el lado largo del modelo sigue la linea de la puerta: el frente mira a los dos lados
        yaw = (yaw_of(ux, uy) + st.get('yaw_off', 0)) % 360
        for (k, h) in [(k, h) for h in range(layers) for k in range(n)]:
            t = (k + .5) / n; px, py = A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t
            if h % 2:   # fila de arriba un poco desplazada, como un muro de sacos
                px += ux * step * 0.25; py += uy * step * 0.25
            pz = zbase_fn(px, py) + h * lh
            fly = '%s_fly_%d_%d' % (name, k, h)
            out += ent([('classname', 'script_model'), ('DYNAMICPATH', '1'), ('model', model),
                        ('origin', '%s %s %s' % (fm(px), fm(py), fm(pz))), ('angles', '0 %s 0' % fm((yaw + random.uniform(-4, 4)) % 360)),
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
    if 'bridge_door' in CFG:
        bd = CFG['bridge_door']
        cu = bd['u']; px0, py0 = BRIDGE_AXIS[0] + cu * bx, BRIDGE_AXIS[1] + cu * by
        A = (px0 + 52 * by, py0 - 52 * bx); B = (px0 - 52 * by, py0 + 52 * bx)
        new += add_debris(bd['label'], A, B, lambda x, y: bridge_deck_z(cu), bd['flag'], bd['cost'])
        rep.append('puerta %s (puente): %s %s pts' % (bd['label'], bd['flag'], bd['cost']))
    elif 'bridge_power_gates' in CFG:
        bpg = CFG['bridge_power_gates']
        sink = float(bpg.get('sink', 84.0))
        gh = float(bpg.get('height', 74.0))
        gmodel = bpg.get('model', 'mc_env_bridge_gate')
        vec = '0 0 %s' % fm(-sink)
        for side_lbl, cu, yaw_add in (('oeste', float(bpg['west_u']), 180.0), ('este', float(bpg['east_u']), 0.0)):
            px0, py0 = BRIDGE_AXIS[0] + cu * bx, BRIDGE_AXIS[1] + cu * by
            pz0 = bridge_deck_z(cu)
            A = (px0 + 40 * by, py0 - 40 * bx)
            B = (px0 - 40 * by, py0 + 40 * bx)
            door_pts.append((px0, py0))
            yaw = (BRIDGE_AXIS[2] + yaw_add) % 360.0
            new += ent([('classname', 'script_brushmodel'), ('DYNAMICPATH', '1'), ('targetname', 'bridge_power_gate'),
                        ('script_vector', vec), ('spawnflags', '1')],
                       [brush(oriented_box(A, B, 8, pz0 - 8, pz0 + gh), 'clip', layer=LAYER)])
            new += ent([('classname', 'script_model'), ('model', gmodel), ('targetname', 'bridge_power_gate'),
                        ('script_vector', vec), ('origin', '%s %s %s' % (fm(px0), fm(py0), fm(pz0))),
                        ('angles', '0 %s 0' % fm(yaw)), ('client_server', 'ServerSide'),
                        ('modelscale', '1'), ('shadow_casting', '1')])
            new += ent([('classname', 'trigger_use'), ('targetname', 'bridge_power_hint'),
                        ('cursorhint', 'HINT_NOICON')],
                       [brush(oriented_box(A, B, 68, pz0 - 8, pz0 + gh + 8), 'trigger', layer=LAYER)])
            rep.append('compuerta electrica puente (%s): u=%s z=%s -> baja %s u.' % (side_lbl, fm(cu), fm(pz0), fm(sink)))

    # f) perks y PaP
    placed = []
    for g, p in CFG['perks'].items():
        if p.get('fixed_pos'):
            x, y, z = p['fixed_pos']
            yaw = float(p.get('fixed_yaw', 0.0)) % 360
        else:
            zmask = masks[p['zone']]
            if p.get('wall'):
                # pegada a una pared, de espaldas a ella (ver wall_spot)
                x, y, face = wall_spot(grid, zmask, p['target'], avoid=perk_avoid(placed, door_pts))
            else:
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
