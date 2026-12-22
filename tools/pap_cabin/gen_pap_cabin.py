"""Genera la Cabina de Direccion de Carrera (PaP) encima del Bar y los 2 pads de
teletransporte estilo Kino der Toten (doble enlace) en zm_montecalo.map.

Idempotente (reemplaza bloques BEGIN/END_AUTO_MONTECALO_PAP_CABIN y _ENTS,
anade la capa 000_Global/12_Cabina_PaP si falta y reubica el prefab de
Pack-a-Punch `{1127C9B4-8853-4BC7-A81D-DD7CB0A50EBB}` dentro de la cabina).

Uso:
  & "<blender_python>" tools/pap_cabin/gen_pap_cabin.py [--dry-run] [--map <ruta>] [--preview <png>]
"""
import argparse
import math
import os
import re
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BO3_ROOT = os.path.abspath(os.path.join(REPO, "..", ".."))
DEFAULT_MAP = os.path.join(BO3_ROOT, "map_source", "zm", "zm_montecalo.map")

sys.path.insert(0, os.path.join(REPO, "tools", "bar_interior"))
sys.path.insert(0, os.path.join(REPO, "tools", "fase1"))
import gen_bar_interior as B  # noqa: E402
import mapground as MG        # noqa: E402

LAYER = "000_Global/12_Cabina_PaP"
B_WORLD = "// === BEGIN_AUTO_MONTECALO_PAP_CABIN_WORLD ==="
E_WORLD = "// === END_AUTO_MONTECALO_PAP_CABIN_WORLD ==="
B_ENTS = "// === BEGIN_AUTO_MONTECALO_PAP_CABIN_ENTS ==="
E_ENTS = "// === END_AUTO_MONTECALO_PAP_CABIN_ENTS ==="

G_PAP = "{1127C9B4-8853-4BC7-A81D-DD7CB0A50EBB}"

# --- Geometria de la Cabina sobre el tejado plano occidental del Bar ---
# El Bar abajo tiene ROOF_Z=372.0; la cabina se apoya justo encima sin volar.
CAB_S0, CAB_S1 = 4.0, 244.0       # 240 u. de fondo (mira hacia -s: puente/paddock/circuito)
CAB_T0, CAB_T1 = 24.0, 348.0      # 324 u. de ancho (norte-sur)
CAB_TH = 8.0
CAB_FLOOR_Z0 = B.ROOF_Z           # 372.0 (tapa del tejado del Bar)
CAB_FLOOR_Z = B.ROOF_Z + 2.0      # 374.0 (evita z-fighting)
CAB_CEIL_Z = 496.0                # 122 u. libres de altura interior
CAB_ROOF_Z = 505.0
CAB_OVERHANG = 12.0
CAB_SILL = CAB_FLOOR_Z + 36.0     # 410.0 (panoramica despejada hacia pista/puente)
CAB_HEAD = CAB_FLOOR_Z + 104.0    # 478.0

# Posicion del PaP (pegado a la pared este s=244, mirando hacia oeste -s)
# Convencion verificada en ESTADO_MAPA_RADIANT.md: PaP yaw = frente + 180
PAP_LOCAL_ST = (214.0, 186.0)
PAP_WORLD_XY = B.W2(*PAP_LOCAL_ST)
PAP_WORLD_Z = CAB_FLOOR_Z
PAP_YAW = (B.WALL_YAW + 360.0) % 360.0  # frente = WALL_YAW + 180 (-s) -> yaw = WALL_YAW

# Pad de llegada dentro de la cabina (frente al PaP y junto al ventanal panoramico)
CAB_PAD_ST = (86.0, 186.0)
CAB_EXIT_PANEL_ST = (52.0, 62.0)  # despejado de la consola oeste (s=12..37)

# Pad de enlace dentro del Bar (esquina NO despejada, lejos de spawns, mesas, QR y puerta 8)
BAR_PAD_ST = (40.0, 295.0)
BAR_PANEL_ST = (40.0, 355.0)

# Pad principal dentro de la carpa oeste del Paddock (mc_bldg_box_west, totalmente vacia)
TENT_CX, TENT_CY, TENT_ANG = 157.5, -979.5, -11.12
TENT_U_MID, TENT_W_MID = 140.4, 5.4
TENT_PAD_Z = 147.0
TENT_PAD_HALF = 44.0

_gid = [0]


def guid_cab():
    _gid[0] += 1
    return "{CABA%04X-F5B1-11F1-9084-50BBB5EE4073}" % _gid[0]


def tw2(u, w):
    rad = math.radians(TENT_ANG)
    c, s = math.cos(rad), math.sin(rad)
    return (TENT_CX + u * c - w * s, TENT_CY + u * s + w * c)


def fmt(v):
    return B.fmt(v)


def ccw_check(poly):
    a = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    if a < 0:
        poly = list(reversed(poly))
    return poly


