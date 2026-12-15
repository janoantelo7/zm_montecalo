"""Genera el interior del Bar de zm_montecalo y lo inserta en el .map.

Uso: py -I gen_bar_interior.py <ruta_map_entrada> <ruta_map_salida>

- Quita `auto_clip 4 (bar_edificio)` (clip macizo que rellenaba el bar).
- Inserta en worldspawn el bloque BEGIN/END_BAR_INTERIOR: paredes clip con hueco de puerta,
  suelo, barra, mueble trasero con baldas y mesas (brushes).
- Distribucion inspirada en el Bar real (15-dic): barra en L al fondo (pared este), mesas junto a la cristalera,
  mural damero en la pared del fondo (material mc_mat_bar_mural, ver gen_bar_textures.py).
- Anade al final entidades (misc_model de props nativos y luces),
  entre marcadores para poder regenerarlas.
"""
import math, re, sys, uuid

LAYER = "000_Global/05_Interior_Bar"
BEGIN = "// === BEGIN_BAR_INTERIOR ==="
END = "// === END_BAR_INTERIOR ==="
EBEGIN = "// === BEGIN_BAR_INTERIOR_ENTITIES ==="
EEND = "// === END_BAR_INTERIOR_ENTITIES ==="

# Esquinas del modelo mc_bldg_bar (leidas del XMODEL_BIN), orden antihorario visto desde arriba
P0 = (1835.1, -1121.5)   # esquina SO (pared de la ventana / pared sur)
P1 = (2349.4, -1229.3)   # esquina SE
C = (2427.4, -866.6)     # esquina NE
D = (1914.4, -759.1)     # esquina N
W = (1688.8, -750.3)     # esquina NO (pared con la puerta)
DOOR_E = (1763.6, -753.2)
DOOR_W = (1699.8, -750.7)

SOUTH_DOOR_S = (40.0, 104.0)   # puerta sur (Fase 2), en u. desde la esquina SO a lo largo de la pared sur
FLOOR_Z = 222.0         # justo por encima del terrain patch (216-221 dentro del bar)

# Marco local: s a lo largo de la pared sur (P0->P1), t hacia dentro (norte)
ux, uy = P1[0] - P0[0], P1[1] - P0[1]
L = math.hypot(ux, uy); ux, uy = ux / L, uy / L
nx, ny = -uy, ux
WALL_YAW = math.degrees(math.atan2(uy, ux))


def W2(s, t):
    return (P0[0] + s * ux + t * nx, P0[1] + s * uy + t * ny)


def guid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def tex(mat, size=128):
    w, h = TEX_SIZE.get(mat, (size, size))
    return f"{mat} {w} {h} 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0"


