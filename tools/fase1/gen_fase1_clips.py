"""
gen_fase1_clips.py  (Fase 1 - colisiones clip de boxes, puente y barreras)
=========================================================================
Genera brushes `clip` convexos y simples a partir de la geometria REAL de los
XModels exportados (`model_export/zm_montecalo/**.XMODEL_BIN`) y los inyecta en
`<BO3_ROOT>/map_source/zm/zm_montecalo.map`, capa `000_Global/01_Colisiones_Clip`.

Metodo (sin Blender, solo Python):
  1. Lee los triangulos del XModel (tools/bar_interior/xbin_mesh.py).
  2. Los rasteriza en planta en celdas de CELL unidades (z min / z max por celda).
     Por modelo se puede ignorar lo que esta por encima de `zcut` (techos de
     carpas, tablero del puente...) para no cerrar pasillos.
  3. Agrupa celdas conexas y las parte recursivamente hasta que cada trozo
     llena >= FILL de su rectangulo orientado minimo; cada trozo = 1 brush
     prisma (4 caras verticales + suelo + techo). Asi un muro curvo de
     neumaticos queda como una cadena de brushes orientados, sin escalones.
  4. Solo se emiten trozos dentro del area jugable (muros perimetrales).

Idempotente: reemplaza el bloque entre BEGIN/END_AUTO_MONTECALO_FASE1_CLIPS.
Con --dry-run solo informa y genera una vista previa PNG.

Uso (PowerShell, Python de Blender porque el de la Store no funciona):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase1\\gen_fase1_clips.py [--dry-run] [--bridge blocked|walkable]
"""
import os, sys, re, json, math, zlib, struct, argparse, collections

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3_ROOT = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'entorno'))
from xbin_mesh import parse  # noqa: E402
from place_kerbs import terrain_grid, ground_z  # noqa: E402
from gen_bridge import (  # noqa: E402
    BRIDGE_AXIS,
    BRIDGE_HALF_W,
    BRIDGE_DECK_U0,
    BRIDGE_DECK_U1,
    BRIDGE_WEST_U,
    BRIDGE_EAST_U,
    BRIDGE_DECK_THICK,
    BRIDGE_RAIL_H,
    BRIDGE_PILLAR_U,
    BRIDGE_PROFILE,
    deck_z as bridge_deck_z,
)

MAP_PATH = os.path.join(BO3_ROOT, 'map_source', 'zm', 'zm_montecalo.map')
MODEL_DIR = os.path.join(BO3_ROOT, 'model_export', 'zm_montecalo')
LAYER = '000_Global/01_Colisiones_Clip'
BEGIN = '// === BEGIN_AUTO_MONTECALO_FASE1_CLIPS ==='
END = '// === END_AUTO_MONTECALO_FASE1_CLIPS ==='

# Area jugable = interior de los muros clip perimetrales (incluye carretera perimetral Zona 5)
PLAY_X = (-2672.0, 2944.0)
PLAY_Y = (-2432.0, 448.0)

CELL = 8.0          # resolucion de la planta
FILL = 0.78         # relleno minimo del rectangulo orientado (Fase 2.5: evita muros invisibles en esquinas/curvas)
MIN_LONG = 28.0     # no partir trozos mas cortos que esto
MIN_THICK = 12.0    # grosor minimo del brush
THIN = 1.0          # grosor en planta (u.) por debajo del cual un triangulo se trata como vertical
PAD = 1.0           # holgura alrededor de la geometria
TOP_EXTRA = 48.0    # el clip sube por encima de la barrera (evita saltarla sin sobresalir de mas)
BOTTOM_EXTRA = 16.0
MIN_CELLS = 3       # ignora tornillos/detalles diminutos
BURIED_CLEARANCE = 2.5  # ignora celdas cuya geometria queda enterrada bajo 01_Suelo_Jugable (evita paredes invisibles)