def raw_prism(poly, z0, z1, mat, label="", detail=False):
    """Brush convexo simple usando una unica textura tool (trigger, volume, clip, glass_clip)."""
    poly = ccw_check(poly)
    lines = []
    if label:
        lines.append(f"// pap_cabin ({label})")
    lines.extend(["{", f' guid "{guid_cab()}"', f' layer "{LAYER}"'])
    if detail:
        lines.append("  contents detail;")
    tstr = f"{mat} 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0"
    v = poly
    lines.append(f" {B.P(v[0][0], v[0][1], z0)} {B.P(v[1][0], v[1][1], z0)} {B.P(v[2][0], v[2][1], z0)} {tstr}")
    lines.append(f" {B.P(v[0][0], v[0][1], z1)} {B.P(v[2][0], v[2][1], z1)} {B.P(v[1][0], v[1][1], z1)} {tstr}")
    for i in range(len(v)):
        a, b = v[i], v[(i + 1) % len(v)]
        lines.append(f" {B.P(a[0], a[1], z0)} {B.P(a[0], a[1], z1)} {B.P(b[0], b[1], z0)} {tstr}")
    lines.append("}")
    return "\n".join(lines)


def raw_tent_ramp(u_low, u_high, w0, w1, z_base, z_low, z_high, mat, label):
    """Rampa suave en coordenadas locales de la carpa oeste."""
    p00 = tw2(min(u_low, u_high), w0)
    p10 = tw2(max(u_low, u_high), w0)
    p11 = tw2(max(u_low, u_high), w1)
    p01 = tw2(min(u_low, u_high), w1)
    za = z_low if u_low < u_high else z_high
    zb = z_high if u_low < u_high else z_low
    tstr = B.tex(mat, 64)
    caulk = B.tex(B.CAULK, 64)
    lines = [f"// pap_cabin ({label})", "{", f' guid "{guid_cab()}"', f' layer "{LAYER}"']
    lines.append(f" {B.P(p00[0], p00[1], z_base)} {B.P(p10[0], p10[1], z_base)} {B.P(p11[0], p11[1], z_base)} {caulk}")
    lines.append(f" {B.P(p00[0], p00[1], za)} {B.P(p01[0], p01[1], zb)} {B.P(p10[0], p10[1], za)} {tstr}")
    poly = [p00, p10, p11, p01]
    for i in range(4):
        a, b = poly[i], poly[(i + 1) % 4]
        lines.append(f" {B.P(a[0], a[1], z_base)} {B.P(a[0], a[1], z_base + 12)} {B.P(b[0], b[1], z_base)} {tstr}")
    lines.append("}")
    return "\n".join(lines)


def st_box(s0, s1, t0, t1, z0, z1, bottom, top, sides, label, detail=False):
    """sides = [south(-t), east(+s), north(+t), west(-s)]"""
    poly = [B.W2(s0, t0), B.W2(s1, t0), B.W2(s1, t1), B.W2(s0, t1)]
    return B.prism_faces(poly, z0, z1, bottom, top, sides, label, detail=detail)


def ent_block(kv, brushes=None):
    lines = ["{", f'guid "{guid_cab()}"', f'layer "{LAYER}"']
    for k, v in kv:
        lines.append(f'"{k}" "{v}"')
    for i, br in enumerate(brushes or []):
        lines.append(f"// brush {i}")
        lines.append(br)
    lines.append("}")
    return "\n".join(lines)


def ent_model(model, x, y, z, yaw, scale=1.0, pitch=0.0, roll=0.0):
    return ent_block([
        ("classname", "misc_model"),
        ("model", model),
        ("origin", f"{fmt(x)} {fmt(y)} {fmt(z)}"),
        ("angles", f"{fmt(pitch)} {fmt(yaw % 360.0)} {fmt(roll)}"),
        ("lightingstate1", "1"),
        ("lightingstate2", "1"),
        ("lightingstate3", "1"),
        ("lightingstate4", "1"),
        ("modelscale", fmt(scale)),
        ("static", "1"),
    ])


def ent_light_cabin(name, s, t, z, color, radius, stops, fov_outer=112, fov_inner=38):
    x, y = B.W2(s, t)
    return ent_block([
        ("classname", "light"),
        ("PRIMARY_NOSHADOWMAP", "0"),
        ("_color", color),
        ("animmode", "loop"),
        ("animscale", "1"),
        ("bulbRadius", "0.01"),
        ("def", "white_light"),
        ("dirSpan", "100 100 100"),
        ("exploderFade", "1"),
        ("name", name),
        ("origin", f"{fmt(x)} {fmt(y)} {fmt(z)}"),
        ("radius", str(radius)),
        ("shadowUpdate", "Never"),
        ("stops", str(stops)),
        ("ENABLE_FALLOFF", "1"),
        ("PRIMARY_TYPE", "PRIMARY_SPOT"),
        ("client_server", "ClientSide"),
        ("def_tile", "1 1"),
        ("excludeDedicated", "Off"),
        ("falloffdistance", "12"),
        ("far_edge", "0.45"),
        ("fov_outer", str(fov_outer)),
        ("fov_inner", str(fov_inner)),
        ("lightingstate1", "1"),
        ("lightingstate2", "1"),
        ("lightingstate3", "1"),
        ("lightingstate4", "1"),
        ("penumbraRadius", "2.5"),
        ("roundness", "0.85"),
        ("shadowmapScale", "1"),
        ("superellipse", "0.2 1 0.2 1"),
        ("volumetricSampleCount", "1"),
        ("cut_on", "2"),
        ("spawnflags", "68"),
    ])


