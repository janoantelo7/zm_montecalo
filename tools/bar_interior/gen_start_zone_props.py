"""Coloca props nativos BO3 de brote zombi en la terraza del Bar y start_zone (100% idempotente).

Uso:
  & "E:\\SteamLibrary\\steamapps\\common\\Blender\\5.3\\python\\bin\\python.exe" tools\\bar_interior\\gen_start_zone_props.py [--dry-run] [--map <ruta>] [--png <ruta>]

Caracteristicas:
- Todos los props se apoyan con `Ground.z(x, y)` (sin flotar ni enterrarse).
- Usa unicamente xmodels nativos verificados en gdt.db como `misc_model` (static 1).
- Respeta 100% spawns iniciales, Quick Revive, escopeta de pared, puente (85-95 u. libres bajo tablero),
  camara intermission y accesos del Bar.
- Genera una vista previa cenital PNG del Bar + start_zone mostrando accesos, clips, PaP y props.
"""
import argparse
import math
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "tools", "fase1"))
sys.path.insert(0, os.path.join(REPO, "tools", "fase2"))

import gen_bar_interior as BAR
from mapground import Ground
import zonelib as ZL

LAYER_TERRACE = "000_Global/05_Interior_Bar"
LAYER_ENV = "000_Global/04_Entorno_Nativo"

B_WORLD = "// === BEGIN_START_ZONE_PROPS_WORLD ==="
E_WORLD = "// === END_START_ZONE_PROPS_WORLD ==="
B_ENTS = "// === BEGIN_START_ZONE_PROPS_ENTS ==="
E_ENTS = "// === END_START_ZONE_PROPS_ENTS ==="

DEFAULT_MAP = ZL.MAP_PATH