# (modelo, carpeta, zcut) - zcut: ignora triangulos cuyo z minimo supera este valor
MODELS = [
    ('mc_bldg_box_west', '02_edificios', 230.0),   # patas + lona lateral, no el tejado
    ('mc_bldg_box_east', '02_edificios', 250.0),
    ('mc_barr_plastic_curves', '03_barreras', None),
    ('mc_barr_plastic_blocks', '03_barreras', None),
    ('mc_barr_plastic_chicane', '03_barreras', None),
    ('mc_barr_fence_a', '03_barreras', None),
    ('mc_barr_fence_b', '03_barreras', None),
    ('mc_barr_fence_c', '03_barreras', None),
    ('mc_barr_props_guardrails', '03_barreras', None),
    # Valla de madera (13-dic-2026, tools/entorno/gen_fence_wood.py): sustituye a la malla de mc_barr_fence_*
    ('mc_env_fence_wood_a', '05_entorno', None),
    ('mc_env_fence_wood_b', '05_entorno', None),
    ('mc_env_fence_wood_c', '05_entorno', None),
    # Valla a media altura entre carriles (24-dic-2026, tools/entorno/gen_fence_low.py)
    ('mc_env_fence_low', '05_entorno', None),
    # Hileras de neumaticos apilados (25-dic-2026, tools/entorno/gen_tyre_stacks.py)
    ('mc_env_tyre_stacks_sur', '05_entorno', None),
    ('mc_env_tyre_stacks_escapatoria', '05_entorno', None),
    ('mc_env_tyre_stacks_isleta_sur', '05_entorno', None),
    # Muros de neumaticos del circuito con el neumatico de BO3 (27-dic-2026, tyre_walls.json)
    ('mc_env_tyre_wall_curva_este', '05_entorno', None),
    ('mc_env_tyre_wall_recta_este', '05_entorno', None),
    ('mc_env_tyre_wall_oeste', '05_entorno', None),
    ('mc_env_tyre_wall_paddock_norte', '05_entorno', None),
    ('mc_env_tyre_wall_chicane', '05_entorno', None),
    ('mc_env_tyre_wall_oeste_medio', '05_entorno', None),
    ('mc_env_tyre_wall_paddock_sur', '05_entorno', None),
    ('mc_env_tyre_wall_oeste_corto', '05_entorno', None),
    ('mc_env_tyre_wall_curva_sur', '05_entorno', None),
    ('mc_env_tyre_wall_chicane_sur', '05_entorno', None),
    ('mc_env_tyre_wall_esquina_suroeste', '05_entorno', None),
]
# Barreras que bloquean al andar pero se pueden saltar (24-dic-2026, pedido por Alvaro). El clip deja de subir
# TOP_EXTRA y se queda a JUMP_TOP u. del suelo mas alto que pisa: por encima del escalon que se sube andando
# (18 u.) y por debajo del salto (39 u.). Solo entran los trozos con el centro a menos de JUMP_RADIUS del eje.
JUMP_TOP = 22.0
JUMP_MIN, JUMP_MAX = 19.0, 34.0
JUMP_RADIUS = 14.0
JUMPABLE = {
    # 1WALL al oeste de la carpa oeste: del extremo libre a la esquina de la carpa
    'mc_barr_plastic_curves': [[(-186, -859), (-108, -862), (-30, -865), (40, -868), (130, -873)]],
}
# Despeje frontal ante cada arma de pared (misc_prefab spawnable_weapon_*): el unitrigger nativo de BO3
# (_zm_weapons.gsc) solo tiene ~24-27 u. de alcance y 6-8 u. de fondo. Los clips de vallas/casetas sobresalian
# +8..+23 u. delante de la tiza (por la rejilla de 8 u. y la base de mc_barr_fence_*), bloqueando la compra.
WALLBUY_HALF_U = 40.0   # ancho libre a cada lado del centro de la tiza (80 u. total)
WALLBUY_T_MAX = -0.5    # plano frontal maximo del clip (a ras por detras de la tiza, como en el Bar)
WALLBUY_T_FAR = 48.0    # profundidad maxima del bolsillo frontal (no toca barreras al otro lado)
BRIDGE = {
    # bloqueado: rampas + pilar central con clip; se pasa solo por debajo
    'blocked': ('mc_bldg_bridge', '02_edificios', 235.0),
    # transitable: solo el pilar central (las rampas usan la colision del modelo)
    'walkable': ('mc_bldg_bridge', '02_edificios', 200.0),
}


# ---------------------------------------------------------------- geometria
def hull(points):
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts
    def cr(o, a, b):
        return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def min_rect(points):
    """Rectangulo orientado de area minima: (area, ang, (umin,umax,vmin,vmax))."""
    h = hull(points)
    if len(h) < 3:
        h = list(points)
    best = None
    n = len(h)
    angs = set()
    for i in range(n):
        a = h[i]; b = h[(i+1) % n]
        angs.add(round(math.atan2(b[1]-a[1], b[0]-a[0]) % (math.pi/2), 6))
    angs.add(0.0)
    for ang in angs:
        c, s = math.cos(ang), math.sin(ang)
        us = [p[0]*c + p[1]*s for p in h]
        vs = [-p[0]*s + p[1]*c for p in h]
        r = (min(us), max(us), min(vs), max(vs))
        area = (r[1]-r[0]) * (r[3]-r[2])
        if best is None or area < best[0]:
            best = (area, ang, r)
    return best


