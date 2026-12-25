"""Genera el reloj analogico fisico estilo Kino der Toten para el Pack-a-Punch del castillo.

Crea (sin Blender, usando xbin_write.py):
  - texture_assets/zm_montecalo/mc_img_pap_clock_face_c.tif (esfera envejecida con numeros 1..12)
  - texture_assets/zm_montecalo/mc_img_pap_clock_red_c.tif  (aguja roja envejecida)
  - model_export/zm_montecalo/05_entorno/mc_prop_pap_clock_face.XMODEL_BIN
  - model_export/zm_montecalo/05_entorno/mc_prop_pap_clock_hand.XMODEL_BIN
  - Registra imagenes, materiales y xmodels en source_data/zm_montecalo_assets.gdt.

Orientacion del modelo:
  - La esfera mira hacia +X local (plano YZ), +Z arriba (las 12), +Y derecha (las 3).
  - La aguja pivota exactamente en (0, 0, 0) apuntando a +Z (las 12) con roll = 0.
  - Al colocar en el .map con el rumbo del frente (place_castillo.py), mira al jugador
    y RotateRoll(-360, 35) gira en sentido horario (12 -> 3 -> 6 -> 9 -> 12).

Uso:
  & "<blender_python>" tools/teletransportador/gen_pap_clock.py [--only-textures] [--dry-run] [--no-bo3]
"""
import argparse
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BO3_ROOT = os.path.abspath(os.path.join(REPO, "..", ".."))

sys.path.insert(0, os.path.join(REPO, "tools", "entorno"))
from xbin_write import write_xmodel_bin  # noqa: E402
from gen_bridge import write_tif_rgb, IMG_BLOCK, XM_BLOCK  # noqa: E402

FOLDER = "05_entorno"
TEX_DIR = os.path.join(REPO, "texture_assets", "zm_montecalo")
BO3_TEX_DIR = os.path.join(BO3_ROOT, "texture_assets", "zm_montecalo")
MDL_DIR = os.path.join(REPO, "model_export", "zm_montecalo", FOLDER)
BO3_MDL_DIR = os.path.join(BO3_ROOT, "model_export", "zm_montecalo", FOLDER)
GDT = os.path.join(REPO, "source_data", "zm_montecalo_assets.gdt")

IMG_FACE = "mc_img_pap_clock_face_c"
IMG_HAND = "mc_img_pap_clock_red_c"
MAT_FACE = "mc_mat_pap_clock_face"
MAT_HAND = "mc_mat_pap_clock_hand"
MAT_RIM = "mc_mat_bridge_rust"  # acero oscuro oxidado ya existente en GDT