def fmt(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


def P(x, y, z):
    return f"( {fmt(x)} {fmt(y)} {fmt(z)} )"


def prism(poly, z0, z1, mat, label, detail=True, top_mat=None, size=128):
    """Brush convexo: poligono 2D antihorario extruido de z0 a z1."""
    lines = [f"// bar_brush ({label})", "{", f" guid \"{guid()}\"", f' layer "{LAYER}"']
    if detail:
        lines.append("  contents detail;")
    v = poly
    tm = top_mat or mat
    lines.append(f" {P(v[0][0], v[0][1], z0)} {P(v[1][0], v[1][1], z0)} {P(v[2][0], v[2][1], z0)} {tex(mat, size)}")
    lines.append(f" {P(v[0][0], v[0][1], z1)} {P(v[2][0], v[2][1], z1)} {P(v[1][0], v[1][1], z1)} {tex(tm, size)}")
    n = len(v)
    for i in range(n):
        a, b = v[i], v[(i + 1) % n]
        lines.append(f" {P(a[0], a[1], z0)} {P(a[0], a[1], z1)} {P(b[0], b[1], z0)} {tex(mat, size)}")
    lines.append("}")
    return "\n".join(lines)


def local_box(s0, s1, t0, t1, z0, z1, mat, label, top_mat=None, detail=True):
    poly = [W2(s0, t0), W2(s1, t0), W2(s1, t1), W2(s0, t1)]
    return prism(poly, z0, z1, mat, label, detail, top_mat)


def wall(a, b, label, th=8.0, z0=196.0, z1=384.0):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = math.hypot(dx, dy); dx, dy = dx / l, dy / l
    ox, oy = dy * th / 2, -dx * th / 2          # derecha del segmento
    ex, ey = dx * th / 2, dy * th / 2
    a2 = (a[0] - ex, a[1] - ey); b2 = (b[0] + ex, b[1] + ey)
    poly = [(a2[0] + ox, a2[1] + oy), (b2[0] + ox, b2[1] + oy), (b2[0] - ox, b2[1] - oy), (a2[0] - ox, a2[1] - oy)]
    # el orden derecha->izquierda recorrido a->b es antihorario
    return prism(poly, z0, z1, "clip", label, detail=False, size=64)


def prism_faces(poly, z0, z1, bottom, top, sides, label, detail=False, contents=None):
    """Brush convexo con material por cara. sides[i] = material de la arista poly[i]->poly[i+1]."""
    lines = [f"// bar_brush ({label})", "{", f" guid \"{guid()}\"", f' layer "{LAYER}"']
    if detail:
        lines.append("  contents detail;")
    v = poly
    lines.append(f" {P(v[0][0], v[0][1], z0)} {P(v[1][0], v[1][1], z0)} {P(v[2][0], v[2][1], z0)} {tex(bottom)}")
    lines.append(f" {P(v[0][0], v[0][1], z1)} {P(v[2][0], v[2][1], z1)} {P(v[1][0], v[1][1], z1)} {tex(top)}")
    for i in range(len(v)):
        a, b = v[i], v[(i + 1) % len(v)]
        lines.append(f" {P(a[0], a[1], z0)} {P(a[0], a[1], z1)} {P(b[0], b[1], z0)} {tex(sides[i])}")
    lines.append("}")
    return "\n".join(lines)


# --- Edificio del bar con brushes nativos (sustituye al modelo mc_bldg_bar) ---
OUTLINE = [P0, P1, C, D, W]          # cara interior de las paredes = linea del modelo antiguo (se recalcula abajo)
TH = 8.0                              # grosor de pared (hacia fuera)
WALL_Z0 = 200.0                       # enterrada en el terreno
CEIL_Z = 364.0                        # techo interior (por encima del cartel del bar, z 336-363)
ROOF_Z = 372.0                        # cara superior del tejado
OVERHANG = 14.0                       # alero

MAT_EXT = "t7_metal_corrugated_01"            # chapa exterior (como el bar real)
MAT_INT = "core_plaster_light"                # yeso interior
MAT_ZOC = "core_wood_dark"                    # zocalo y marcos
MAT_CEIL = "t7_metal_aged_ceiling_01"         # techo interior
MAT_ROOF = "t7_metal_corrugated_rust"         # tejado
MAT_TRIM = "t7_metal_black_trim_01"           # canto del tejado
MAT_GLASS = "com_glass_clear"                 # cristal transparente nativo
CAULK = "caulk"


def _offset_poly(poly, d):
    """Desplaza un poligono antihorario hacia fuera d unidades (inglete en esquinas).
    d puede ser un numero o una lista con un desplazamiento por arista (negativo = hacia dentro)."""
    n = len(poly); lines = []
    ds = d if isinstance(d, (list, tuple)) else [d] * n
    for i in range(n):
        d = ds[i]
        a, b = poly[i], poly[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dy); dx, dy = dx / l, dy / l
        nx_, ny_ = dy, -dx                     # derecha = exterior
        lines.append(((a[0] + nx_ * d, a[1] + ny_ * d), (dx, dy)))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out


# La cristalera (arista 4, W->P0) se mete 9 u. hacia dentro para que su cara exterior quede justo detras
# del cartel mc_bldg_cartel_bar, que esta en el plano de la fachada antigua.
OUTLINE = _offset_poly(OUTLINE, [0, 0, 0, 0, -(TH + 1)])
OUTER = _offset_poly(OUTLINE, TH)


def _edge_point(i, f):
    """Punto a fraccion f de la arista i: (interior, exterior)."""
    n = len(OUTLINE)
    a, b = OUTLINE[i], OUTLINE[(i + 1) % n]
    ip = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
    if f <= 0.0:
        return ip, OUTER[i]
    if f >= 1.0:
        return ip, OUTER[(i + 1) % n]
    dx, dy = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dy)
    return ip, (ip[0] + dy / l * TH, ip[1] - dx / l * TH)


def _frac(i, p):
    a, b = OUTLINE[i], OUTLINE[(i + 1) % len(OUTLINE)]
    dx, dy = b[0] - a[0], b[1] - a[1]
    return ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)


def wall_piece(i, f0, f1, z0, z1, label, ext=MAT_EXT, inn=MAT_INT, end=CAULK, bottom=CAULK, top=CAULK):
    i0, o0 = _edge_point(i, f0); i1, o1 = _edge_point(i, f1)
    poly = [o0, o1, i1, i0]                  # exterior a->b, luego interior b->a: antihorario
    return prism_faces(poly, z0, z1, bottom, top, [ext, end, inn, end], label)


def inner_strip(i, f0, f1, z0, z1, depth, mat, label):
    """Tira pegada a la cara interior (zocalo, alfeizar)."""
    n = len(OUTLINE)
    a, b = OUTLINE[i], OUTLINE[(i + 1) % n]
    dx, dy = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dy)
    nx_, ny_ = -dy / l * depth, dx / l * depth      # hacia dentro
    p0 = (a[0] + dx * f0, a[1] + dy * f0); p1 = (a[0] + dx * f1, a[1] + dy * f1)
    poly = [p0, p1, (p1[0] + nx_, p1[1] + ny_), (p0[0] + nx_, p0[1] + ny_)]
    return prism_faces(poly, z0, z1, CAULK, mat, [CAULK, mat, mat, mat], label, detail=True)