def raster(v, t, zcut, model_name=None, tgrid=None):
    cells = {}
    for idx, o, m in t:
        if max(idx) >= len(v):
            continue
        P = [v[i] for i in idx]
        zmin = min(p[2] for p in P); zmax = max(p[2] for p in P)
        if zcut is not None and zmin > zcut:
            continue
        xs = [p[0] for p in P]; ys = [p[1] for p in P]
        # Carpas del Paddock: ignorar cualquier triangulo aereo (cenefas, vigas, techo) respecto al suelo
        # local para que nunca aparezcan clips invisibles bloqueando el paso por dentro.
        if model_name in ('mc_bldg_box_west', 'mc_bldg_box_east') and tgrid is not None:
            mx = sum(xs) / 3.0; my = sum(ys) / 3.0
            gz_tri = float(ground_z(tgrid[0], tgrid[1], tgrid[2], mx, my))
            if zmin > gz_tri + 45.0:
                continue
        # Fase 2.5: pantalla/arco de meta sobre la pista (mc_barr_props_guardrails, X 1310..1435, Y -1680..-1385):
        # ignorar el travesano aereo (zmin >= 255) para que solo los dos postes laterales tengan clip
        # y el jugador pueda pasar de pie sin agacharse por debajo de la pantalla.
        if model_name == 'mc_barr_props_guardrails' and zmin >= 255.0:
            mx = sum(xs) / 3.0; my = sum(ys) / 3.0
            if 1310.0 <= mx <= 1435.0 and -1680.0 <= my <= -1385.0:
                continue
        i0, i1 = int(math.floor(min(xs)/CELL)), int(math.floor(max(xs)/CELL))
        j0, j1 = int(math.floor(min(ys)/CELL)), int(math.floor(max(ys)/CELL))
        area = (xs[1]-xs[0])*(ys[2]-ys[0]) - (ys[1]-ys[0])*(xs[2]-xs[0])
        L = [math.hypot(xs[(k+1) % 3]-xs[k], ys[(k+1) % 3]-ys[k]) for k in range(3)]
        lmax = max(L)
        small = (i1-i0) <= 1 and (j1-j0) <= 1
        if not small and abs(area) < THIN * lmax:
            # Triangulo vertical (pano de valla): en planta es una linea. Marcar solo las celdas que pisa la
            # linea y no su caja alineada a los ejes, que en vallas diagonales metia muros invisibles en pista.
            k = L.index(lmax)
            n = int(math.ceil(lmax / (CELL * 0.25)))
            for q in range(n + 1):
                f = q / float(n)
                c = (int(math.floor((xs[k] + (xs[(k+1) % 3]-xs[k])*f)/CELL)),
                     int(math.floor((ys[k] + (ys[(k+1) % 3]-ys[k])*f)/CELL)))
                z = cells.get(c)
                if z is None:
                    cells[c] = [zmin, zmax]
                else:
                    z[0] = min(z[0], zmin); z[1] = max(z[1], zmax)
            continue
        for i in range(i0, i1+1):
            for j in range(j0, j1+1):
                hit = False
                if small:
                    hit = True  # triangulo pequeno: marca su caja
                else:
                    px, py = (i+0.5)*CELL, (j+0.5)*CELL
                    # punto dentro, o celda tocada por una arista (tolerancia media celda)
                    def ed(ax, ay, bx, by):
                        return (bx-ax)*(py-ay) - (by-ay)*(px-ax)
                    w = [ed(xs[0], ys[0], xs[1], ys[1]), ed(xs[1], ys[1], xs[2], ys[2]), ed(xs[2], ys[2], xs[0], ys[0])]
                    # w_k = longitud_arista_k * distancia con signo -> tolerancia de 0.75 celdas
                    sg = 1.0 if area > 0 else -1.0
                    hit = all(sg * w[k] >= -0.75 * CELL * L[k] for k in range(3))
                if hit:
                    c = cells.get((i, j))
                    if c is None:
                        cells[(i, j)] = [zmin, zmax]
                    else:
                        c[0] = min(c[0], zmin); c[1] = max(c[1], zmax)
    return cells


def comps(cells):
    seen = set(); out = []
    for k in sorted(cells):
        if k in seen:
            continue
        stack = [k]; seen.add(k); g = []
        while stack:
            c = stack.pop(); g.append(c)
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    n = (c[0]+di, c[1]+dj)
                    if n in cells and n not in seen:
                        seen.add(n); stack.append(n)
        out.append(g)
    return out


def corners_of(g):
    pts = []
    for i, j in g:
        x0, y0 = i*CELL, j*CELL
        pts += [(x0, y0), (x0+CELL, y0), (x0, y0+CELL), (x0+CELL, y0+CELL)]
    return pts


def split(g, out, depth=0):
    area, ang, r = min_rect(corners_of(g))
    lu, lv = r[1]-r[0], r[3]-r[2]
    fill = len(g) * CELL * CELL / max(area, 1e-6)
    if fill >= FILL or max(lu, lv) <= MIN_LONG or len(g) <= 2 or depth > 40:
        out.append((g, ang, r)); return
    c, s = math.cos(ang), math.sin(ang)
    if lu >= lv:
        key = lambda q: ((q[0]+.5)*CELL)*c + ((q[1]+.5)*CELL)*s
    else:
        key = lambda q: -((q[0]+.5)*CELL)*s + ((q[1]+.5)*CELL)*c
    gs = sorted(g, key=key)
    mid = len(gs)//2
    # Cada mitad puede quedar en islas separadas: sin volver a agrupar, dos celdas sueltas y lejanas acababan
    # unidas por un unico brush que cruzaba la pista.
    for half in (gs[:mid], gs[mid:]):
        for isla in comps(set(half)):
            split(isla, out, depth+1)


def rect_corners(ang, r):
    u0, u1, v0, v1 = r
    u0 -= PAD; u1 += PAD; v0 -= PAD; v1 += PAD
    if u1-u0 < MIN_THICK:
        m = (u0+u1)/2; u0, u1 = m-MIN_THICK/2, m+MIN_THICK/2
    if v1-v0 < MIN_THICK:
        m = (v0+v1)/2; v0, v1 = m-MIN_THICK/2, m+MIN_THICK/2
    c, s = math.cos(ang), math.sin(ang)
    def w(u, vv):
        return (round(u*c - vv*s), round(u*s + vv*c))
    pts = [w(u0, v0), w(u1, v0), w(u1, v1), w(u0, v1)]
    # CCW visto desde arriba
    a2 = sum(pts[k][0]*pts[(k+1) % 4][1] - pts[(k+1) % 4][0]*pts[k][1] for k in range(4))
    if a2 < 0:
        pts.reverse()
    return pts