MAT_EMISSIVE_BLOCK = '''\t"{name}" ( "material.gdf" )
\t{{
\t\t"colorMap" "{img}"
\t\t"colorMap00" "{img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit_emissive"
\t\t"scaleRGB" "{scale}"
\t\t"surfaceType" "{surf}"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''

# Trazos vectoriales de digitos (0..9) en caja normalizada [0..1] x [0..1] (y=0 arriba)
DIGITS = {
    "0": [((0.15, 0.05), (0.85, 0.05)), ((0.85, 0.05), (0.85, 0.95)), ((0.85, 0.95), (0.15, 0.95)), ((0.15, 0.95), (0.15, 0.05))],
    "1": [((0.30, 0.18), (0.55, 0.05)), ((0.55, 0.05), (0.55, 0.95)), ((0.25, 0.95), (0.82, 0.95))],
    "2": [((0.15, 0.18), (0.82, 0.05)), ((0.82, 0.05), (0.85, 0.36)), ((0.85, 0.36), (0.15, 0.95)), ((0.15, 0.95), (0.88, 0.95))],
    "3": [((0.15, 0.08), (0.85, 0.08)), ((0.85, 0.08), (0.82, 0.48)), ((0.30, 0.48), (0.82, 0.48)), ((0.82, 0.48), (0.85, 0.94)), ((0.85, 0.94), (0.15, 0.92))],
    "4": [((0.72, 0.95), (0.72, 0.05)), ((0.72, 0.05), (0.12, 0.65)), ((0.12, 0.65), (0.88, 0.65))],
    "5": [((0.85, 0.06), (0.20, 0.06)), ((0.20, 0.06), (0.18, 0.46)), ((0.18, 0.46), (0.82, 0.46)), ((0.82, 0.46), (0.85, 0.92)), ((0.85, 0.92), (0.15, 0.92))],
    "6": [((0.82, 0.08), (0.20, 0.08)), ((0.20, 0.08), (0.15, 0.94)), ((0.15, 0.94), (0.85, 0.94)), ((0.85, 0.94), (0.85, 0.50)), ((0.85, 0.50), (0.18, 0.50))],
    "7": [((0.12, 0.07), (0.88, 0.07)), ((0.88, 0.07), (0.38, 0.95))],
    "8": [((0.18, 0.06), (0.82, 0.06)), ((0.82, 0.06), (0.82, 0.94)), ((0.82, 0.94), (0.18, 0.94)), ((0.18, 0.94), (0.18, 0.06)), ((0.18, 0.48), (0.82, 0.48))],
    "9": [((0.82, 0.50), (0.16, 0.50)), ((0.16, 0.50), (0.16, 0.07)), ((0.16, 0.07), (0.84, 0.07)), ((0.84, 0.07), (0.82, 0.94)), ((0.82, 0.94), (0.22, 0.94))],
}


def draw_seg(canvas, x0, y0, x1, y1, r, col):
    import numpy as np
    h, w, _ = canvas.shape
    pad = int(math.ceil(r + 2))
    ix0 = max(0, int(min(x0, x1)) - pad)
    ix1 = min(w - 1, int(max(x0, x1)) + pad)
    iy0 = max(0, int(min(y0, y1)) - pad)
    iy1 = min(h - 1, int(max(y0, y1)) + pad)
    if ix1 < ix0 or iy1 < iy0:
        return
    yy, xx = np.mgrid[iy0:iy1 + 1, ix0:ix1 + 1]
    dx, dy = x1 - x0, y1 - y0
    l2 = dx * dx + dy * dy
    if l2 < 1e-6:
        dist = np.hypot(xx - x0, yy - y0)
    else:
        t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / l2, 0.0, 1.0)
        dist = np.hypot(xx - (x0 + t * dx), yy - (y0 + t * dy))
    alpha = np.clip(r + 0.8 - dist, 0.0, 1.0)[..., None]
    patch = canvas[iy0:iy1 + 1, ix0:ix1 + 1]
    canvas[iy0:iy1 + 1, ix0:ix1 + 1] = patch * (1.0 - alpha) + np.array(col, dtype=np.float32) * alpha


def draw_number(canvas, text, cx, cy, dw, dh, thick, col):
    gap = dw * 0.24
    total_w = len(text) * dw + max(0, len(text) - 1) * gap
    sx = cx - total_w * 0.5
    sy = cy - dh * 0.5
    for idx, ch in enumerate(text):
        ox = sx + idx * (dw + gap)
        for (ax, ay), (bx, by) in DIGITS[ch]:
            draw_seg(canvas, ox + ax * dw, sy + ay * dh, ox + bx * dw, sy + by * dh, thick, col)


def make_clock_face_tif(size=512):
    import numpy as np
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) * 0.5
    rr = np.hypot(xx - c, yy - c) / (size * 0.5)

    # Fondo crema/marfil envejecido estilo Kino der Toten con suciedad en bordes
    rng = np.random.default_rng(1963)
    noise = rng.normal(0.0, 0.025, (size, size)).astype(np.float32)
    vign = np.clip((rr - 0.55) / 0.45, 0.0, 1.0)
    base_r = np.clip(0.84 - 0.24 * (vign ** 1.6) + noise, 0.0, 1.0)
    base_g = np.clip(0.81 - 0.25 * (vign ** 1.6) + noise, 0.0, 1.0)
    base_b = np.clip(0.73 - 0.26 * (vign ** 1.5) + noise, 0.0, 1.0)
    img = np.stack([base_r, base_g, base_b], axis=-1)

    # Manchas sutiles de humedad/antiguedad arriba (como la pared del cine)
    ang = np.arctan2(yy - c, xx - c)
    stain = 0.07 * np.sin(ang * 5.0 + 0.9) * np.clip(rr - 0.3, 0.0, 1.0)
    img = np.clip(img - stain[..., None], 0.0, 1.0)

    # Anillo oscuro del bisel exterior
    bezel = np.clip((rr - 0.90) / 0.025, 0.0, 1.0)[..., None]
    img = img * (1.0 - bezel) + np.array([0.11, 0.11, 0.12], dtype=np.float32) * bezel

    # 60 marcas de minutos y 12 marcas gruesas de horas
    ink = (0.09, 0.09, 0.10)
    for k in range(60):
        th = math.radians(k * 6.0 - 90.0)
        ca, sa = math.cos(th), math.sin(th)
        r_out = 0.87 * (size * 0.5)
        if k % 5 == 0:
            r_in = 0.785 * (size * 0.5)
            thick = 3.2
        else:
            r_in = 0.825 * (size * 0.5)
            thick = 1.4
        draw_seg(img, c + ca * r_in, c + sa * r_in, c + ca * r_out, c + sa * r_out, thick, ink)

    # Numeros 12, 1..11 en sentido horario
    r_num = 0.655 * (size * 0.5)
    for h in range(1, 13):
        th = math.radians((h % 12) * 30.0 - 90.0)
        nx = c + math.cos(th) * r_num
        ny = c + math.sin(th) * r_num
        draw_number(img, str(h), nx, ny, 22.0, 38.0, 3.0, ink)

    # Manecilla de horas fija sutil (guiño a Kino: ~10:15) y anillo central
    for deg, ln, thk in ((210.0, 0.42, 3.4), (0.0, 0.56, 2.2)):
        th = math.radians(deg - 90.0)
        draw_seg(img, c, c, c + math.cos(th) * ln * (size * 0.5), c + math.sin(th) * ln * (size * 0.5), thk, (0.20, 0.20, 0.22))

    cap = np.clip((0.055 - rr) / 0.01, 0.0, 1.0)[..., None]
    img = img * (1.0 - cap) + np.array([0.14, 0.14, 0.16], dtype=np.float32) * cap
    return (np.clip(img, 0.0, 1.0) * 255.0).astype(np.uint8)


def make_clock_red_tif(size=128):
    import numpy as np
    rng = np.random.default_rng(77)
    n = rng.normal(0.0, 0.03, (size, size)).astype(np.float32)
    r = np.clip(0.84 + n, 0.0, 1.0)
    g = np.clip(0.11 + n * 0.4, 0.0, 1.0)
    b = np.clip(0.09 + n * 0.4, 0.0, 1.0)
    return (np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add_tri(verts, tris, mi, p0, p1, p2, n, uv0, uv1, uv2):
    """Winding horario (pv_blender_cod) orientado hacia n."""
    b = len(verts)
    verts.extend([p0, p1, p2])
    if _dot(_cross(_sub(p1, p0), _sub(p2, p0)), n) < 0:
        tris.append((mi, [(b, n, uv0), (b + 1, n, uv1), (b + 2, n, uv2)]))
    else:
        tris.append((mi, [(b, n, uv0), (b + 2, n, uv2), (b + 1, n, uv1)]))


def build_clock_face_mesh(radius=19.5, depth=2.6, segs=36):
    verts, tris = [], []
    mats = [MAT_FACE, MAT_RIM]

    # Cara frontal de la esfera en x = +depth, mirando a +X (+Z arriba, +Y derecha -> u=+y, v=-z)
    center = (depth, 0.0, 0.0)
    ring_f = []
    ring_b = []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        y = math.sin(ang) * radius
        z = math.cos(ang) * radius
        ring_f.append((depth, y, z))
        ring_b.append((0.0, y, z))

    for k in range(segs):
        nk = (k + 1) % segs
        p1, p2 = ring_f[k], ring_f[nk]
        uv1 = (0.5 + (p1[1] / radius) * 0.49, 0.5 - (p1[2] / radius) * 0.49)
        uv2 = (0.5 + (p2[1] / radius) * 0.49, 0.5 - (p2[2] / radius) * 0.49)
        _add_tri(verts, tris, 0, center, p1, p2, (1.0, 0.0, 0.0), (0.5, 0.5), uv1, uv2)

        # Aro cilindrico exterior (bezel metalico oxidado)
        b1, b2 = ring_b[k], ring_b[nk]
        rad_n = (0.0, 0.5 * (p1[1] + p2[1]) / radius, 0.5 * (p1[2] + p2[2]) / radius)
        nl = math.hypot(rad_n[1], rad_n[2]) or 1.0
        rad_n = (0.0, rad_n[1] / nl, rad_n[2] / nl)
        _add_tri(verts, tris, 1, b1, p1, p2, rad_n, (0, 0), (1, 0), (1, 1))
        _add_tri(verts, tris, 1, b1, p2, b2, rad_n, (0, 0), (1, 1), (0, 1))

        # Tapa trasera (por seguridad)
        _add_tri(verts, tris, 1, (0.0, 0.0, 0.0), b2, b1, (-1.0, 0.0, 0.0), (0.5, 0.5), (0, 0), (1, 0))

    # Labio/bisel fino sobresaliente delante del borde de la esfera
    lip_r = radius * 0.91
    lip_x = depth + 0.55
    for k in range(segs):
        nk = (k + 1) % segs
        ang0, ang1 = 2.0 * math.pi * k / segs, 2.0 * math.pi * nk / segs
        o0 = (lip_x, math.sin(ang0) * radius, math.cos(ang0) * radius)
        o1 = (lip_x, math.sin(ang1) * radius, math.cos(ang1) * radius)
        i0 = (depth, math.sin(ang0) * lip_r, math.cos(ang0) * lip_r)
        i1 = (depth, math.sin(ang1) * lip_r, math.cos(ang1) * lip_r)
        _add_tri(verts, tris, 1, o0, o1, i1, (1.0, 0.0, 0.0), (0, 0), (1, 0), (1, 1))
        _add_tri(verts, tris, 1, o0, i1, i0, (1.0, 0.0, 0.0), (0, 0), (1, 1), (0, 1))
        fo0 = (depth, o0[1], o0[2])
        fo1 = (depth, o1[1], o1[2])
        rad_n = (0.0, math.sin(0.5 * (ang0 + ang1)), math.cos(0.5 * (ang0 + ang1)))
        _add_tri(verts, tris, 1, fo0, o0, o1, rad_n, (0, 0), (1, 0), (1, 1))
        _add_tri(verts, tris, 1, fo0, o1, fo1, rad_n, (0, 0), (1, 1), (0, 1))

    return verts, tris, mats


def build_clock_hand_mesh(length=14.8, tail=3.4, thick=0.55):
    """Aguja roja ahusada pivotada exactamente en (0, 0, 0) apuntando a +Z (las 12)."""
    verts, tris = [], []
    mats = [MAT_HAND, MAT_RIM]
    # Perfil 2D (y, z) de la aguja + contrapeso
    prof = [
        (-0.95, -tail), (0.95, -tail),
        (1.15, 0.0), (0.42, length * 0.85), (0.0, length), (-0.42, length * 0.85), (-1.15, 0.0),
    ]
    xf, xb = thick * 0.5, -thick * 0.5
    c_f = (xf, 0.0, 0.0)
    c_b = (xb, 0.0, 0.0)
    n = len(prof)
    for k in range(n):
        nk = (k + 1) % n
        y0, z0 = prof[k]
        y1, z1 = prof[nk]
        pf0, pf1 = (xf, y0, z0), (xf, y1, z1)
        pb0, pb1 = (xb, y0, z0), (xb, y1, z1)
        _add_tri(verts, tris, 0, c_f, pf0, pf1, (1.0, 0.0, 0.0), (0.5, 0.5), (0, 0), (1, 1))
        _add_tri(verts, tris, 0, c_b, pb1, pb0, (-1.0, 0.0, 0.0), (0.5, 0.5), (0, 0), (1, 1))
        dy, dz = y1 - y0, z1 - z0
        ln = math.hypot(dy, dz) or 1.0
        sn = (0.0, dz / ln, -dy / ln)
        _add_tri(verts, tris, 0, pb0, pf0, pf1, sn, (0, 0), (1, 0), (1, 1))
        _add_tri(verts, tris, 0, pb0, pf1, pb1, sn, (0, 0), (1, 1), (0, 1))

    # Tapon metalico central
    br, segs = 1.55, 16
    bx0, bx1 = xf, xf + 0.55
    for k in range(segs):
        nk = (k + 1) % segs
        a0, a1 = 2.0 * math.pi * k / segs, 2.0 * math.pi * nk / segs
        p0 = (bx1, math.sin(a0) * br, math.cos(a0) * br)
        p1 = (bx1, math.sin(a1) * br, math.cos(a1) * br)
        _add_tri(verts, tris, 1, (bx1, 0.0, 0.0), p0, p1, (1.0, 0.0, 0.0), (0.5, 0.5), (0, 0), (1, 0))
    return verts, tris, mats


def update_gdt():
    raw = open(GDT, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    blocks = [(m.group(2), m.group(1)) for m in re.finditer(r'(\t"([^"]+)"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\})', text, re.S)]
    new = {
        IMG_FACE: IMG_BLOCK.format(name=IMG_FACE, comp="compressed no alpha"),
        IMG_HAND: IMG_BLOCK.format(name=IMG_HAND, comp="compressed no alpha"),
        MAT_FACE: MAT_EMISSIVE_BLOCK.format(name=MAT_FACE, img=IMG_FACE, scale="0.72", surf="glass"),
        MAT_HAND: MAT_EMISSIVE_BLOCK.format(name=MAT_HAND, img=IMG_HAND, scale="0.95", surf="metal"),
        "mc_prop_pap_clock_face": XM_BLOCK.format(name="mc_prop_pap_clock_face", folder=FOLDER, mats=f"{MAT_FACE}\\r\\n{MAT_RIM}\\r\\n"),
        "mc_prop_pap_clock_hand": XM_BLOCK.format(name="mc_prop_pap_clock_hand", folder=FOLDER, mats=f"{MAT_HAND}\\r\\n{MAT_RIM}\\r\\n"),
    }
    seen = set()
    out = []
    for name, blk in blocks:
        out.append(new.get(name, blk))
        seen.add(name)
    for name, blk in new.items():
        if name not in seen:
            out.append(blk)
    with open(GDT, "w", encoding="utf-8", newline=nl) as fh:
        fh.write("{\n" + "\n".join(out) + "\n}\n")
    return len(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-textures", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-bo3", action="store_true")
    args = ap.parse_args()

    face_img = make_clock_face_tif()
    hand_img = make_clock_red_tif()

    tex_dirs = [TEX_DIR] + ([] if args.no_bo3 else [BO3_TEX_DIR])
    if not args.dry_run:
        for d in tex_dirs:
            os.makedirs(d, exist_ok=True)
            write_tif_rgb(os.path.join(d, IMG_FACE + ".tif"), face_img)
            write_tif_rgb(os.path.join(d, IMG_HAND + ".tif"), hand_img)
    print(f"[CLOCK] texturas={len(tex_dirs) * 2} (face=512x512, hand=128x128)")

    if args.only_textures:
        return

    fv, ft, fm_ = build_clock_face_mesh()
    hv, ht, hm_ = build_clock_hand_mesh()
    print(f"[CLOCK] face verts={len(fv)} tris={len(ft)} | hand verts={len(hv)} tris={len(ht)}")

    if args.dry_run:
        print("[CLOCK] --dry-run: no se escriben modelos ni GDT")
        return

    mdl_dirs = [MDL_DIR] + ([] if args.no_bo3 else [BO3_MDL_DIR])
    for d in mdl_dirs:
        os.makedirs(d, exist_ok=True)
        write_xmodel_bin(os.path.join(d, "mc_prop_pap_clock_face.XMODEL_BIN"), fv, ft, fm_,
                         object_name="mc_prop_pap_clock_face", comment="zm_montecalo Kino PaP clock face")
        write_xmodel_bin(os.path.join(d, "mc_prop_pap_clock_hand.XMODEL_BIN"), hv, ht, hm_,
                         object_name="mc_prop_pap_clock_hand", comment="zm_montecalo Kino PaP clock hand")

    total = update_gdt()
    print(f"[CLOCK] GDT actualizado ({total} entradas en {GDT})")


if __name__ == "__main__":
    main()