def build_world_brushes(ground):
    B.guid = guid_cab
    B.LAYER = LAYER
    out = []
    fz0, fz, cz, rz = CAB_FLOOR_Z0, CAB_FLOOR_Z, CAB_CEIL_Z, CAB_ROOF_Z
    s0, s1, t0, t1, th = CAB_S0, CAB_S1, CAB_T0, CAB_T1, CAB_TH
    sill, head = CAB_SILL, CAB_HEAD
    ext, inn, trim, ck = B.MAT_EXT, B.MAT_INT, B.MAT_TRIM, B.MAT_CHECKER
    glass, caulk = B.MAT_GLASS, B.CAULK

    # --- 1) SUELO DE LA CABINA (plaqueta blanca + plataforma central chapa) ---
    out.append(st_box(s0, s1, t0, t1, fz0, fz, caulk, B.MAT_FLOOR_TILE, [trim] * 4, "cab_suelo"))
    # Marco del pad de llegada dentro de la cabina (s=86, t=186)
    ps, pt = CAB_PAD_ST
    out.append(st_box(ps - 34, ps + 34, pt - 34, pt + 34, fz, fz + 0.6, caulk, B.MAT_BAR_FRONT, [trim] * 4, "cab_pad_chapa", detail=True))
    # Ribete LED emisivo sutil (4 tiras) en los bordes del pad de llegada
    for ds0, ds1, dt0, dt1, nm in (
        (-36, 36, -36, -34, "s"), (-36, 36, 34, 36, "n"), (-36, -34, -34, 34, "o"), (34, 36, -34, 34, "e")
    ):
        out.append(st_box(ps + ds0, ps + ds1, pt + dt0, pt + dt1, fz, fz + 0.8, caulk, B.MAT_LED_EMISSIVE, [B.MAT_LED_EMISSIVE] * 4, f"cab_pad_led_{nm}", detail=True))

    # --- 2) PARED ESTE (s = s1-th..s1): MACIZA, RESPALDO DEL PACK-A-PUNCH ---
    out.append(st_box(s1 - th, s1, t0, t1, fz, cz, caulk, caulk, [trim, ext, trim, ck], "cab_pared_este"))

    # --- 3) PARED OESTE (s = s0..s0+th): VENTANAL ABIERTO AL PUENTE Y CIRCUITO (sin cristal para poder disparar) ---
    w0, w1 = t0 + 18.0, t1 - 18.0
    out.append(st_box(s0, s0 + th, t0, t1, fz, sill, caulk, trim, [trim, inn, trim, ext], "cab_oeste_murete"))
    out.append(st_box(s0, s0 + th, t0, t1, head, cz, trim, caulk, [trim, inn, trim, ext], "cab_oeste_dintel"))
    out.append(st_box(s0, s0 + th, t0, w0, sill, head, caulk, caulk, [trim, trim, trim, ext], "cab_oeste_pilar_s"))
    out.append(st_box(s0, s0 + th, w1, t1, sill, head, caulk, caulk, [trim, trim, trim, ext], "cab_oeste_pilar_n"))
    for k, tm in enumerate((113.0, 186.0, 259.0)):
        out.append(st_box(s0 + 0.5, s0 + th - 0.5, tm - 2.0, tm + 2.0, sill, head, trim, trim, [trim] * 4, f"cab_oeste_montante_{k}", detail=True))
    out.append(raw_prism([B.W2(s0 + 3.0, w0), B.W2(s0 + 5.0, w0), B.W2(s0 + 5.0, w1), B.W2(s0 + 3.0, w1)], sill, head, "clip_player", "cab_oeste_clip_player"))

    # --- 4) PARED SUR (t = t0..t0+th): VENTANAL ABIERTO HACIA TERRAZA Y CURVA SUR ---
    sw0, sw1 = s0 + 20.0, s1 - 56.0
    out.append(st_box(s0 + th, s1 - th, t0, t0 + th, fz, sill, caulk, trim, [ext, trim, inn, trim], "cab_sur_murete"))
    out.append(st_box(s0 + th, s1 - th, t0, t0 + th, head, cz, trim, caulk, [ext, trim, inn, trim], "cab_sur_dintel"))
    out.append(st_box(s0 + th, sw0, t0, t0 + th, sill, head, caulk, caulk, [ext, trim, trim, trim], "cab_sur_pilar_o"))
    out.append(st_box(sw1, s1 - th, t0, t0 + th, sill, head, caulk, caulk, [ext, trim, inn, trim], "cab_sur_pilar_e"))
    out.append(st_box(102.0, 106.0, t0 + 0.5, t0 + th - 0.5, sill, head, trim, trim, [trim] * 4, "cab_sur_montante", detail=True))
    out.append(raw_prism([B.W2(sw0, t0 + 3.0), B.W2(sw1, t0 + 3.0), B.W2(sw1, t0 + 5.0), B.W2(sw0, t0 + 5.0)], sill, head, "clip_player", "cab_sur_clip_player"))

    # --- 5) PARED NORTE (t = t1-th..t1): VENTANA ABIERTA HACIA CARRETERA/HELICOPTERO ---
    nw0, nw1 = s0 + 20.0, s1 - 92.0
    out.append(st_box(s0 + th, s1 - th, t1 - th, t1, fz, sill, caulk, trim, [inn, trim, ext, trim], "cab_norte_murete"))
    out.append(st_box(s0 + th, s1 - th, t1 - th, t1, head, cz, trim, caulk, [inn, trim, ext, trim], "cab_norte_dintel"))
    out.append(st_box(s0 + th, nw0, t1 - th, t1, sill, head, caulk, caulk, [trim, trim, ext, trim], "cab_norte_pilar_o"))
    out.append(st_box(nw1, s1 - th, t1 - th, t1, sill, head, caulk, caulk, [inn, trim, ext, trim], "cab_norte_pilar_e"))
    out.append(raw_prism([B.W2(nw0, t1 - 5.0), B.W2(nw1, t1 - 5.0), B.W2(nw1, t1 - 3.0), B.W2(nw0, t1 - 3.0)], sill, head, "clip_player", "cab_norte_clip_player"))

    # --- 6) TEJADO VOLADIZO + FRANJA ROJA EXTERIOR (a juego con el Bar) ---
    ov = CAB_OVERHANG
    out.append(st_box(s0 - ov, s1 + ov, t0 - ov, t1 + ov, cz, rz, B.MAT_CEIL, B.MAT_ROOF, [trim] * 4, "cab_tejado"))
    out.append(st_box(s0 - ov - 1.5, s0 - ov, t0 - ov, t1 + ov, cz - 4, rz - 1, B.MAT_RED, B.MAT_RED, [B.MAT_RED] * 4, "cab_franja_roja_o", detail=True))
    out.append(st_box(s0 - ov, s1 + ov, t0 - ov - 1.5, t0 - ov, cz - 4, rz - 1, B.MAT_RED, B.MAT_RED, [B.MAT_RED] * 4, "cab_franja_roja_s", detail=True))
    out.append(st_box(s0 - ov, s1 + ov, t1 + ov, t1 + ov + 1.5, cz - 4, rz - 1, B.MAT_RED, B.MAT_RED, [B.MAT_RED] * 4, "cab_franja_roja_n", detail=True))

    # --- 7) CONSOLA DE CRONOMETRAJE BAJO EL VENTANAL OESTE ---
    out.append(st_box(s0 + th, s0 + th + 22.0, 58.0, 314.0, fz, fz + 30.0, caulk, B.MAT_BAR_SIDE, ["core_wood_dark"] * 4, "cab_consola_base", detail=True))
    out.append(st_box(s0 + th, s0 + th + 25.0, 56.0, 316.0, fz + 30.0, fz + 32.0, B.MAT_BAR_SIDE, B.MAT_BAR_SIDE, [trim] * 4, "cab_consola_tapa", detail=True))

    # --- 8) 2 PLAFONES LED EMISIVOS VISIBLES (1:1 con cabin_light_pap y cabin_light_desk) ---
    for cs, ct, nm in ((194.0, 186.0, "cab_led_pap"), (88.0, 186.0, "cab_led_desk")):
        out.append(st_box(cs - 12.0, cs + 12.0, ct - 12.0, ct + 12.0, cz - 1.5, cz, trim, caulk, [trim] * 4, f"{nm}_marco", detail=True))
        out.append(st_box(cs - 10.5, cs + 10.5, ct - 10.5, ct + 10.5, cz - 2.6, cz - 1.5, B.MAT_LED_EMISSIVE, caulk, [B.MAT_LED_EMISSIVE] * 4, f"{nm}_difusor", detail=True))

    # --- 9) PAD DE ENLACE DENTRO DEL BAR (s=40, t=295, al ras del suelo de plaqueta) ---
    bs, bt = BAR_PAD_ST
    out.append(st_box(bs - 30.0, bs + 30.0, bt - 30.0, bt + 30.0, B.FLOOR_Z, B.FLOOR_Z + 0.6, caulk, B.MAT_BAR_FRONT, [trim] * 4, "bar_pad_chapa", detail=True))
    for ds0, ds1, dt0, dt1, nm in (
        (-32, 32, -32, -30, "s"), (-32, 32, 30, 32, "n"), (-32, -30, -30, 30, "o"), (30, 32, -30, 30, "e")
    ):
        out.append(st_box(bs + ds0, bs + ds1, bt + dt0, bt + dt1, B.FLOOR_Z, B.FLOOR_Z + 0.9, caulk, B.MAT_LED_EMISSIVE, [B.MAT_LED_EMISSIVE] * 4, f"bar_pad_led_{nm}", detail=True))

    # --- 10) PAD PRINCIPAL DENTRO DE LA CARPA OESTE DEL PADDOCK ---
    hw = TENT_PAD_HALF
    pad_poly = [tw2(TENT_U_MID - hw, TENT_W_MID - hw), tw2(TENT_U_MID + hw, TENT_W_MID - hw),
                tw2(TENT_U_MID + hw, TENT_W_MID + hw), tw2(TENT_U_MID - hw, TENT_W_MID + hw)]
    out.append(B.prism_faces(ccw_check(pad_poly), 126.0, TENT_PAD_Z, caulk, B.MAT_BAR_FRONT, [trim] * 4, "tent_pad_base", detail=False))
    # Ribete LED emisivo en el borde superior del pad principal
    for u0, u1, w0, w1, nm in (
        (-hw - 2, hw + 2, -hw - 2, -hw, "s"), (-hw - 2, hw + 2, hw, hw + 2, "n"),
        (-hw - 2, -hw, -hw, hw, "o"), (hw, hw + 2, -hw, hw, "e"),
    ):
        rp = [tw2(TENT_U_MID + u0, TENT_W_MID + w0), tw2(TENT_U_MID + u1, TENT_W_MID + w0),
              tw2(TENT_U_MID + u1, TENT_W_MID + w1), tw2(TENT_U_MID + u0, TENT_W_MID + w1)]
        out.append(B.prism_faces(ccw_check(rp), TENT_PAD_Z - 1.5, TENT_PAD_Z + 0.6, caulk, B.MAT_LED_EMISSIVE, [B.MAT_LED_EMISSIVE] * 4, f"tent_pad_led_{nm}", detail=True))
    # Rampas suaves oeste y este para subir andando desde cualquier lado de la carpa
    out.append(raw_tent_ramp(TENT_U_MID - hw - 36.0, TENT_U_MID - hw, TENT_W_MID - hw, TENT_W_MID + hw, 126.0, 134.0, TENT_PAD_Z, B.MAT_BAR_FRONT, "tent_pad_rampa_o"))
    out.append(raw_tent_ramp(TENT_U_MID + hw, TENT_U_MID + hw + 32.0, TENT_W_MID - hw, TENT_W_MID + hw, 126.0, TENT_PAD_Z, 141.0, B.MAT_BAR_FRONT, "tent_pad_rampa_e"))

    return out