# ---------------------------------------------------------------- .map
def fm(x):
    return ('%.3f' % x).rstrip('0').rstrip('.')


def brush_text(idx, label, pts, z0, z1):
    guid = '{F1C1%04X-F5B1-11F1-9084-50BBB5EE4073}' % idx
    s = 'clip 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'
    P = lambda p, z: '( %s %s %s )' % (fm(p[0]), fm(p[1]), fm(z))
    c0, c1, c2, c3 = pts
    faces = [
        ' %s %s %s %s' % (P(c2, z0), P(c3, z0), P(c0, z0), s),   # suelo
        ' %s %s %s %s' % (P(c0, z1), P(c3, z1), P(c2, z1), s),   # techo
    ]
    for k in range(4):
        a, b = pts[k], pts[(k+1) % 4]
        faces.append(' %s %s %s %s' % (P(a, z1), P(b, z1), P(b, z0), s))
    return '\n'.join(['// fase1_clip %d (%s)' % (idx, label), '{', ' guid "%s"' % guid, ' layer "%s"' % LAYER] + faces + ['}'])


def clip_material_for(label):
    """Material tool de Radiant para el brush: pasarela metalica en el suelo del puente y metal en barandillas/pilar."""
    if label in ('puente_rampa_oeste', 'puente_tablero', 'puente_rampa_este'):
        return 'metal_clip_catwalk'
    if label in ('puente_barandilla', 'puente_pilar_central'):
        return 'metal_clip'
    return 'clip'


def poly_brush_text(idx, label, verts):
    """Brush convexo a partir de sus 2*N vertices (prisma de N caras con techo opcionalmente inclinado).
    verts: N de abajo + N de arriba, mismo orden CCW en planta. Cada cara se escribe
    con 3 puntos cuyo (p2-p1)x(p3-p1) apunta HACIA DENTRO (convencion del .map)."""
    guid = '{F1C1%04X-F5B1-11F1-9084-50BBB5EE4073}' % idx
    s = '%s 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0' % clip_material_for(label)
    n_v = len(verts) // 2
    b = verts[:n_v]; tp = verts[n_v:]
    cen = [sum(p[k] for p in verts) / float(2 * n_v) for k in range(3)]
    quads = [b, tp] + [[b[k], b[(k+1) % n_v], tp[(k+1) % n_v], tp[k]] for k in range(n_v)]
    out = ['// fase1_clip %d (%s)' % (idx, label), '{', ' guid "%s"' % guid, ' layer "%s"' % LAYER]
    for q in quads:
        p1, p2, p3 = q[0], q[1], q[2]
        u = [p2[k]-p1[k] for k in range(3)]; w = [p3[k]-p1[k] for k in range(3)]
        n = [u[1]*w[2]-u[2]*w[1], u[2]*w[0]-u[0]*w[2], u[0]*w[1]-u[1]*w[0]]
        if sum(n[k]*(cen[k]-p1[k]) for k in range(3)) < 0:
            p2, p3 = p3, p2
        out.append(' ( %s ) ( %s ) ( %s ) %s' % tuple([' '.join(fm(c) for c in p) for p in (p1, p2, p3)] + [s]))
    out.append('}')
    return '\n'.join(out)


def bridge_walkable_brushes():
    """Clips exactos para el puente inclinado regenerado por gen_bridge.py (sin leer el XMODEL local)."""
    cx, cy, a = BRIDGE_AXIS
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))

    def W(u, w, z):
        return (round(cx + u * c - w * s, 1), round(cy + u * s + w * c, 1), round(z, 1))

    res = []
    hw = BRIDGE_HALF_W
    dt = BRIDGE_DECK_THICK
    rh = BRIDGE_RAIL_H
    for u0, z0, u1, z1, label in BRIDGE_PROFILE:
        if label == 'puente_tablero':
            bot0, bot1 = z0 - dt, z1 - dt  # hueco 100% libre por debajo (85-107 u.)
        else:
            bot0 = bot1 = min(z0, z1) - 24.0  # rampa maciza hasta el suelo
        verts = [W(u0, -hw, bot0), W(u1, -hw, bot1), W(u1, hw, bot1), W(u0, hw, bot0),
                 W(u0, -hw, z0), W(u1, -hw, z1), W(u1, hw, z1), W(u0, hw, z0)]
        res.append((label, verts))
        # Barandillas continuas siguiendo la pendiente del tablero y ambas escaleras
        for side in (-1, 1):
            w0, w1 = sorted((side * hw, side * (hw + 6.0)))
            zb0, zb1 = z0 - dt, z1 - dt
            zt0, zt1 = z0 + rh, z1 + rh
            res.append(('puente_barandilla', [W(u0, w0, zb0), W(u1, w0, zb1), W(u1, w1, zb1), W(u0, w1, zb0),
                                              W(u0, w0, zt0), W(u1, w0, zt1), W(u1, w1, zt1), W(u0, w1, zt0)]))
    # Pilar central pesado (u=BRIDGE_PILLAR_U, tope bajo la cara inferior del tablero)
    pu = BRIDGE_PILLAR_U
    pz_top = bridge_deck_z(pu) - dt
    res.append(('puente_pilar_central', [W(pu - 7.0, -7.0, 155.0), W(pu + 7.0, -7.0, 155.0),
                                         W(pu + 7.0, 7.0, 155.0), W(pu - 7.0, 7.0, 155.0),
                                         W(pu - 7.0, -7.0, pz_top), W(pu + 7.0, -7.0, pz_top),
                                         W(pu + 7.0, 7.0, pz_top), W(pu - 7.0, 7.0, pz_top)]))
    return res


