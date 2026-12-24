"""Genera el Bar remodelado de zm_montecalo (estetica de brote zombi) y lo inserta en el .map.

Uso:
  python tools/bar_interior/gen_bar_interior.py [--dry-run] [--map <ruta>] [src] [dst]

Caracteristicas (100% idempotente):
- Quita `auto_clip 4 (bar_edificio)` y el antiguo `misc_model mc_bldg_bar` si existieran.
- Inserta en worldspawn (capa `000_Global/05_Interior_Bar`) la estructura jugable de brushes:
  * Paredes exteriores selladas (chapa corrugada exterior, yeso interior, zocalo, tejado principal).
  * SIN tejado/alero sobre la terraza exterior sur (a cielo abierto como en la realidad).
  * 3 accesos amplios funcionales con rampas suaves para NavMesh:
      - Puerta Sur 1 (principal a terraza SO, s=32..104, 72 u.)
      - Puerta Sur 2 (lateral a terraza SE / aseos, s=412..480, 68 u.)
      - Puerta NO (salida al pasillo norte -> carretera general / Zona 5, ~64 u.)
  * Zona de aseos/lavabo con espejo ampliada al fondo Este (s=385..525.5, 132 u. libres).
  * Barra en L abierta (tramo largo paralelo al mural + brazo corto en chaflan hacia NO/-s,+t,
    unidos en inglete exacto) con chapa antideslizante + encimera roja + mural oficial al derecho.
  * Hueco para Quick Revive en la pared Norte (s=120..210, t=304..371).
  * Cristalera oeste limpia (sin tablas clavadas en las ventanas).
- Inserta entidades (props nativos BO3 de brote zombi + iluminacion nocturna calibrada a zm_factory).
"""
import argparse
import math
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DEFAULT_MAP = os.path.join(REPO, "map_source", "zm", "zm_montecalo.map")

LAYER = "000_Global/05_Interior_Bar"
BEGIN = "// === BEGIN_BAR_INTERIOR ==="
END = "// === END_BAR_INTERIOR ==="
EBEGIN = "// === BEGIN_BAR_INTERIOR_ENTITIES ==="
EEND = "// === END_BAR_INTERIOR_ENTITIES ==="

# Esquinas del contorno base (orden antihorario visto desde arriba)
P0 = (1835.1, -1121.5)   # esquina SO (cristalera / pared sur)
P1 = (2349.4, -1229.3)   # esquina SE
C = (2427.4, -866.6)     # esquina NE
D = (1914.4, -759.1)     # esquina N
W = (1688.8, -750.3)     # esquina NO (puerta hacia carretera general)
DOOR_E = (1763.6, -753.2)
DOOR_W = (1699.8, -750.7)

# Puertas en pared Sur (hacia la terraza):
# - Puerta 1: principal (SO, s=32..104 -> 72 u.)
# - Puerta 2: aseos/lavabo (SE, s=412..480 -> 68 u.)
# Entre ambas (s=104..412) queda el pano macizo con la escopeta de pared (s~300).
SOUTH_DOOR_S = (32.0, 104.0)
SOUTH_DOOR2_S = (412.0, 480.0)

FLOOR_Z = 222.0         # justo por encima del terrain patch (216-221 dentro del bar)
TERRACE_Z = 219.0       # pavimento de plaqueta blanca de la terraza exterior sur

# Marco local: s a lo largo de la pared sur (P0->P1), t hacia dentro (norte)
ux, uy = P1[0] - P0[0], P1[1] - P0[1]
L = math.hypot(ux, uy)
ux, uy = ux / L, uy / L
nx, ny = -uy, ux
WALL_YAW = math.degrees(math.atan2(uy, ux))


def W2(s, t):
    return (P0[0] + s * ux + t * nx, P0[1] + s * uy + t * ny)


def guid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def tex(mat, size=128):
    spec = TEX_SPEC.get(mat)
    if spec is not None:
        w, h, ox, oy = spec
        return f"{mat} {w} {h} {ox} {oy} 0 0 lightmap_gray 16384 16384 0 0 0 0"
    return f"{mat} {size} {size} 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0"