def build_entities(ground):
    ents = []
    fz = CAB_FLOOR_Z
    cz = CAB_CEIL_Z

    # --- 1) info_volume de la cabina (sin target -> 0 spawners dentro; los zombis esperan abajo en start_zone) ---
    vol_poly = [B.W2(CAB_S0 + 8.0, CAB_T0 + 8.0), B.W2(CAB_S1 - 8.0, CAB_T0 + 8.0),
                B.W2(CAB_S1 - 8.0, CAB_T1 - 8.0), B.W2(CAB_S0 + 8.0, CAB_T1 - 8.0)]
    ents.append(ent_block([
        ("classname", "info_volume"),
        ("script_noteworthy", "player_volume"),
        ("targetname", "pap_cabin_zone"),
    ], [raw_prism(vol_poly, fz - 4.0, cz + 6.0, "volume", "pap_cabin_zone_vol")]))

    # --- 2) Destinos de teletransporte (4 slots no solapados en cada extremo) ---
    ps, pt = CAB_PAD_ST
    for ds, dt in ((-14.0, -14.0), (-14.0, 14.0), (14.0, -14.0), (14.0, 14.0)):
        x, y = B.W2(ps + ds, pt + dt)
        ents.append(ent_block([
            ("classname", "script_struct"),
            ("targetname", "mc_tp_cabin_dest"),
            ("origin", f"{fmt(x)} {fmt(y)} {fmt(fz + 1.0)}"),
            ("angles", f"0 {fmt(B.WALL_YAW % 360.0)} 0"),
        ]))
    bs, bt = BAR_PAD_ST
    for ds, dt in ((-12.0, -12.0), (-12.0, 12.0), (12.0, -12.0), (12.0, 12.0)):
        x, y = B.W2(bs + ds, bt + dt)
        ents.append(ent_block([
            ("classname", "script_struct"),
            ("targetname", "mc_tp_bar_dest"),
            ("origin", f"{fmt(x)} {fmt(y)} {fmt(B.FLOOR_Z + 1.0)}"),
            ("angles", f"0 {fmt(B.WALL_YAW % 360.0)} 0"),
        ]))

    # --- 3) Anclajes de FX para ambos pads ---
    tx, ty = tw2(TENT_U_MID, TENT_W_MID)
    bx, by = B.W2(*BAR_PAD_ST)
    cx, cy = B.W2(*CAB_PAD_ST)
    for tn, x, y, z in (
        ("mc_tp_main_fx", tx, ty, TENT_PAD_Z + 1.0),
        ("mc_tp_link_fx", bx, by, B.FLOOR_Z + 1.0),
        ("mc_tp_cabin_fx", cx, cy, fz + 1.0),
    ):
        ents.append(ent_block([
            ("classname", "script_struct"),
            ("targetname", tn),
            ("origin", f"{fmt(x)} {fmt(y)} {fmt(z)}"),
        ]))

    # --- 4) Paneles de control nativos Der Riese + trigger_use ---
    # 4a) Pad principal (carpa oeste del Paddock)
    tpx, tpy = tw2(TENT_U_MID, TENT_W_MID + 76.0)
    tpz = ground.z(tpx, tpy)
    ents.append(ent_model("p7_zm_der2_teleporter_control_panel", tpx, tpy, tpz, (TENT_ANG + 270.0) % 360.0))
    trig_main = [tw2(TENT_U_MID - 54.0, TENT_W_MID - 54.0), tw2(TENT_U_MID + 54.0, TENT_W_MID - 54.0),
                 tw2(TENT_U_MID + 54.0, TENT_W_MID + 88.0), tw2(TENT_U_MID - 54.0, TENT_W_MID + 88.0)]
    ents.append(ent_block([
        ("classname", "trigger_use"),
        ("targetname", "mc_tp_main_trigger"),
        ("cursorhint", "HINT_ACTIVATE"),
    ], [raw_prism(trig_main, TENT_PAD_Z - 12.0, TENT_PAD_Z + 84.0, "trigger", "mc_tp_main_trigger")]))

    # 4b) Pad de enlace (interior del Bar, esquina NO)
    bpx, bpy = B.W2(*BAR_PANEL_ST)
    ents.append(ent_model("p7_zm_der2_teleporter_control_panel", bpx, bpy, B.FLOOR_Z, (B.WALL_YAW + 270.0) % 360.0))
    trig_link = [B.W2(bs - 38.0, bt - 38.0), B.W2(bs + 38.0, bt - 38.0),
                 B.W2(bs + 38.0, 366.0), B.W2(bs - 38.0, 366.0)]
    ents.append(ent_block([
        ("classname", "trigger_use"),
        ("targetname", "mc_tp_link_trigger"),
        ("cursorhint", "HINT_ACTIVATE"),
    ], [raw_prism(trig_link, B.FLOOR_Z - 4.0, B.FLOOR_Z + 84.0, "trigger", "mc_tp_link_trigger")]))

    # 4c) Panel de salida rapida dentro de la Cabina PaP
    epx, epy = B.W2(*CAB_EXIT_PANEL_ST)
    ents.append(ent_model("p7_zm_der2_teleporter_control_panel", epx, epy, fz, (B.WALL_YAW + 90.0) % 360.0))
    es, et = CAB_EXIT_PANEL_ST
    trig_exit = [B.W2(es - 22.0, et - 26.0), B.W2(es + 30.0, et - 26.0),
                 B.W2(es + 30.0, et + 30.0), B.W2(es - 22.0, et + 30.0)]
    ents.append(ent_block([
        ("classname", "trigger_use"),
        ("targetname", "mc_tp_exit_trigger"),
        ("cursorhint", "HINT_ACTIVATE"),
    ], [raw_prism(trig_exit, fz - 4.0, fz + 80.0, "trigger", "mc_tp_exit_trigger")]))

    # --- 5) Props verificados en gdt.db (Direccion de Carrera + brote zombi) ---
    # 3 monitores de cronometraje en la pared este flanqueando al PaP
    for t_mon in (62.0, 114.0, 260.0):
        mx, my = B.W2(CAB_S1 - CAB_TH - 2.5, t_mon)
        ents.append(ent_model("p7_consumer_grade_monitor_wall_medium", mx, my, fz + 78.0, (B.WALL_YAW + 270.0) % 360.0))
    # Reloj analogico fisico estilo Kino der Toten encima del PaP (esfera + aguja giratoria script_model)
    clk_x, clk_y = B.W2(CAB_S1 - CAB_TH - 0.5, 186.0)
    clk_yaw = (B.WALL_YAW + 180.0) % 360.0
    clk_z = fz + 101.0
    ents.append(ent_model("mc_prop_pap_clock_face", clk_x, clk_y, clk_z, clk_yaw))
    hnd_x, hnd_y = B.W2(CAB_S1 - CAB_TH - 3.9, 186.0)
    ents.append(ent_block([
        ("classname", "script_model"),
        ("model", "mc_prop_pap_clock_hand"),
        ("targetname", "mc_tp_clock_hand"),
        ("origin", f"{fmt(hnd_x)} {fmt(hnd_y)} {fmt(clk_z)}"),
        ("angles", f"0 {fmt(clk_yaw)} 0"),
        ("client_server", "ServerSide"),
        ("modelscale", "1"),
        ("shadow_casting", "0"),
    ]))
    # Radio, portapapeles y desorden sobre la consola de cronometraje oeste
    rx, ry = B.W2(24.0, 240.0)
    ents.append(ent_model("p7_zm_der_radio_receiver", rx, ry, fz + 32.0, (B.WALL_YAW + 0.0) % 360.0))
    for ct, cyaw in ((140.0, 18.0), (204.0, -25.0)):
        px, py = B.W2(25.0, ct)
        ents.append(ent_model("p7_clipboard_01_wpaper", px, py, fz + 32.4, (B.WALL_YAW + cyaw) % 360.0))
    dx, dy = B.W2(26.0, 108.0)
    ents.append(ent_model("p7_debris_trash_cup_coffee_02", dx, dy, fz + 32.2, (B.WALL_YAW + 40.0) % 360.0))
    dx2, dy2 = B.W2(118.0, 286.0)
    ents.append(ent_model("p7_debris_trash_paper_02", dx2, dy2, fz + 0.5, (B.WALL_YAW + 110.0) % 360.0))
    # Sillas de direccion de carrera (1 volcada)
    for cs, ct, cyaw, cpitch in (
        (54.0, 250.0, 185.0, 0.0),
        (58.0, 134.0, 160.0, 0.0),
        (134.0, 82.0, 42.0, 90.0),
    ):
        sx, sy = B.W2(cs, ct)
        zz = fz + 10.0 if cpitch > 0 else fz
        ents.append(ent_model("p7_chair_wood_fancy_01", sx, sy, zz, (B.WALL_YAW + cyaw) % 360.0, pitch=cpitch))

    # --- 6) Iluminacion 1:1 con los 2 plafones LED visibles (sombras sf=68, calibrada a zm_factory) ---
    ents.append(ent_light_cabin("cabin_light_pap", 194.0, 186.0, cz - 12.0, "0.78 0.94 1.0", 230, 9.1, fov_outer=112, fov_inner=38))
    ents.append(ent_light_cabin("cabin_light_desk", 88.0, 186.0, cz - 12.0, "1.0 0.80 0.56", 250, 8.9, fov_outer=115, fov_inner=42))

    return ents