def jump_top(name, pts, cx, cy, tgrid):
    """Techo del clip si el trozo es de una barrera saltable; None si no lo es."""
    for axis in JUMPABLE.get(name, []):
        for (ax, ay), (bx, by) in zip(axis, axis[1:]):
            dx, dy = bx - ax, by - ay
            k = max(0.0, min(1.0, ((cx - ax) * dx + (cy - ay) * dy) / (dx * dx + dy * dy)))
            if math.hypot(ax + k * dx - cx, ay + k * dy - cy) > JUMP_RADIUS:
                continue
            # suelo junto a los dos lados del trozo (el jugador llega hasta 15 u. del clip)
            x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
            y0, y1 = min(p[1] for p in pts) - 15, max(p[1] for p in pts) + 15
            gs = [float(ground_z(tgrid[0], tgrid[1], tgrid[2], x0 + (x1 - x0) * i / 8.0, y0 + (y1 - y0) * j / 4.0))
                  for i in range(9) for j in range(5)]
            top = math.ceil(max(gs) + JUMP_TOP)
            if top - max(gs) < JUMP_MIN or top - min(gs) > JUMP_MAX:
                raise SystemExit('[CLIP] barrera saltable en (%.0f, %.0f): %.0f-%.0f u. sobre el suelo, fuera de %d-%d'
                                 % (cx, cy, top - max(gs), top - min(gs), JUMP_MIN, JUMP_MAX))
            print('[CLIP] saltable (%.0f, %.0f): %.1f-%.1f u. sobre el suelo' % (cx, cy, top - max(gs), top - min(gs)))
            return top
    return None


def window_openings():
    """Huecos de las ventanas con `keep_walls` (fase2_config.json): el muro de hormigon sigue visible bajo el
    alfeizar, pero su clip (que sube TOP_EXTRA) taparia la entrada. El marco ya tiene sus propios clips."""
    with open(os.path.join(REPO, 'tools', 'fase2', 'fase2_config.json'), encoding='utf-8-sig') as fh:
        cuts = json.load(fh)['cuts']
    out = []
    for c in cuts:
        if c.get('keep_walls'):
            (ax, ay), (bx, by) = c['a'], c['b']
            L = math.hypot(bx - ax, by - ay)
            out.append((ax, ay, (bx - ax) / L, (by - ay) / L, L, float(c['breach'])))
    return out


def in_window(x, y, wins):
    for ax, ay, ux, uy, L, d in wins:
        s = (x - ax) * ux + (y - ay) * uy
        if 0.0 <= s <= L and abs((y - ay) * ux - (x - ax) * uy) <= d:
            return True
    return False


def wallbuy_pockets(map_text):
    """Extrae (nombre, ox, oy, oz, ux, uy, nx, ny) de cada arma de pared del .map
    (tanto prefabs `spawnable_weapon_*` como `script_struct` directos `weapon_upgrade`).
    +X local = (ux, uy) a lo largo de la pared; +Y local = (nx, ny) hacia el jugador."""
    out = []
    depth = 0
    cur = []
    for ln in map_text.split('\n'):
        s = ln.strip()
        if s == '{':
            if depth == 0:
                cur = []
            depth += 1
        elif s == '}':
            depth -= 1
            if depth == 0:
                et = '\n'.join(cur)
                if 'spawnable_weapon_' in et or '"weapon_upgrade"' in et:
                    kv = dict(re.findall(r'"([^"]+)" "([^"]+)"', et))
                    if kv.get('classname') == 'misc_prefab' and 'origin' in kv and 'spawnable_weapon_' in kv.get('model', ''):
                        ox, oy, oz = [float(c) for c in kv['origin'].split()]
                        yaw = float(kv.get('angles', '0 0 0').split()[1])
                        r = math.radians(yaw)
                        out.append((os.path.basename(kv['model']),
                                    ox, oy, oz, math.cos(r), math.sin(r), -math.sin(r), math.cos(r)))
                    elif kv.get('classname') == 'script_struct' and kv.get('targetname') == 'weapon_upgrade' and 'origin' in kv:
                        ox, oy, oz = [float(c) for c in kv['origin'].split()]
                        yaw = float(kv.get('angles', '0 0 0').split()[1])
                        r = math.radians(yaw)
                        out.append(('weapon_upgrade_' + kv.get('zombie_weapon_upgrade', 'custom'),
                                    ox, oy, oz - 56.0, math.cos(r), math.sin(r), -math.sin(r), math.cos(r)))
        elif depth == 1:
            cur.append(ln)
    return out


def _poly_area(pts):
    n = len(pts)
    if n < 3:
        return 0.0
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))