def fmt(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


def P(x, y, z):
    return f"( {fmt(x)} {fmt(y)} {fmt(z)} )"


def prism(poly, z0, z1, mat, label, detail=True, top_mat=None, size=128):
    """Brush convexo: poligono 2D antihorario extruido de z0 a z1."""
    lines = [f"// bar_brush ({label})", "{", f' guid "{guid()}"', f' layer "{LAYER}"']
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


def local_ramp(s0, s1, t_low, t_high, z_base, z_low, z_high, mat, label):
    """Rampa suave en coordenadas locales (t_low -> t_high sube de z_low a z_high) para NavMesh."""
    p00 = W2(s0, min(t_low, t_high))
    p10 = W2(s1, min(t_low, t_high))
    p11 = W2(s1, max(t_low, t_high))
    p01 = W2(s0, max(t_low, t_high))
    za = z_low if t_low < t_high else z_high
    zb = z_high if t_low < t_high else z_low
    lines = [f"// bar_brush ({label})", "{", f' guid "{guid()}"', f' layer "{LAYER}"']
    lines.append(f" {P(p00[0], p00[1], z_base)} {P(p10[0], p10[1], z_base)} {P(p11[0], p11[1], z_base)} {tex(CAULK)}")
    lines.append(f" {P(p00[0], p00[1], za)} {P(p01[0], p01[1], zb)} {P(p10[0], p10[1], za)} {tex(mat)}")
    poly = [p00, p10, p11, p01]
    for i in range(4):
        a, b = poly[i], poly[(i + 1) % 4]
        lines.append(f" {P(a[0], a[1], z_base)} {P(a[0], a[1], z_base + 16)} {P(b[0], b[1], z_base)} {tex(mat)}")
    lines.append("}")
    return "\n".join(lines)


def prism_faces(poly, z0, z1, bottom, top, sides, label, detail=False):
    """Brush convexo con material por cara. sides[i] = material de la arista poly[i]->poly[i+1]."""
    lines = [f"// bar_brush ({label})", "{", f' guid "{guid()}"', f' layer "{LAYER}"']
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


# --- Materiales y cotas del edificio ---
OUTLINE = [P0, P1, C, D, W]
TH = 8.0
WALL_Z0 = 200.0
CEIL_Z = 364.0
DROP_CEIL_Z = 359.5     # falso techo desmontable (4.5 u. de plenum bajo el forjado; vigas rojas bajan a 356)
ROOF_Z = 372.0
OVERHANG = 14.0

MAT_EXT = "t7_metal_corrugated_01"            # chapa exterior oscura (fotos 3-4)
MAT_EXT_RUST = "t7_metal_corrugated_rust"     # chapa oxidada
MAT_INT = "core_plaster_light"                # yeso interior
MAT_ZOC = "core_wood_dark"                    # zocalo y marcos
MAT_CEIL = "t7_metal_aged_ceiling_01"         # forjado metalico oscuro sobre el falso techo
MAT_DROP_CEIL = "mc_mat_bar_ceiling"          # falso techo acustico 4x4 placas apocaliptico (Bar)
MAT_DROP_CEIL_BATH = "mc_mat_bar_ceiling_bath"  # falso techo mas humedo/mohoso para el Bano
MAT_CEIL_GRID = "t7_metal_bare_stainless_steel_brushed"  # perfileria metalica T en 3D en huecos rotos
MAT_ROOF = "t7_metal_corrugated_rust"         # tejado oxidado
MAT_TRIM = "t7_metal_black_trim_01"           # canto del tejado / carpinteria metalica
MAT_GLASS = "com_glass_clear"                 # cristal transparente nativo
MAT_FLOOR_TILE = "t7_ceramic_tile_large_white_wide_grout"  # plaqueta blanca interior (Bar + terraza)
MAT_BATH_FLOOR = "t7_ceramic_tile_small_white"             # plaqueta blanca pequena en aseos
MAT_BATH_WALL = "core_plaster_light"
CAULK = "caulk"

MAT_BAR_FRONT = "t7_metal_diamond_plate_worn"        # frontal de chapa antideslizante (fotos 1-2)
MAT_BAR_TOP = "t7_acrylic_red_flake"                  # encimera roja brillante
MAT_BAR_SIDE = "t7_metal_bare_stainless_steel_brushed"
MAT_RED = "t7_acrylic_red_flake"                      # vigas rojas y franja superior
MAT_TABLE = "t7_metal_painted_clean_white"            # tableros blancos
MAT_MURAL = "mc_mat_bar_mural"                        # mural damero + logo KARTING MONTECALO
MAT_CHECKER = "mc_mat_bar_checker"                    # damero inclinado sin costuras para paredes del bar
MAT_LED_EMISSIVE = "mc_mat_farola_led_on"             # panel LED emisivo real (ya en GDT) para plafones del techo
# Decals nativos BO3 de sangre (wc/t7_decal_blood_*) para suelo del Bar y Bano
MAT_BLOOD_POOL = "t7_decal_blood_pool_01"
MAT_BLOOD_POOL_DARK = "t7_decal_blood_pool_01_dark"
MAT_BLOOD_SPLAT = "t7_decal_blood_splatter_02"
MAT_BLOOD_SPRAY_DARK = "t7_decal_blood_spray_01_dark"
MAT_BLOOD_SPRAY = "t7_decal_blood_spray_02"
MAT_BLOOD_SMEAR_1 = "t7_decal_blood_smear_01"
MAT_BLOOD_SMEAR_2 = "t7_decal_blood_smear_02"
# Decals nativos BO3 de suciedad/moho/humedad y sustrato de mortero bajo plaquetas rotas
MAT_SUBFLOOR = "t7_concrete_bare_weathered_01"
MAT_MORTAR_DARK = "t7_asphalt_dirty_dark_desert"
MAT_GRUNGE_DIRT = "t7_decal_grunge_dirt_erosion"
MAT_GRUNGE_CHAR = "t7_decal_grunge_charred_stain_01"
MAT_GRUNGE_OIL_1 = "t7_decal_grunge_oil_stain_01"
MAT_GRUNGE_OIL_2 = "t7_decal_grunge_oil_stain_02"
MAT_GRUNGE_WATER_1 = "t7_decal_grunge_water_stain_01"
MAT_GRUNGE_WATER_4 = "t7_decal_grunge_water_stain_04"
MAT_GRUNGE_PUDDLE = "t7_decal_grunge_water_puddle_02"
# Mural en cara orientada hacia -X: w negativo invierte U horizontalmente para leerse al derecho,
# offset_v alinea el borde inferior con FLOOR_Z=222 (364-222=142 u. de alto).
TEX_SPEC = {
    MAT_MURAL: (-275, 142, 0, 80),
    MAT_CHECKER: (176, 176, 0, 0),
    MAT_FLOOR_TILE: (64, 64, 0, 0),
    MAT_BATH_FLOOR: (48, 48, 0, 0),
    MAT_LED_EMISSIVE: (24, 24, 0, 0),
}


def _offset_poly(poly, d):
    n = len(poly)
    lines = []
    ds = d if isinstance(d, (list, tuple)) else [d] * n
    for i in range(n):
        di = ds[i]
        a, b = poly[i], poly[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ll = math.hypot(dx, dy)
        dx, dy = dx / ll, dy / ll
        nx_, ny_ = dy, -dx
        lines.append(((a[0] + nx_ * di, a[1] + ny_ * di), (dx, dy)))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out


# La cristalera (arista 4, W->P0) se mete 9 u. hacia dentro para quedar detras de mc_bldg_cartel_bar
OUTLINE = _offset_poly(OUTLINE, [0, 0, 0, 0, -(TH + 1)])
OUTER = _offset_poly(OUTLINE, TH)


def _edge_point(i, f):
    n = len(OUTLINE)
    a, b = OUTLINE[i], OUTLINE[(i + 1) % n]
    ip = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
    if f <= 0.0:
        return ip, OUTER[i]
    if f >= 1.0:
        return ip, OUTER[(i + 1) % n]
    dx, dy = b[0] - a[0], b[1] - a[1]
    ll = math.hypot(dx, dy)
    return ip, (ip[0] + dy / ll * TH, ip[1] - dx / ll * TH)


def _frac(i, p):
    a, b = OUTLINE[i], OUTLINE[(i + 1) % len(OUTLINE)]
    dx, dy = b[0] - a[0], b[1] - a[1]
    return ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)


def wall_piece(i, f0, f1, z0, z1, label, ext=MAT_EXT, inn=MAT_INT, end=CAULK, bottom=CAULK, top=CAULK):
    i0, o0 = _edge_point(i, f0)
    i1, o1 = _edge_point(i, f1)
    poly = [o0, o1, i1, i0]
    return prism_faces(poly, z0, z1, bottom, top, [ext, end, inn, end], label)


def inner_strip(i, f0, f1, z0, z1, depth, mat, label):
    n = len(OUTLINE)
    a, b = OUTLINE[i], OUTLINE[(i + 1) % n]
    dx, dy = b[0] - a[0], b[1] - a[1]
    ll = math.hypot(dx, dy)
    nx_, ny_ = -dy / ll * depth, dx / ll * depth
    p0 = (a[0] + dx * f0, a[1] + dy * f0)
    p1 = (a[0] + dx * f1, a[1] + dy * f1)
    poly = [p0, p1, (p1[0] + nx_, p1[1] + ny_), (p0[0] + nx_, p0[1] + ny_)]
    return prism_faces(poly, z0, z1, CAULK, mat, [CAULK, mat, mat, mat], label, detail=True)


def mid_slab(i, f0, f1, z0, z1, off, th, mat, label, contents_detail=True, sides=None):
    n = len(OUTLINE)
    a, b = OUTLINE[i], OUTLINE[(i + 1) % n]
    dx, dy = b[0] - a[0], b[1] - a[1]
    ll = math.hypot(dx, dy)
    ox, oy = dy / ll, -dx / ll
    p0 = (a[0] + dx * f0, a[1] + dy * f0)
    p1 = (a[0] + dx * f1, a[1] + dy * f1)
    q = lambda p, k: (p[0] + ox * k, p[1] + oy * k)
    poly = [q(p0, off + th), q(p1, off + th), q(p1, off), q(p0, off)]
    m = sides or [mat] * 4
    return prism_faces(poly, z0, z1, mat, mat, m, label, detail=contents_detail)


# --- Parametros de planta (revision 2026-12-18) ---
# 1) Zona de aseos/lavabo ampliada al fondo Este: tabique en s = 385..393 (132 u. de ancho interior)
BATH_WALL_S0, BATH_WALL_S1 = 385.0, 393.0
BATH_DOOR_T0, BATH_DOOR_T1 = 24.0, 96.0

# 2) Barra en L abierta (foto 2 + plano rojo):
#    - Tramo largo paralelo al muro trasero del mural: s = 294..314, t = 110..260 (paso camarero s=318..360)
#    - Brazo corto en chaflan abierto (~140 deg): gira en (s=294, t=260) hacia (-s, +t), es decir
#      hacia el cliente y el norte/izquierda (como una L abierta casi perpendicular, NO un gancho hacia atras).
BAR_S0, BAR_S1 = 294.0, 314.0
BAR_T0, BAR_T1 = 110.0, 260.0
BAR_ARM_LEN = 74.0
BAR_ARM_ANG = 148.0   # 148 deg en (s, t): ds = -0.848 (hacia cliente), dt = +0.530 (abierto hacia N)
BACK_S0, BACK_S1 = 363.0, 383.0         # mueble bajo pegado a la cara oeste del tabique de aseos
BACK_T0, BACK_T1 = 108.0, 326.0

# 3) Hueco Quick Revive (reemplaza al PaP en pared Norte: s = 120..210, t = 304..371)
QR_S0, QR_S1 = 120.0, 210.0
QR_CENTER_LOCAL = (165.0, 344.0)
QR_CENTER_WORLD = W2(*QR_CENTER_LOCAL)

# 4) Cristalera (EDGE_WIN: W -> P0) en coordenadas locales (s, t)
_WIN_A = (10.8, 0.0)
_WIN_B = (-209.6, 334.9)
_wl = math.hypot(_WIN_B[0] - _WIN_A[0], _WIN_B[1] - _WIN_A[1])
WIN_U = ((_WIN_B[0] - _WIN_A[0]) / _wl, (_WIN_B[1] - _WIN_A[1]) / _wl)
WIN_N = (-WIN_U[1], WIN_U[0])
if WIN_N[0] < 0:
    WIN_N = (-WIN_N[0], -WIN_N[1])

TABLE_SPECS = [
    (0.20, 50.0, 8.0),
    (0.37, 54.0, -14.0),
    (0.55, 48.0, 5.0),
]


def win_point(f, off):
    return (
        _WIN_A[0] + (_WIN_B[0] - _WIN_A[0]) * f + WIN_N[0] * off,
        _WIN_A[1] + (_WIN_B[1] - _WIN_A[1]) * f + WIN_N[1] * off,
    )


def oriented_box_rot(c, hu, hv, z0, z1, mat, label, extra_deg=0.0, top_mat=None):
    """Caja en coordenadas locales alineada con la cristalera + giro extra (mesas descolocadas)."""
    s, t = c
    rad = math.radians(extra_deg)
    cr, sr = math.cos(rad), math.sin(rad)
    ru = (WIN_U[0] * cr - WIN_U[1] * sr, WIN_U[0] * sr + WIN_U[1] * cr)
    rn = (WIN_N[0] * cr - WIN_N[1] * sr, WIN_N[0] * sr + WIN_N[1] * cr)
    pts = []
    for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        pts.append(W2(s + ru[0] * hu * su + rn[0] * hv * sv, t + ru[1] * hu * su + rn[1] * hv * sv))
    area = sum(pts[i][0] * pts[(i + 1) % 4][1] - pts[(i + 1) % 4][0] * pts[i][1] for i in range(4))
    if area < 0:
        pts.reverse()
    return prism(pts, z0, z1, mat, label, True, top_mat)


def _ccw_world(local_pts):
    pts = [W2(s, t) for (s, t) in local_pts]
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area < 0:
        pts.reverse()
    return pts


def bar_l_polygons(pad=0.0):
    """Devuelve (poly_main, poly_arm) en coordenadas de mundo, unidos con inglete exacto en el codo.

    La barra sigue el plano rojo y la foto 2:
    - Tramo largo paralelo al muro trasero (s = BAR_S0..BAR_S1, t = BAR_T0..BAR_T1).
    - En el codo norte (t = BAR_T1) gira hacia (-s, +t) con angulo BAR_ARM_ANG (~148 deg),
      formando una L abierta (casi perpendicular hacia el cliente/oeste).
    """
    s0 = BAR_S0 - pad
    s1 = BAR_S1 + pad
    t0 = BAR_T0 - pad
    w = s1 - s0

    # Vector unitario del brazo corto (hacia -s, +t) y su normal hacia el lado camarero (+s, +t)
    rad = math.radians(BAR_ARM_ANG)
    du_s, du_t = math.cos(rad), math.sin(rad)      # (-0.848, +0.530)
    # Normal hacia el interior/camarero (queremos +s, +t): (-du_t, du_s) da (-0.530, -0.848), asi que (du_t, -du_s) = (+0.530, +0.848)
    dn_s, dn_t = du_t, -du_s

    # Linea cliente del tramo largo: s = s0; linea cliente del brazo: pasa por (s0, BAR_T1) con dir (du_s, du_t)
    # Punto de inglete cliente (outer corner)
    c_out = (s0, BAR_T1)
    # Interseccion de linea camarero del tramo largo (s = s1) con linea camarero del brazo (desplazada w*dn)
    # Brazo camarero: (s0 + w*dn_s + k*du_s, BAR_T1 + w*dn_t + k*du_t) = (s1, t_in)
    # Como s1 - s0 = w: k*du_s = w*(1 - dn_s) -> k = w*(1 - dn_s) / du_s
    k_in = w * (1.0 - dn_s) / du_s
    c_in = (s1, BAR_T1 + w * dn_t + k_in * du_t)

    # Extremo libre del brazo corto (longitud BAR_ARM_LEN + pad medida desde c_out)
    L_arm = BAR_ARM_LEN + pad
    e_out = (c_out[0] + du_s * L_arm, c_out[1] + du_t * L_arm)
    e_in = (e_out[0] + dn_s * w, e_out[1] + dn_t * w)

    poly_main = _ccw_world([(s0, t0), (s1, t0), c_in, c_out])
    poly_arm = _ccw_world([c_out, c_in, e_in, e_out])
    return poly_main, poly_arm, (c_out, e_out, du_s, du_t, dn_s, dn_t)


def building():
    out = []
    fz = FLOOR_Z
    EDGE_S, EDGE_E, EDGE_N, EDGE_NW, EDGE_WIN = 0, 1, 2, 3, 4

    # --- PARED SUR (hacia terraza): 2 puertas amplias funcionales (SO principal + SE aseos) ---
    Ls = math.hypot(OUTLINE[1][0] - OUTLINE[0][0], OUTLINE[1][1] - OUTLINE[0][1])
    sa1, sb1 = SOUTH_DOOR_S[0] / Ls, SOUTH_DOOR_S[1] / Ls
    sa2, sb2 = SOUTH_DOOR2_S[0] / Ls, SOUTH_DOOR2_S[1] / Ls
    bath_mid_s = 0.5 * (BATH_WALL_S0 + BATH_WALL_S1)
    f_s_bath = _frac(EDGE_S, W2(bath_mid_s, 0.0))
    DOOR_TOP = fz + 96

    out.append(wall_piece(EDGE_S, 0.0, sa1, WALL_Z0, CEIL_Z, "pared_sur_puerta_a", inn=MAT_CHECKER, end=MAT_ZOC))
    out.append(wall_piece(EDGE_S, sb1, f_s_bath, WALL_Z0, CEIL_Z, "pared_sur_puerta_b_bar", inn=MAT_CHECKER, end=MAT_ZOC))
    out.append(wall_piece(EDGE_S, f_s_bath, sa2, WALL_Z0, CEIL_Z, "pared_sur_puerta_b_aseo", inn=MAT_BATH_WALL, end=MAT_ZOC))
    out.append(wall_piece(EDGE_S, sb2, 1.0, WALL_Z0, CEIL_Z, "pared_sur_puerta_c", inn=MAT_BATH_WALL, end=MAT_ZOC))
    out.append(wall_piece(EDGE_S, sa1, sb1, DOOR_TOP, CEIL_Z, "dintel_puerta_sur", ext=MAT_EXT, inn=MAT_CHECKER, end=MAT_ZOC, bottom=MAT_ZOC))
    out.append(wall_piece(EDGE_S, sa1, sb1, WALL_Z0, fz, "umbral_puerta_sur", ext=MAT_ZOC, inn=MAT_ZOC, end=MAT_ZOC, top=MAT_ZOC))
    out.append(wall_piece(EDGE_S, sa2, sb2, DOOR_TOP, CEIL_Z, "dintel_puerta_sur2", ext=MAT_EXT, inn=MAT_BATH_WALL, end=MAT_ZOC, bottom=MAT_ZOC))
    out.append(wall_piece(EDGE_S, sa2, sb2, WALL_Z0, fz, "umbral_puerta_sur2", ext=MAT_ZOC, inn=MAT_ZOC, end=MAT_ZOC, top=MAT_ZOC))
    out.append(inner_strip(EDGE_S, 0.0, sa1, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_sur_a"))
    out.append(inner_strip(EDGE_S, sb1, sa2, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_sur_b"))
    out.append(inner_strip(EDGE_S, sb2, 1.0, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_sur_c"))
    # Rampas suaves exteriores en ambas puertas sur (bajan de FLOOR_Z=222 a TERRACE_Z=219)
    out.append(local_ramp(SOUTH_DOOR_S[0] + 10, SOUTH_DOOR_S[1] + 10, -28.0, -8.0, WALL_Z0, TERRACE_Z, fz - 0.2, MAT_FLOOR_TILE, "rampa_puerta_sur1"))
    out.append(local_ramp(SOUTH_DOOR2_S[0] + 10, SOUTH_DOOR2_S[1] + 10, -28.0, -8.0, WALL_Z0, TERRACE_Z, fz - 0.2, MAT_FLOOR_TILE, "rampa_puerta_sur2"))
    # Pavimento de plaqueta blanca cubriendo toda la terraza exterior sur hasta la barandilla oeste y la valla diagonal
    terrace_poly = [
        W2(14.0, -124.0),
        W2(34.6, -214.0),
        W2(105.0, -195.0),
        W2(485.0, -41.0),
        W2(525.0, -21.0),
        W2(525.0, -8.0),
        W2(2.0, -8.0),
    ]
    out.append(prism(terrace_poly, 192.0, TERRACE_Z, MAT_TRIM, "terraza_suelo_plaqueta", detail=False, top_mat=MAT_FLOOR_TILE))

    # --- PAREDES MACIZAS ESTE (fondo aseos) Y NORTE (carretera general: aseos en yeso + bar en damero) ---
    out.append(wall_piece(EDGE_E, 0.0, 1.0, WALL_Z0, CEIL_Z, "pared_este", ext=MAT_EXT, inn=MAT_BATH_WALL))
    out.append(inner_strip(EDGE_E, 0.0, 1.0, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_este"))
    f_n_bath = _frac(EDGE_N, W2(bath_mid_s, 371.0))
    out.append(wall_piece(EDGE_N, 0.0, f_n_bath, WALL_Z0, CEIL_Z, "pared_norte_aseo", ext=MAT_EXT, inn=MAT_BATH_WALL))
    out.append(wall_piece(EDGE_N, f_n_bath, 1.0, WALL_Z0, CEIL_Z, "pared_norte_bar", ext=MAT_EXT, inn=MAT_CHECKER))
    out.append(inner_strip(EDGE_N, 0.0, 1.0, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_norte"))

    # --- PARED NOROESTE CON PUERTA DE SALIDA A CARRETERA GENERAL (ZONA 5) ---
    fa, fb = sorted((_frac(EDGE_NW, DOOR_E), _frac(EDGE_NW, DOOR_W)))
    out.append(wall_piece(EDGE_NW, 0.0, fa, WALL_Z0, CEIL_Z, "pared_puerta_a", inn=MAT_CHECKER, end=MAT_ZOC))
    out.append(wall_piece(EDGE_NW, fb, 1.0, WALL_Z0, CEIL_Z, "pared_puerta_b", inn=MAT_CHECKER, end=MAT_ZOC))
    out.append(wall_piece(EDGE_NW, fa, fb, DOOR_TOP, CEIL_Z, "dintel_puerta", ext=MAT_EXT, inn=MAT_CHECKER, end=MAT_ZOC, bottom=MAT_ZOC))
    out.append(inner_strip(EDGE_NW, 0.0, fa, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_puerta_a"))
    out.append(inner_strip(EDGE_NW, fb, 1.0, fz, fz + 8, 1.5, MAT_ZOC, "zocalo_puerta_b"))
    out.append(wall_piece(EDGE_NW, fa, fb, WALL_Z0, fz, "umbral_puerta", ext=MAT_ZOC, inn=MAT_ZOC, end=MAT_ZOC, top=MAT_ZOC))
    out.append(local_ramp(-206.0, -142.0, 370.0, 344.0, WALL_Z0, fz - 5.0, fz - 0.5, MAT_BATH_FLOOR, "rampa_puerta_no"))

    # --- CRISTALERA OESTE LIMPIA (sin tablas clavadas en las ventanas) ---
    SILL, HEAD = fz + 34, 332.0
    out.append(wall_piece(EDGE_WIN, 0.0, 1.0, WALL_Z0, SILL, "cristalera_murete", inn=MAT_CHECKER, end=CAULK, top=MAT_TRIM))
    out.append(wall_piece(EDGE_WIN, 0.0, 1.0, HEAD, CEIL_Z, "cristalera_franja_sup", inn=MAT_CHECKER, end=CAULK, bottom=MAT_TRIM))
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

    # --- TEJADO DEL EDIFICIO (sin tejado sobre la terraza sur, que es descubierta en la realidad) ---
    roof_poly = _offset_poly(OUTLINE, TH + OVERHANG)
    out.append(prism_faces(roof_poly, CEIL_Z, ROOF_Z, MAT_CEIL, MAT_ROOF, [MAT_TRIM] * len(roof_poly), "tejado"))

    # Franja roja decorativa pegada a la fachada sur (encima de las puertas, como foto 5)
    out.append(local_box(12.0, 524.0, -10.0, -8.0, CEIL_Z - 20, CEIL_Z - 2, MAT_RED, "fachada_sur_franja_roja", detail=True))

    # Vigas rojas interiores bajo el techo (como foto 1; sobresalen 3.5 u. bajo el falso techo en DROP_CEIL_Z=359.5)
    for k, s in enumerate((55, 165, 275, 360)):
        out.append(local_box(s - 4, s + 4, 0, 371, CEIL_Z - 8, CEIL_Z, MAT_RED, f"viga_{k}", detail=True))

    # --- FALSO TECHO DESMONTABLE APOCALIPTICO (BAR + BANO) ---
    out.extend(drop_ceiling_brushes())

    return out


def _emit_quad_mesh(corners_xyz_uv, mat, label, flip_normal=False):
    """Emite un brush `mesh` solido (`contents detail;`) de 2x2 vertices con UVs exactas.

    `corners_xyz_uv`: [(x00,y00,z00,u00,v00), (x10,...), (x01,...), (x11,...)] donde
    row0 = [p00, p10] (eje C = p00->p10) y row1 = [p01, p11] (eje R = p00->p01).
    La normal del patch en Radiant sigue dR x dC.
    """
    p00, p10, p01, p11 = corners_xyz_uv
    rows = [[p00, p10], [p01, p11]]
    if flip_normal:
        rows = [rows[1], rows[0]]
    lines = [
        f"// bar_mesh ({label})",
        "{",
        f' guid "{guid()}"',
        " mesh",
        " {",
        f' layer "{LAYER}"',
        " contents detail;",
        " toolFlags;",
        f"  {mat}",
        "  lightmap_gray",
        "  2 2 0 8",
    ]
    for row in rows:
        lines.append("  (")
        for x, y, z, ut, vt in row:
            lines.append(
                f"\tv {fmt(x)} {fmt(y)} {fmt(z)} "
                f"t {fmt(ut)} {fmt(vt)} {fmt(ut / 1024.0)} {fmt(vt / 1024.0)}"
            )
        lines.append("  )")
    lines.extend([" }", "}"])
    return "\n".join(lines)


def _ceil_pt(s, t, z=DROP_CEIL_Z):
    """Punto 3D + UV exacta para falso techo 4x4 placas (1 placa = 24 u. = 256 px, 1 tile = 96 u. = 1024 px)."""
    x, y = W2(s, t)
    return (x, y, z, (s / 96.0) * 1024.0, (t / 96.0) * 1024.0)


def _s_min_west(t):
    """Borde interior oeste del Bar en coordenadas locales (s, t) a lo largo de P0->W y W->D."""
    # P0=(0, 0), W=(-219.34, 333.29), D=(3.27, 370.96)
    if t <= 333.29:
        return -219.34 * (t / 333.29)
    return -219.34 + (3.27 - (-219.34)) * ((t - 333.29) / (370.96 - 333.29))


def drop_ceiling_brushes():
    """Falso techo desmontable 60x60 cm (24x24 u.) con huecos rotos, placas descolgadas,
    perfileria T 3D y tuberias oxidadas en el plenum, tanto en el Bar como en el Bano.
    """
    out = []
    TILE = 24.0
    dz = DROP_CEIL_Z

    # Huecos rotos (celdas is_idx, it_idx de 24x24 u., libres de vigas rojas y plafones LED):
    # - Salon Bar: 4 zonas rotas (7 placas)
    #   * (3,2)+(4,2) -> s=72..120, t=48..72 (entrada sur / mesas)
    #   * (8,10)+(9,10) -> s=192..240, t=240..264 (centro-norte frente a barra y Quick Revive)
    #   * (13,3)+(13,4) -> s=312..336, t=72..120 (paso barra / entrada aseos)
    #   * (1,9) -> s=24..48, t=216..240 (junto a la cristalera oeste)
    # - Bano: 2 zonas rotas (3 placas)
    #   * (17,4)+(17,5) -> s=408..432, t=96..144 (entrada del bano)
    #   * (20,12) -> s=480..504, t=288..312 (sobre el lavabo y espejo)
    bar_holes = {(3, 2), (4, 2), (8, 10), (9, 10), (13, 3), (13, 4), (1, 9)}
    bath_holes = {(17, 4), (17, 5), (20, 12)}

    # 1) Placas intactas del triangulo/trapecio oeste (s < 0, entre cristalera P0->W->D y s=0)
    # Se corta en franjas de t de 24 u. (y un corte exacto en W.t=333.29) para seguir P0->W y W->D.
    t_breaks = [float(i * TILE) for i in range(14)] + [333.29, 360.0, 370.40]
    for k in range(len(t_breaks) - 1):
        t0, t1 = t_breaks[k], t_breaks[k + 1]
        if t1 - t0 < 0.5:
            continue
        sm0 = min(0.0, _s_min_west(t0))
        sm1 = min(0.0, _s_min_west(t1))
        if abs(sm0) < 0.25 and abs(sm1) < 0.25:
            continue
        # Evitar arista degenerada de longitud 0 en P0(0,0) o en D(0,370.4)
        p00 = _ceil_pt(min(sm0, -0.25), t0, dz)
        p10 = _ceil_pt(0.0, t0, dz)
        p01 = _ceil_pt(min(sm1, -0.25), t1, dz)
        p11 = _ceil_pt(0.0, t1, dz)
        # dR (+t) x dC (+s) = -Z (mirando hacia abajo al interior del Bar)
        out.append(_emit_quad_mesh([p00, p10, p01, p11], MAT_DROP_CEIL, f"falso_techo_oeste_{k}"))

    # 2) Cuadricula principal del Salon del Bar (s=0..385.5) y del Bano (s=392.5..525.5)
    def emit_tiled_region(s_min, s_max, holes, mat, prefix):
        i_start = int(math.floor(s_min / TILE))
        i_end = int(math.ceil(s_max / TILE))
        j_end = int(math.ceil(371.0 / TILE))
        panel_idx = 0
        for j in range(j_end):
            t0 = max(0.0, j * TILE)
            t1 = min(370.9, (j + 1) * TILE)
            run_s0 = None
            run_s1 = None
            for i in range(i_start, i_end + 1):
                is_open = (i == i_end) or ((i, j) in holes)
                if not is_open:
                    cs0 = max(s_min, i * TILE)
                    cs1 = min(s_max, (i + 1) * TILE)
                    if cs1 - cs0 > 0.25:
                        if run_s0 is None:
                            run_s0, run_s1 = cs0, cs1
                        else:
                            run_s1 = cs1
                else:
                    if run_s0 is not None:
                        p00 = _ceil_pt(run_s0, t0, dz)
                        p10 = _ceil_pt(run_s1, t0, dz)
                        p01 = _ceil_pt(run_s0, t1, dz)
                        p11 = _ceil_pt(run_s1, t1, dz)
                        out.append(_emit_quad_mesh([p00, p10, p01, p11], mat, f"{prefix}_{panel_idx}"))
                        panel_idx += 1
                        run_s0 = run_s1 = None

    emit_tiled_region(0.0, BATH_WALL_S0 + 0.5, bar_holes, MAT_DROP_CEIL, "falso_techo_bar")
    emit_tiled_region(BATH_WALL_S1 - 0.5, 525.5, bath_holes, MAT_DROP_CEIL_BATH, "falso_techo_bano")

    # 3) Perfileria metalica en T 3D rodeando y dividiendo cada hueco roto
    all_holes = bar_holes | bath_holes
    t_bar_w = 0.65  # semiancho de perfil (total 1.3 u.)
    h_edges_done = set()
    v_edges_done = set()
    for (hi, hj) in sorted(all_holes):
        s0, s1 = hi * TILE, (hi + 1) * TILE
        t0, t1 = hj * TILE, (hj + 1) * TILE
        for ts in (t0, t1):
            key = (hi, int(round(ts)))
            if key not in h_edges_done:
                h_edges_done.add(key)
                out.append(local_box(s0 - t_bar_w, s1 + t_bar_w, ts - t_bar_w, ts + t_bar_w,
                                     dz - 0.35, dz + 1.1, MAT_CEIL_GRID, f"perfil_t_h_{hi}_{int(round(ts))}", detail=True))
        for ss in (s0, s1):
            key = (int(round(ss)), hj)
            if key not in v_edges_done:
                v_edges_done.add(key)
                out.append(local_box(ss - t_bar_w, ss + t_bar_w, t0 - t_bar_w, t1 + t_bar_w,
                                     dz - 0.35, dz + 1.1, MAT_CEIL_GRID, f"perfil_t_v_{int(round(ss))}_{hj}", detail=True))

    # 4) Placas descolgadas/colgando inclinadas en 3D dentro de 5 huecos (doble cara para no transparentar por detras)
    # hinge: 's0'|'s1'|'t0'|'t1' (arista apoyada en la perfileria T), tilt_deg: inclinacion hacia abajo
    hanging_specs = [
        (4, 2, "s1", 33.0, MAT_DROP_CEIL, "placa_colgando_entrada"),
        (8, 10, "t1", 28.0, MAT_DROP_CEIL, "placa_colgando_centro"),
        (13, 4, "t1", 35.0, MAT_DROP_CEIL, "placa_colgando_barra"),
        (1, 9, "s0", 25.0, MAT_DROP_CEIL, "placa_colgando_cristalera"),
        (17, 5, "t1", 34.0, MAT_DROP_CEIL_BATH, "placa_colgando_bano"),
    ]
    for hi, hj, hinge, deg, mat, lbl in hanging_specs:
        # Margen de 0.7 u. para que no solape con los perfiles T
        s0, s1 = hi * TILE + 0.7, (hi + 1) * TILE - 0.7
        t0, t1 = hj * TILE + 0.7, (hj + 1) * TILE - 0.7
        rad = math.radians(deg)
        c_ang, s_ang = math.cos(rad), math.sin(rad)

        def tilt_pt(s, t, z_off=0.0):
            # Pivota sobre la arista `hinge` a cota dz - 0.4
            if hinge == "s0":
                d = s - s0
                sn, tn, zn = s0 + d * c_ang, t, (dz - 0.4) - d * s_ang + z_off
            elif hinge == "s1":
                d = s1 - s
                sn, tn, zn = s1 - d * c_ang, t, (dz - 0.4) - d * s_ang + z_off
            elif hinge == "t0":
                d = t - t0
                sn, tn, zn = s, t0 + d * c_ang, (dz - 0.4) - d * s_ang + z_off
            else:  # t1
                d = t1 - t
                sn, tn, zn = s, t1 - d * c_ang, (dz - 0.4) - d * s_ang + z_off
            x, y = W2(sn, tn)
            return (x, y, zn, (s / 96.0) * 1024.0, (t / 96.0) * 1024.0)

        bot_quad = [tilt_pt(s0, t0, 0.0), tilt_pt(s1, t0, 0.0), tilt_pt(s0, t1, 0.0), tilt_pt(s1, t1, 0.0)]
        top_quad = [tilt_pt(s0, t0, 0.8), tilt_pt(s1, t0, 0.8), tilt_pt(s0, t1, 0.8), tilt_pt(s1, t1, 0.8)]
        out.append(_emit_quad_mesh(bot_quad, mat, f"{lbl}_cara_inf", flip_normal=False))
        out.append(_emit_quad_mesh(top_quad, MAT_CEIL, f"{lbl}_cara_sup", flip_normal=True))

    # 5) Conductos y tuberias oxidadas en el plenum (visibles mirando por los huecos rotos)
    plenum_pipes = [
        # (s0, s1, t0, t1, z0, z1, mat, label)
        (64.0, 128.0, 56.5, 62.5, dz + 1.3, CEIL_Z - 0.2, MAT_EXT_RUST, "plenum_conducto_entrada"),
        (184.0, 248.0, 248.0, 254.0, dz + 1.3, CEIL_Z - 0.2, MAT_EXT_RUST, "plenum_conducto_centro"),
        (320.0, 323.5, 66.0, 126.0, dz + 1.5, CEIL_Z - 0.4, MAT_EXT_RUST, "plenum_tubo_barra"),
        (34.0, 37.0, 210.0, 246.0, dz + 1.5, CEIL_Z - 0.4, MAT_EXT_RUST, "plenum_tubo_cristalera"),
        (417.0, 420.5, 90.0, 152.0, dz + 1.4, CEIL_Z - 0.3, MAT_EXT_RUST, "plenum_tubo_bano_a"),
        (423.5, 426.0, 90.0, 152.0, dz + 1.8, CEIL_Z - 0.5, MAT_CEIL_GRID, "plenum_tubo_bano_b"),
        (488.0, 492.5, 282.0, 318.0, dz + 1.3, CEIL_Z - 0.2, MAT_EXT_RUST, "plenum_tubo_bano_lavabo"),
    ]
    for s0, s1, t0, t1, z0, z1, mat, lbl in plenum_pipes:
        out.append(local_box(s0, s1, t0, t1, z0, z1, mat, lbl, detail=True))

    return out


def interior_brushes():
    out = []
    z = FLOOR_Z

    # --- SUELO PRINCIPAL DE PLAQUETA BLANCA + CHAPA ANTIDESLIZANTE EN ZONA BARRA ---
    out.append(prism(OUTLINE, z - 14, z, MAT_FLOOR_TILE, "suelo", detail=False))
    # Suelo de aseos (plaqueta blanca pequena en cuadricula de 12 u. con huecos fisicos de plaquetas rotas)
    out.extend(bath_floor_with_broken_tiles())
    # Chapa antideslizante delante de la barra y pasillo camarero
    out.append(local_box(225.0, 292.0, 96.0, 308.0, z, z + 0.5, MAT_BAR_FRONT, "suelo_chapa_barra", detail=True))
    out.append(local_box(BAR_S1 + 2, BACK_S0, 100.0, 340.0, z, z + 0.5, MAT_BAR_FRONT, "suelo_chapa_camarero", detail=True))

    # --- TABIQUE DE ASEOS (s = 385..393) CON PASO INTERIOR (t = 24..96) Y MURAL AL DERECHO ---
    poly_tab_sur = [W2(BATH_WALL_S0, 0.0), W2(BATH_WALL_S1, 0.0), W2(BATH_WALL_S1, BATH_DOOR_T0), W2(BATH_WALL_S0, BATH_DOOR_T0)]
    out.append(prism_faces(poly_tab_sur, z, CEIL_Z, CAULK, CAULK, [CAULK, MAT_BATH_WALL, MAT_ZOC, MAT_CHECKER], "tabique_aseo_sur", detail=False))
    poly_tab = [W2(BATH_WALL_S0, BATH_DOOR_T1), W2(BATH_WALL_S1, BATH_DOOR_T1), W2(BATH_WALL_S1, 371.0), W2(BATH_WALL_S0, 371.0)]
    # Arista 3 = cara oeste mirando hacia la barra -> MAT_MURAL (con w negativo para leerse al derecho)
    out.append(prism_faces(poly_tab, z, CEIL_Z, CAULK, CAULK, [MAT_ZOC, MAT_BATH_WALL, CAULK, MAT_MURAL], "tabique_aseo_mural", detail=False))
    poly_tab_din = [W2(BATH_WALL_S0, BATH_DOOR_T0), W2(BATH_WALL_S1, BATH_DOOR_T0), W2(BATH_WALL_S1, BATH_DOOR_T1), W2(BATH_WALL_S0, BATH_DOOR_T1)]
    out.append(prism_faces(poly_tab_din, z + 96, CEIL_Z, MAT_ZOC, CAULK, [CAULK, MAT_BATH_WALL, CAULK, MAT_CHECKER], "tabique_aseo_dintel", detail=False))

    # --- LAVABO CON ESPEJO EN ASEOS AMPLIADOS (s=415..505, t=340..369) ---
    out.append(local_box(415.0, 505.0, 340.0, 369.0, z + 30, z + 35, MAT_TABLE, "aseo_lavabo_encimera", detail=True))
    out.append(local_box(420.0, 500.0, 344.0, 369.0, z, z + 30, "core_wood_dark", "aseo_lavabo_mueble", detail=True))
    out.append(local_box(444.0, 476.0, 346.0, 362.0, z + 34.5, z + 35.5, "t7_metal_bare_stainless_steel_brushed", "aseo_lavabo_pila", detail=True))
    # Espejo visible montado sobre la pared norte encima del lavabo (marco oscuro + superficie reflectante)
    out.append(local_box(432.0, 488.0, 368.5, 370.5, z + 46, z + 86, MAT_TRIM, "aseo_espejo_marco", detail=True))
    out.append(local_box(434.5, 485.5, 367.8, 368.8, z + 48.5, z + 83.5, "t7_metal_bare_chrome_brushed", "aseo_espejo_vidrio", detail=True))

    # --- BARRA EN L ABIERTA CON INGLETE EXACTO (foto 2 + plano rojo) ---
    body_main, body_arm, _ = bar_l_polygons(pad=0.0)
    top_main, top_arm, _ = bar_l_polygons(pad=4.0)
    out.append(prism(body_main, z, z + 40, MAT_BAR_FRONT, "barra_cuerpo", detail=False, top_mat=MAT_BAR_SIDE))
    out.append(prism(body_arm, z, z + 40, MAT_BAR_FRONT, "barra_brazo_cuerpo", detail=False, top_mat=MAT_BAR_SIDE))
    out.append(prism(top_main, z + 40, z + 43, MAT_BAR_TOP, "barra_encimera", detail=True))
    out.append(prism(top_arm, z + 40, z + 43, MAT_BAR_TOP, "barra_brazo_encimera", detail=True))
    out.append(local_box(BAR_S0 - 3, BAR_S0 - 1, BAR_T0 + 4, BAR_T1 - 6, z + 4, z + 6, "t7_metal_bare_chrome_brushed", "barra_reposapies", detail=True))

    # Mueble bajo trasero detras de la barra (bajo el mural)
    out.append(local_box(BACK_S0, BACK_S1, BACK_T0, BACK_T1, z, z + 36, "core_wood_dark", "mueble_trasero", detail=False))
    out.append(local_box(BACK_S0 - 2, BACK_S1, BACK_T0 - 2, BACK_T1 + 2, z + 36, z + 38, MAT_BAR_SIDE, "mueble_trasero_tapa", detail=True))

    # Estanteria con botellas en la pared norte detras de la barra (s=270..375, t=352..370)
    out.append(local_box(270.0, 375.0, 352.0, 370.0, z, z + 36, "core_wood_dark", "estanteria_mueble", detail=False))
    out.append(local_box(268.0, 377.0, 350.0, 370.0, z + 36, z + 38, MAT_BAR_SIDE, "estanteria_tapa", detail=True))
    out.append(local_box(270.0, 375.0, 358.0, 370.0, z + 62, z + 64, "core_wood_dark", "balda_1", detail=True))
    out.append(local_box(270.0, 375.0, 358.0, 370.0, z + 84, z + 86, "core_wood_dark", "balda_2", detail=True))

    # --- HUECO / NICHO QUICK REVIVE (pared Norte, s=120..210, t=304..371) ---
    out.append(local_box(QR_S0, QR_S0 + 7, 344.0, 370.0, z, z + 114, MAT_TRIM, "qr_nicho_pilar_o", detail=True))
    out.append(local_box(QR_S1 - 7, QR_S1, 344.0, 370.0, z, z + 114, MAT_TRIM, "qr_nicho_pilar_e", detail=True))
    out.append(local_box(QR_S0, QR_S1, 342.0, 370.0, z + 112, z + 122, MAT_RED, "qr_nicho_dintel", detail=True))
    out.append(local_box(QR_S0 + 7, QR_S1 - 7, 310.0, 369.0, z, z + 0.5, MAT_BAR_FRONT, "qr_nicho_suelo", detail=True))

    # --- PLAFONES LED EMISIVOS VISIBLES EN FALSO TECHO, NICHO QR Y BANO (emparejados 1:1 con cada luz) ---
    # Cada luminaria lleva carcasa oscura (MAT_TRIM) + difusor emisivo saliente (MAT_LED_EMISSIVE) con
    # cara inferior en mesh UV [0.16..0.84] para evitar el marco oscuro de mc_img_farola_led_on_c.
    def led_panel(cs, ct, hs, ht, z_bot, z_top, label, drop=1.0):
        poly_frame = [W2(cs - hs, ct - ht), W2(cs + hs, ct - ht), W2(cs + hs, ct + ht), W2(cs - hs, ct + ht)]
        ls0, ls1 = cs - (hs - 1.5), cs + (hs - 1.5)
        lt0, lt1 = ct - (ht - 1.5), ct + (ht - 1.5)
        poly_lens = [W2(ls0, lt0), W2(ls1, lt0), W2(ls1, lt1), W2(ls0, lt1)]
        # Cara inferior emisiva limpia (UV interior sin el borde negro del tile)
        zl = z_bot - drop - 0.05
        u0, u1 = 160.0, 864.0
        x00, y00 = W2(ls0, lt0)
        x10, y10 = W2(ls1, lt0)
        x01, y01 = W2(ls0, lt1)
        x11, y11 = W2(ls1, lt1)
        lens_face = _emit_quad_mesh(
            [(x00, y00, zl, u0, u0), (x10, y10, zl, u1, u0), (x01, y01, zl, u0, u1), (x11, y11, zl, u1, u1)],
            MAT_LED_EMISSIVE,
            f"{label}_difusor_cara",
        )
        return [
            prism_faces(poly_frame, z_bot, z_top, MAT_TRIM, CAULK, [MAT_TRIM] * 4, f"{label}_marco", detail=True),
            prism_faces(poly_lens, z_bot - drop, z_bot, CAULK, CAULK, [MAT_LED_EMISSIVE] * 4, f"{label}_difusor", detail=True),
            lens_face,
        ]

    out.extend(led_panel(296.0, 195.0, 12.0, 12.0, DROP_CEIL_Z - 1.5, DROP_CEIL_Z, "panel_led_barra"))
    out.extend(led_panel(348.0, 225.0, 12.0, 12.0, DROP_CEIL_Z - 1.5, DROP_CEIL_Z, "panel_led_mural"))
    out.extend(led_panel(125.0, 165.0, 12.0, 12.0, DROP_CEIL_Z - 1.5, DROP_CEIL_Z, "panel_led_centro"))
    out.extend(led_panel(QR_CENTER_LOCAL[0], 353.0, 9.0, 6.0, z + 110.5, z + 112.0, "panel_led_qr", drop=0.8))
    # Fluorescente emisivo centrado en el falso techo del bano (justo encima de bar_light_aseos, 14x58 u.)
    out.extend(led_panel(460.0, 225.0, 7.0, 29.0, DROP_CEIL_Z - 2.0, DROP_CEIL_Z, "panel_led_aseos", drop=2.2))

    # --- MESAS BLANCAS DESCOLOCADAS JUNTO A LA CRISTALERA ---
    for i, (f, off, deg) in enumerate(TABLE_SPECS):
        c = win_point(f, off)
        out.append(oriented_box_rot(c, 20, 15, z + 29, z + 31, MAT_TABLE, f"mesa_{i}_tablero", extra_deg=deg))
        out.append(oriented_box_rot(c, 2, 2, z + 1, z + 29, "t7_metal_dark", f"mesa_{i}_pata", extra_deg=deg))
        out.append(oriented_box_rot(c, 10, 10, z, z + 1, "t7_metal_dark", f"mesa_{i}_base", extra_deg=deg))

    # --- PLAQUETAS ROTAS EN SUELO DEL BAR Y BANO (mortero expuesto + cascotes ceramicos 3D) ---
    out.extend(broken_floor_tile_brushes())

    # --- SUCIEDAD, HUMEDAD Y DESGASTE EN SUELOS Y PAREDES (estilo apocaliptico) ---
    out.extend(grime_decal_brushes())

    # --- MANCHAS Y RASTROS DE SANGRE EN EL SUELO DEL BAR Y DEL BANO ---
    out.extend(blood_decal_brushes())

    return out


def _floor_z_at(s, t):
    """Devuelve la cota superior exacta del pavimento en (s, t) para evitar z-fighting o enterramiento."""
    # Suelo de aseos (plaqueta pequena a +0.5 u.)
    if s >= BATH_WALL_S1 - 1.0:
        return FLOOR_Z + 0.5
    # Chapa antideslizante delante de barra, pasillo camarero y nicho Quick Revive (+0.5 u.)
    if (224.0 <= s <= 293.0 and 95.0 <= t <= 309.0):
        return FLOOR_Z + 0.5
    if (BAR_S1 + 1.0 <= s <= BACK_S0 + 1.0 and 99.0 <= t <= 341.0):
        return FLOOR_Z + 0.5
    if (QR_S0 + 6.0 <= s <= QR_S1 - 6.0 and 309.0 <= t <= 370.0):
        return FLOOR_Z + 0.5
    return FLOOR_Z


def _emit_floor_decal(cs, ct, size_s, size_t, rot_deg, mat, label, alpha=230, z_override=None,
                      sort_layer="Water", z_lift=0.22, feather=False):
    """Emite un brush `mesh` deferred decal sobre el suelo con normal garantizada +Z.

    Si `feather=True` (obligatorio para materiales tileables como `t7_decal_grunge_dirt_erosion`),
    emite una malla 5x5 con alfa 0 en todo el borde exterior para eliminar cortes rectangulares.
    """
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    hs, ht = size_s * 0.5, size_t * 0.5
    local_corners = [(-hs, -ht), (hs, -ht), (-hs, ht), (hs, ht)]
    st_pts = [(cs + ls * ca - lt * sa, ct + ls * sa + lt * ca) for ls, lt in local_corners]
    z_base = z_override if z_override is not None else max(
        _floor_z_at(cs, ct),
        *(_floor_z_at(ps, pt) for ps, pt in st_pts),
    )
    z_dec = z_base + z_lift

    # Comprobar orientacion +Z en el plano (u_s, v_t)
    w00 = W2(cs - hs * ca + ht * sa, ct - hs * sa - ht * ca)
    w10 = W2(cs + hs * ca + ht * sa, ct + hs * sa - ht * ca)
    w01 = W2(cs - hs * ca - ht * sa, ct - hs * sa + ht * ca)
    cross_z = (w01[0] - w00[0]) * (w10[1] - w00[1]) - (w01[1] - w00[1]) * (w10[0] - w00[0])
    flip_rows = cross_z < 0.0

    gn = 5 if (feather or mat == MAT_GRUNGE_DIRT) else 2
    grid_rows = []
    for ri in range(gn):
        fv = ri / float(gn - 1)
        lt = -ht + fv * size_t
        row = []
        for ci in range(gn):
            fu = ci / float(gn - 1)
            ls = -hs + fu * size_s
            wx, wy = W2(cs + ls * ca - lt * sa, ct + ls * sa + lt * ca)
            if gn > 2:
                # Falloff suave hasta 0 en los 4 bordes (sin cortes rectos)
                su = math.sin(math.pi * fu)
                sv = math.sin(math.pi * fv)
                a_v = int(round(alpha * ((su * sv) ** 0.75)))
            else:
                a_v = alpha
            row.append((wx, wy, z_dec, fu * 1024.0, fv * 1024.0, a_v))
        grid_rows.append(row)
    if flip_rows:
        grid_rows.reverse()

    lines = [
        f"// bar_decal ({label})",
        "{",
        f' guid "{guid()}"',
        " mesh",
        " {",
        f' layer "{LAYER}"',
        " contents nonColliding;",
        " toolFlags;",
        f"  {mat}",
        "  lightmap_gray",
        f"  {gn} {gn} 0 8",
    ]
    for row in grid_rows:
        lines.append("  (")
        for x, y, zz, ut, vt, a_v in row:
            lines.append(
                f"\tv {fmt(x)} {fmt(y)} {fmt(zz)} c 255 255 255 {a_v} "
                f"t {fmt(ut)} {fmt(vt)} {fmt(ut / 1024.0)} {fmt(vt / 1024.0)}"
            )
        lines.append("  )")
    lines.extend([
        f'  decalLayerSort "{sort_layer}"',
        "  decalEditorSort -1",
        " }",
        "}",
    ])
    return "\n".join(lines)


def _emit_wall_decal(cs, ct, cz, size_h, size_v, us, ut, ns, nt, mat, label, alpha=210, sort_layer="Grunge",
                     fade_bottom=False):
    """Emite un deferred decal vertical en malla 5x5 con difuminado suave (alfa 0 en bordes)
    para integrarse sin cortes rectangulares sobre el damero y el yeso del Bano.
    """
    os_, ot_ = cs + ns * 0.35, ct + nt * 0.35
    hh, hv = size_h * 0.5, size_v * 0.5
    # Comprobar normal del patch frente a la normal interior de la habitacion
    w00 = W2(os_ - us * hh, ot_ - ut * hh)
    w10 = W2(os_ + us * hh, ot_ + ut * hh)
    wnx, wny = W2(ns, nt)[0] - W2(0.0, 0.0)[0], W2(ns, nt)[1] - W2(0.0, 0.0)[1]
    dr = (0.0, 0.0, size_v)
    dc = (w10[0] - w00[0], w10[1] - w00[1], 0.0)
    cx = dr[1] * dc[2] - dr[2] * dc[1]
    cy = dr[2] * dc[0] - dr[0] * dc[2]
    flip_rows = (cx * wnx + cy * wny) < 0.0

    gn = 5
    grid_rows = []
    for ri in range(gn):
        fv = ri / float(gn - 1)  # 0 = abajo, 1 = arriba
        pz = cz - hv + fv * size_v
        v_px = (1.0 - fv) * 1024.0
        # Difuminado vertical: 0 arriba siempre; abajo 0 si fade_bottom o suave si apoya en zocalo
        sv = math.sin(math.pi * fv) if fade_bottom else math.sin(math.pi * (0.20 + 0.80 * fv))
        row = []
        for ci in range(gn):
            fu = ci / float(gn - 1)
            lh = -hh + fu * size_h
            wx, wy = W2(os_ + us * lh, ot_ + ut * lh)
            su = math.sin(math.pi * fu)
            a_v = int(round(alpha * max(0.0, (su * sv)) ** 0.70))
            row.append((wx, wy, pz, fu * 1024.0, v_px, a_v))
        grid_rows.append(row)
    if flip_rows:
        grid_rows.reverse()

    lines = [
        f"// bar_wall_decal ({label})",
        "{",
        f' guid "{guid()}"',
        " mesh",
        " {",
        f' layer "{LAYER}"',
        " contents nonColliding;",
        " toolFlags;",
        f"  {mat}",
        "  lightmap_gray",
        f"  {gn} {gn} 0 8",
    ]
    for row in grid_rows:
        lines.append("  (")
        for x, y, zz, ut_px, vt_px, a_v in row:
            lines.append(
                f"\tv {fmt(x)} {fmt(y)} {fmt(zz)} c 255 255 255 {a_v} "
                f"t {fmt(ut_px)} {fmt(vt_px)} {fmt(ut_px / 1024.0)} {fmt(vt_px / 1024.0)}"
            )
        lines.append("  )")
    lines.extend([
        f'  decalLayerSort "{sort_layer}"',
        "  decalEditorSort -1",
        " }",
        "}",
    ])
    return "\n".join(lines)


def _emit_noncolliding_quad(stz_uv_pts, mat, label, uv_scale=64.0):
    """Emite un quad `mesh` nonColliding (para mortero expuesto o cascote de plaqueta rota) con normal +Z."""
    w_pts = []
    for ps, pt, pz in stz_uv_pts:
        wx, wy = W2(ps, pt)
        w_pts.append((wx, wy, pz, (ps / uv_scale) * 1024.0, (pt / uv_scale) * 1024.0))
    p00, p10, p01, p11 = w_pts
    drx, dry = p01[0] - p00[0], p01[1] - p00[1]
    dcx, dcy = p10[0] - p00[0], p10[1] - p00[1]
    rows = [[p01, p11], [p00, p10]] if (drx * dcy - dry * dcx) < 0.0 else [[p00, p10], [p01, p11]]
    lines = [
        f"// bar_broken_tile ({label})",
        "{",
        f' guid "{guid()}"',
        " mesh",
        " {",
        f' layer "{LAYER}"',
        " contents nonColliding;",
        " toolFlags;",
        f"  {mat}",
        "  lightmap_gray",
        "  2 2 0 8",
    ]
    for row in rows:
        lines.append("  (")
        for x, y, zz, ut_px, vt_px in row:
            lines.append(
                f"\tv {fmt(x)} {fmt(y)} {fmt(zz)} "
                f"t {fmt(ut_px)} {fmt(vt_px)} {fmt(ut_px / 1024.0)} {fmt(vt_px / 1024.0)}"
            )
        lines.append("  )")
    lines.extend([" }", "}"])
    return "\n".join(lines)


# Huecos reales de plaquetas rotas en la cuadricula de 12 u. del Bano (s=393..525.5 -> 11 cols, t=0.5..370.5)
BATH_TILE = 12.0
BATH_BROKEN_CELLS = {
    # 1) Entrada del bano bajo placa de techo colgada (s~417..441, t~108..132)
    (2, 9), (3, 9), (2, 10),
    # 2) Centro del bano bajo el fluorescente (s~453..489, t~192..228)
    (5, 16), (6, 16), (6, 17), (7, 17),
    # 3) Delante del lavabo y espejo roto (s~441..477, t~300..324)
    (4, 25), (5, 25), (5, 26),
}


def bath_floor_with_broken_tiles():
    """Suelo de aseos (plaqueta blanca pequena a +0.5 u.) recortado fisicamente donde faltan plaquetas rotas."""
    out = []
    z = FLOOR_Z
    s_min, s_max = BATH_WALL_S1, 525.5
    t_min, t_max = 0.5, 370.5
    n_s = int(math.ceil((s_max - s_min) / BATH_TILE))
    n_t = int(math.ceil((t_max - t_min) / BATH_TILE))
    idx = 0
    for j in range(n_t):
        t0 = t_min + j * BATH_TILE
        t1 = min(t_max, t0 + BATH_TILE)
        if t1 - t0 < 0.25:
            continue
        run_s0 = None
        run_s1 = None
        for i in range(n_s + 1):
            is_hole = (i == n_s) or ((i, j) in BATH_BROKEN_CELLS)
            if not is_hole:
                cs0 = s_min + i * BATH_TILE
                cs1 = min(s_max, cs0 + BATH_TILE)
                if cs1 - cs0 > 0.25:
                    if run_s0 is None:
                        run_s0, run_s1 = cs0, cs1
                    else:
                        run_s1 = cs1
            else:
                if run_s0 is not None:
                    out.append(local_box(run_s0, run_s1, t0, t1, z, z + 0.5, MAT_BATH_FLOOR,
                                         f"suelo_aseos_{idx}", detail=True))
                    idx += 1
                    run_s0 = run_s1 = None
    return out


def _broken_tile_shard(cs, ct, z_base, w_s, w_t, rot_deg, tilt_z, mat, label, uv_scale=64.0):
    """Cascote/trozo irregular de plaqueta ceramica levantada e inclinada en 3D (sin colision)."""
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    # Trapecio/cuadrilatero irregular de ceramica partida
    raw = [(-w_s * 0.55, -w_t * 0.45, 0.0), (w_s * 0.48, -w_t * 0.52, tilt_z * 0.35),
           (-w_s * 0.42, w_t * 0.50, tilt_z * 0.70), (w_s * 0.52, w_t * 0.34, tilt_z)]
    pts = [(cs + ls * ca - lt * sa, ct + ls * sa + lt * ca, z_base + dz) for ls, lt, dz in raw]
    return _emit_noncolliding_quad(pts, mat, label, uv_scale=uv_scale)


def broken_floor_tile_brushes():
    """Plaquetas rotas en el suelo del Bar (5 zonas) y del Bano (3 huecos fisicos):
    mortero/hormigon oscuro expuesto + bordes sucios + cascotes ceramicos 3D sin colision.
    """
    out = []
    z = FLOOR_Z

    # --- 1) BAR SALON: 5 zonas de plaquetas partidas/levantadas (cuadricula ~16 u.) ---
    # (cs, ct, rot_deg, hole_w, hole_h, label)
    bar_patches = [
        # Centro del salon (bajo bar_light_centro, junto a los tablones rotos y sangre)
        (136.0, 144.0,  6.0, 32.0, 20.0, "bar_rota_centro_a"),
        (152.0, 158.0, -9.0, 20.0, 18.0, "bar_rota_centro_b"),
        # Entrada sur (justo bajo la placa descolgada del falso techo)
        ( 84.0,  58.0, 14.0, 26.0, 18.0, "bar_rota_entrada_a"),
        ( 96.0,  70.0, -5.0, 16.0, 15.0, "bar_rota_entrada_b"),
        # Zona mesas / cristalera oeste
        ( 26.0, 178.0, -16.0, 28.0, 18.0, "bar_rota_mesas_a"),
        ( 16.0, 194.0,  22.0, 16.0, 14.0, "bar_rota_mesas_b"),
        # Frente a Quick Revive (bajo la segunda placa caida del techo)
        (202.0, 258.0,  8.0, 26.0, 19.0, "bar_rota_qr_a"),
        (188.0, 272.0, -12.0, 18.0, 16.0, "bar_rota_qr_b"),
        # Paso hacia la puerta del bano
        (344.0,  68.0,  5.0, 28.0, 18.0, "bar_rota_paso_bano_a"),
        (360.0,  76.0, -14.0, 17.0, 15.0, "bar_rota_paso_bano_b"),
    ]
    for k, (cs, ct, rot, hw, hh, lbl) in enumerate(bar_patches):
        rad = math.radians(rot)
        ca, sa = math.cos(rad), math.sin(rad)
        # Parche de mortero/hormigon aspero expuesto (levemente irregular)
        raw = [(-hw * 0.52, -hh * 0.48), (hw * 0.48, -hh * 0.52),
               (-hw * 0.46, hh * 0.52), (hw * 0.54, hh * 0.44)]
        pts_sub = [(cs + ls * ca - lt * sa, ct + ls * sa + lt * ca, z + 0.14) for ls, lt in raw]
        out.append(_emit_noncolliding_quad(pts_sub, MAT_SUBFLOOR, f"{lbl}_mortero", uv_scale=48.0))
        # Nucleo interior mas oscuro (grieta/bache de mortero)
        pts_in = [(cs + ls * 0.58 * ca - lt * 0.58 * sa, ct + ls * 0.58 * sa + lt * 0.58 * ca, z + 0.17)
                  for ls, lt in raw]
        out.append(_emit_noncolliding_quad(pts_in, MAT_MORTAR_DARK, f"{lbl}_grieta", uv_scale=48.0))
        # Cerco de suciedad/escombro alrededor del boquete de plaqueta
        out.append(_emit_floor_decal(cs, ct, hw * 2.1, hh * 2.1, rot + 18.0, MAT_GRUNGE_DIRT,
                                     f"{lbl}_borde_sucio", alpha=215, z_override=z, sort_layer="Grunge", z_lift=0.20))
        # 2-3 cascotes de plaqueta ceramica partida/inclinada alrededor
        out.append(_broken_tile_shard(cs + 7.5, ct - 4.0, z + 0.22, 9.5, 6.5, rot + 28.0, 0.95,
                                      MAT_FLOOR_TILE, f"{lbl}_cascote_1", uv_scale=64.0))
        out.append(_broken_tile_shard(cs - 9.0, ct + 6.5, z + 0.20, 7.5, 5.5, rot - 42.0, 0.70,
                                      MAT_FLOOR_TILE, f"{lbl}_cascote_2", uv_scale=64.0))
        if k % 2 == 0:
            out.append(_broken_tile_shard(cs + 12.0, ct + 8.0, z + 0.18, 6.0, 4.8, rot + 65.0, 0.55,
                                          MAT_FLOOR_TILE, f"{lbl}_cascote_3", uv_scale=64.0))

    # --- 2) BANO: mortero expuesto dentro de los huecos fisicos de BATH_BROKEN_CELLS + cascotes ---
    for idx, (ci, cj) in enumerate(sorted(BATH_BROKEN_CELLS)):
        s0 = BATH_WALL_S1 + ci * BATH_TILE
        t0 = 0.5 + cj * BATH_TILE
        cs, ct = s0 + BATH_TILE * 0.5, t0 + BATH_TILE * 0.5
        pts = [(s0 - 0.1, t0 - 0.1, z + 0.10), (s0 + BATH_TILE + 0.1, t0 - 0.1, z + 0.10),
               (s0 - 0.1, t0 + BATH_TILE + 0.1, z + 0.10), (s0 + BATH_TILE + 0.1, t0 + BATH_TILE + 0.1, z + 0.10)]
        mat_sub = MAT_MORTAR_DARK if (idx % 3 == 0) else MAT_SUBFLOOR
        out.append(_emit_noncolliding_quad(pts, mat_sub, f"bano_hueco_mortero_{ci}_{cj}", uv_scale=48.0))
        # Cascote de plaqueta blanca pequena volcado al lado del hueco
        ang = (idx * 57 + 19) % 180 - 90
        out.append(_broken_tile_shard(cs + (4.5 if idx % 2 == 0 else -5.0),
                                      ct + (-3.5 if idx % 3 == 0 else 4.5),
                                      z + 0.58, 7.2, 5.2, ang, 0.85,
                                      MAT_BATH_FLOOR, f"bano_cascote_{ci}_{cj}", uv_scale=48.0))
    # Cercos de suciedad sobre los 3 grupos de plaquetas rotas del bano
    for cs, ct, ss, st, rot, lbl in (
        (425.0, 118.0, 56.0, 48.0, 14.0, "bano_rotas_entrada_sucio"),
        (468.0, 208.0, 72.0, 62.0, -22.0, "bano_rotas_centro_sucio"),
        (456.0, 312.0, 64.0, 52.0, 31.0, "bano_rotas_lavabo_sucio"),
    ):
        out.append(_emit_floor_decal(cs, ct, ss, st, rot, MAT_GRUNGE_DIRT, lbl,
                                     alpha=225, z_override=z + 0.5, sort_layer="Grunge", z_lift=0.18))
    return out


def grime_decal_brushes():
    """Suciedad, mugre, manchas de humedad, barro y grasa en suelos y paredes del Bar y Bano."""
    out = []
    # --- SUELO DEL BAR (manchas grandes de barro/suciedad, carbonilla y grasa en rodapies y centro) ---
    floor_specs = [
        # Gran mancha central de suciedad y barro bajo los tablones rotos y sangre (estilo foto ref)
        (138.0, 152.0, 138.0, 118.0,  15.0, MAT_GRUNGE_DIRT,   235, "Grunge", "bar_sucio_centro_a"),
        (112.0, 128.0, 108.0,  92.0, -32.0, MAT_GRUNGE_CHAR,   195, "Grunge", "bar_sucio_centro_b"),
        (168.0, 168.0,  96.0,  84.0,  48.0, MAT_GRUNGE_OIL_1,  205, "Grunge", "bar_sucio_centro_c"),
        # Entrada sur y paso hacia las mesas (pisadas de barro desde la pista)
        ( 82.0,  46.0, 116.0,  88.0,  12.0, MAT_GRUNGE_DIRT,   230, "Grunge", "bar_sucio_entrada_sur"),
        ( 52.0,  92.0,  94.0,  78.0, -24.0, MAT_GRUNGE_WATER_1,200, "Grunge", "bar_sucio_paso_mesas"),
        # Junto a la cristalera oeste y mesas volcadas
        ( 16.0, 154.0, 110.0,  86.0,  64.0, MAT_GRUNGE_DIRT,   220, "Grunge", "bar_sucio_mesas_a"),
        (-36.0, 218.0, 112.0,  82.0, -45.0, MAT_GRUNGE_CHAR,   185, "Grunge", "bar_sucio_mesas_b"),
        (-84.0, 286.0, 115.0,  84.0,  28.0, MAT_GRUNGE_DIRT,   225, "Grunge", "bar_sucio_pasillo_no_a"),
        (-145.0,330.0,  96.0,  74.0, -18.0, MAT_GRUNGE_OIL_2,  210, "Grunge", "bar_sucio_pasillo_no_b"),
        # Frente al nicho de Quick Revive y pared norte
        (168.0, 286.0, 118.0,  86.0,  -8.0, MAT_GRUNGE_DIRT,   225, "Grunge", "bar_sucio_qr_a"),
        (216.0, 296.0,  88.0,  76.0,  38.0, MAT_GRUNGE_WATER_4,205, "Grunge", "bar_sucio_qr_b"),
        ( 84.0, 326.0, 110.0,  74.0,  10.0, MAT_GRUNGE_CHAR,   195, "Grunge", "bar_sucio_pared_norte"),
        # Frente a la barra y detras de la barra (derrames, grasa, humedad junto a nevera)
        (256.0, 162.0,  92.0, 112.0,   6.0, MAT_GRUNGE_OIL_2,  215, "Grunge", "bar_sucio_barra_frente"),
        (344.0, 268.0,  76.0, 108.0, -12.0, MAT_GRUNGE_OIL_1,  225, "Grunge", "bar_sucio_detras_barra_a"),
        (352.0, 332.0,  68.0,  68.0,  25.0, MAT_GRUNGE_WATER_1,220, "Grunge", "bar_sucio_nevera"),
        (342.0, 152.0,  72.0,  86.0,  18.0, MAT_GRUNGE_DIRT,   220, "Grunge", "bar_sucio_detras_barra_b"),
        # Paso hacia el bano y esquina sur-este del bar
        (338.0,  62.0, 106.0,  74.0,  -6.0, MAT_GRUNGE_DIRT,   230, "Grunge", "bar_sucio_paso_bano"),
        (248.0,  46.0, 114.0,  78.0,  20.0, MAT_GRUNGE_CHAR,   195, "Grunge", "bar_sucio_sur_escopeta"),
        # --- SUELO DEL BANO (mugre intensa, humedad y charcos sucios) ---
        (434.0,  58.0,  86.0,  78.0,  14.0, MAT_GRUNGE_DIRT,   235, "Grunge", "bano_sucio_entrada"),
        (466.0, 146.0, 104.0,  96.0, -26.0, MAT_GRUNGE_CHAR,   205, "Grunge", "bano_sucio_sur"),
        (464.0, 212.0, 112.0, 102.0,  18.0, MAT_GRUNGE_DIRT,   235, "Grunge", "bano_sucio_centro"),
        (488.0, 264.0,  82.0,  88.0, -40.0, MAT_GRUNGE_OIL_1,  215, "Grunge", "bano_sucio_este"),
        (460.0, 318.0,  96.0,  76.0,   8.0, MAT_GRUNGE_WATER_4,230, "Grunge", "bano_sucio_lavabo"),
        (456.0, 316.0,  66.0,  52.0,  12.0, MAT_GRUNGE_PUDDLE, 215, "Water",  "bano_charco_lavabo"),
        (426.0, 120.0,  58.0,  48.0, -18.0, MAT_GRUNGE_PUDDLE, 200, "Water",  "bano_charco_gotera"),
        # Grandes rastros de arrastre de sangre bajo los escombros centrales (como foto ref)
        (142.0, 146.0, 118.0,  64.0,  28.0, MAT_BLOOD_SMEAR_1, 225, "Water",  "bar_arrastre_sangre_centro"),
        (118.0, 162.0,  94.0,  52.0, -42.0, MAT_BLOOD_SMEAR_2, 210, "Water",  "bar_arrastre_sangre_centro_b"),
        (462.0, 198.0,  96.0,  52.0,  68.0, MAT_BLOOD_SMEAR_1, 220, "Water",  "bano_arrastre_sangre"),
    ]
    for cs, ct, ss, st, rot, mat, al, layer_sort, lbl in floor_specs:
        out.append(_emit_floor_decal(cs, ct, ss, st, rot, mat, lbl, alpha=al,
                                     sort_layer=layer_sort, z_lift=0.19 if layer_sort == "Grunge" else 0.23))

    # --- PAREDES SUCIAS / MOHOSAS (water_stain_01/04 + charred difuminado 5x5, SIN dirt_erosion en pared) ---
    z = FLOOR_Z
    # Vectores tangente y normal interior de la cristalera oeste (EDGE_WIN: P0(0,0) -> W(-219.34, 333.29))
    w_len = math.hypot(-219.34, 333.29)
    wu_s, wu_t = -219.34 / w_len, 333.29 / w_len
    wn_s, wn_t = 333.29 / w_len, 219.34 / w_len  # hacia dentro del Bar (+s, +t)
    # Vectores de pared noroeste (EDGE_NW: W(-219.34, 333.29) -> D(3.27, 370.96))
    nw_len = math.hypot(3.27 - (-219.34), 370.96 - 333.29)
    nwu_s, nwu_t = (3.27 + 219.34) / nw_len, (370.96 - 333.29) / nw_len
    nwn_s, nwn_t = nwu_t, -nwu_s  # hacia dentro del Bar (+s, -t)

    wall_specs = [
        # --- BAR PARED SUR (t=0.5, normal interior +t): water_stain_01 protagonista + humedad suave ---
        ( 18.0,   0.5, z + 58.0,  34.0, 108.0, 1.0, 0.0,  0.0,  1.0, MAT_GRUNGE_WATER_1, 225, False, "bar_pared_s_izq"),
        (165.0,   0.5, z + 58.0, 138.0, 112.0, 1.0, 0.0,  0.0,  1.0, MAT_GRUNGE_WATER_1, 230, False, "bar_pared_s_a"),
        (248.0,   0.5, z + 64.0, 132.0, 116.0, 1.0, 0.0,  0.0,  1.0, MAT_GRUNGE_WATER_4, 215, False, "bar_pared_s_mid"),
        (322.0,   0.5, z + 56.0, 128.0, 110.0, 1.0, 0.0,  0.0,  1.0, MAT_GRUNGE_WATER_1, 230, False, "bar_pared_s_b"),
        (215.0,   0.5, z + 98.0, 145.0,  76.0, 1.0, 0.0,  0.0,  1.0, MAT_GRUNGE_WATER_1, 185, True,  "bar_pared_s_alta"),

        # --- BAR PARED NORTE (t=370.5, normal interior -t): sustituye el dirt_erosion brusco por water_stain_01 suave ---
        ( 38.0, 370.5, z + 60.0, 118.0, 114.0, 1.0, 0.0,  0.0, -1.0, MAT_GRUNGE_WATER_1, 230, False, "bar_pared_n_o1"),
        ( 92.0, 370.5, z + 66.0, 104.0, 118.0, 1.0, 0.0,  0.0, -1.0, MAT_GRUNGE_WATER_4, 210, False, "bar_pared_n_o2"),
        ( 64.0, 370.5, z + 98.0, 124.0,  72.0, 1.0, 0.0,  0.0, -1.0, MAT_GRUNGE_WATER_1, 190, True,  "bar_pared_n_alta"),
        (165.0, 370.5, z + 54.0,  78.0,  98.0, 1.0, 0.0,  0.0, -1.0, MAT_GRUNGE_WATER_1, 215, False, "bar_nicho_qr_fondo"),
        (244.0, 370.5, z + 58.0,  86.0, 112.0, 1.0, 0.0,  0.0, -1.0, MAT_GRUNGE_WATER_1, 225, False, "bar_pared_n_e"),
        (320.0, 370.5, z + 72.0, 110.0, 118.0, 1.0, 0.0,  0.0, -1.0, MAT_GRUNGE_WATER_4, 200, False, "bar_pared_n_estant"),

        # --- BAR PARED NOROESTE (flancos de puerta a Carretera Zona 5) ---
        (-196.0, 337.2, z + 60.0,  52.0, 112.0, nwu_s, nwu_t, nwn_s, nwn_t, MAT_GRUNGE_WATER_1, 225, False, "bar_pared_no_a"),
        ( -54.0, 361.3, z + 62.0, 118.0, 114.0, nwu_s, nwu_t, nwn_s, nwn_t, MAT_GRUNGE_WATER_1, 225, False, "bar_pared_no_b"),

        # --- BAR MURETE BAJO DE LA CRISTALERA OESTE (entre zocalo z+8 y alfeizar z+32) ---
        ( -55.0,  83.3, z + 20.0, 118.0,  24.0, wu_s, wu_t, wn_s, wn_t, MAT_GRUNGE_WATER_1, 220, False, "bar_cristalera_bajo_a"),
        (-138.0, 209.5, z + 20.0, 128.0,  24.0, wu_s, wu_t, wn_s, wn_t, MAT_GRUNGE_WATER_4, 215, False, "bar_cristalera_bajo_b"),
        (-192.0, 291.6, z + 20.0,  82.0,  24.0, wu_s, wu_t, wn_s, wn_t, MAT_GRUNGE_WATER_1, 220, False, "bar_cristalera_bajo_c"),

        # --- BAR TABIQUE OESTE DEL BANO (s=385.0, normal -s): paso al bano y laterales sin tapar el logo ---
        (385.0,  12.0, z + 56.0,  22.0, 108.0, 0.0, 1.0, -1.0,  0.0, MAT_GRUNGE_WATER_1, 225, False, "bar_tabique_sur"),
        (385.0, 114.0, z + 42.0,  46.0,  80.0, 0.0, 1.0, -1.0,  0.0, MAT_GRUNGE_WATER_1, 205, False, "bar_tabique_bajo_s"),
        (385.0, 344.0, z + 58.0,  52.0, 108.0, 0.0, 1.0, -1.0,  0.0, MAT_GRUNGE_WATER_1, 215, False, "bar_tabique_norte"),

        # --- BANO PARED ESTE (s=525.0, normal interior -s) ---
        (525.0,  86.0, z + 58.0, 136.0, 112.0, 0.0, 1.0, -1.0,  0.0, MAT_GRUNGE_WATER_1, 230, False, "bano_pared_e_a"),
        (525.0, 198.0, z + 62.0, 146.0, 118.0, 0.0, 1.0, -1.0,  0.0, MAT_GRUNGE_WATER_4, 225, False, "bano_pared_e_b"),
        (525.0, 304.0, z + 58.0, 132.0, 112.0, 0.0, 1.0, -1.0,  0.0, MAT_GRUNGE_WATER_1, 230, False, "bano_pared_e_c"),
        (525.0, 214.0, z + 34.0,  68.0,  56.0, 0.0, 1.0, -1.0,  0.0, MAT_BLOOD_SPLAT,    205, True,  "bano_pared_e_sangre"),

        # --- BANO PARED NORTE (t=370.5, normal interior -t, alrededor del lavabo y espejo) ---
        (418.0, 370.5, z + 60.0,  78.0, 112.0, 1.0, 0.0,  0.0, -1.0, MAT_GRUNGE_WATER_1, 230, False, "bano_pared_n_o"),
        (506.0, 370.5, z + 60.0,  72.0, 112.0, 1.0, 0.0,  0.0, -1.0, MAT_GRUNGE_WATER_1, 230, False, "bano_pared_n_e"),
        (460.0, 370.5, z + 106.0,122.0,  58.0, 1.0, 0.0,  0.0, -1.0, MAT_GRUNGE_WATER_4, 210, True,  "bano_pared_n_arriba"),

        # --- BANO TABIQUE OESTE INTERIOR (s=393.0, normal interior +s) ---
        (393.0, 174.0, z + 58.0, 138.0, 112.0, 0.0, 1.0,  1.0,  0.0, MAT_GRUNGE_WATER_1, 230, False, "bano_tabique_o_a"),
        (393.0, 296.0, z + 60.0, 134.0, 114.0, 0.0, 1.0,  1.0,  0.0, MAT_GRUNGE_WATER_4, 225, False, "bano_tabique_o_b"),
        (393.0, 148.0, z + 40.0,  58.0,  54.0, 0.0, 1.0,  1.0,  0.0, MAT_BLOOD_SPRAY_DARK, 195, True, "bano_tabique_sangre"),

        # --- BANO PARED SUR (t=0.5, normal interior +t) ---
        (408.0,   0.5, z + 56.0,  46.0, 108.0, 1.0, 0.0,  0.0,  1.0, MAT_GRUNGE_WATER_1, 220, False, "bano_pared_s_o"),
        (508.0,   0.5, z + 56.0,  48.0, 108.0, 1.0, 0.0,  0.0,  1.0, MAT_GRUNGE_WATER_4, 220, False, "bano_pared_s_e"),
    ]
    for cs, ct, cz, sh, sv, us, ut, ns, nt, mat, al, fb, lbl in wall_specs:
        out.append(_emit_wall_decal(cs, ct, cz, sh, sv, us, ut, ns, nt, mat, lbl, alpha=al, fade_bottom=fb))
    return out


def blood_decal_brushes():
    """Manchas, charcos y rastros de sangre (decals nativos BO3) en el suelo del Bar y del Bano."""
    # (cs, ct, size_s, size_t, rot_deg, mat, alpha, label)
    specs = [
        # --- SALON DEL BAR ---
        # 1) Entrada principal sur: rastro entrando desde la terraza + salpicadura
        (72.0, 32.0, 52.0, 44.0, 22.0, MAT_BLOOD_SPLAT, 225, "bar_entrada_sur_splat"),
        (88.0, 64.0, 58.0, 38.0, 58.0, MAT_BLOOD_SPRAY_DARK, 215, "bar_entrada_sur_rastro"),
        # 2) Zona de mesas / cristalera oeste
        (28.0, 128.0, 62.0, 56.0, -35.0, MAT_BLOOD_POOL_DARK, 235, "bar_mesas_charco"),
        (-14.0, 186.0, 48.0, 42.0, 115.0, MAT_BLOOD_SPLAT, 220, "bar_cristalera_splat"),
        # 3) Centro del salon (bajo bar_light_centro, bien visible al spawnear)
        (134.0, 154.0, 68.0, 62.0, 18.0, MAT_BLOOD_POOL, 240, "bar_centro_charco"),
        (164.0, 178.0, 56.0, 42.0, -48.0, MAT_BLOOD_SPRAY, 215, "bar_centro_spray"),
        # 4) Frente al nicho de Quick Revive (alguien cayo intentando revivir)
        (162.0, 282.0, 60.0, 54.0, 74.0, MAT_BLOOD_POOL_DARK, 235, "bar_qr_charco"),
        (184.0, 260.0, 44.0, 38.0, -15.0, MAT_BLOOD_SPLAT, 220, "bar_qr_splat"),
        # 5) Delante de la barra en L (sobre la chapa antideslizante, junto al taburete volcado)
        (264.0, 176.0, 54.0, 50.0, -24.0, MAT_BLOOD_POOL, 235, "bar_barra_charco"),
        (252.0, 238.0, 46.0, 40.0, 132.0, MAT_BLOOD_SPLAT, 225, "bar_barra_splat"),
        # 6) Detras de la barra / zona camarero (bajo el mural Karting Montecalo)
        (338.0, 214.0, 50.0, 58.0, 12.0, MAT_BLOOD_POOL_DARK, 240, "bar_camarero_charco"),
        (340.0, 154.0, 44.0, 52.0, -78.0, MAT_BLOOD_SPRAY_DARK, 220, "bar_camarero_spray"),
        # 7) Pasillo noroeste hacia la puerta a carretera general (Zona 5)
        (-38.0, 316.0, 62.0, 44.0, 162.0, MAT_BLOOD_SPRAY, 220, "bar_pasillo_no_spray"),
        # 8) Rastro cruzando hacia la puerta interior de los aseos
        (354.0, 58.0, 54.0, 36.0, 6.0, MAT_BLOOD_SPRAY_DARK, 225, "bar_hacia_bano_rastro"),

        # --- BANO / ASEOS (s=393..525.5, sobre plaqueta blanca pequena Z=222.72) ---
        # 9) Continuacion del rastro nada mas cruzar la puerta interior del bano
        (422.0, 62.0, 48.0, 38.0, -8.0, MAT_BLOOD_SPRAY, 230, "bano_entrada_rastro"),
        # 10) Cerca de la puerta sur de aseos (hacia la terraza)
        (450.0, 44.0, 46.0, 42.0, 44.0, MAT_BLOOD_SPLAT, 225, "bano_puerta_sur_splat"),
        # 11) Escena central bajo el fluorescente (bar_light_aseos)
        (458.0, 182.0, 66.0, 60.0, 28.0, MAT_BLOOD_POOL, 242, "bano_centro_charco"),
        (482.0, 224.0, 54.0, 48.0, -64.0, MAT_BLOOD_POOL_DARK, 235, "bano_centro_charco_oscuro"),
        (434.0, 218.0, 48.0, 42.0, 112.0, MAT_BLOOD_SPLAT, 225, "bano_centro_splat"),
        # 12) Frente al lavabo y espejo (alguien herido se apoyo en la pila)
        (456.0, 308.0, 56.0, 48.0, 15.0, MAT_BLOOD_POOL_DARK, 240, "bano_lavabo_charco"),
        (490.0, 314.0, 44.0, 38.0, -32.0, MAT_BLOOD_SPRAY_DARK, 225, "bano_lavabo_spray"),
        # 13) Esquina este del bano
        (498.0, 132.0, 46.0, 40.0, 82.0, MAT_BLOOD_SPLAT, 220, "bano_este_splat"),
    ]
    return [
        _emit_floor_decal(cs, ct, ss, st, rot, mat, lbl, alpha=al)
        for (cs, ct, ss, st, rot, mat, al, lbl) in specs
    ]


def brushes():
    return building() + interior_brushes()


def ent_model(model, s, t, zz, yaw_off=0.0, scale=1.0, pitch=0.0, roll=0.0):
    x, y = W2(s, t)
    yaw = (WALL_YAW + yaw_off) % 360
    return [
        f'layer "{LAYER}"', '"classname" "misc_model"', f'"model" "{model}"',
        f'"origin" "{fmt(x)} {fmt(y)} {fmt(zz)}"', f'"angles" "{fmt(pitch)} {fmt(yaw)} {fmt(roll)}"',
        '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"', '"lightingstate4" "1"',
        f'"modelscale" "{fmt(scale)}"', '"static" "1"',
    ]


def ent_light(name, s, t, zz, color="0.88 0.92 0.96", radius=220, stops=9.0, spot=True,
              fov_outer=115, fov_inner=40, shadows=True, superellipse="0.2 1 0.2 1",
              roundness="0.85", far_edge="0.45", cut_on=0):
    x, y = W2(s, t)
    light_type = "PRIMARY_SPOT" if spot else "PRIMARY_OMNI"
    if shadows:
        spawnflags = "68" if spot else "66"
        noshadow = "0"
    else:
        spawnflags = "84" if spot else "82"
        noshadow = "1"
    kv = [
        f'layer "{LAYER}"', '"classname" "light"', f'"PRIMARY_NOSHADOWMAP" "{noshadow}"', f'"_color" "{color}"',
        '"animmode" "loop"', '"animscale" "1"', '"bulbRadius" "0.01"',
        '"def" "white_light"', '"dirSpan" "100 100 100"', '"exploderFade" "1"',
        f'"name" "{name}"', f'"origin" "{fmt(x)} {fmt(y)} {fmt(zz)}"', f'"radius" "{radius}"',
        '"shadowUpdate" "Never"', f'"stops" "{stops}"', '"ENABLE_FALLOFF" "1"', f'"PRIMARY_TYPE" "{light_type}"',
        '"client_server" "ClientSide"', '"def_tile" "1 1"', '"excludeDedicated" "Off"', '"falloffdistance" "12"',
        f'"far_edge" "{far_edge}"', f'"fov_outer" "{fov_outer}"', f'"fov_inner" "{fov_inner}"',
        '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"', '"lightingstate4" "1"',
        '"penumbraRadius" "2.5"', f'"roundness" "{roundness}"', '"shadowmapScale" "1"',
        f'"superellipse" "{superellipse}"', '"volumetricSampleCount" "1"', f'"spawnflags" "{spawnflags}"',
    ]
    if cut_on > 0:
        kv.append(f'"cut_on" "{cut_on}"')
    return kv


def win_yaw():
    return math.degrees(math.atan2(-WIN_N[1], -WIN_N[0])) % 360


def entities():
    z = FLOOR_Z
    ents = []

    # --- TABURETES DELANTE DE LA BARRA EN L ABIERTA (3 en tramo largo + 2 en brazo corto, 1 volcado) ---
    for i, t in enumerate((132, 176, 220)):
        ents.append(ent_model("p7_barstool_modern_02_red", BAR_S0 - 20, t, z, yaw_off=(i * 37) % 90))
    # 2 taburetes frente al brazo corto en chaflan (lado cliente = -dn)
    _, _, (c_out, _, du_s, du_t, dn_s, dn_t) = bar_l_polygons(pad=0.0)
    for k, dist in enumerate((26.0, 62.0)):
        bs = c_out[0] + du_s * dist - dn_s * 22.0
        bt = c_out[1] + du_t * dist - dn_t * 22.0
        if k == 1:
            ents.append(ent_model("p7_barstool_modern_02_red", bs - 4, bt - 6, z + 10, yaw_off=30, pitch=90))
        else:
            ents.append(ent_model("p7_barstool_modern_02_red", bs, bt, z, yaw_off=55))

    # --- BOTELLAS, VASOS, BARRILES Y EQUIPAMIENTO DETRAS DE LA BARRA ---
    liquor = [
        "p7_bottle_glass_liquor_01", "p7_bottle_glass_liquor_02", "p7_bottle_glass_liquor_03",
        "p7_bottle_glass_liquor_04", "p7_bottle_glass_wine_01",
    ]
    k = 0
    for s in range(280, 368, 16):
        ents.append(ent_model(liquor[k % 5], s, 360, z + 38, yaw_off=(k * 53) % 360))
        k += 1
    for s in range(278, 368, 18):
        ents.append(ent_model(liquor[(k + 2) % 5], s, 362, z + 64, yaw_off=(k * 41) % 360))
        k += 1
    for s in range(282, 366, 22):
        if abs(s - 298) < 14:
            continue  # hueco para el farol de tormenta
        ents.append(ent_model(liquor[(k + 1) % 5], s, 362, z + 86, yaw_off=(k * 29) % 360))
        k += 1
    for t in range(130, 210, 18):
        ents.append(ent_model(liquor[k % 5], BACK_S1 - 8, t, z + 38, yaw_off=(k * 67) % 360))
        k += 1

    # Vasos sobre la encimera roja
    ents.append(ent_model("p6_bar_beer_glass", BAR_S0 + 6, 145, z + 43))
    ents.append(ent_model("p6_bar_beer_glass", BAR_S0 + 10, 205, z + 43, pitch=90, yaw_off=35))
    ents.append(ent_model("p7_bartop_glass_wine", BAR_S0 + 4, 244, z + 43))
    # Radio, nevera y barril detras de la barra
    ents.append(ent_model("p7_zm_der_radio_receiver", BACK_S0 + 8, 290, z + 38, yaw_off=180))
    ents.append(ent_model("p7_cai_fridge_metal_plant", 368, 348, z, yaw_off=180))
    ents.append(ent_model("p7_barrel_keg_beer_metal", 336, 128, z, yaw_off=15))
    # 2 pantallas de TV pegadas al mural (yaw_off=270 orienta la pantalla frontal hacia -s, sin atravesar al bano)
    for t in (140, 305):
        ents.append(ent_model("p7_consumer_grade_monitor_wall_medium", BATH_WALL_S0 - 2.5, t, z + 94, yaw_off=270))

    # --- LAVABO CON ESPEJO EN ASEOS AMPLIADOS (s=415..505, t=340..370) ---
    ents.append(ent_model("p7_faucet_kitchen_stainless_modern_01", 460, 361.0, z + 35, yaw_off=270))
    ents.append(ent_model("p7_medical_dispenser_soap", 498, 369.0, z + 46, yaw_off=270))
    ents.append(ent_model("p7_dispenser_paper_towel", 418, 369.0, z + 52, yaw_off=270))
    ents.append(ent_model("p7_trashcan_metal_modern_paper", 512, 310, z, yaw_off=180))
    ents.append(ent_model("p7_debris_glass_shards_04_mirror", 460, 312, z + 0.5, yaw_off=40))

    # --- MESAS, SILLAS Y SOFAS DESCOLOCADOS JUNTO A LA CRISTALERA (sin tablas en ventanas) ---
    wy = win_yaw()
    for idx, (f, off, deg) in enumerate(TABLE_SPECS):
        s, t = win_point(f, off)
        for side in (-1, 1):
            cs = s + WIN_N[0] * 30 + WIN_U[0] * 14 * side
            ct = t + WIN_N[1] * 30 + WIN_U[1] * 14 * side
            if (idx == 0 and side == 1) or (idx == 2 and side == -1):
                ents.append(ent_model("p7_chair_wood_fancy_01", cs + 6, ct, z + 10, yaw_off=wy + 35 * side, pitch=90))
            else:
                ents.append(ent_model("p7_chair_wood_fancy_01", cs, ct, z, yaw_off=wy + deg + 12 * side))
    for f in (0.28, 0.46):
        ss, tt = win_point(f, 18.0)
        ents.append(ent_model("p7_couch_modern_leather", ss, tt, z, yaw_off=(wy + 180) % 360, scale=0.85))

    # --- ESCOMBRO APOCALIPTICO EN SUELO DEL BAR Y BANO (tablones, periodicos, cristales, botellas, trapos) ---
    # Todo static sin clip para que el jugador y los zombis caminen sin engancharse
    # 1) Monton central de tablones rotos y escombros sobre la mancha central (estilo foto ref)
    ents.append(ent_model("p7_debris_wood_plank_old_64", 132, 148, z + 0.8, yaw_off=24, scale=0.82))
    ents.append(ent_model("p7_debris_wood_plank_old_64", 148, 136, z + 1.4, yaw_off=108, scale=0.72, pitch=2))
    ents.append(ent_model("p7_debris_wood_plank_old_64", 158, 162, z + 1.0, yaw_off=152, scale=0.68))
    ents.append(ent_model("p7_debris_wood_plank_old_64", 82, 54, z + 0.8, yaw_off=42, scale=0.70))
    ents.append(ent_model("p7_debris_wood_plywood_4x8_cracked", 242, 42, z + 0.8, yaw_off=16, scale=0.58))
    # 2) Periodicos, papeles, vasos y trapos desperdigados por el Bar
    bar_clutter = [
        ("p7_debris_newspaper_01", 118, 174, 0.5, 32, 0.95),
        ("p7_debris_newspaper_02", 162, 120, 0.5, 118, 0.90),
        ("p7_debris_newspaper_03", 76, 86, 0.5, 65, 0.95),
        ("p7_debris_newspaper_04", 204, 246, 0.5, 145, 0.90),
        ("p7_debris_newspaper_05", 32, 166, 0.5, 22, 0.92),
        ("p7_debris_newspaper_06", 340, 82, 0.5, 88, 0.90),
        ("p7_debris_newspaper_07", -46, 294, 0.5, 134, 0.95),
        ("p7_debris_paper_sheet_01", 148, 184, 0.5, 50, 1.0),
        ("p7_debris_paper_sheet_01", 92, 138, 0.5, 170, 1.0),
        ("p7_debris_paper_sheet_01", 258, 132, 0.5, 95, 1.0),
        ("p7_debris_trash_paper_02", 140, 295, 0.5, 45, 1.0),
        ("p7_debris_trash_paper_03", 184, 96, 0.5, 125, 1.0),
        ("p7_debris_trash_paper_04", 135, 95, 0.5, 200, 1.0),
        ("p7_debris_trash_paper_04", 352, 242, 0.5, 35, 1.0),
        ("p7_debris_trash_cup_red_02", 278, 232, 0.5, 20, 1.0),
        ("p7_debris_trash_cup_red_02", 122, 132, 0.5, 165, 1.0),
        ("p7_debris_trash_cup_coffee_02", 85, 220, 0.5, 130, 1.0),
        ("p7_debris_trash_cup_coffee_02", 196, 268, 0.5, 75, 1.0),
        ("p7_debris_glass_shards_01", 150, 152, 0.5, 40, 1.0),
        ("p7_debris_glass_shards_03", 272, 175, 0.5, 70, 1.0),
        ("p7_debris_glass_shards_01", 342, 192, 0.5, 155, 1.0),
        ("mc_prop_bottle_broken", 128, 164, 0.5, 15, 1.0),
        ("mc_prop_bottle_broken_brown", 254, 154, 0.5, 110, 1.0),
        ("mc_prop_bottle_broken", 42, 122, 0.5, 225, 1.0),
        ("mc_prop_bottle_broken_brown", 346, 316, 0.5, 65, 1.0),
        ("p7_debris_clothing_tshirts_01", 64, 304, 0.5, 48, 0.90),
        ("p7_debris_clothing_pants_01", 196, 56, 0.5, 132, 0.90),
        ("p7_foliage_leaves_ivy_dead_32x16", 68, 22, 0.4, 18, 1.15),
        ("p7_foliage_leaves_ivy_dead_32x16", -124, 338, 0.4, 112, 1.15),
    ]
    for mdl, cs, ct, zo, yoff, sc in bar_clutter:
        ents.append(ent_model(mdl, cs, ct, _floor_z_at(cs, ct) + zo, yaw_off=yoff, scale=sc))
    ents.append(ent_model("p7_trashcan_metal_modern_paper", 20, 18, z, yaw_off=0))

    # 3) Suciedad y escombros dentro del Bano (sobre plaqueta z+0.5)
    bath_clutter = [
        ("p7_debris_wood_plank_old_64", 442, 154, 0.8, 62, 0.55),
        ("p7_debris_newspaper_08", 436, 108, 0.5, 25, 0.88),
        ("p7_debris_newspaper_02", 488, 252, 0.5, 140, 0.85),
        ("p7_debris_paper_sheet_01", 452, 232, 0.5, 78, 1.0),
        ("p7_debris_trash_paper_02", 494, 302, 0.5, 15, 1.0),
        ("p7_debris_trash_paper_03", 418, 264, 0.5, 110, 1.0),
        ("p7_debris_trash_cup_red_02", 496, 168, 0.5, 50, 1.0),
        ("mc_prop_bottle_broken", 484, 134, 0.5, 35, 1.0),
        ("p7_debris_glass_shards_01", 468, 212, 0.5, 92, 1.0),
        ("p7_debris_clothing_tshirts_02", 498, 220, 0.5, 165, 0.88),
    ]
    for mdl, cs, ct, zo, yoff, sc in bath_clutter:
        ents.append(ent_model(mdl, cs, ct, z + 0.5 + zo, yaw_off=yoff, scale=sc))

    # --- ILUMINACION NOCTURNA INTERIOR (1:1 con cada luminaria emisiva visible, calibrada a zm_factory) ---
    # Todas las PRIMARY_SPOT activan sombras reales (sf=68) y superellipse suave (0.2 1 0.2 1)
    # para impedir fugas entre bano/salon/exterior y evitar bordes circulares duros en paredes.
    # Plafones LED emisivos de techo (panel_led_barra, panel_led_mural, panel_led_centro):
    ceiling_lights = (
        ("bar_light_barra",   296, 195, "1.0 0.84 0.62", 260, 9.1, 115, 40),   # calida sobre la barra en L
        ("bar_light_mural",   348, 225, "1.0 0.90 0.78", 220, 9.0, 115, 38),   # extra tras la barra: mural + TVs
        ("bar_light_centro",  125, 165, "0.90 0.93 0.97", 275, 9.0, 115, 40),  # neutra en salon principal y mesas
    )
    for name, ls, lt, col, rad, stops, fovo, fovi in ceiling_lights:
        ents.append(ent_light(name, ls, lt, CEIL_Z - 12, color=col, radius=rad, stops=stops, spot=True,
                              fov_outer=fovo, fov_inner=fovi, shadows=True, cut_on=2))

    # Luz focal sobre Quick Revive: sale directamente de panel_led_qr (bajo el dintel rojo en z=332.5) con sombras
    qr_ls, qr_lt = QR_CENTER_LOCAL[0], 353.0
    ents.append(ent_light("bar_light_qr", qr_ls, qr_lt, z + 106.0,
                          color="0.72 0.90 1.0", radius=155, stops=8.8, spot=True,
                          fov_outer=95, fov_inner=30, shadows=True, roundness="0.90", cut_on=2))

    # Farol de tormenta en balda superior detras de la barra (s=298 + rad=86 = 384 < tabique 385 -> 0 fuga al bano)
    hl_s, hl_t, hl_z = 298.0, 362.0, z + 86.0
    ents.append(ent_model("p7_zm_der2_light_hurricane_lamp", hl_s, hl_t, hl_z, yaw_off=270, scale=0.78))
    ents.append(ent_light("bar_light_hurricane", hl_s, hl_t - 6.0, hl_z + 10.0,
                          color="1.0 0.74 0.40", radius=86, stops=8.5, spot=False, shadows=False, far_edge="0.30"))

    # Fluorescente en el techo de los aseos ampliados: emite desde panel_led_aseos con sombras reales (sf=68)
    ents.append(ent_light("bar_light_aseos", 460, 225, CEIL_Z - 14,
                          color="0.86 0.96 0.90", radius=230, stops=8.9, spot=True,
                          fov_outer=115, fov_inner=38, shadows=True,
                          superellipse="0.25 1 0.25 1", roundness="0.35", far_edge="0.45", cut_on=4))

    # Foco LED de pared en el pasillo norte (hacia puerta NO -> Zona 5) con sombras reales
    nw_s, nw_t, nw_z = 20.0, 370.5, z + 112.0
    ents.append(ent_model("mc_env_foco_led_on", nw_s, nw_t, nw_z, yaw_off=270))
    ents.append(ent_light("bar_light_pasillo_no", nw_s, nw_t - 18.0, nw_z - 4.0,
                          color="0.90 0.92 0.96", radius=230, stops=8.9, spot=True,
                          fov_outer=112, fov_inner=36, shadows=True, cut_on=4))

    return ents


# Spawns de jugadores dentro del Bar (zona central despejada en plaqueta blanca, mirando hacia la barra/mural/QR)
SPAWN_YAW = (WALL_YAW + 5.0) % 360.0
SPAWN_GUID_LOCAL = {
    "{A461D6F4-EB4F-41A1-96E0-12917846D930}": (142.0, 140.0),  # info_player_start
    "{B539AFA5-D7BE-4F06-B0D4-C10677A8A824}": (142.0, 140.0),  # player_respawn_point
    "{765AF289-2015-4E05-B15F-47A9B76EB8FB}": (110.0,  65.0),  # initial_spawn_points 1
    "{E9F9D28C-42C4-45FC-BEA2-41A04DFBE7EB}": (110.0, 115.0),  # initial_spawn_points 2
    "{F3B58547-7A7F-4762-9E71-9CA4F4D4D28A}": (110.0, 165.0),  # initial_spawn_points 3
    "{FF7DD7CB-6064-4B64-9736-69A57893A0EF}": (110.0, 215.0),  # initial_spawn_points 4
    "{D20AB367-4935-4B05-8351-1EA616F240FA}": (175.0,  65.0),  # initial_spawn_points 5
    "{41A2AF19-DADF-47CD-B57C-A41B8659E244}": (175.0, 115.0),  # initial_spawn_points 6
    "{76EC74E1-1879-49C5-AD6D-C68795605325}": (175.0, 165.0),  # initial_spawn_points 7
    "{5A279C37-5418-4ECF-A990-A011F983269A}": (175.0, 215.0),  # initial_spawn_points 8
}


def move_player_spawns(text):
    """Reubica de forma idempotente info_player_start, player_respawn_point y los 8 initial_spawn_points al Bar."""
    moved = 0
    z_sp = FLOOR_Z + 1.0
    ang_str = f"0 {fmt(SPAWN_YAW)} 0"
    for g_id, (ss, tt) in SPAWN_GUID_LOCAL.items():
        x, y = W2(ss, tt)
        org_str = f"{fmt(x)} {fmt(y)} {fmt(z_sp)}"
        pat = re.compile(r'(guid "' + re.escape(g_id) + r'"\n(?:(?!\n\}).)*?\n\})', flags=re.S)
        def _repl(m):
            blk = m.group(1)
            blk = re.sub(r'"origin" "[^"]+"', f'"origin" "{org_str}"', blk, count=1)
            blk = re.sub(r'"angles" "[^"]+"', f'"angles" "{ang_str}"', blk, count=1)
            return blk
        text, n = pat.subn(_repl, text, count=1)
        moved += n
    return text, moved


def main():
    ap = argparse.ArgumentParser(description="Genera el Bar remodelado en el .map (idempotente).")
    ap.add_argument("--dry-run", action="store_true", help="No escribe en el .map; solo informa.")
    ap.add_argument("--map", default=None, help="Ruta del .map (entrada y salida).")
    ap.add_argument("pos", nargs="*", help="Opcional: <src> [dst] por compatibilidad.")
    args = ap.parse_args()

    if args.map:
        src = dst = args.map
    elif len(args.pos) >= 2:
        src, dst = args.pos[0], args.pos[1]
    elif len(args.pos) == 1:
        src = dst = args.pos[0]
    else:
        src = dst = DEFAULT_MAP

    text = open(src, encoding="utf-8").read()
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")

    # 1) quitar clip macizo y modelo antiguo si existieran
    text, n1 = re.subn(r"// auto_clip 4 \(bar_edificio\)\n\{.*?\n\}\n", "", text, flags=re.S)
    text, n2 = re.subn(r'// entity \d+\n\{\n(?:(?!\n\}\n).)*?"model" "mc_bldg_bar"\n.*?\n\}\n', "", text, flags=re.S)

    # 2) quitar generacion anterior (idempotente)
    text = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n", "", text, flags=re.S)
    text = re.sub(re.escape(EBEGIN) + r".*?" + re.escape(EEND) + r"\n?", "", text, flags=re.S)

    # 3) capa en cabecera
    if f'"{LAYER}"' not in text:
        text = text.replace(
            '"000_Global/04_Entorno_Nativo" flags \n',
            f'"000_Global/04_Entorno_Nativo" flags \n"{LAYER}" flags \n',
            1,
        )
        assert f'"{LAYER}"' in text, "no se pudo anadir la capa"

    # 4) brushes en worldspawn
    br_list = brushes()
    block = BEGIN + "\n" + "\n".join(br_list) + "\n" + END + "\n"
    anchor_f1 = "// === END_AUTO_MONTECALO_FASE1_CLIPS ===\n"
    anchor_g = "// === END_AUTO_MONTECALO_GROUND_AND_CLIPS ===\n"
    if anchor_f1 in text:
        text = text.replace(anchor_f1, anchor_f1 + block, 1)
    elif anchor_g in text:
        text = text.replace(anchor_g, anchor_g + block, 1)
    else:
        raise AssertionError("no encuentro el ancla en worldspawn para insertar el Bar")

    # 5) entidades al final
    ent_list = entities()
    last = max(int(m) for m in re.findall(r"^// entity (\d+)$", text, flags=re.M))
    parts = [EBEGIN]
    for i, e in enumerate(ent_list):
        parts.append(f"// entity {last + 1 + i}")
        parts.append("{")
        parts.append(f'guid "{guid()}"')
        parts.extend(e)
        parts.append("}")
    parts.append(EEND)
    if not text.endswith("\n"):
        text += "\n"
    text += "\n".join(parts) + "\n"

    # 6) reubicar spawns de jugadores dentro del Bar (info_player_start + respawn + 8 initial_spawn_points)
    text, n_spawns = move_player_spawns(text)

    print(
        f"[BAR] brushes={len(br_list)} entidades={len(ent_list)} spawns_movidos={n_spawns} "
        f"auto_clip_rm={n1} mc_bldg_bar_rm={n2} "
        f"qr_world=({QR_CENTER_WORLD[0]:.1f}, {QR_CENTER_WORLD[1]:.1f}) yaw={WALL_YAW:.2f}"
    )
    if args.dry_run:
        print("[BAR] --dry-run: no se modifica el .map")
        return

    open(dst, "w", encoding="utf-8", newline=nl).write(text.replace("\n", nl))
    print(f"[BAR] actualizado: {dst}")


if __name__ == "__main__":
    main()
