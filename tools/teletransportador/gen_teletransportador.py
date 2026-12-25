"""Genera los 2 pads de teletransporte del circuito (doble enlace estilo Kino der Toten): el
principal en la carpa oeste del Paddock y el receptor dentro del Bar.

El destino esta en el patio del castillo: lo pone tools/entorno/place_castillo.py, con el
Pack-a-Punch, el reloj y el panel de vuelta. La logica: scripts/zm/_zm_montecalo_teleporter.gsc.

Idempotente (reemplaza los bloques TELETRANSPORTADOR_WORLD y _ENTS; capa 12_Teletransportador).

Uso:
  & "<blender_python>" tools/teletransportador/gen_teletransportador.py [--dry-run] [--map <ruta>]
"""
import argparse
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BO3_ROOT = os.path.abspath(os.path.join(REPO, "..", ".."))
DEFAULT_MAP = os.path.join(BO3_ROOT, "map_source", "zm", "zm_montecalo.map")

sys.path.insert(0, os.path.join(REPO, "tools", "bar_interior"))
sys.path.insert(0, os.path.join(REPO, "tools", "fase1"))
import gen_bar_interior as B  # noqa: E402
import mapground as MG        # noqa: E402

LAYER = "000_Global/12_Teletransportador"
B_WORLD = "// === BEGIN_AUTO_MONTECALO_TELETRANSPORTADOR_WORLD ==="
E_WORLD = "// === END_AUTO_MONTECALO_TELETRANSPORTADOR_WORLD ==="
B_ENTS = "// === BEGIN_AUTO_MONTECALO_TELETRANSPORTADOR_ENTS ==="
E_ENTS = "// === END_AUTO_MONTECALO_TELETRANSPORTADOR_ENTS ==="

# Pad de enlace dentro del Bar (esquina NO despejada, lejos de spawns, mesas, QR y puerta 8)
BAR_PAD_ST = (40.0, 295.0)
BAR_PANEL_ST = (40.0, 355.0)

# Pad principal dentro de la carpa oeste del Paddock (mc_bldg_box_west, totalmente vacia)
TENT_CX, TENT_CY, TENT_ANG = 157.5, -979.5, -11.12
TENT_U_MID, TENT_W_MID = 140.4, 5.4
TENT_PAD_Z = 147.0
TENT_PAD_HALF = 44.0

_gid = [0]


def guid_tp():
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
        lines.append(f"// teletransportador ({label})")
    lines.extend(["{", f' guid "{guid_tp()}"', f' layer "{LAYER}"'])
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
    lines = [f"// teletransportador ({label})", "{", f' guid "{guid_tp()}"', f' layer "{LAYER}"']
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
    lines = ["{", f'guid "{guid_tp()}"', f'layer "{LAYER}"']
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


def build_world_brushes(ground):
    B.guid = guid_tp
    B.LAYER = LAYER
    out = []
    trim, caulk = B.MAT_TRIM, B.CAULK

    # --- 1) PAD DE ENLACE DENTRO DEL BAR (s=40, t=295, al ras del suelo de plaqueta) ---
    bs, bt = BAR_PAD_ST
    out.append(st_box(bs - 30.0, bs + 30.0, bt - 30.0, bt + 30.0, B.FLOOR_Z, B.FLOOR_Z + 0.6, caulk, B.MAT_BAR_FRONT, [trim] * 4, "bar_pad_chapa", detail=True))
    for ds0, ds1, dt0, dt1, nm in (
        (-32, 32, -32, -30, "s"), (-32, 32, 30, 32, "n"), (-32, -30, -30, 30, "o"), (30, 32, -30, 30, "e")
    ):
        out.append(st_box(bs + ds0, bs + ds1, bt + dt0, bt + dt1, B.FLOOR_Z, B.FLOOR_Z + 0.9, caulk, B.MAT_LED_EMISSIVE, [B.MAT_LED_EMISSIVE] * 4, f"bar_pad_led_{nm}", detail=True))

    # --- 2) PAD PRINCIPAL DENTRO DE LA CARPA OESTE DEL PADDOCK ---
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

    # --- 1) Llegada de vuelta al Bar (4 sitios no solapados) ---
    bs, bt = BAR_PAD_ST
    for ds, dt in ((-12.0, -12.0), (-12.0, 12.0), (12.0, -12.0), (12.0, 12.0)):
        x, y = B.W2(bs + ds, bt + dt)
        ents.append(ent_block([
            ("classname", "script_struct"),
            ("targetname", "mc_tp_bar_dest"),
            ("origin", f"{fmt(x)} {fmt(y)} {fmt(B.FLOOR_Z + 1.0)}"),
            ("angles", f"0 {fmt(B.WALL_YAW % 360.0)} 0"),
        ]))

    # --- 2) Anclajes de FX para ambos pads ---
    tx, ty = tw2(TENT_U_MID, TENT_W_MID)
    bx, by = B.W2(*BAR_PAD_ST)
    for tn, x, y, z in (
        ("mc_tp_main_fx", tx, ty, TENT_PAD_Z + 1.0),
        ("mc_tp_link_fx", bx, by, B.FLOOR_Z + 1.0),
    ):
        ents.append(ent_block([
            ("classname", "script_struct"),
            ("targetname", tn),
            ("origin", f"{fmt(x)} {fmt(y)} {fmt(z)}"),
        ]))

    # --- 3) Paneles de control nativos Der Riese + trigger_use ---
    # 3a) Pad principal (carpa oeste del Paddock)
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

    # 3b) Pad de enlace (interior del Bar, esquina NO)
    bpx, bpy = B.W2(*BAR_PANEL_ST)
    ents.append(ent_model("p7_zm_der2_teleporter_control_panel", bpx, bpy, B.FLOOR_Z, (B.WALL_YAW + 270.0) % 360.0))
    trig_link = [B.W2(bs - 38.0, bt - 38.0), B.W2(bs + 38.0, bt - 38.0),
                 B.W2(bs + 38.0, 366.0), B.W2(bs - 38.0, 366.0)]
    ents.append(ent_block([
        ("classname", "trigger_use"),
        ("targetname", "mc_tp_link_trigger"),
        ("cursorhint", "HINT_ACTIVATE"),
    ], [raw_prism(trig_link, B.FLOOR_Z - 4.0, B.FLOOR_Z + 84.0, "trigger", "mc_tp_link_trigger")]))

    return ents


def main():
    ap = argparse.ArgumentParser(description="Genera los pads del teletransportador.")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--map", default=DEFAULT_MAP)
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

    tx, ty = tw2(TENT_U_MID, TENT_W_MID)
    bx, by = B.W2(*BAR_PAD_ST)
    print(f"[TP] brushes={len(br_list)} entidades={len(en_list)}")
    print(f"[TP] Pad Paddock (carpa oeste)=({tx:.1f}, {ty:.1f}, {TENT_PAD_Z:.1f})")
    print(f"[TP] Pad Bar=({bx:.1f}, {by:.1f}, {B.FLOOR_Z:.1f})")

    if args.dry_run:
        print("[TP] --dry-run: no se modifica el .map")
        return

    open(args.map, "w", encoding="utf-8", newline=nl).write(text.replace("\n", nl))
    print(f"[TP] actualizado: {args.map}")


if __name__ == "__main__":
    main()