def move_pap_entity(text):
    """Reubica el prefab de Pack-a-Punch dentro de la Cabina de Direccion de Carrera."""
    org = f"{fmt(PAP_WORLD_XY[0])} {fmt(PAP_WORLD_XY[1])} {fmt(PAP_WORLD_Z)}"
    ang = f"0 {fmt(PAP_YAW)} 0"
    pat = re.compile(r'(guid "' + re.escape(G_PAP) + r'"\n(?:(?!\n\}).)*?\n\})', flags=re.S)

    def _repl(m):
        blk = m.group(1)
        blk = re.sub(r'"origin" "[^"]+"', f'"origin" "{org}"', blk, count=1)
        blk = re.sub(r'"angles" "[^"]+"', f'"angles" "{ang}"', blk, count=1)
        return blk

    return pat.subn(_repl, text, count=1)


def write_preview(out_png):
    x0, x1, y0, y1, res = 0.0, 2500.0, -1400.0, -650.0, 4.0
    W, H = int((x1 - x0) / res), int((y1 - y0) / res)
    img = [[(24, 28, 34)] * W for _ in range(H)]

    def fill_poly(poly, col):
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        for yy in range(max(0, int((y1 - max(ys)) / res)), min(H, int((y1 - min(ys)) / res) + 1)):
            wy = y1 - (yy + 0.5) * res
            for xx in range(max(0, int((min(xs) - x0) / res)), min(W, int((max(xs) - x0) / res) + 1)):
                wx = x0 + (xx + 0.5) * res
                inside = all(
                    (poly[(k + 1) % len(poly)][0] - poly[k][0]) * (wy - poly[k][1])
                    - (poly[(k + 1) % len(poly)][1] - poly[k][1]) * (wx - poly[k][0]) >= 0
                    for k in range(len(poly))
                )
                if inside:
                    img[yy][xx] = col

    def dot(x, y, r, col):
        for yy in range(max(0, int((y1 - y - r) / res)), min(H, int((y1 - y + r) / res) + 1)):
            for xx in range(max(0, int((x - r - x0) / res)), min(W, int((x + r - x0) / res) + 1)):
                if math.hypot(x0 + xx * res - x, y1 - yy * res - y) <= r:
                    img[yy][xx] = col

    # Bar footprint + Cabin + Pads
    fill_poly(ccw_check(list(B.OUTLINE)), (65, 72, 82))
    fill_poly(ccw_check([B.W2(CAB_S0, CAB_T0), B.W2(CAB_S1, CAB_T0), B.W2(CAB_S1, CAB_T1), B.W2(CAB_S0, CAB_T1)]), (120, 150, 195))
    # Tent west pad
    hw = TENT_PAD_HALF
    fill_poly(ccw_check([tw2(TENT_U_MID - hw, TENT_W_MID - hw), tw2(TENT_U_MID + hw, TENT_W_MID - hw),
                         tw2(TENT_U_MID + hw, TENT_W_MID + hw), tw2(TENT_U_MID - hw, TENT_W_MID + hw)]), (60, 210, 140))
    # Bar pad
    bs, bt = BAR_PAD_ST
    fill_poly(ccw_check([B.W2(bs - 30, bt - 30), B.W2(bs + 30, bt - 30), B.W2(bs + 30, bt + 30), B.W2(bs - 30, bt + 30)]), (60, 210, 140))
    # PaP + Arrival + Quick Revive
    dot(PAP_WORLD_XY[0], PAP_WORLD_XY[1], 22, (255, 210, 60))
    cx, cy = B.W2(*CAB_PAD_ST)
    dot(cx, cy, 24, (90, 240, 255))
    dot(B.QR_CENTER_WORLD[0], B.QR_CENTER_WORLD[1], 16, (100, 180, 255))

    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in img)

    def ch(tp, d):
        return struct.pack(">I", len(d)) + tp + d + struct.pack(">I", zlib.crc32(tp + d) & 0xFFFFFFFF)

    with open(out_png, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b""))