def guid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def fmt(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


def clip_box(cx, cy, hx, hy, z0, z1, label, layer=LAYER_TERRACE):
    """Brush clip sencillo alineado a ejes para props grandes."""
    pts = [(cx - hx, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy), (cx - hx, cy + hy)]
    lines = [f"// start_prop_clip ({label})", "{", f' guid "{guid()}"', f' layer "{layer}"']
    t = "clip 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0"
    P = lambda x, y, z: f"( {fmt(x)} {fmt(y)} {fmt(z)} )"
    lines.append(f" {P(pts[0][0], pts[0][1], z0)} {P(pts[1][0], pts[1][1], z0)} {P(pts[2][0], pts[2][1], z0)} {t}")
    lines.append(f" {P(pts[0][0], pts[0][1], z1)} {P(pts[2][0], pts[2][1], z1)} {P(pts[1][0], pts[1][1], z1)} {t}")
    for i in range(4):
        a, b = pts[i], pts[(i + 1) % 4]
        lines.append(f" {P(a[0], a[1], z0)} {P(a[0], a[1], z1)} {P(b[0], b[1], z0)} {t}")
    lines.append("}")
    return "\n".join(lines)


def make_model(model, x, y, z, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0, layer=LAYER_ENV):
    return [
        f'layer "{layer}"',
        '"classname" "misc_model"',
        f'"model" "{model}"',
        f'"origin" "{fmt(x)} {fmt(y)} {fmt(z)}"',
        f'"angles" "{fmt(pitch)} {fmt(yaw % 360)} {fmt(roll)}"',
        '"lightingstate1" "1"',
        '"lightingstate2" "1"',
        '"lightingstate3" "1"',
        '"lightingstate4" "1"',
        f'"modelscale" "{fmt(scale)}"',
        '"static" "1"',
    ]


def build_props(ground):
    """Devuelve (world_brushes, entities, preview_points)."""
    brushes = []
    ents = []
    pts = []  # (x, y, kind) para la vista previa PNG

    def gz(x, y, default=215.0):
        v = ground.z(x, y)
        return v if v is not None else default

    def add_local(model, s, t, z_off=0.0, yaw_off=0.0, pitch=0.0, roll=0.0, scale=1.0, layer=LAYER_TERRACE, clip_r=0.0, kind="prop"):
        x, y = BAR.W2(s, t)
        z = max(gz(x, y), BAR.TERRACE_Z) + z_off
        yaw = (BAR.WALL_YAW + yaw_off) % 360
        ents.append(make_model(model, x, y, z, yaw=yaw, pitch=pitch, roll=roll, scale=scale, layer=layer))
        if clip_r > 0:
            brushes.append(clip_box(x, y, clip_r, clip_r, z - 8, z + 42, f"{model}_{int(s)}_{int(t)}", layer=layer))
        pts.append((x, y, kind))

    def add_world(model, x, y, z_off=0.0, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0, layer=LAYER_ENV, clip_r=0.0, kind="prop"):
        z = gz(x, y) + z_off
        ents.append(make_model(model, x, y, z, yaw=yaw, pitch=pitch, roll=roll, scale=scale, layer=layer))
        if clip_r > 0:
            brushes.append(clip_box(x, y, clip_r, clip_r, z - 8, z + 42, f"{model}_{int(x)}_{int(y)}", layer=layer))
        pts.append((x, y, kind))

    # =========================================================================
    # 1) TERRAZA EXTERIOR SUR DEL BAR (zona amarilla, t = -18..-110)
    #    Accesos despejados: Puerta 1 (s=32..104), Puerta 2 (s=446..512), Escopeta (s~300, t=-10)
    # =========================================================================
    # Sombrillas cerradas (como fotos 3 y 5), una caida/inclinada
    add_local("p7_cai_umbrella_support_concrete", 150, -56, yaw_off=10, kind="terrace")
    add_local("p7_cai_umbrella_large_solid_closed_01", 150, -56, z_off=4, yaw_off=10, kind="terrace")
    add_local("p7_cai_umbrella_support_concrete", 242, -62, yaw_off=45, kind="terrace")
    add_local("p7_cai_umbrella_large_solid_closed_01", 248, -74, z_off=8, yaw_off=125, pitch=82, kind="terrace")
    add_local("p7_cai_umbrella_support_concrete", 386, -54, yaw_off=25, kind="terrace")
    add_local("p7_cai_umbrella_large_solid_closed_01", 386, -54, z_off=4, yaw_off=25, kind="terrace")

    # 3 mesas de cafe de terraza (con clip sencillo) + sillas plegables descolocadas/volcadas
    for (ms, mt, myaw) in ((148, -76, 12), (234, -76, -18), (380, -64, 24)):
        add_local("p7_cai_table_cafe_01", ms, mt, yaw_off=myaw, clip_r=15.0, kind="terrace")
    # Sillas plegables alrededor (algunas volcadas con pitch=90, sin colision)
    add_local("p7_chair_folding", 126, -72, yaw_off=75, kind="terrace")
    add_local("p7_chair_folding", 170, -82, z_off=8, yaw_off=210, pitch=90, kind="terrace")
    add_local("p7_chair_folding", 214, -70, yaw_off=110, kind="terrace")
    add_local("p7_chair_folding_folded", 256, -84, z_off=3, yaw_off=40, pitch=86, kind="terrace")
    add_local("p7_chair_folding", 358, -62, yaw_off=65, kind="terrace")
    add_local("p7_chair_folding", 402, -68, z_off=8, yaw_off=290, pitch=90, kind="terrace")

    # Barril, papelera, tablones y escombros ligeros junto a la fachada sur (sin bloquear Puerta Sur 2 en s=412..480)
    add_local("p7_barrel_keg_beer_metal", 122, -20, yaw_off=15, clip_r=10.0, kind="terrace")
    add_local("p7_barrel_keg_beer_metal", 506, -20, yaw_off=75, clip_r=10.0, kind="terrace")
    add_local("p7_3arc_park_trashcan", 14, -22, yaw_off=0, kind="terrace")
    add_local("p7_debris_wood_plywood_4x8_cracked", 196, -24, z_off=1.0, yaw_off=14, kind="debris")
    add_local("p7_debris_glass_shards_01", 72, -45, z_off=0.5, yaw_off=30, kind="debris")
    add_local("p7_debris_trash_cup_red_02", 162, -72, z_off=0.5, yaw_off=80, kind="debris")
    add_local("p7_debris_trash_paper_02", 340, -48, z_off=0.5, yaw_off=145, kind="debris")
    add_local("p7_debris_wood_plank_old_64", 498, -48, z_off=1.0, yaw_off=32, kind="debris")

    # =========================================================================
    # 2) NEUMATICOS Y CONOS GUIANDO HACIA LA PISTA (bordes de start_zone)
    #    Spawns libres: x 1460..1652, y -1300..-1370
    # =========================================================================
    # OJO: los p7_tire_rubber_worn salen de pie; ejecutar despues tools/entorno/place_ambientacion.py, que los tumba.
    # Pilas de neumaticos pegadas a la barrera blanca/azul del Bar (lejos de spawns y paso central)
    for (tx, ty, stacks) in ((1705, -1380, 2), (1748, -1132, 2), (1716, -1042, 2)):
        for st in range(stacks):
            add_world("p7_tire_rubber_worn", tx, ty, z_off=st * 14.0, yaw=(tx + st * 47) % 360, kind="tire")

    # Neumaticos sueltos esparcidos de forma organica en parrilla y bordes (sin filas rectas)
    for (cx, cy, cyaw) in (
        (1285, -1655, 23), (1162, -1512, 118), (1042, -1678, 67),   # esparcidos en parrilla hacia Puerta 1
        (1465, -940, 80), (1385, -885, 110),                        # borde hacia Puerta 2
        (1795, -1255, 35),                                          # entrada a la terraza
    ):
        add_world("p7_tire_rubber_worn", cx, cy, yaw=cyaw, kind="cone")
    # Bloque de hormigon caido para ambiente de brote
    add_world("p7_cinder_block", 1315, -1505, z_off=0.5, yaw=140, kind="cone")

    # =========================================================================
    # 3) DETALLE ALREDEDOR DE QUICK REVIVE (1556, -852) sin tapar el frente
    # =========================================================================
    add_world("p7_sandbag_civilian_01", 1608, -838, yaw=20, kind="detail")
    add_world("p7_sandbag_civilian_02", 1612, -844, z_off=10.0, yaw=32, kind="detail")
    add_world("p7_3arc_park_trashcan", 1506, -836, yaw=180, kind="detail")
    add_world("p7_debris_wood_plank_old_64", 1585, -812, z_off=1.0, yaw=64, kind="debris")
    add_world("p7_debris_trash_paper_04", 1538, -885, z_off=0.5, yaw=12, kind="debris")

    # =========================================================================
    # 4) DETALLE JUNTO A LA BARRERA OESTE DEL BAR Y BASES DEL PUENTE
    # =========================================================================
    add_world("p7_tire_rubber_worn", 1756, -1188, yaw=55, kind="cone")
    add_world("p7_cinder_block", 1730, -1095, z_off=0.5, yaw=120, kind="cone")
    add_world("p7_sandbag_civilian_01", 1738, -1072, yaw=30, kind="detail")
    add_world("p7_debris_trash_paper_02", 1510, -1230, z_off=0.5, yaw=95, kind="debris")

    return brushes, ents, pts


def render_preview_png(map_text, pts, out_png):
    """Genera una vista cenital PNG del Bar + start_zone (accesos, clips, PaP y props)."""
    import numpy as np

    # Region cenital: X 1050..2550, Y -1700..-550 (2 u. por pixel -> 750 x 575)
    x0, x1 = 1050.0, 2550.0
    y0, y1 = -1700.0, -550.0
    scale = 2.0
    W = int((x1 - x0) / scale)
    H = int((y1 - y0) / scale)
    img = np.zeros((H, W, 3), dtype=np.uint8)
    img[:, :] = (24, 28, 34)

    def to_px(x, y):
        return int((x - x0) / scale), int((y1 - y) / scale)

    def draw_rect(xa, ya, xb, yb, col, alpha=0.45):
        px0, py0 = to_px(min(xa, xb), max(ya, yb))
        px1, py1 = to_px(max(xa, xb), min(ya, yb))
        px0, px1 = max(0, px0), min(W - 1, px1)
        py0, py1 = max(0, py0), min(H - 1, py1)
        if px1 > px0 and py1 > py0:
            img[py0:py1, px0:px1] = (img[py0:py1, px0:px1] * (1.0 - alpha) + np.array(col) * alpha).astype(np.uint8)

    def draw_dot(x, y, col, r=4):
        px, py = to_px(x, y)
        y_a, y_b = max(0, py - r), min(H, py + r + 1)
        x_a, x_b = max(0, px - r), min(W, px + r + 1)
        if y_b > y_a and x_b > x_a:
            img[y_a:y_b, x_a:x_b] = col

    def draw_line(a, b, col, thick=2):
        steps = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / scale) + 1)
        for k in range(steps + 1):
            t = k / steps
            draw_dot(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, col, r=thick)

    # 1) Zonas y clips desde zonelib
    grid = ZL.Grid(map_text)
    _, masks, _, _ = ZL.analyse(grid)
    for py in range(H):
        wy = y1 - py * scale
        for px in range(W):
            wx = x0 + px * scale
            j, i = ZL.cell(wx, wy)
            if 0 <= j < ZL.NY and 0 <= i < ZL.NX:
                if grid.blk[j, i]:
                    img[py, px] = (175, 65, 65)  # rojo: clips/muros
                elif masks["start_zone"][j, i]:
                    img[py, px] = (46, 72, 54)   # verde oscuro: start_zone
                elif masks["carretera_heli_zone"][j, i]:
                    img[py, px] = (52, 62, 86)   # azulado: Zona 5 carretera

    # 2) Contorno exterior del Bar + zona de terraza descubierta
    for i in range(len(BAR.OUTER)):
        draw_line(BAR.OUTER[i], BAR.OUTER[(i + 1) % len(BAR.OUTER)], (245, 245, 245), thick=2)
    # Zona terraza (sin tejado)
    t_poly = [BAR.W2(10, -8), BAR.W2(526, -8), BAR.W2(526, -86), BAR.W2(10, -86)]
    for i in range(4):
        draw_line(t_poly[i], t_poly[(i + 1) % 4], (235, 200, 60), thick=1)
    # Tabique aseos (ampliado en s=385)
    draw_line(BAR.W2(BAR.BATH_WALL_S0, 96), BAR.W2(BAR.BATH_WALL_S0, 371), (200, 200, 220), thick=1)
    # Barra roja en L abierta (tramo largo + brazo corto hacia NO/-s,+t)
    bm, ba, _ = BAR.bar_l_polygons(pad=0.0)
    for poly in (bm, ba):
        for i in range(len(poly)):
            draw_line(poly[i], poly[(i + 1) % len(poly)], (240, 60, 60), thick=2)

    # 3) Accesos (verde brillante)
    draw_line(BAR.W2(BAR.SOUTH_DOOR_S[0], 0), BAR.W2(BAR.SOUTH_DOOR_S[1], 0), (80, 255, 120), thick=3)      # Puerta Sur 1
    draw_line(BAR.W2(BAR.SOUTH_DOOR2_S[0], 0), BAR.W2(BAR.SOUTH_DOOR2_S[1], 0), (80, 255, 120), thick=3)     # Puerta Sur 2 (aseos)
    draw_line(BAR.DOOR_W, BAR.DOOR_E, (80, 255, 120), thick=3)                                                # Puerta NO -> Zona 5
    draw_line((1692, -688), (1768, -692), (255, 180, 40), thick=3)                                            # Debris Puerta 8 (750 pts)

    # 4) Entidades clave
    draw_dot(*BAR.QR_CENTER_WORLD, (255, 90, 255), r=7)        # Quick Revive dentro del Bar (magenta)
    draw_dot(2133.5, -1193.7, (255, 150, 40), r=5)             # Escopeta pared (naranja)
    draw_dot(1365.6, -1160, (210, 210, 210), r=6)              # Puente centro (gris claro)
    for sx in (1460, 1524, 1588, 1652):
        for sy in (-1300, -1370):
            draw_dot(sx, sy, (90, 200, 255), r=3)              # 8 spawns iniciales

    # 5) Props colocados
    col_map = {
        "terrace": (255, 225, 80),
        "tire": (160, 160, 175),
        "cone": (255, 120, 40),
        "detail": (180, 240, 180),
        "debris": (150, 130, 110),
    }
    for (x, y, kind) in pts:
        draw_dot(x, y, col_map.get(kind, (220, 220, 220)), r=3)

    ZL.png(out_png, img)
    print(f"[PROPS] vista previa PNG: {out_png} ({W}x{H})")