def _clip_halfplane(pts, fn):
    """Recorta un poligono 2D convexo conservando los puntos con fn(x, y) <= 0."""
    if not pts:
        return []
    out = []
    n = len(pts)
    for i in range(n):
        a = pts[i]; b = pts[(i + 1) % n]
        da = fn(a[0], a[1]); db = fn(b[0], b[1])
        ia = da <= 1e-6; ib = db <= 1e-6
        if ia:
            out.append(a)
        if ia != ib:
            f = da / (da - db)
            out.append((a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
    return out


def _clean_poly(pts):
    """Elimina vertices duplicados o colineales, asegura CCW y descarta astillas degeneradas."""
    if len(pts) < 3:
        return None
    pts = [(round(p[0], 1), round(p[1], 1)) for p in pts]
    dedup = []
    for p in pts:
        if not dedup or math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) >= 0.4:
            dedup.append(p)
    if len(dedup) >= 2 and math.hypot(dedup[0][0] - dedup[-1][0], dedup[0][1] - dedup[-1][1]) < 0.4:
        dedup.pop()
    if len(dedup) < 3:
        return None
    if _poly_area(dedup) < 0:
        dedup.reverse()
    # Quitar vertices casi colineales para evitar planos degenerados en cod2map64
    res = []
    n = len(dedup)
    for i in range(n):
        a = dedup[(i - 1) % n]; b = dedup[i]; c = dedup[(i + 1) % n]
        la = math.hypot(b[0] - a[0], b[1] - a[1])
        lb = math.hypot(c[0] - b[0], c[1] - b[1])
        cr = abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
        if la > 0.4 and lb > 0.4 and cr > 0.05 * la * lb:
            res.append(b)
    if len(res) < 3:
        return None
    area = _poly_area(res)
    perim = sum(math.hypot(res[(i + 1) % len(res)][0] - res[i][0],
                           res[(i + 1) % len(res)][1] - res[i][1]) for i in range(len(res)))
    # Descartar astillas finas (< 1.5 u. de grosor medio o < 8 u^2 de area)
    if area < 8.0 or (2.0 * area / max(perim, 1e-6)) < 0.8:
        return None
    return res


def trim_wallbuy_pockets(brushes, map_text):
    """Recorta cualquier clip que invada el bolsillo frontal de un arma de pared
    (|u| <= WALLBUY_HALF_U, WALLBUY_T_MAX < t < WALLBUY_T_FAR), manteniendo intacto
    el clip solido por detras (t <= WALLBUY_T_MAX) y a ambos lados."""
    pockets = wallbuy_pockets(map_text)
    if not pockets:
        return brushes, 0
    trimmed = 0
    cur = brushes
    for wname, ox, oy, oz, ux, uy, nx, ny in pockets:
        u_of = lambda x, y, ox=ox, oy=oy, ux=ux, uy=uy: (x - ox) * ux + (y - oy) * uy
        t_of = lambda x, y, ox=ox, oy=oy, nx=nx, ny=ny: (x - ox) * nx + (y - oy) * ny
        nxt = []
        hits = 0
        for name, verts in cur:
            n_v = len(verts) // 2
            z0 = verts[0][2]; z1 = verts[n_v][2]
            if z1 < oz - 8.0 or z0 > oz + 76.0:
                nxt.append((name, verts))
                continue
            poly = [(p[0], p[1]) for p in verts[:n_v]]
            # Comprobar si el poligono entra realmente en el bolsillo frontal
            p_in = _clip_halfplane(poly, lambda x, y: -WALLBUY_HALF_U - u_of(x, y))
            p_in = _clip_halfplane(p_in, lambda x, y: u_of(x, y) - WALLBUY_HALF_U)
            p_in = _clip_halfplane(p_in, lambda x, y: WALLBUY_T_MAX - t_of(x, y))
            p_in = _clip_halfplane(p_in, lambda x, y: t_of(x, y) - WALLBUY_T_FAR)
            if _poly_area(p_in) < 0.5:
                nxt.append((name, verts))
                continue
            hits += 1
            trimmed += 1
            # Particion convexa exacta de poly \ pocket en hasta 4 trozos disjuntos
            p_left = _clip_halfplane(poly, lambda x, y: u_of(x, y) + WALLBUY_HALF_U)
            p_right = _clip_halfplane(poly, lambda x, y: WALLBUY_HALF_U - u_of(x, y))
            p_mid = _clip_halfplane(poly, lambda x, y: -WALLBUY_HALF_U - u_of(x, y))
            p_mid = _clip_halfplane(p_mid, lambda x, y: u_of(x, y) - WALLBUY_HALF_U)
            p_back = _clip_halfplane(p_mid, lambda x, y: t_of(x, y) - WALLBUY_T_MAX)
            p_far = _clip_halfplane(p_mid, lambda x, y: WALLBUY_T_FAR - t_of(x, y))
            for piece in (p_left, p_right, p_back, p_far):
                cp = _clean_poly(piece)
                if cp is not None:
                    nxt.append((name, [(p[0], p[1], z0) for p in cp] + [(p[0], p[1], z1) for p in cp]))
        if hits:
            print('[CLIP] despeje arma %-36s: %d brush(es) recortados' % (wname, hits))
        cur = nxt
    return cur, trimmed


def bridge_local(x, y):
    cx, cy, a = BRIDGE_AXIS
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    dx, dy = x - cx, y - cy
    return dx * c + dy * s, -dx * s + dy * c


def in_bridge_ramp_corridor(x, y, pad_w=16.0, pad_u=14.0):
    """True si (x, y) cae dentro de las rampas oeste/este transitables del puente."""
    u, w = bridge_local(x, y)
    if abs(w) > BRIDGE_HALF_W + pad_w:
        return False
    return (BRIDGE_WEST_U - pad_u <= u < BRIDGE_DECK_U0 + 4.0) or (BRIDGE_DECK_U1 - 4.0 < u <= BRIDGE_EAST_U + pad_u)


def under_bridge_deck(x, y, pad_w=14.0, pad_u=12.0):
    """True si (x, y) cae bajo el tablero del puente (donde los clips deben topar bajo el tablero)."""
    u, w = bridge_local(x, y)
    return (BRIDGE_DECK_U0 - pad_u <= u <= BRIDGE_DECK_U1 + pad_u) and abs(w) <= BRIDGE_HALF_W + pad_w


def build(bridge_mode, map_path=MAP_PATH, model_dir=MODEL_DIR, jumps=None):
    with open(map_path, 'r', encoding='utf-8', newline='') as fh:
        map_text = fh.read().replace('\r\n', '\n')
    t_xs, t_ys, t_g = terrain_grid(map_text)

    specs = list(MODELS) if bridge_mode == 'walkable' else list(MODELS) + [BRIDGE[bridge_mode]]
    wins = window_openings()
    brushes = []; stats = []
    for name, folder, zcut in specs:
        path = os.path.join(model_dir, folder, name + '.XMODEL_BIN')
        v, t = parse(path)
        cells = raster(v, t, zcut, model_name=name, tgrid=(t_xs, t_ys, t_g))
        # Filtrar celdas enterradas bajo el terreno jugable (p. ej. faldas subterraneas de mc_barr_plastic_blocks
        # en curva_sur a Z=-11..-6 que, al sumar TOP_EXTRA=+48, creaban paredes invisibles sobre el piano/asfalto).
        if cells:
            kept = {}
            for q, zv in cells.items():
                cx_c = (q[0] + 0.5) * CELL
                cy_c = (q[1] + 0.5) * CELL
                gz = float(ground_z(t_xs, t_ys, t_g, cx_c, cy_c))
                if zv[1] > gz + BURIED_CLEARANCE and not in_window(cx_c, cy_c, wins):
                    kept[q] = zv
            cells = kept
        if bridge_mode == 'walkable' and name != 'mc_bldg_bridge':
            # Fase 2.5: quitar celdas de barreras dentro de las rampas/escaleras del puente
            # para que sus clips nunca atraviesen la escalera (las rampas ya son macizas hasta el suelo).
            cells = {q: zv for q, zv in cells.items()
                     if not in_bridge_ramp_corridor((q[0] + 0.5) * CELL, (q[1] + 0.5) * CELL)}
        pieces = []
        for g in comps(cells):
            if len(g) < MIN_CELLS:
                continue
            split(g, pieces)
        n0 = len(brushes)
        for g, ang, r in pieces:
            pts = rect_corners(ang, r)
            cx = sum(p[0] for p in pts)/4.0; cy = sum(p[1] for p in pts)/4.0
            if not (PLAY_X[0] - 16 <= cx <= PLAY_X[1] + 16 and PLAY_Y[0] - 16 <= cy <= PLAY_Y[1] + 16):
                continue
            z0 = min(cells[q][0] for q in g) - BOTTOM_EXTRA
            z1 = max(cells[q][1] for q in g) + TOP_EXTRA
            if bridge_mode == 'walkable':
                if name == 'mc_bldg_bridge':
                    # solo el pilar central, y sin atravesar el tablero
                    if math.hypot(cx - BRIDGE_AXIS[0], cy - BRIDGE_AXIS[1]) > 150:
                        continue
                    z1 = min(z1, BRIDGE_DECK_Z - BRIDGE_DECK_THICK)
                elif any(under_bridge_deck(p[0], p[1]) for p in pts + [(cx, cy)]):
                    # Fase 2.5: ningun clip de barrera bajo el tablero puede subir por encima de la cara inferior del tablero
                    u_min = min(bridge_local(p[0], p[1])[0] for p in pts + [(cx, cy)])
                    z1 = min(z1, bridge_deck_z(u_min) - BRIDGE_DECK_THICK)
            z0 = round(z0); z1 = round(z1)
            if z1 <= z0 + 2:
                continue
            low = jump_top(name, pts, cx, cy, (t_xs, t_ys, t_g))
            if low is not None:
                if jumps is not None:
                    jumps.append((name, pts, z0, z1, low))
                z1 = low
            brushes.append((name, [(p[0], p[1], z0) for p in pts] + [(p[0], p[1], z1) for p in pts]))
        stats.append((name, len(cells), len(brushes) - n0))
    brushes, n_trim = trim_wallbuy_pockets(brushes, map_text)
    if n_trim:
        stats.append(('despeje armas de pared', 0, n_trim))
    if bridge_mode == 'walkable':
        extra = bridge_walkable_brushes()
        brushes += extra
        stats.append(('puente transitable (rampas/tablero)', 0, len(extra)))
    return brushes, stats


def preview(brushes, out_png, res=6.0):
    x0, x1 = PLAY_X[0]-64, PLAY_X[1]+64; y0, y1 = PLAY_Y[0]-64, PLAY_Y[1]+64
    W = int((x1-x0)/res); H = int((y1-y0)/res)
    img = [[(20, 20, 20)]*W for _ in range(H)]
    for gx in range(int(x0//256)*256, int(x1), 256):
        for yy in range(H):
            xx = int((gx-x0)/res)
            if 0 <= xx < W: img[yy][xx] = (45, 45, 45)
    for gy in range(int(y0//256)*256, int(y1), 256):
        yy = int((y1-gy)/res)
        if 0 <= yy < H: img[yy] = [(45, 45, 45)]*W
    pal = [(255, 90, 90), (90, 200, 255), (255, 210, 80), (120, 255, 120), (230, 120, 255), (255, 150, 60), (80, 255, 220), (200, 200, 200), (255, 120, 180), (160, 160, 255), (180, 255, 90), (255, 255, 255)]
    names = sorted(set(b[0] for b in brushes))
    for name, verts in brushes:
        n_v = len(verts) // 2
        pts = [(p[0], p[1]) for p in verts[:n_v]]
        col = pal[names.index(name) % len(pal)]
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        for yy in range(max(0, int((y1-max(ys))/res)), min(H, int((y1-min(ys))/res)+1)):
            wy = y1 - (yy+.5)*res
            for xx in range(max(0, int((min(xs)-x0)/res)), min(W, int((max(xs)-x0)/res)+1)):
                wx = x0 + (xx+.5)*res
                inside = all((pts[(k+1) % n_v][0]-pts[k][0])*(wy-pts[k][1]) - (pts[(k+1) % n_v][1]-pts[k][1])*(wx-pts[k][0]) >= -res for k in range(n_v))
                if inside: img[yy][xx] = col
    raw = b''.join(b'\x00' + bytes([c for px in row for c in px]) for row in img)
    def ch(tp, d):
        return struct.pack('>I', len(d)) + tp + d + struct.pack('>I', zlib.crc32(tp+d) & 0xffffffff)
    open(out_png, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw, 9)) + ch(b'IEND', b''))
    return [(n, pal[i % len(pal)]) for i, n in enumerate(names)]


def inject(brushes, map_path=MAP_PATH):
    with open(map_path, 'r', encoding='utf-8', newline='') as fh:
        text = fh.read()
    nl = '\r\n' if '\r\n' in text else '\n'
    block = nl.join([BEGIN] + [poly_brush_text(i, n, vv).replace('\n', nl) for i, (n, vv) in enumerate(brushes)] + [END])
    pat = re.compile(re.escape(BEGIN) + r'.*?' + re.escape(END), re.DOTALL)
    if pat.search(text):
        text = pat.sub(lambda m: block, text, count=1)
    else:
        anchor = '// === END_AUTO_MONTECALO_GROUND_AND_CLIPS ==='
        k = text.find(anchor)
        if k < 0:
            raise RuntimeError('No encuentro el bloque del suelo jugable para anclar los clips')
        k += len(anchor)
        text = text[:k] + nl + block + text[k:]
    with open(map_path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)


def patch_jumpable(jumps, map_path=MAP_PATH):
    """Baja en el .map solo los clips de JUMPABLE, sin reescribir ni renumerar el resto del bloque."""
    with open(map_path, 'r', encoding='utf-8', newline='') as fh:
        text = fh.read()
    nl = '\r\n' if '\r\n' in text else '\n'
    faces = lambda name, pts, z0, z1: nl.join(poly_brush_text(
        0, name, [(p[0], p[1], z0) for p in pts] + [(p[0], p[1], z1) for p in pts]).split('\n')[4:-1])
    done = 0
    for name, pts, z0, z1, low in jumps:
        old, new = faces(name, pts, z0, z1), faces(name, pts, z0, low)
        if text.count(old) == 1:
            text = text.replace(old, new)
            done += 1
        elif text.count(new) != 1:
            raise SystemExit('[CLIP] no encuentro en el .map el clip saltable de %s en %s' % (name, pts[0]))
    with open(map_path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)
    print('[MAP] clips saltables: %d cambiados, %d ya estaban' % (done, len(jumps) - done))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--bridge', choices=sorted(BRIDGE), default='walkable')
    ap.add_argument('--map', default=MAP_PATH)
    ap.add_argument('--model-dir', default=MODEL_DIR)
    ap.add_argument('--preview', default=os.path.join(HERE, 'fase1_clips_preview.png'))
    ap.add_argument('--solo-saltables', action='store_true', help='solo baja los clips de JUMPABLE en el .map')
    a = ap.parse_args()
    jumps = []
    brushes, stats = build(a.bridge, map_path=a.map, model_dir=a.model_dir, jumps=jumps)
    if a.solo_saltables:
        if not a.dry_run:
            patch_jumpable(jumps, map_path=a.map)
        return
    for n, c, b in stats:
        print('[CLIP] %-28s celdas=%6d brushes=%4d' % (n, c, b))
    print('[CLIP] total brushes: %d' % len(brushes))
    legend = preview(brushes, a.preview)
    print('[CLIP] vista previa: %s' % a.preview)
    for n, col in legend:
        print('       %s rgb%s' % (n, col))
    if not a.dry_run:
        inject(brushes, map_path=a.map)
        print('[MAP] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()