def mid_slab(i, f0, f1, z0, z1, off, th, mat, label, contents_detail=True, sides=None):
    """Lamina dentro del grosor del muro (cristal / clip): off = distancia desde la cara interior hacia fuera."""
    n = len(OUTLINE)
    a, b = OUTLINE[i], OUTLINE[(i + 1) % n]
    dx, dy = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dy)
    ox, oy = dy / l, -dx / l                          # hacia fuera
    p0 = (a[0] + dx * f0, a[1] + dy * f0); p1 = (a[0] + dx * f1, a[1] + dy * f1)
    q = lambda p, k: (p[0] + ox * k, p[1] + oy * k)
    poly = [q(p0, off + th), q(p1, off + th), q(p1, off), q(p0, off)]
    m = sides or [mat] * 4
    return prism_faces(poly, z0, z1, mat, mat, m, label, detail=contents_detail)


def building():
    out = []
    fz = FLOOR_Z
    EDGE_S, EDGE_E, EDGE_N, EDGE_NW, EDGE_WIN = 0, 1, 2, 3, 4
    # Pared sur con puerta (Fase 2: la puerta noroeste da contra la valla norte, asi que el Bar
    # se abre por el sur, hacia el spawn). s = distancia desde la esquina SO, 40-104 u.
    Ls = math.hypot(OUTLINE[1][0] - OUTLINE[0][0], OUTLINE[1][1] - OUTLINE[0][1])
    sa, sb = SOUTH_DOOR_S[0] / Ls, SOUTH_DOOR_S[1] / Ls
    out.append(wall_piece(EDGE_S, 0.0, sa, WALL_Z0, CEIL_Z, "pared_sur_puerta_a", end=MAT_ZOC))
    out.append(wall_piece(EDGE_S, sb, 1.0, WALL_Z0, CEIL_Z, "pared_sur_puerta_b", end=MAT_ZOC))
    out.append(wall_piece(EDGE_S, sa, sb, fz + 96, CEIL_Z, "dintel_puerta_sur", ext=MAT_EXT, inn=MAT_INT, end=MAT_ZOC, bottom=MAT_ZOC))
    out.append(wall_piece(EDGE_S, sa, sb, WALL_Z0, fz, "umbral_puerta_sur", ext=MAT_ZOC, inn=MAT_ZOC, end=MAT_ZOC, top=MAT_ZOC))
    out.append(inner_strip(EDGE_S, 0.0, sa, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_sur_a"))
    out.append(inner_strip(EDGE_S, sb, 1.0, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_sur_b"))
    # Paredes macizas este y norte
    # Pared del fondo (este): mural damero + logo KARTING MONTECALO en la cara interior, detras de la barra
    for i, name, inn in ((EDGE_E, "este", MAT_MURAL), (EDGE_N, "norte", MAT_INT)):
        out.append(wall_piece(i, 0.0, 1.0, WALL_Z0, CEIL_Z, f"pared_{name}", inn=inn))
        out.append(inner_strip(i, 0.0, 1.0, fz, fz + 8, 1.5, MAT_ZOC, f"zocalo_{name}"))
    # Pared noroeste con la puerta (la abertura que ya tenia el modelo)
    fa, fb = sorted((_frac(EDGE_NW, DOOR_E), _frac(EDGE_NW, DOOR_W)))
    DOOR_TOP = fz + 96
    out.append(wall_piece(EDGE_NW, 0.0, fa, WALL_Z0, CEIL_Z, "pared_puerta_a", end=MAT_ZOC))
    out.append(wall_piece(EDGE_NW, fb, 1.0, WALL_Z0, CEIL_Z, "pared_puerta_b", end=MAT_ZOC))
    out.append(wall_piece(EDGE_NW, fa, fb, DOOR_TOP, CEIL_Z, "dintel_puerta", ext=MAT_EXT, inn=MAT_INT, end=MAT_ZOC, bottom=MAT_ZOC))
    out.append(inner_strip(EDGE_NW, 0.0, fa, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_puerta_a"))
    out.append(inner_strip(EDGE_NW, fb, 1.0, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_puerta_b"))
    # Umbral de la puerta (pisable, tapa el hueco entre suelo y terreno)
    out.append(wall_piece(EDGE_NW, fa, fb, WALL_Z0, fz, "umbral_puerta", ext=MAT_ZOC, inn=MAT_ZOC, end=MAT_ZOC, top=MAT_ZOC))
    # Cristalera hacia el circuito (pared W->P0): murete, cristal con montantes y franja superior
    SILL, HEAD = fz + 34, 332.0           # el cartel mc_bldg_cartel_bar va encima del cristal
    out.append(wall_piece(EDGE_WIN, 0.0, 1.0, WALL_Z0, SILL, "cristalera_murete", end=CAULK, top=MAT_TRIM))
    out.append(wall_piece(EDGE_WIN, 0.0, 1.0, HEAD, CEIL_Z, "cristalera_franja_sup", end=CAULK, bottom=MAT_TRIM))
    L_win = math.hypot(OUTLINE[0][0] - OUTLINE[4][0], OUTLINE[0][1] - OUTLINE[4][1])
    post = 6.0 / L_win
    out.append(wall_piece(EDGE_WIN, 0.0, post, SILL, HEAD, "cristalera_poste_a", ext=MAT_TRIM, inn=MAT_ZOC, end=MAT_TRIM))
    out.append(wall_piece(EDGE_WIN, 1.0 - post, 1.0, SILL, HEAD, "cristalera_poste_b", ext=MAT_TRIM, inn=MAT_ZOC, end=MAT_TRIM))
    panes = 6
    for k in range(1, panes):
        f = k / panes
        out.append(mid_slab(EDGE_WIN, f - 1.5 / L_win, f + 1.5 / L_win, SILL, HEAD, 0.5, TH - 1.0, MAT_TRIM, f"cristalera_montante_{k}"))
    out.append(mid_slab(EDGE_WIN, post, 1.0 - post, SILL, HEAD, 3.5, 1.0, MAT_GLASS, "cristalera_vidrio"))
    out.append(mid_slab(EDGE_WIN, post, 1.0 - post, SILL, HEAD, 3.0, 2.0, "glass_clip", "cristalera_clip", contents_detail=False))
    out.append(inner_strip(EDGE_WIN, 0.0, 1.0, SILL - 2, SILL, 6, MAT_ZOC, "cristalera_alfeizar"))
    out.append(inner_strip(EDGE_WIN, 0.0, 1.0, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_cristalera"))
    # Tejado: losa con alero, techo interior y canto metalico
    roof_poly = _offset_poly(OUTLINE, TH + OVERHANG)
    out.append(prism_faces(roof_poly, CEIL_Z, ROOF_Z, MAT_CEIL, MAT_ROOF, [MAT_TRIM] * len(roof_poly), "tejado"))
    # Vigas vistas bajo el techo, perpendiculares a la pared sur. Rojas como la viga del bar real;
    # la ultima (s=410) queda sobre la barra en L en lugar de pegada al mural.
    for k, s in enumerate((60, 190, 320, 410)):
        out.append(local_box(s - 4, s + 4, 0, 371, CEIL_Z - 8, CEIL_Z, MAT_RED, f"viga_{k}"))
    return out


# --- Distribucion inspirada en el Bar real de Karting Montecalo (foto de referencia 2026-12-15) ---
# Barra en L al fondo (pared este, EDGE_E en s~525.5) con brazo corto hacia el oeste junto a la pared norte;
# mesas blancas junto a la cristalera (EDGE_WIN) mirando al circuito; centro libre para los spawns
# (s=180..372, t=155..219) y las dos puertas (sur s=40..104, noroeste junto a W) despejadas.
MAT_BAR_FRONT = "t7_metal_diamond_plate_worn"        # frontal de chapa antideslizante (como el bar real)
MAT_BAR_TOP = "t7_acrylic_red_flake"                  # encimera roja brillante
MAT_BAR_SIDE = "t7_metal_bare_stainless_steel_brushed"
MAT_RED = "t7_acrylic_red_flake"                      # vigas rojas del techo
MAT_TABLE = "t7_metal_painted_clean_white"            # tableros blancos de las mesas
MAT_MURAL = "mc_mat_bar_mural"                        # damero + logo KARTING MONTECALO (gen_bar_textures.py)
TEX_SIZE = {MAT_MURAL: (372, 144)}                    # una sola repeticion en la pared este (Fit en Radiant si se desplaza)

BAR_S0, BAR_S1 = 436.0, 456.0          # cuerpo del tramo principal (paralelo a EDGE_E)
BAR_T0, BAR_T1 = 60.0, 296.0
ARM_S0 = 344.0                          # brazo de la L: s 344..436, t 276..296
ARM_T0 = 276.0
BACK_S0, BACK_S1 = 503.0, 523.0         # mueble bajo pegado a EDGE_E (pasillo del camarero s 460..503)
BACK_T0, BACK_T1 = 24.0, 318.0
SHELF_S0, SHELF_S1 = 345.0, 485.0       # estanteria con botellas en la pared norte, detras del brazo
SHELF_T0, SHELF_T1 = 349.0, 369.0

# Cristalera: arista W->P0 en coordenadas locales (s, t)
_WIN_A = (10.8, 0.0)
_WIN_B = (-209.6, 334.9)
_wl = math.hypot(_WIN_B[0] - _WIN_A[0], _WIN_B[1] - _WIN_A[1])
WIN_U = ((_WIN_B[0] - _WIN_A[0]) / _wl, (_WIN_B[1] - _WIN_A[1]) / _wl)   # a lo largo del cristal (hacia el NO)
WIN_N = (-WIN_U[1], WIN_U[0])                                            # hacia dentro del local
if WIN_N[0] < 0:
    WIN_N = (-WIN_N[0], -WIN_N[1])
TABLE_F = (0.22, 0.39, 0.56)            # fraccion a lo largo de la cristalera (evita las dos puertas)
TABLE_OFF = 45.0                        # distancia del centro de la mesa a la cara interior del cristal


def win_point(f, off):
    return (_WIN_A[0] + (_WIN_B[0] - _WIN_A[0]) * f + WIN_N[0] * off,
            _WIN_A[1] + (_WIN_B[1] - _WIN_A[1]) * f + WIN_N[1] * off)


TABLES = [win_point(f, TABLE_OFF) for f in TABLE_F]


def oriented_box(c, hu, hv, z0, z1, mat, label, top_mat=None):
    """Caja en coordenadas locales alineada con la cristalera (u = WIN_U, v = WIN_N)."""
    s, t = c
    pts = []
    for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        pts.append(W2(s + WIN_U[0] * hu * su + WIN_N[0] * hv * sv, t + WIN_U[1] * hu * su + WIN_N[1] * hv * sv))
    # asegurar orden antihorario
    area = sum(pts[i][0] * pts[(i + 1) % 4][1] - pts[(i + 1) % 4][0] * pts[i][1] for i in range(4))
    if area < 0:
        pts.reverse()
    return prism(pts, z0, z1, mat, label, True, top_mat)


def brushes():
    out = building()
    # Suelo: cemento sellado oscuro + chapa antideslizante delante de la barra y en el pasillo del camarero
    out.append(prism(OUTLINE, FLOOR_Z - 14, FLOOR_Z, "t7_concrete_floor_sealed_01_warm_drk", "suelo"))
    z = FLOOR_Z
    out.append(local_box(380, 432, 30, ARM_T0 - 4, z, z + 0.5, MAT_BAR_FRONT, "suelo_chapa_barra"))
    out.append(local_box(330, 380, 230, ARM_T0 - 4, z, z + 0.5, MAT_BAR_FRONT, "suelo_chapa_brazo"))
    out.append(local_box(BAR_S1 + 4, BACK_S0, 4, 345, z, z + 0.5, MAT_BAR_FRONT, "suelo_chapa_camarero"))
    # Barra en L: cuerpo de chapa, encimera roja con vuelo de 4 u. y reposapies cromado
    out.append(local_box(BAR_S0, BAR_S1, BAR_T0, BAR_T1, z, z + 40, MAT_BAR_FRONT, "barra_cuerpo", top_mat=MAT_BAR_SIDE))
    out.append(local_box(ARM_S0, BAR_S0, ARM_T0, BAR_T1, z, z + 40, MAT_BAR_FRONT, "barra_brazo_cuerpo", top_mat=MAT_BAR_SIDE))
    out.append(local_box(BAR_S0 - 4, BAR_S1 + 4, BAR_T0 - 4, BAR_T1 + 4, z + 40, z + 43, MAT_BAR_TOP, "barra_encimera"))
    out.append(local_box(ARM_S0 - 4, BAR_S0 - 4, ARM_T0 - 4, BAR_T1 + 4, z + 40, z + 43, MAT_BAR_TOP, "barra_brazo_encimera"))
    out.append(local_box(BAR_S0 - 3, BAR_S0 - 1, BAR_T0, ARM_T0 - 3, z + 4, z + 6, "t7_metal_bare_chrome_brushed", "barra_reposapies"))
    out.append(local_box(ARM_S0, BAR_S0 - 3, ARM_T0 - 3, ARM_T0 - 1, z + 4, z + 6, "t7_metal_bare_chrome_brushed", "barra_brazo_reposapies"))
    # Mueble bajo pegado a la pared del fondo (cafetera / radio / vasos), bajo el mural
    out.append(local_box(BACK_S0, BACK_S1, BACK_T0, BACK_T1, z, z + 36, "core_wood_dark", "mueble_trasero"))
    out.append(local_box(BACK_S0 - 2, BACK_S1, BACK_T0 - 2, BACK_T1 + 2, z + 36, z + 38, MAT_BAR_SIDE, "mueble_trasero_tapa"))
    # Estanteria oscura con botellas en la pared norte (detras del brazo de la L)
    out.append(local_box(SHELF_S0, SHELF_S1, SHELF_T0, SHELF_T1, z, z + 36, "core_wood_dark", "estanteria_mueble"))
    out.append(local_box(SHELF_S0 - 2, SHELF_S1 + 2, SHELF_T0 - 2, SHELF_T1, z + 36, z + 38, MAT_BAR_SIDE, "estanteria_tapa"))
    out.append(local_box(SHELF_S0, SHELF_S1, SHELF_T1 - 12, SHELF_T1, z + 60, z + 62, "core_wood_dark", "balda_1"))
    out.append(local_box(SHELF_S0, SHELF_S1, SHELF_T1 - 12, SHELF_T1, z + 82, z + 84, "core_wood_dark", "balda_2"))
    for s in (SHELF_S0, (SHELF_S0 + SHELF_S1) / 2 - 1, SHELF_S1 - 2):
        out.append(local_box(s, s + 2, SHELF_T1 - 12, SHELF_T1, z + 38, z + 60, "core_wood_dark", f"balda_soporte_a_{int(s)}"))
        out.append(local_box(s, s + 2, SHELF_T1 - 12, SHELF_T1, z + 62, z + 82, "core_wood_dark", f"balda_soporte_b_{int(s)}"))
    # Mesas blancas junto a la cristalera (tablero alineado con el cristal + pata + base)
    for i, c in enumerate(TABLES):
        out.append(oriented_box(c, 20, 15, z + 29, z + 31, MAT_TABLE, f"mesa_{i}_tablero"))
        out.append(oriented_box(c, 2, 2, z + 1, z + 29, "t7_metal_dark", f"mesa_{i}_pata"))
        out.append(oriented_box(c, 10, 10, z, z + 1, "t7_metal_dark", f"mesa_{i}_base"))
    return out


def ent_model(model, s, t, zz, yaw_off=0.0, scale=1.0, pitch=0.0, roll=0.0):
    x, y = W2(s, t)
    yaw = (WALL_YAW + yaw_off) % 360
    return [
        f'layer "{LAYER}"', '"classname" "misc_model"', f'"model" "{model}"',
        f'"origin" "{fmt(x)} {fmt(y)} {fmt(zz)}"', f'"angles" "{fmt(pitch)} {fmt(yaw)} {fmt(roll)}"',
        '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"', '"lightingstate4" "1"',
        f'"modelscale" "{fmt(scale)}"', '"static" "1"',
    ]


def ent_light(name, s, t, zz, color="0.88 0.92 0.96", radius=220, stops=9.3, spot=True, fov_outer=115, fov_inner=48, shadows=True):
    x, y = W2(s, t)
    light_type = "PRIMARY_SPOT" if spot else "PRIMARY_OMNI"
    # Bitmask oficial BO3 (zm_giant_light.map):
    #   con sombras:  68 = SPOT+FALLOFF, 66 = OMNI+FALLOFF
    #   sin sombras:  84 = SPOT+FALLOFF+NOSHADOWMAP, 82 = OMNI+FALLOFF+NOSHADOWMAP
    # Sin culling_cutoff/culling_falloff para evitar apagados/encendidos al acercarse al Bar.
    # En PRIMARY_SPOT, omitir "angles" apunta hacia abajo (-Z).
    if shadows:
        spawnflags = "68" if spot else "66"
        noshadow = "0"
    else:
        spawnflags = "84" if spot else "82"
        noshadow = "1"
    out = [
        f'layer "{LAYER}"', '"classname" "light"', f'"PRIMARY_NOSHADOWMAP" "{noshadow}"', f'"_color" "{color}"',
        '"animmode" "loop"', '"animscale" "1"', '"bulbRadius" "0.01"',
        '"def" "white_light"', '"dirSpan" "100 100 100"', '"exploderFade" "1"',
        f'"name" "{name}"', f'"origin" "{fmt(x)} {fmt(y)} {fmt(zz)}"', f'"radius" "{radius}"',
        '"shadowUpdate" "Never"', f'"stops" "{stops}"', '"ENABLE_FALLOFF" "1"', f'"PRIMARY_TYPE" "{light_type}"',
        '"client_server" "ClientSide"', '"def_tile" "1 1"', '"excludeDedicated" "Off"', '"falloffdistance" "12"',
        '"far_edge" "0.95"', f'"fov_outer" "{fov_outer}"', f'"fov_inner" "{fov_inner}"', '"lightingstate1" "1"', '"lightingstate2" "1"',
        '"lightingstate3" "1"', '"lightingstate4" "1"', '"penumbraRadius" "2.5"', '"roundness" "0.5"',
        '"shadowmapScale" "1"', '"superellipse" "0.75 1 0.75 1"', '"volumetricSampleCount" "1"', f'"spawnflags" "{spawnflags}"',
    ]
    return out


def ent_probe(s, t, zz):
    x, y = W2(s, t)
    return [
        f'layer "{LAYER}"', '"classname" "reflection_probe"', '"ao_power" "2"', '"ao_range" "16"',
        '"ao_strength_double_sided" "0.2"', '"exploderFade" "1"', f'"origin" "{fmt(x)} {fmt(y)} {fmt(zz)}"',
        '"radius" "320"', '"resolution" "3x"', '"adaptive_quality_boost" "Off"', '"ao_strength" "1"',
        '"blend_maxs" "3 3 3"', '"blend_mins" "3 3 3"', '"box" "0"', '"client_server" "ClientSide"',
        '"debugColor" "1 0.6 0.2"', '"grid_density" "0"', '"high_detail" "1"', '"in_play_space" "1"',
        '"inpaint_occluded_rays" "1"', '"name" "probe_bar"', '"placement_offset" "72"',
        '"size_max" "72 72 72"', '"size_min" "72 72 72"',
    ]


def win_yaw():
    """yaw_off (grados, marco local) para que un modelo con frente +X mire hacia el cristal."""
    return math.degrees(math.atan2(-WIN_N[1], -WIN_N[0])) % 360


def entities():
    z = FLOOR_Z
    ents = []
    # Taburetes delante de la barra en L (frente en s=432 / t=272), separados 45 u. para no atascar
    for i, t in enumerate((85, 130, 175, 220)):
        ents.append(ent_model("p7_barstool_modern_02_red", BAR_S0 - 22, t, z, yaw_off=(i * 37) % 90))
    for i, s in enumerate((355, 392)):
        ents.append(ent_model("p7_barstool_modern_02_red", s, ARM_T0 - 24, z, yaw_off=(i * 53) % 90))
    liquor = ["p7_bottle_glass_liquor_01", "p7_bottle_glass_liquor_02", "p7_bottle_glass_liquor_03",
              "p7_bottle_glass_liquor_04", "p7_bottle_glass_wine_01"]
    # Botellas en la estanteria de la pared norte (tapa + dos baldas)
    k = 0
    for s in range(int(SHELF_S0) + 10, int(SHELF_S1) - 6, 16):
        ents.append(ent_model(liquor[k % 5], s, SHELF_T1 - 8, z + 38, yaw_off=(k * 53) % 360)); k += 1
    for s in range(int(SHELF_S0) + 8, int(SHELF_S1) - 6, 14):
        ents.append(ent_model(liquor[(k + 2) % 5], s, SHELF_T1 - 6, z + 62, yaw_off=(k * 41) % 360)); k += 1
    for s in range(int(SHELF_S0) + 14, int(SHELF_S1) - 6, 20):
        # Deja libre el centro de balda_2 (s ~ 415) para el farol de tormenta
        if abs(s - 415) < 12:
            continue
        ents.append(ent_model(liquor[(k + 1) % 5], s, SHELF_T1 - 6, z + 84, yaw_off=(k * 29) % 360)); k += 1
    # Unas cuantas botellas mas en el mueble bajo del fondo
    for t in range(40, 120, 16):
        ents.append(ent_model(liquor[k % 5], BACK_S1 - 8, t, z + 38, yaw_off=(k * 67) % 360)); k += 1
    # Vasos sobre la encimera roja y radio + nevera detras de la barra
    for t in (100, 160, 215, 262):
        ents.append(ent_model("p6_bar_beer_glass", BAR_S0 + 4, t, z + 43))
    for s in (370, 410):
        ents.append(ent_model("p7_bartop_glass_wine", s, ARM_T0 + 6, z + 43))
    for t in (150, 166, 182):
        ents.append(ent_model("p6_bar_beer_glass", BACK_S0 + 8, t, z + 38))
    ents.append(ent_model("p7_zm_der_radio_receiver", BACK_S0 + 9, 280, z + 38, yaw_off=180))
    ents.append(ent_model("p7_cai_fridge_metal_plant", 508, 350, z, yaw_off=180))
    # Pantallas en la pared del fondo, a ambos lados del logo del mural (frente hacia el oeste)
    for t in (55, 300):
        ents.append(ent_model("p7_consumer_grade_monitor_wall_medium", 523, t, z + 92, yaw_off=180))
    # Sillas junto a la cristalera: dos por mesa en el lado de dentro, mirando al cristal / circuito
    wy = win_yaw()
    for (s, t) in TABLES:
        for side in (-1, 1):
            cs = s + WIN_N[0] * 30 + WIN_U[0] * 13 * side
            ct = t + WIN_N[1] * 30 + WIN_U[1] * 13 * side
            ents.append(ent_model("p7_chair_wood_fancy_01", cs, ct, z, yaw_off=wy))
    # Ambiente de brote: cristales rotos, vasos y papeles por el suelo, lejos de puertas y spawns
    ents.append(ent_model("p7_debris_glass_shards_01", 395, 150, z + 0.5))
    ents.append(ent_model("p7_debris_glass_shards_03", 150, 330, z + 0.5, yaw_off=70))
    ents.append(ent_model("p7_debris_trash_cup_red_02", 405, 245, z + 0.5, yaw_off=20))
    ents.append(ent_model("p7_debris_trash_cup_coffee_02", 40, 230, z + 0.5, yaw_off=130))
    ents.append(ent_model("p7_debris_trash_paper_02", 260, 345, z + 0.5, yaw_off=45))
    ents.append(ent_model("p7_debris_trash_paper_04", 150, 110, z + 0.5, yaw_off=200))
    # Papelera en la esquina de la cristalera (esquina SO, al oeste de la puerta sur), como en el bar real
    ents.append(ent_model("p7_trashcan_metal_modern_paper", 22, 16, z, yaw_off=0))
    # Iluminacion nocturna interior (calibrada a zm_factory + falloffdistance=12, ref. zm_giant_light.map):
    # - 3 focos LED empotrados en el techo (`p7_light_metal_recessed_led` + PRIMARY_SPOT hacia abajo, spawnflags=68)
    # - 1 farol de tormenta (`p7_zm_der2_light_hurricane_lamp`) en la repisa superior de las bebidas detras de la barra
    #   con luz calida PRIMARY_OMNI sin sombras (spawnflags=82) para que la jaula del farol no proyecte sombras duras.
    # (Se quitan los antiguos focos de obra en el suelo cuyo soporte proyectaba sombra negra sobre la pared.)
    lights = (
        ("bar_light_barra",   430, 180, "1.0 0.84 0.62", 240, 9.3, 115, 48),   # calida sobre la barra en L y mural
        ("bar_light_centro",  235, 190, "0.88 0.92 0.96", 270, 9.3, 120, 52),  # neutra sobre el centro/spawns
        ("bar_light_entrada", -20, 165, "0.84 0.90 0.96", 230, 9.0, 115, 48),  # tenue sobre las mesas de la cristalera
    )
    for name, ls, lt, col, rad, stops, fovo, fovi in lights:
        ents.append(ent_model("p7_light_metal_recessed_led", ls, lt, CEIL_Z - 1, yaw_off=0))
        ents.append(ent_light(name, ls, lt, CEIL_Z - 12, color=col, radius=rad, stops=stops, spot=True,
                              fov_outer=fovo, fov_inner=fovi, shadows=True))
    # Farol de tormenta en la repisa de las bebidas (balda_2 de la estanteria norte, detras de la barra)
    hl_s, hl_t, hl_z = 415.0, SHELF_T1 - 6.5, z + 84.0
    ents.append(ent_model("p7_zm_der2_light_hurricane_lamp", hl_s, hl_t, hl_z, yaw_off=270, scale=0.78))
    ents.append(ent_light("bar_light_hurricane", hl_s, hl_t - 7.5, hl_z + 10.0,
                          color="1.0 0.76 0.42", radius=200, stops=8.8, spot=False, shadows=False))
    # Foco LED de pared en el muro norte oscuro (entre la esquina NO y la estanteria de bebidas)
    nw_s, nw_t, nw_z = 135.0, 370.8, z + 114.0
    ents.append(ent_model("mc_env_foco_led_on", nw_s, nw_t, nw_z, yaw_off=270))
    ents.append(ent_light("bar_light_pared_norte", nw_s, nw_t - 18.0, nw_z - 4.0,
                          color="0.90 0.92 0.96", radius=250, stops=9.0, spot=True,
                          fov_outer=120, fov_inner=55, shadows=False))
    # Sin reflection probe propio: un probe sin brushes da 'Multi-face probe has an unclosed shape' al iluminar.
    return ents


def main():
    src, dst = sys.argv[1], sys.argv[2]
    text = open(src, encoding="utf-8").read()
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")

    # 1) quitar el clip macizo del bar
    text, n = re.subn(r"// auto_clip 4 \(bar_edificio\)\n\{.*?\n\}\n", "", text, flags=re.S)
    print("auto_clip 4 eliminado:", n)

    # 1b) quitar el misc_model del edificio antiguo (planos de Blender); el asset sigue en el GDT
    text, n = re.subn(r"// entity \d+\n\{\n(?:(?!\n\}\n).)*?\"model\" \"mc_bldg_bar\"\n.*?\n\}\n", "", text, flags=re.S)
    print("misc_model mc_bldg_bar eliminado:", n)

    # 2) quitar una generacion anterior (idempotente)
    text = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n", "", text, flags=re.S)
    text = re.sub(re.escape(EBEGIN) + r".*?" + re.escape(EEND) + r"\n?", "", text, flags=re.S)

    # 3) capa nueva en la cabecera
    if f'"{LAYER}"' not in text:
        text = text.replace('"000_Global/04_Entorno_Nativo" flags \n',
                            f'"000_Global/04_Entorno_Nativo" flags \n"{LAYER}" flags \n', 1)
        assert f'"{LAYER}"' in text, "no se pudo anadir la capa"

    # 4) brushes dentro del worldspawn (idempotente antes o despues de FASE1_CLIPS)
    block = BEGIN + "\n" + "\n".join(brushes()) + "\n" + END + "\n"
    anchor_f1 = "// === END_AUTO_MONTECALO_FASE1_CLIPS ===\n"
    anchor_g = "// === END_AUTO_MONTECALO_GROUND_AND_CLIPS ===\n"
    if anchor_f1 in text:
        text = text.replace(anchor_f1, anchor_f1 + block, 1)
    elif anchor_g in text:
        text = text.replace(anchor_g, anchor_g + block, 1)
    else:
        raise AssertionError("no encuentro el ancla en worldspawn para insertar el Bar")

    # 5) entidades al final
    last = max(int(m) for m in re.findall(r"^// entity (\d+)$", text, flags=re.M))
    parts = [EBEGIN]
    for i, e in enumerate(entities()):
        parts.append(f"// entity {last + 1 + i}")
        parts.append("{")
        parts.append(f"guid \"{guid()}\"")
        parts.extend(e)
        parts.append("}")
    parts.append(EEND)
    if not text.endswith("\n"):
        text += "\n"
    text += "\n".join(parts) + "\n"

    open(dst, "w", encoding="utf-8", newline=nl).write(text.replace("\n", nl))
    print("brushes:", len(brushes()), "entidades:", len(entities()), "yaw pared:", round(WALL_YAW, 2))


if __name__ == "__main__":
    main()