def main():
    ap = argparse.ArgumentParser(description="Genera Cabina PaP encima del Bar y teletransporte doble enlace.")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--map", default=DEFAULT_MAP)
    ap.add_argument("--preview", default=os.path.join(HERE, "pap_cabin_preview.png"))
    args = ap.parse_args()

    raw = open(args.map, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")

    # Limpieza idempotente
    text = re.sub(re.escape(B_WORLD) + r".*?" + re.escape(E_WORLD) + r"\n", "", text, flags=re.S)
    text = re.sub(re.escape(B_ENTS) + r".*?" + re.escape(E_ENTS) + r"\n?", "", text, flags=re.S)

    if f'"{LAYER}"' not in text:
        anchor_layer = '"000_Global/05_Interior_Bar" flags \n'
        assert anchor_layer in text, "Falta la capa 000_Global/05_Interior_Bar en cabecera"
        text = text.replace(anchor_layer, anchor_layer + f'"{LAYER}" flags \n', 1)

    ground = MG.Ground(text)
    br_list = build_world_brushes(ground)
    en_list = build_entities(ground)

    # Insertar brushes en worldspawn justo tras END_BAR_INTERIOR
    w_block = B_WORLD + "\n" + "\n".join(br_list) + "\n" + E_WORLD + "\n"
    anchor_bar = "// === END_BAR_INTERIOR ===\n"
    assert anchor_bar in text, "Falta // === END_BAR_INTERIOR === en worldspawn"
    text = text.replace(anchor_bar, anchor_bar + w_block, 1)

    # Insertar entidades al final
    last = max(int(m) for m in re.findall(r"^// entity (\d+)$", text, flags=re.M))
    parts = [B_ENTS]
    for i, e in enumerate(en_list):
        parts.append(f"// entity {last + 1 + i}")
        parts.append(e)
    parts.append(E_ENTS)
    if not text.endswith("\n"):
        text += "\n"
    text += "\n".join(parts) + "\n"

    # Mover prefab PaP dentro de la cabina
    text, n_pap = move_pap_entity(text)
    assert n_pap == 1, f"No se encontro el prefab Pack-a-Punch {G_PAP}"

    write_preview(args.preview)
    tx, ty = tw2(TENT_U_MID, TENT_W_MID)
    bx, by = B.W2(*BAR_PAD_ST)
    print(f"[CABIN] brushes={len(br_list)} entidades={len(en_list)} pap_movido={n_pap}")
    print(f"[CABIN] PaP world=({PAP_WORLD_XY[0]:.2f}, {PAP_WORLD_XY[1]:.2f}, {PAP_WORLD_Z:.2f}) yaw={PAP_YAW:.2f}")
    print(f"[CABIN] Pad Paddock (carpa oeste)=({tx:.1f}, {ty:.1f}, {TENT_PAD_Z:.1f})")
    print(f"[CABIN] Pad Bar=({bx:.1f}, {by:.1f}, {B.FLOOR_Z:.1f})")
    print(f"[CABIN] preview={args.preview}")

    if args.dry_run:
        print("[CABIN] --dry-run: no se modifica el .map")
        return

    open(args.map, "w", encoding="utf-8", newline=nl).write(text.replace("\n", nl))
    print(f"[CABIN] actualizado: {args.map}")


if __name__ == "__main__":
    main()