def main():
    ap = argparse.ArgumentParser(description="Coloca props nativos en la terraza del Bar y start_zone.")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--map", default=DEFAULT_MAP)
    ap.add_argument("--png", default=os.path.join(HERE, "bar_startzone_preview.png"))
    args = ap.parse_args()

    raw = open(args.map, "r", encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")

    # Quitar generacion anterior (idempotente)
    text = re.sub(re.escape(B_WORLD) + r".*?" + re.escape(E_WORLD) + r"\n", "", text, flags=re.S)
    text = re.sub(re.escape(B_ENTS) + r".*?" + re.escape(E_ENTS) + r"\n?", "", text, flags=re.S)

    # Quitar setos y arbol de 04_Entorno_Nativo que invadian la terraza exterior sur del Bar
    rm_foliage = 0
    for fguid in (
        "{B4040001-F5B1-11F1-9084-50BBB5EE4073}",  # p7_foliage_tree_albizia_tall_full_sway (2350,-1320)
        "{B4040004-F5B1-11F1-9084-50BBB5EE4073}",  # p7_foliage_hedge_box_128_48_60_sway (2050,-1260)
        "{B4040005-F5B1-11F1-9084-50BBB5EE4073}",  # p7_foliage_hedge_box_128_48_60_sway (2178,-1260)
    ):
        text, n_rm = re.subn(
            r"// entity \d+\n\{\nguid \"" + re.escape(fguid) + r"\".*?\n\}\n",
            "",
            text,
            flags=re.S,
        )
        rm_foliage += n_rm
    if rm_foliage:
        print(f"[PROPS] eliminados {rm_foliage} arbustos/ramas de la terraza sur")

    ground = Ground(text)
    br_list, ent_list, pts = build_props(ground)

    # Insertar brushes de clip en worldspawn (tras END_BAR_INTERIOR)
    w_block = B_WORLD + "\n" + "\n".join(br_list) + "\n" + E_WORLD + "\n"
    anchor = "// === END_BAR_INTERIOR ===\n"
    assert anchor in text, "No encuentro END_BAR_INTERIOR en worldspawn"
    text = text.replace(anchor, anchor + w_block, 1)

    # Insertar entidades al final
    last = max(int(m) for m in re.findall(r"^// entity (\d+)$", text, flags=re.M))
    parts = [B_ENTS]
    for i, e in enumerate(ent_list):
        parts.append(f"// entity {last + 1 + i}")
        parts.append("{")
        parts.append(f'guid "{guid()}"')
        parts.extend(e)
        parts.append("}")
    parts.append(E_ENTS)
    if not text.endswith("\n"):
        text += "\n"
    text += "\n".join(parts) + "\n"

    print(f"[PROPS] clips={len(br_list)} props_misc_model={len(ent_list)}")
    if args.png:
        render_preview_png(text, pts, args.png)

    if args.dry_run:
        print("[PROPS] --dry-run: no se modifica el .map")
        return

    open(args.map, "w", encoding="utf-8", newline=nl).write(text.replace("\n", nl))
    print(f"[PROPS] actualizado: {args.map}")


if __name__ == "__main__":
    main()
