"""
create_destroyed_kart.py
========================
Genera proceduralmente y exporta los props realistas estilo Call of Duty: Black Ops III
del kart real de Montecalo (Sodikart SR4: antracita/negro, graficos verde menta y blanco,
dorsal #14, parachoques continuo ProLine 360 rozado contra barreras azules, motor Honda
GX270 rojo con deposito negro + pegatina de aviso, pedales verdes ajustables, cronometro
en el volante y arco trasero compacto de cinturon).

Pipeline PBR completo para BO3 (Diffuse _c + Normal _n + Gloss _g):
  - 6 materiales PBR (18 texturas .tif 8-bit potencia de 2 en <BO3_ROOT>/texture_assets/zm_montecalo/):
      * mc_mat_kart_hood    : capota delantera curva SR4 (#14, franjas menta/blanco, grietas y hollin)
      * mc_mat_kart_body    : carenado trasero, tapa motor SR4 y pontones (antracita + menta/blanco + quemadura)
      * mc_mat_kart_rubber  : parachoques continuo HDPE 360 (con rozaduras horizontales/pintura azul) + slicks
      * mc_mat_kart_chassis : chasis tubular negro/oxido, suelo aluminio, asiento fibra, llantas sucias y varillas
      * mc_mat_kart_engine  : motor Honda GX270 rojo con rejillas, aletas de aluminio aceitosas y escape quemado
      * mc_mat_kart_accents : pedales verdes Sodikart desgastados, deposito negro con pegatina de advertencia y pantalla crono

  - 2 variantes XMODEL_BIN en pulgadas reales BO3 (~77" x 52" x 29", origen en (0, 0, 0), Z >= 0):
      * mc_prop_kart_destroyed.XMODEL_BIN  : kart siniestrado de pie (impacto frontal-derecho, parachoques
        ProLine partido, rueda delantera derecha arrancada en el suelo, hollin de incendio — Zona 1 GDD).
      * mc_prop_kart_overturned.XMODEL_BIN : kart volcado boca arriba/costado apoyado de forma natural
        mostrando bajos tubulares, pedales verdes y ruedas slick (Zona 3 / Recta de Meta GDD).

Uso desde PowerShell:
  & "E:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe" -b --python "tools\\blender\\create_destroyed_kart.py"
"""

import math
import os
import re
import shutil
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_PATH = os.path.abspath(__file__)
WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(SCRIPT_PATH), "..", ".."))
BO3_ROOT = os.path.abspath(os.path.join(WORKSPACE_DIR, "..", ".."))

TEX_OUT_DIR = os.path.join(BO3_ROOT, "texture_assets", "zm_montecalo")
MODEL_OUT_DIR_BO3 = os.path.join(BO3_ROOT, "model_export", "zm_montecalo", "04_props")
MODEL_OUT_DIR_REPO = os.path.join(WORKSPACE_DIR, "model_export", "zm_montecalo", "04_props")

USERMAP_GDT_PATH = os.path.join(WORKSPACE_DIR, "source_data", "zm_montecalo_assets.gdt")
ROOT_GDT_PATH = os.path.join(BO3_ROOT, "source_data", "zm_montecalo_assets.gdt")
GDT_OUT_PATH = USERMAP_GDT_PATH if os.path.exists(USERMAP_GDT_PATH) else ROOT_GDT_PATH

# 6 materiales PBR BO3: mat_name -> (prefix, size, surfaceType)
MATERIALS_SPEC = {
    "mc_mat_kart_hood": ("mc_img_kart_hood", 1024, "plastic"),
    "mc_mat_kart_body": ("mc_img_kart_body", 1024, "plastic"),
    "mc_mat_kart_rubber": ("mc_img_kart_rubber", 1024, "rubber"),
    "mc_mat_kart_chassis": ("mc_img_kart_chassis", 1024, "metal"),
    "mc_mat_kart_engine": ("mc_img_kart_engine", 512, "metal"),
    "mc_mat_kart_accents": ("mc_img_kart_accents", 512, "metal"),
}

MAT_ORDER = [
    "mc_mat_kart_hood",     # 0
    "mc_mat_kart_body",     # 1
    "mc_mat_kart_rubber",   # 2
    "mc_mat_kart_chassis",  # 3
    "mc_mat_kart_engine",   # 4
    "mc_mat_kart_accents",  # 5
]


def parse_cli_args():
    preview_path = None
    closeup_path = None
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1 :]
        if "--preview" in args:
            idx = args.index("--preview")
            if idx + 1 < len(args):
                preview_path = args[idx + 1]
        if "--closeup" in args:
            idx = args.index("--closeup")
            if idx + 1 < len(args):
                closeup_path = args[idx + 1]
    return preview_path, closeup_path


# ---------------------------------------------------------------------------
# 1. Generador de ruido, mapas de altura -> Normal Map y Gloss Map PBR
# ---------------------------------------------------------------------------
def fbm_noise(h, w, seed=1, octaves=5, freq_x=4, freq_y=4):
    """Ruido fractal 2D tileable (soporta anisotropia para aranazos horizontales)."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    fx_cur = freq_x
    fy_cur = freq_y
    total_amp = 0.0

    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)

    for _ in range(octaves):
        grid = rng.random((fy_cur + 1, fx_cur + 1), dtype=np.float32)
        grid[-1, :] = grid[0, :]
        grid[:, -1] = grid[:, 0]

        gy = yy * fy_cur
        gx = xx * fx_cur
        y0 = np.floor(gy).astype(np.int32)
        x0 = np.floor(gx).astype(np.int32)
        fy = (gy - y0)[:, None]
        fx = (gx - x0)[None, :]
        fy = fy * fy * (3.0 - 2.0 * fy)
        fx = fx * fx * (3.0 - 2.0 * fx)

        v00 = grid[y0[:, None], x0[None, :]]
        v10 = grid[y0[:, None], (x0 + 1)[None, :]]
        v01 = grid[(y0 + 1)[:, None], x0[None, :]]
        v11 = grid[(y0 + 1)[:, None], (x0 + 1)[None, :]]

        interp = (v00 * (1 - fx) + v10 * fx) * (1 - fy) + (v01 * (1 - fx) + v11 * fx) * fy
        acc += interp * amp
        total_amp += amp
        amp *= 0.5
        fx_cur = min(fx_cur * 2, w)
        fy_cur = min(fy_cur * 2, h)

    return acc / max(total_amp, 1e-6)


def height_to_normal(height_map, strength=3.0):
    """Convierte un heightmap [0..1] en Tangent-Space Normal Map RGB [0..1]."""
    gx = (np.roll(height_map, -1, axis=1) - np.roll(height_map, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height_map, -1, axis=0) - np.roll(height_map, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = -gy
    nz = np.ones_like(height_map)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    r = nx * inv_len * 0.5 + 0.5
    g = ny * inv_len * 0.5 + 0.5
    b = nz * inv_len * 0.5 + 0.5
    return np.stack([r, g, b, np.ones_like(height_map)], axis=-1).astype(np.float32)


def save_tif(asset_name, rgba_float, colorspace="sRGB"):
    """Guarda .tif 8-bit sin View Transform en <BO3_ROOT>/texture_assets/zm_montecalo/."""
    os.makedirs(TEX_OUT_DIR, exist_ok=True)
    h, w, _ = rgba_float.shape
    out_path = os.path.join(TEX_OUT_DIR, f"{asset_name}.tif")

    img = bpy.data.images.new(name=asset_name, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    clamped = np.clip(rgba_float, 0.0, 1.0).astype(np.float32)
    img.pixels.foreach_set(clamped.ravel())
    img.filepath_raw = out_path
    img.file_format = "TIFF"
    img.save()
    print(f"[TEX] {asset_name}.tif ({w}x{h}, {colorspace}) -> {out_path}")
    return img


def save_pbr_triplet(prefix, rgb_c, height_map, gloss_map, normal_strength=3.5):
    """Guarda _c (Diffuse sRGB), _n (Normal Non-Color) y _g (Gloss Linear)."""
    h, w, _ = rgb_c.shape
    ones = np.ones((h, w, 1), dtype=np.float32)
    c_rgba = np.concatenate([rgb_c.astype(np.float32), ones], axis=-1)
    n_rgba = height_to_normal(height_map.astype(np.float32), strength=normal_strength)
    g_val = np.clip(gloss_map.astype(np.float32), 0.02, 0.96)
    g_rgba = np.stack([g_val, g_val, g_val, np.ones_like(g_val)], axis=-1)

    return {
        "c": save_tif(f"{prefix}_c", c_rgba, colorspace="sRGB"),
        "n": save_tif(f"{prefix}_n", n_rgba, colorspace="Non-Color"),
        "g": save_tif(f"{prefix}_g", g_rgba, colorspace="Non-Color"),
    }


def draw_rect_mask(u, v, u0, v0, u1, v1):
    return (u >= u0) & (u <= u1) & (v >= v0) & (v <= v1)


def generate_pbr_textures():
    """Genera los 6 juegos completos PBR (_c, _n, _g) fieles al Sodikart SR4 de Montecalo."""
    pbr = {}

    # -----------------------------------------------------------------------
    # 1) CAPOTA DELANTERA SR4 (mc_img_kart_hood): u=ancho (-Y..+Y), v=largo (atras=0..punta=1)
    # -----------------------------------------------------------------------
    s = 1024
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    u = xx / s
    v = yy / s

    n_big = fbm_noise(s, s, seed=11, octaves=4)
    n_med = fbm_noise(s, s, seed=12, octaves=5)
    n_fine = fbm_noise(s, s, seed=13, octaves=6)
    n_scratches = fbm_noise(s, s, seed=14, octaves=5, freq_x=32, freq_y=4)

    # Base antracita / gris carbon oscuro mate-satinado Sodikart
    r = np.full((s, s), 0.115, dtype=np.float32) + (n_med - 0.5) * 0.025
    g = np.full((s, s), 0.122, dtype=np.float32) + (n_med - 0.5) * 0.025
    b = np.full((s, s), 0.132, dtype=np.float32) + (n_med - 0.5) * 0.025

    # Panel central ligeramente mas claro (fibra/plastico gris humo)
    center_panel = (np.abs(u - 0.5) < 0.34 - v * 0.08) & (v > 0.08) & (v < 0.90)
    r = np.where(center_panel, r + 0.045, r)
    g = np.where(center_panel, g + 0.045, g)
    b = np.where(center_panel, b + 0.048, b)

    # Franjas laterales VERDE MENTA TURQUESA desgastado (tono realista BO3, menos saturado)
    flank_dist = np.abs(u - 0.5)
    teal_stripe = (flank_dist > 0.29 - v * 0.06) & (flank_dist < 0.35 - v * 0.06) & (v > 0.12) & (v < 0.88)
    white_accent = (flank_dist > 0.35 - v * 0.06) & (flank_dist < 0.385 - v * 0.06) & (v > 0.18) & (v < 0.82)

    r = np.where(teal_stripe, 0.04, r)
    g = np.where(teal_stripe, 0.46, g)
    b = np.where(teal_stripe, 0.37, b)

    r = np.where(white_accent, 0.68, r)
    g = np.where(white_accent, 0.70, g)
    b = np.where(white_accent, 0.69, b)

    # Dorsal blanco "14" orientado correctamente visto desde delante (u: izq->der, v: arriba->abajo)
    # Digito "1" (izquierda: u en 0.31..0.44, v en 0.26..0.70)
    d1 = draw_rect_mask(u, v, 0.385, 0.26, 0.445, 0.70) | (
        (u >= 0.315) & (u <= 0.39) & (v >= 0.56 - (0.39 - u) * 1.1) & (v <= 0.65 - (0.39 - u) * 0.6)
    )
    # Digito "4" (derecha: u en 0.49..0.68, v en 0.26..0.70)
    d4_vert = draw_rect_mask(u, v, 0.605, 0.26, 0.660, 0.70)
    d4_horz = draw_rect_mask(u, v, 0.485, 0.39, 0.685, 0.448)
    d4_diag = (u >= 0.485) & (u <= 0.615) & (np.abs((v - 0.44) - (u - 0.485) * 1.95) < 0.036) & (v >= 0.43) & (v <= 0.70)
    num_14 = d1 | d4_vert | d4_horz | d4_diag

    r = np.where(num_14, 0.74, r)
    g = np.where(num_14, 0.75, g)
    b = np.where(num_14, 0.73, b)

    # Desgaste, suciedad de pista, aranazos y chamuscado de accidente en el flanco derecho (u < 0.42)
    crash_zone = np.clip((0.46 - u) * 2.2 + (v - 0.35) * 0.7, 0.0, 1.0)
    soot = np.clip((n_big * 0.65 + n_med * 0.35 - 0.35) * 2.6, 0.0, 1.0) * (0.25 + 0.75 * crash_zone)
    r = r * (1.0 - soot * 0.86) + 0.025 * soot
    g = g * (1.0 - soot * 0.86) + 0.024 * soot
    b = b * (1.0 - soot * 0.86) + 0.024 * soot

    # Aranazos profundos y grieta en la esquina golpeada
    scratches = (n_scratches > 0.76) & (n_med > 0.45)
    r = np.where(scratches, 0.26, r)
    g = np.where(scratches, 0.26, g)
    b = np.where(scratches, 0.27, b)

    # Barro / polvo de circuito
    dust = np.clip((n_fine - 0.58) * 2.4, 0.0, 0.35)
    r = r * (1.0 - dust) + 0.24 * dust
    g = g * (1.0 - dust) + 0.22 * dust
    b = b * (1.0 - dust) + 0.19 * dust

    # Heightmap & Glossmap PBR
    height = 0.5 + (n_fine - 0.5) * 0.14 - scratches.astype(np.float32) * 0.35
    # Tornillos de fijacion en las 4 esquinas de la capota
    for bu, bv in ((0.16, 0.14), (0.84, 0.14), (0.24, 0.82), (0.76, 0.82)):
        d_bolt = np.sqrt((u - bu) ** 2 + (v - bv) ** 2)
        height = np.where(d_bolt < 0.014, height - 0.25, height)
        r = np.where(d_bolt < 0.011, 0.35, r)
        g = np.where(d_bolt < 0.011, 0.36, g)
        b = np.where(d_bolt < 0.011, 0.38, b)

    gloss = 0.58 - soot * 0.46 - dust * 0.35 - scratches.astype(np.float32) * 0.22 + (n_fine - 0.5) * 0.08
    pbr["mc_mat_kart_hood"] = save_pbr_triplet("mc_img_kart_hood", np.stack([r, g, b], axis=-1), height, gloss, normal_strength=4.5)

    # -----------------------------------------------------------------------
    # 2) CARENADO TRASERO, PONTONES Y TAPA MOTOR SR4 (mc_img_kart_body)
    # -----------------------------------------------------------------------
    nb1 = fbm_noise(s, s, seed=21, octaves=4)
    nb2 = fbm_noise(s, s, seed=22, octaves=5)
    nb3 = fbm_noise(s, s, seed=23, octaves=6)
    n_scr_b = fbm_noise(s, s, seed=24, octaves=5, freq_x=24, freq_y=6)

    # Antracita oscuro texturizado (plastico ABS moldeado Sodikart)
    r = np.full((s, s), 0.105, dtype=np.float32) + (nb2 - 0.5) * 0.025
    g = np.full((s, s), 0.112, dtype=np.float32) + (nb2 - 0.5) * 0.025
    b = np.full((s, s), 0.120, dtype=np.float32) + (nb2 - 0.5) * 0.025

    # Graficos diagonales verde menta + blanco/plata caracteristicos del lateral SR4
    diag = (u * 0.85 + v * 0.55) % 1.0
    mint_band = (diag > 0.38) & (diag < 0.52)
    white_band = (diag > 0.53) & (diag < 0.62)
    silver_band = (diag > 0.33) & (diag <= 0.38)

    r = np.where(mint_band, 0.04, r)
    g = np.where(mint_band, 0.46, g)
    b = np.where(mint_band, 0.37, b)

    r = np.where(white_band, 0.64, r)
    g = np.where(white_band, 0.66, g)
    b = np.where(white_band, 0.65, b)

    r = np.where(silver_band, 0.34, r)
    g = np.where(silver_band, 0.36, g)
    b = np.where(silver_band, 0.37, b)

    # Quemadura de aceite/incendio y hollin negro
    burn = np.clip((nb1 * 0.65 + nb2 * 0.35 - 0.44) * 3.0, 0.0, 1.0)
    r = r * (1.0 - burn * 0.85) + 0.030 * burn
    g = g * (1.0 - burn * 0.85) + 0.026 * burn
    b = b * (1.0 - burn * 0.85) + 0.024 * burn

    scratches_b = (n_scr_b > 0.77) & (nb2 > 0.44)
    r = np.where(scratches_b, 0.25, r)
    g = np.where(scratches_b, 0.25, g)
    b = np.where(scratches_b, 0.26, b)

    # Grano micro-texturizado de plastico ABS + polvo
    grain = (nb3 - 0.5) * 0.06
    height_b = 0.5 + (nb3 - 0.5) * 0.20 - scratches_b.astype(np.float32) * 0.32
    gloss_b = 0.52 - burn * 0.42 - scratches_b.astype(np.float32) * 0.20 + (nb3 - 0.5) * 0.08
    pbr["mc_mat_kart_body"] = save_pbr_triplet(
        "mc_img_kart_body",
        np.stack([r + grain, g + grain, b + grain], axis=-1),
        height_b,
        gloss_b,
        normal_strength=4.0,
    )

    # -----------------------------------------------------------------------
    # 3) PARACHOQUES PROLINE 360 HDPE + NEUMATICOS SLICK (mc_img_kart_rubber)
    #    (Fiel a la foto: HDPE negro con intensas rozaduras horizontales grises/azules!)
    # -----------------------------------------------------------------------
    nr_horiz = fbm_noise(s, s, seed=31, octaves=5, freq_x=4, freq_y=48)
    nr_fine = fbm_noise(s, s, seed=32, octaves=6)
    nr_patch = fbm_noise(s, s, seed=33, octaves=4)

    base_rub = 0.068 + (nr_fine - 0.5) * 0.032 + (nr_patch - 0.5) * 0.028
    # Marcas de roce horizontales de barreras y goma de pista (como el parachoques de la foto!)
    scrape_str = np.clip((nr_horiz - 0.52) * 3.4, 0.0, 1.0) * (0.45 + 0.55 * nr_patch)
    # Sutil transferencia de pintura azul de las barreras reales de Montecalo (visibles en la foto!)
    blue_transfer = np.clip((nr_horiz - 0.72) * 5.0, 0.0, 1.0) * (nr_patch > 0.58)

    r = base_rub + scrape_str * 0.16 - blue_transfer * 0.06
    g = base_rub + scrape_str * 0.165 + blue_transfer * 0.02
    b = base_rub + scrape_str * 0.175 + blue_transfer * 0.18

    # Polvo de asfalto seco
    dust_r = np.clip((nr_patch - 0.62) * 2.2, 0.0, 0.18)
    r += dust_r * 0.45
    g += dust_r * 0.43
    b += dust_r * 0.39

    height_r = 0.5 + (nr_fine - 0.5) * 0.25 - scrape_str * 0.38
    gloss_r = 0.16 + scrape_str * 0.14 - dust_r * 0.12 + (nr_fine - 0.5) * 0.05
    pbr["mc_mat_kart_rubber"] = save_pbr_triplet(
        "mc_img_kart_rubber",
        np.stack([r, g, b], axis=-1),
        height_r,
        gloss_r,
        normal_strength=5.5,
    )

    # -----------------------------------------------------------------------
    # 4) CHASIS TUBULAR, LLANTAS ALUMINIO SUCIAS, SUELO Y ASIENTO (mc_img_kart_chassis)
    #    Atlas simple por mitades V:
    #      v < 0.50 -> acero oscuro / fibra negra / oxido (chasis, asiento, arco cinturon)
    #      v >= 0.50 -> aluminio cepillado sucio / polvo de freno (llantas 3 tornillos, suelo, varillas)
    # -----------------------------------------------------------------------
    nc1 = fbm_noise(s, s, seed=41, octaves=5)
    nc2 = fbm_noise(s, s, seed=42, octaves=6)
    nc_brush = fbm_noise(s, s, seed=43, octaves=4, freq_x=40, freq_y=6)

    is_alu = v >= 0.50

    # Mitad inferior: acero negro / fibra oscura con oxido y desgaste
    rust = np.clip((nc1 - 0.55) * 3.4, 0.0, 1.0)
    dark_m = 0.095 + (nc2 - 0.5) * 0.055
    r_d = dark_m * (1.0 - rust) + (0.29 + nc2 * 0.10) * rust
    g_d = dark_m * (1.0 - rust) + (0.12 + nc2 * 0.05) * rust
    b_d = (dark_m * 1.05) * (1.0 - rust) + (0.06 + nc2 * 0.03) * rust

    # Mitad superior: aluminio cepillado sucio con grasa/polvo de freno (llantas + suelo + varillas)
    grime_a = np.clip((nc1 - 0.45) * 2.5, 0.0, 0.72)
    alu_base = 0.54 + (nc_brush - 0.5) * 0.14 + (nc2 - 0.5) * 0.08
    r_a = alu_base * (1.0 - grime_a * 0.68) + 0.12 * grime_a
    g_a = alu_base * (1.0 - grime_a * 0.70) + 0.11 * grime_a
    b_a = (alu_base * 0.98) * (1.0 - grime_a * 0.74) + 0.09 * grime_a

    r = np.where(is_alu, r_a, r_d)
    g = np.where(is_alu, g_a, g_d)
    b = np.where(is_alu, b_a, b_d)

    height_c = 0.5 + (nc2 - 0.5) * 0.22 + np.where(is_alu, (nc_brush - 0.5) * 0.25, -rust * 0.18)
    gloss_c = np.where(is_alu, 0.66 - grime_a * 0.45, 0.34 - rust * 0.24) + (nc2 - 0.5) * 0.08
    pbr["mc_mat_kart_chassis"] = save_pbr_triplet(
        "mc_img_kart_chassis",
        np.stack([r, g, b], axis=-1),
        height_c,
        gloss_c,
        normal_strength=4.0,
    )

    # -----------------------------------------------------------------------
    # 5) MOTOR HONDA GX270 ROJO + BLOQUE ALUMINIO + ESCAPE (mc_img_kart_engine)
    #    Atlas por mitades V:
    #      v < 0.50 -> carcasa ROJA Honda GX270 con rejillas radiales, aceite y hollin!
    #      v >= 0.50 -> aluminio fundido aceitoso con aletas y escape recalentado
    # -----------------------------------------------------------------------
    s2 = 512
    yy2, xx2 = np.mgrid[0:s2, 0:s2].astype(np.float32)
    u2 = xx2 / s2
    v2 = yy2 / s2
    ne1 = fbm_noise(s2, s2, seed=51, octaves=5)
    ne2 = fbm_noise(s2, s2, seed=52, octaves=6)

    is_metal_eng = v2 >= 0.50

    # Carcasa roja Honda GX270 con ranuras de ventilacion oscuras y manchas de aceite/hollin
    louvre_wave = np.sin(u2 * 36.0 * math.pi)
    louvres = (louvre_wave > 0.55) & (v2 > 0.08) & (v2 < 0.42)
    oil_red = np.clip((ne1 - 0.44) * 2.6, 0.0, 1.0)
    r_h = np.where(louvres, 0.06, 0.66 * (1.0 - oil_red * 0.72) + 0.05 * oil_red)
    g_h = np.where(louvres, 0.03, 0.065 * (1.0 - oil_red * 0.75) + 0.03 * oil_red)
    b_h = np.where(louvres, 0.03, 0.060 * (1.0 - oil_red * 0.75) + 0.03 * oil_red)

    # Bloque aluminio + aletas + escape oxidado por calor
    fins = 0.09 * np.sin(v2 * 64.0 * math.pi)
    oil_alu = np.clip((ne1 - 0.46) * 2.5, 0.0, 1.0)
    alu_e = 0.44 + (ne2 - 0.5) * 0.14 + fins
    r_e = alu_e * (1.0 - oil_alu * 0.65) + 0.16 * oil_alu
    g_e = alu_e * (1.0 - oil_alu * 0.72) + 0.09 * oil_alu
    b_e = alu_e * (1.0 - oil_alu * 0.76) + 0.06 * oil_alu

    r = np.where(is_metal_eng, r_e, r_h)
    g = np.where(is_metal_eng, g_e, g_h)
    b = np.where(is_metal_eng, b_e, b_h)

    height_e = 0.5 + (ne2 - 0.5) * 0.25 + np.where(is_metal_eng, fins * 1.6, -louvres.astype(np.float32) * 0.45)
    gloss_e = np.where(is_metal_eng, 0.54 - oil_alu * 0.25, 0.58 - oil_red * 0.32 - louvres.astype(np.float32) * 0.45)
    pbr["mc_mat_kart_engine"] = save_pbr_triplet(
        "mc_img_kart_engine",
        np.stack([r, g, b], axis=-1),
        height_e,
        gloss_e,
        normal_strength=5.0,
    )

    # -----------------------------------------------------------------------
    # 6) ACCENTS REALES SODIKART (mc_img_kart_accents):
    #      v < 0.50 -> PEDALES VERDE SODIKART (#19a855) con pintura rozada en metal
    #      v >= 0.50 -> DEPOSITO NEGRO + PEGATINA DE AVISO BLANCA/NARANJA (y pantalla crono)
    # -----------------------------------------------------------------------
    na1 = fbm_noise(s2, s2, seed=61, octaves=5)
    na2 = fbm_noise(s2, s2, seed=62, octaves=6)

    is_tank = v2 >= 0.50

    # Pedales verde Sodikart desgastados por zapatillas
    wear_p = (na2 > 0.68) & (na1 > 0.48)
    r_p = np.where(wear_p, 0.48, 0.08 + (na2 - 0.5) * 0.05)
    g_p = np.where(wear_p, 0.50, 0.58 + (na2 - 0.5) * 0.08)
    b_p = np.where(wear_p, 0.51, 0.22 + (na2 - 0.5) * 0.05)

    # Deposito plastico negro mate con etiqueta blanca/naranja de advertencia (visible en la foto!)
    r_t = np.full((s2, s2), 0.065, dtype=np.float32) + (na2 - 0.5) * 0.025
    g_t = np.full((s2, s2), 0.068, dtype=np.float32) + (na2 - 0.5) * 0.025
    b_t = np.full((s2, s2), 0.072, dtype=np.float32) + (na2 - 0.5) * 0.025

    # Pegatina rectangular blanca con cabecera naranja centrada en la cara exterior del deposito
    sticker = draw_rect_mask(u2, v2, 0.24, 0.62, 0.76, 0.86)
    sticker_hdr = draw_rect_mask(u2, v2, 0.26, 0.805, 0.74, 0.848)
    sticker_lines = sticker & (v2 < 0.785) & (v2 > 0.64) & ((np.floor(v2 * 76) % 2) == 0) & (u2 > 0.28) & (u2 < 0.72)

    r_t = np.where(sticker, 0.72 - na1 * 0.14, r_t)
    g_t = np.where(sticker, 0.71 - na1 * 0.15, g_t)
    b_t = np.where(sticker, 0.67 - na1 * 0.16, b_t)

    r_t = np.where(sticker_hdr, 0.78, r_t)
    g_t = np.where(sticker_hdr, 0.32, g_t)
    b_t = np.where(sticker_hdr, 0.07, b_t)

    r_t = np.where(sticker_lines, 0.16, r_t)
    g_t = np.where(sticker_lines, 0.16, g_t)
    b_t = np.where(sticker_lines, 0.17, b_t)

    r = np.where(is_tank, r_t, r_p)
    g = np.where(is_tank, g_t, g_p)
    b = np.where(is_tank, b_t, b_p)

    height_a = 0.5 + (na2 - 0.5) * 0.22 - wear_p.astype(np.float32) * 0.15
    gloss_a = np.where(is_tank, np.where(sticker, 0.52, 0.26), np.where(wear_p, 0.68, 0.48))
    pbr["mc_mat_kart_accents"] = save_pbr_triplet(
        "mc_img_kart_accents",
        np.stack([r, g, b], axis=-1),
        height_a,
        gloss_a,
        normal_strength=3.5,
    )

    return pbr


def create_materials(pbr_textures):
    """Crea los 6 materiales PBR en Blender con Diffuse + Normal + Gloss (invertido a Roughness)."""
    mats = {}
    for mat_name in MAT_ORDER:
        mat = bpy.data.materials.new(name=mat_name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

        tex_c = nt.nodes.new("ShaderNodeTexImage")
        tex_c.image = pbr_textures[mat_name]["c"]

        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = pbr_textures[mat_name]["n"]

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.85

        tex_g = nt.nodes.new("ShaderNodeTexImage")
        tex_g.image = pbr_textures[mat_name]["g"]

        inv = nt.nodes.new("ShaderNodeInvert")
        inv.inputs["Fac"].default_value = 1.0

        if mat_name in ("mc_mat_kart_chassis", "mc_mat_kart_engine"):
            bsdf.inputs["Metallic"].default_value = 0.58
        elif mat_name == "mc_mat_kart_accents":
            bsdf.inputs["Metallic"].default_value = 0.25
        elif mat_name == "mc_mat_kart_rubber":
            bsdf.inputs["Metallic"].default_value = 0.0
        else:
            bsdf.inputs["Metallic"].default_value = 0.08

        nt.links.new(tex_c.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(tex_g.outputs["Color"], inv.inputs["Color"])
        nt.links.new(inv.outputs["Color"], bsdf.inputs["Roughness"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        mats[mat_name] = mat
    return mats


# ---------------------------------------------------------------------------
# 2. Utilidades bmesh con UVs dedicados (para mapas reales sin distorsion)
# ---------------------------------------------------------------------------
def merge_tmp_bmesh(dst_bm, tmp_bm):
    """Copia tmp_bm (con materiales, smooth y UVs propios) dentro de dst_bm."""
    mesh_tmp = bpy.data.meshes.new("_tmp_part")
    tmp_bm.to_mesh(mesh_tmp)
    tmp_bm.free()
    dst_bm.from_mesh(mesh_tmp)
    bpy.data.meshes.remove(mesh_tmp)


def assign_box_uvs_range(bm, scale=0.032, v_min=0.0, v_max=1.0):
    """Asigna UVs box remapeados en V a [v_min, v_max] (ideal para atlas por mitades)."""
    uv_layer = bm.loops.layers.uv.verify()
    v_span = v_max - v_min
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            v_mapped = v_min + (v % 1.0) * v_span
            loop[uv_layer].uv = (u, v_mapped)


def add_beveled_box(
    dst_bm,
    center,
    size,
    rot_deg=(0.0, 0.0, 0.0),
    mat_idx=0,
    bevel=0.6,
    bevel_segs=2,
    taper_top=(1.0, 1.0),
    taper_front=(1.0, 1.0),
    subdiv=0,
    smooth=False,
    uv_scale=0.032,
    v_range=(0.0, 1.0),
):
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    sx, sy, sz = size
    for v in tmp.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
        if v.co.z > 0.0:
            v.co.x *= taper_top[0]
            v.co.y *= taper_top[1]
        if v.co.x > 0.0:
            v.co.y *= taper_front[0]
            v.co.z *= taper_front[1]

    if subdiv > 0:
        bmesh.ops.subdivide_edges(tmp, edges=list(tmp.edges), cuts=subdiv, use_grid_fill=True)

    if bevel > 0.0:
        b_amt = min(bevel, min(sx, sy, sz) * 0.28)
        if b_amt > 0.04:
            bmesh.ops.bevel(
                tmp,
                geom=list(tmp.edges),
                offset=b_amt,
                offset_type="OFFSET",
                segments=bevel_segs,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )

    rot = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rot, verts=tmp.verts)
    tmp.normal_update()
    assign_box_uvs_range(tmp, scale=uv_scale, v_min=v_range[0], v_max=v_range[1])
    for f in tmp.faces:
        f.material_index = mat_idx
        f.smooth = smooth
    merge_tmp_bmesh(dst_bm, tmp)


def add_tube(dst_bm, p1, p2, radius, segments=12, mat_idx=3, v_range=(0.02, 0.46), smooth=True):
    v1 = Vector(p1)
    v2 = Vector(p2)
    diff = v2 - v1
    length = diff.length
    if length < 1e-4:
        return
    tmp = bmesh.new()
    mid = (v1 + v2) * 0.5
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(diff.normalized())
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(
        tmp,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=mat,
    )
    tmp.normal_update()
    assign_box_uvs_range(tmp, scale=0.05, v_min=v_range[0], v_max=v_range[1])
    for f in tmp.faces:
        f.material_index = mat_idx
        f.smooth = smooth
    merge_tmp_bmesh(dst_bm, tmp)


def add_tubular_polyline(dst_bm, pts, radius, segments=10, mat_idx=3, v_range=(0.02, 0.46)):
    """Barra tubular continua con codos suaves a lo largo de una polilinea 3D."""
    for i in range(len(pts) - 1):
        add_tube(dst_bm, pts[i], pts[i + 1], radius=radius, segments=segments, mat_idx=mat_idx, v_range=v_range)
    # Esferas pequenas en las uniones para codos sin grietas
    for p in pts[1:-1]:
        tmp = bmesh.new()
        bmesh.ops.create_uvsphere(tmp, u_segments=8, v_segments=6, radius=radius * 1.01, matrix=Matrix.Translation(Vector(p)))
        tmp.normal_update()
        assign_box_uvs_range(tmp, scale=0.05, v_min=v_range[0], v_max=v_range[1])
        for f in tmp.faces:
            f.material_index = mat_idx
            f.smooth = True
        merge_tmp_bmesh(dst_bm, tmp)


def add_cylinder(
    dst_bm,
    center,
    r1,
    r2,
    depth,
    axis="Y",
    rot_deg=(0.0, 0.0, 0.0),
    segments=20,
    mat_idx=3,
    v_range=(0.02, 0.46),
    smooth=True,
):
    tmp = bmesh.new()
    if axis == "Y":
        base_rot = Euler((math.radians(90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    elif axis == "X":
        base_rot = Euler((0.0, math.radians(90.0), 0.0), "XYZ").to_matrix().to_4x4()
    else:
        base_rot = Matrix.Identity(4)

    extra_rot = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    mat = Matrix.Translation(Vector(center)) @ extra_rot @ base_rot
    bmesh.ops.create_cone(
        tmp,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r1,
        radius2=r2,
        depth=depth,
        matrix=mat,
    )
    tmp.normal_update()
    assign_box_uvs_range(tmp, scale=0.05, v_min=v_range[0], v_max=v_range[1])
    for f in tmp.faces:
        f.material_index = mat_idx
        f.smooth = smooth
    merge_tmp_bmesh(dst_bm, tmp)


# ---------------------------------------------------------------------------
# 3. Componentes escultoricos especificos del Sodikart SR4 real de Montecalo
# ---------------------------------------------------------------------------
def catmull_rom_closed(ctrl_pts, samples_per_seg=4):
    """Interpola suavemente un contorno cerrado Catmull-Rom 2D/3D."""
    n = len(ctrl_pts)
    out = []
    for i in range(n):
        p0 = Vector(ctrl_pts[(i - 1) % n])
        p1 = Vector(ctrl_pts[i])
        p2 = Vector(ctrl_pts[(i + 1) % n])
        p3 = Vector(ctrl_pts[(i + 2) % n])
        for s in range(samples_per_seg):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(pt)
    return out


def add_proline_360_bumper(dst_bm, mat_idx=2, broken=True):
    """
    Parachoques envolvente continuo 360 ProLine negro HDPE del Sodikart SR4:
    rodea el morro, abre sobre las ruedas delanteras, entalla en la cintura,
    abre en las ruedas traseras y envuelve la trasera. Con rotura en la esquina
    delantera derecha (+X, -Y) en la version siniestrada.
    """
    ctrl = [
        (37.2, 0.0, 6.8),     # Punta delantera centro
        (35.8, 13.5, 6.8),    # Esquina delantera izq
        (29.0, 24.5, 6.8),    # Proteccion rueda del izq
        (16.0, 25.4, 6.8),    # Tras rueda del izq
        (1.0, 22.8, 6.8),     # Entalle cintura izq
        (-14.0, 25.2, 6.8),   # Ante rueda tras izq
        (-28.5, 25.8, 6.8),   # Rueda tras izq
        (-36.8, 18.0, 6.8),   # Esquina trasera izq
        (-37.8, 0.0, 6.8),    # Trasera centro
        (-36.8, -18.0, 6.8),  # Esquina trasera der
        (-28.5, -25.8, 6.8),  # Rueda tras der
        (-14.0, -25.2, 6.8),  # Ante rueda tras der
        (1.0, -22.8, 6.8),    # Entalle cintura der
        (16.0, -25.4, 6.8),   # Tras rueda del der (zona de impacto!)
        (29.0, -24.5, 6.8),   # Proteccion rueda del der
        (35.8, -13.5, 6.8),   # Esquina delantera der
    ]
    spine = catmull_rom_closed(ctrl, samples_per_seg=5)
    n = len(spine)

    # Perfil transversal redondeado del cinturon HDPE (ancho ~1.9", alto ~6.2")
    # (outward_offset, z_offset)
    prof = [
        (0.0, -2.8),
        (1.2, -3.1),
        (1.9, -2.2),
        (2.05, 0.0),
        (1.9, 2.2),
        (1.2, 3.1),
        (0.0, 2.8),
        (-0.35, 1.5),
        (-0.35, -1.5),
    ]
    np_len = len(prof)

    # Si esta roto, abrimos la cinta en el indice del impacto frontal-derecho (alrededor de 88% del recorrido)
    break_idx = int(n * 0.87)
    gap_half = 2 if broken else 0

    tmp = bmesh.new()
    uv_layer = tmp.loops.layers.uv.verify()

    # Construir anillos a lo largo del perimetro (saltando los indices rotos si broken=True)
    rings = []
    ring_u = []
    arc_len = 0.0
    prev_p = spine[0]

    for i in range(n):
        p = spine[i].copy()
        p_prev = spine[(i - 1) % n]
        p_next = spine[(i + 1) % n]
        tangent = (p_next - p_prev).normalized()
        # Vector hacia fuera en XY
        outward = Vector((tangent.y, -tangent.x, 0.0)).normalized()
        # Verificar que outward apunte hacia fuera desde el centro (0,0)
        if outward.dot(Vector((p.x, p.y, 0.0))) < 0:
            outward = -outward

        arc_len += (p - prev_p).length
        prev_p = p.copy()

        # Saltar pequeno hueco de fractura en esquina delantera derecha
        dist_break = min(abs(i - break_idx), n - abs(i - break_idx))
        if broken and dist_break < gap_half:
            rings.append(None)
            ring_u.append(arc_len)
            continue

        # Doblar los extremos fracturados de forma creible sin invadir la rueda suelta
        z_twist = 0.0
        if broken and dist_break < 8:
            f_imp = (1.0 - dist_break / 8.0) ** 1.6
            if i >= break_idx:
                p.x -= 2.0 * f_imp
                p.y += 2.2 * f_imp
                p.z += 1.4 * f_imp
                z_twist = 0.22 * f_imp
            else:
                p.y -= 1.4 * f_imp
                p.z += 0.6 * f_imp
                z_twist = -0.18 * f_imp

        ring_verts = []
        for out_d, z_d in prof:
            # Pequena torsion alrededor de la tangente en la fractura
            c_t, s_t = math.cos(z_twist), math.sin(z_twist)
            od2 = out_d * c_t - z_d * s_t
            zd2 = out_d * s_t + z_d * c_t
            pos = p + outward * od2 + Vector((0.0, 0.0, zd2))
            ring_verts.append(tmp.verts.new(pos))
        rings.append(ring_verts)
        ring_u.append(arc_len)

    # Conectar anillos consecutivos con UVs alineados al perimetro (rozaduras horizontales!)
    for i in range(n):
        ra = rings[i]
        rb = rings[(i + 1) % n]
        if ra is None or rb is None:
            # Tapar extremos de la fractura para que sea solido
            if ra is not None:
                f_cap = tmp.faces.new(ra)
                f_cap.material_index = mat_idx
            if rb is not None:
                f_cap = tmp.faces.new(list(reversed(rb)))
                f_cap.material_index = mat_idx
            continue
        ua = ring_u[i] * 0.022
        ub = (ring_u[(i + 1) % n] if i + 1 < n else ring_u[i] + 3.5) * 0.022
        for j in range(np_len):
            jn = (j + 1) % np_len
            f = tmp.faces.new((ra[j], rb[j], rb[jn], ra[jn]))
            f.material_index = mat_idx
            f.smooth = True
            va = j / float(np_len)
            vb = (j + 1) / float(np_len)
            f.loops[0][uv_layer].uv = (ua, va)
            f.loops[1][uv_layer].uv = (ub, va)
            f.loops[2][uv_layer].uv = (ub, vb)
            f.loops[3][uv_layer].uv = (ua, vb)

    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    merge_tmp_bmesh(dst_bm, tmp)


def add_curved_nose_hood(dst_bm, mat_idx=0, crushed=False):
    """
    Capota delantera curva aerodinamica Sodikart SR4 (dorsal #14 + franjas verde menta).
    Superficie parametrica suave con espesor y UVs dedicados [0..1] para el dorsal!
    """
    tmp = bmesh.new()
    uv_layer = tmp.loops.layers.uv.verify()

    nu, nv = 14, 16
    top_grid = []
    bot_grid = []
    thickness = 1.15

    for iv in range(nv + 1):
        tv = iv / float(nv)  # 0 = junto al volante (X=11), 1 = punta delantera (X=34.5)
        x_base = 11.2 + tv * 23.2
        # Perfil arqueado elegante del Sodi SR4 (sube ligeramente y cae suave hacia el morro)
        if not crushed:
            z_center = 21.8 - 11.2 * (tv ** 1.38) + 1.2 * math.sin(tv * math.pi)
        else:
            # En el kart volcado la capota queda aplastada hacia abajo
            z_center = 14.5 - 4.5 * (tv ** 1.25)

        half_w = 7.4 * (1.0 - 0.14 * tv) + 1.4 * math.sin(tv * math.pi)
        row_t = []
        row_b = []
        for iu in range(nu + 1):
            tu = iu / float(nu)  # 0 = derecha (-Y), 1 = izquierda (+Y)
            su = (tu - 0.5) * 2.0  # -1..+1
            y = su * half_w
            # Corona convexa transversal con caida en los flancos
            crown = (1.0 - (su * su) ** 1.25) * (2.4 - 0.8 * tv)
            flange_drop = max(0.0, abs(su) - 0.72) * 3.8
            z_t = z_center + crown - flange_drop
            # Leve inclinacion/abolladura en la esquina derecha (+X, -Y)
            if not crushed and tu < 0.35 and tv > 0.45:
                d_cr = (0.35 - tu) * (tv - 0.45) * 6.5
                z_t -= d_cr * 0.65
            vt = tmp.verts.new((x_base, y, z_t))
            vb = tmp.verts.new((x_base - 0.15, y * 0.96, z_t - thickness))
            row_t.append(vt)
            row_b.append(vb)
        top_grid.append(row_t)
        bot_grid.append(row_b)

    # Caras superiores (UV exacto [0..1] para dorsal #14 y franjas laterales)
    for iv in range(nv):
        for iu in range(nu):
            v00 = top_grid[iv][iu]
            v10 = top_grid[iv][iu + 1]
            v11 = top_grid[iv + 1][iu + 1]
            v01 = top_grid[iv + 1][iu]
            f = tmp.faces.new((v00, v10, v11, v01))
            f.material_index = mat_idx
            f.smooth = True
            # Visto desde delante (+X mirando a -X): -Y (iu=0) es izq (u=0), volante (iv=0) es arriba (v=1)
            u0, u1 = iu / float(nu), (iu + 1) / float(nu)
            v0, v1 = 1.0 - (iv / float(nv)), 1.0 - ((iv + 1) / float(nv))
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

            # Cara inferior (antracita oscura en borde del UV)
            b00 = bot_grid[iv][iu]
            b10 = bot_grid[iv][iu + 1]
            b11 = bot_grid[iv + 1][iu + 1]
            b01 = bot_grid[iv + 1][iu]
            fb = tmp.faces.new((b00, b01, b11, b10))
            fb.material_index = mat_idx
            fb.smooth = True
            for lp in fb.loops:
                lp[uv_layer].uv = (0.04, 0.04)

    # Cerrar los 4 bordes del caparazon
    for iu in range(nu):
        for iv_edge, flip in ((0, False), (nv, True)):
            t0, t1 = top_grid[iv_edge][iu], top_grid[iv_edge][iu + 1]
            b0, b1 = bot_grid[iv_edge][iu], bot_grid[iv_edge][iu + 1]
            fe = tmp.faces.new((t0, b0, b1, t1) if not flip else (t0, t1, b1, b0))
            fe.material_index = mat_idx
            fe.smooth = False
            for lp in fe.loops:
                lp[uv_layer].uv = (0.05, 0.05)

    for iv in range(nv):
        for iu_edge, flip in ((0, True), (nu, False)):
            t0, t1 = top_grid[iv][iu_edge], top_grid[iv + 1][iu_edge]
            b0, b1 = bot_grid[iv][iu_edge], bot_grid[iv + 1][iu_edge]
            fe = tmp.faces.new((t0, b0, b1, t1) if not flip else (t0, t1, b1, b0))
            fe.material_index = mat_idx
            fe.smooth = False
            for lp in fe.loops:
                lp[uv_layer].uv = (0.05, 0.05)

    # Rotar ligeramente la capota desencajada tras el choque
    if not crushed:
        rot = Euler((math.radians(3.5), math.radians(1.5), math.radians(-3.0)), "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(tmp, matrix=rot, verts=tmp.verts)

    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    merge_tmp_bmesh(dst_bm, tmp)


def add_rear_cowling(dst_bm, mat_idx=1):
    """Carenado trasero curvado envolvente del Sodikart SR4 sobre eje y ruedas traseras."""
    tmp = bmesh.new()
    uv_layer = tmp.loops.layers.uv.verify()

    nu, nv = 18, 10
    top_g = []
    bot_g = []
    thick = 1.2

    for iv in range(nv + 1):
        tv = iv / float(nv)  # 0 = borde delantero tras asiento (-17), 1 = borde trasero (-35)
        x = -17.0 - tv * 18.0
        half_w = 21.5 - 3.2 * (tv ** 1.8)
        z_base = 14.2 - 3.6 * (tv ** 1.5)
        row_t = []
        row_b = []
        for iu in range(nu + 1):
            tu = iu / float(nu)
            su = (tu - 0.5) * 2.0
            y = su * half_w
            # Relieve sobre los guardabarros traseros y caida central tras el asiento
            arch = 1.6 * math.sin(abs(su) * math.pi) - 0.8 * (su ** 4)
            z_t = z_base + arch
            row_t.append(tmp.verts.new((x, y, z_t)))
            row_b.append(tmp.verts.new((x, y * 0.98, z_t - thick)))
        top_g.append(row_t)
        bot_g.append(row_b)

    for iv in range(nv):
        for iu in range(nu):
            f = tmp.faces.new((top_g[iv][iu], top_g[iv][iu + 1], top_g[iv + 1][iu + 1], top_g[iv + 1][iu]))
            f.material_index = mat_idx
            f.smooth = True
            # Visto desde delante (+X mirando a -X): -Y (iu=0) es izq (u=0), volante (iv=0) es arriba (v=1)
            u0, u1 = iu / float(nu), (iu + 1) / float(nu)
            v0, v1 = 1.0 - (iv / float(nv)), 1.0 - ((iv + 1) / float(nv))
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

            fb = tmp.faces.new((bot_g[iv][iu], bot_g[iv + 1][iu], bot_g[iv + 1][iu + 1], bot_g[iv][iu + 1]))
            fb.material_index = mat_idx
            fb.smooth = True
            for lp in fb.loops:
                lp[uv_layer].uv = (0.05, 0.05)

    for iu in range(nu):
        for iv_e, fl in ((0, False), (nv, True)):
            t0, t1 = top_g[iv_e][iu], top_g[iv_e][iu + 1]
            b0, b1 = bot_g[iv_e][iu], bot_g[iv_e][iu + 1]
            fe = tmp.faces.new((t0, b0, b1, t1) if not fl else (t0, t1, b1, b0))
            fe.material_index = mat_idx
            for lp in fe.loops:
                lp[uv_layer].uv = (0.05, 0.05)

    for iv in range(nv):
        for iu_e, fl in ((0, True), (nu, False)):
            t0, t1 = top_g[iv][iu_e], top_g[iv + 1][iu_e]
            b0, b1 = bot_g[iv][iu_e], bot_g[iv + 1][iu_e]
            fe = tmp.faces.new((t0, b0, b1, t1) if not fl else (t0, t1, b1, b0))
            fe.material_index = mat_idx
            for lp in fe.loops:
                lp[uv_layer].uv = (0.05, 0.05)

    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    merge_tmp_bmesh(dst_bm, tmp)


def add_bucket_seat(dst_bm, mat_idx=3):
    """Asiento bucket ergonomico curvo de fibra negra con orejeras envolventes."""
    tmp = bmesh.new()
    # Carcasa curva del respaldo y laterales en U (perfil en U extruido hacia arriba e inclinado)
    nu, nv = 16, 10
    thick = 1.0
    in_g = []
    out_g = []

    for iv in range(nv + 1):
        tv = iv / float(nv)  # 0 = base del asiento, 1 = hombros
        z = 5.4 + tv * 18.2
        x_back = -9.0 - tv * 8.2
        # Anchura ligeramente mayor en hombros y cintura ajustada
        half_w = 7.4 + 0.7 * math.sin(tv * math.pi)
        side_depth = 10.5 * (1.0 - 0.45 * tv) + 2.5
        row_i = []
        row_o = []
        for iu in range(nu + 1):
            ang = math.pi * (iu / float(nu))  # 0 = lado derecho (-Y), pi/2 = espalda, pi = lado izq (+Y)
            ca, sa = math.cos(ang), math.sin(ang)
            y = -ca * half_w + 1.8  # desplazado ligeramente a +Y por el motor a la derecha
            x = x_back + (1.0 - sa) * side_depth
            row_i.append(tmp.verts.new((x, y, z)))
            # Espesor hacia fuera
            nx_out = -sa
            ny_out = -ca
            row_o.append(tmp.verts.new((x + nx_out * thick, y + ny_out * thick, z)))
        in_g.append(row_i)
        out_g.append(row_o)

    for iv in range(nv):
        for iu in range(nu):
            fi = tmp.faces.new((in_g[iv][iu], in_g[iv][iu + 1], in_g[iv + 1][iu + 1], in_g[iv + 1][iu]))
            fi.material_index = mat_idx
            fi.smooth = True
            fo = tmp.faces.new((out_g[iv][iu], out_g[iv + 1][iu], out_g[iv + 1][iu + 1], out_g[iv][iu + 1]))
            fo.material_index = mat_idx
            fo.smooth = True

    # Cerrar bordes del bucket
    for iu in range(nu):
        for iv_e, fl in ((0, True), (nv, False)):
            f = tmp.faces.new(
                (in_g[iv_e][iu], out_g[iv_e][iu], out_g[iv_e][iu + 1], in_g[iv_e][iu + 1])
                if not fl
                else (in_g[iv_e][iu], in_g[iv_e][iu + 1], out_g[iv_e][iu + 1], out_g[iv_e][iu])
            )
            f.material_index = mat_idx
    for iv in range(nv):
        for iu_e, fl in ((0, False), (nu, True)):
            f = tmp.faces.new(
                (in_g[iv][iu_e], out_g[iv][iu_e], out_g[iv + 1][iu_e], in_g[iv + 1][iu_e])
                if not fl
                else (in_g[iv][iu_e], in_g[iv + 1][iu_e], out_g[iv + 1][iu_e], out_g[iv][iu_e])
            )
            f.material_index = mat_idx

    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    tmp.normal_update()
    assign_box_uvs_range(tmp, scale=0.04, v_min=0.02, v_max=0.45)
    merge_tmp_bmesh(dst_bm, tmp)

    # Cojin base del asiento + banda del cinturon suelto/caido sobre el respaldo
    add_beveled_box(
        dst_bm,
        center=(-3.8, 1.8, 5.8),
        size=(13.5, 13.8, 2.0),
        rot_deg=(0.0, -5.0, 0.0),
        bevel=0.65,
        mat_idx=mat_idx,
        smooth=True,
        v_range=(0.02, 0.45),
    )


def add_wheel(dst_bm, center, radius, width, rot_deg=(0.0, 0.0, 0.0), rubber_idx=2, chassis_idx=3):
    """
    Rueda slick ancha de kart con hombros curvos y llanta concava de aluminio
    sucio con 3 tornillos (identica a la foto del Sodikart SR4!).
    """
    tmp = bmesh.new()
    segs = 28
    hw = width * 0.5
    sh_w = width * 0.37
    rim_r = radius * 0.55
    dish_r = radius * 0.43
    bev_r = radius * 0.92

    profile = [
        (rim_r, -hw * 0.88),
        (bev_r, -hw),
        (radius, -sh_w),
        (radius, sh_w),
        (bev_r, hw),
        (rim_r, hw * 0.88),
        (rim_r, hw * 0.62),
        (dish_r, hw * 0.30),
        (dish_r, -hw * 0.30),
        (rim_r, -hw * 0.62),
    ]

    rings = []
    for s in range(segs):
        ang = (2.0 * math.pi * s) / segs
        ca, sa = math.cos(ang), math.sin(ang)
        rings.append([tmp.verts.new((ca * rad, y_off, sa * rad)) for rad, y_off in profile])

    uv_layer = tmp.loops.layers.uv.verify()
    n_p = len(profile)
    for s in range(segs):
        ra = rings[s]
        rb = rings[(s + 1) % segs]
        ua = s / float(segs)
        ub = (s + 1) / float(segs)
        for p in range(n_p):
            pn = (p + 1) % n_p
            f = tmp.faces.new((ra[p], rb[p], rb[pn], ra[pn]))
            f.smooth = True
            if p >= 5:
                # Aro concavo de aluminio (mitad superior del atlas chassis: v en 0.54..0.96)
                f.material_index = chassis_idx
                v0, v1 = 0.55, 0.92
            else:
                f.material_index = rubber_idx
                v0, v1 = p / 6.0, (p + 1) / 6.0
            f.loops[0][uv_layer].uv = (ua * 2.0, v0)
            f.loops[1][uv_layer].uv = (ub * 2.0, v0)
            f.loops[2][uv_layer].uv = (ub * 2.0, v1)
            f.loops[3][uv_layer].uv = (ua * 2.0, v1)

    rot = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    trans = Matrix.Translation(Vector(center))
    bmesh.ops.transform(tmp, matrix=trans @ rot, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    merge_tmp_bmesh(dst_bm, tmp)

    # Disco interior aluminio + tuerca central + 3 esparragos de llanta de kart
    add_cylinder(dst_bm, center, dish_r + 0.15, dish_r + 0.15, width * 0.36, axis="Y", rot_deg=rot_deg, segments=18, mat_idx=chassis_idx, v_range=(0.56, 0.94))
    add_cylinder(dst_bm, center, radius * 0.19, radius * 0.17, width * 0.68, axis="Y", rot_deg=rot_deg, segments=10, mat_idx=chassis_idx, v_range=(0.56, 0.94))
    c_vec = Vector(center)
    for k in range(3):
        ang = (2.0 * math.pi * k) / 3.0
        for side in (-1.0, 1.0):
            local_p = Vector((math.cos(ang) * dish_r * 0.62, side * width * 0.25, math.sin(ang) * dish_r * 0.62))
            p_world = c_vec + (rot @ local_p)
            add_cylinder(dst_bm, p_world, 0.36, 0.36, 0.9, axis="Y", rot_deg=rot_deg, segments=6, mat_idx=chassis_idx, v_range=(0.56, 0.94))


def add_steering_and_dash(dst_bm, center, radius, rot_deg=(0.0, 0.0, 0.0), rubber_idx=2, chassis_idx=3, accent_idx=5):
    """Volante Sodi con contorno ergonomico + pantalla digital cronometro arriba."""
    rot = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    c = Vector(center)
    segs = 20
    ring_pts = []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / segs
        z_r = radius * (0.88 if math.sin(ang) < -0.5 else 1.0)
        local_p = Vector((0.0, math.cos(ang) * radius, math.sin(ang) * z_r))
        ring_pts.append(c + (rot @ local_p))

    for i in range(segs):
        add_tube(dst_bm, ring_pts[i], ring_pts[(i + 1) % segs], radius=0.66, segments=10, mat_idx=rubber_idx, v_range=(0.0, 1.0))

    # Cubo + 3 radios aluminio cepillado
    add_cylinder(dst_bm, center, 1.6, 1.4, 1.8, axis="X", rot_deg=rot_deg, segments=14, mat_idx=chassis_idx, v_range=(0.56, 0.94))
    for spoke_deg in (-22.0, 202.0, 270.0):
        ang = math.radians(spoke_deg)
        p_out = c + (rot @ Vector((0.0, math.cos(ang) * (radius - 0.5), math.sin(ang) * (radius - 0.7))))
        add_tube(dst_bm, c, p_out, radius=0.48, segments=8, mat_idx=chassis_idx, v_range=(0.56, 0.94))

    # Cronometro digital (MyChron / Sodi) montado justo encima del aro/buje (visible en la foto!)
    dash_pos = c + (rot @ Vector((1.2, 0.0, radius * 0.72)))
    add_beveled_box(
        dst_bm,
        center=dash_pos,
        size=(1.4, 5.2, 3.2),
        rot_deg=rot_deg,
        bevel=0.32,
        mat_idx=chassis_idx,
        smooth=False,
        v_range=(0.02, 0.45),
    )


def apply_crash_deformation(bm):
    """Abolladura organica controlada en la esquina delantera derecha (+X, -Y)."""
    impact = Vector((26.5, -18.0, 8.5))
    for v in bm.verts:
        dist = (v.co - impact).length
        if dist < 19.5:
            falloff = (1.0 - dist / 19.5) ** 2
            v.co.x -= 3.6 * falloff
            v.co.y += 2.6 * falloff
            v.co.z += 1.2 * falloff


def clean_bmesh(bm):
    bmesh.ops.dissolve_degenerate(bm, dist=0.004, edges=bm.edges)
    bad_faces = [f for f in bm.faces if f.calc_area() < 1e-4]
    if bad_faces:
        bmesh.ops.delete(bm, geom=bad_faces, context="FACES")
    loose_verts = [v for v in bm.verts if not v.link_faces]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()


# ---------------------------------------------------------------------------
# 4. Ensamblaje completo del Sodikart SR4 destruido (pulgadas reales BO3)
# ---------------------------------------------------------------------------
def build_sodikart_sr4(name, mats, overturned=False):
    M_HOOD = 0
    M_BODY = 1
    M_RUBBER = 2
    M_CHASSIS = 3
    M_ENGINE = 4
    M_ACCENTS = 5

    bm = bmesh.new()

    # -- A. Chasis tubular inferior + suelo aluminio + consola central SR --
    add_tube(bm, (-31.5, 11.2, 4.3), (26.5, 9.5, 4.3), radius=0.88, segments=10, mat_idx=M_CHASSIS)
    add_tube(bm, (-31.5, -11.2, 4.3), (12.0, -9.8, 4.3), radius=0.88, segments=10, mat_idx=M_CHASSIS)
    add_tube(bm, (12.0, -9.8, 4.3), (23.0, -5.8, 5.2), radius=0.88, segments=10, mat_idx=M_CHASSIS)
    for xp in (-30.0, -18.0, -4.0, 10.0, 23.0):
        add_tube(bm, (xp, -10.5, 4.3), (xp, 10.5, 4.3), radius=0.75, segments=8, mat_idx=M_CHASSIS)

    # Suelo de aluminio cepillado sucio (v_range superior del atlas chassis!)
    add_beveled_box(bm, (6.0, 0.5, 3.8), (44.0, 18.8, 0.8), bevel=0.18, bevel_segs=1, mat_idx=M_CHASSIS, v_range=(0.56, 0.95))
    # Consola central negra mate entre las piernas (igual que el SR4 de la foto)
    add_beveled_box(
        bm,
        center=(11.5, 1.5, 8.8),
        size=(14.5, 5.8, 8.4),
        rot_deg=(0.0, 12.0, 0.0),
        taper_top=(0.82, 0.72),
        bevel=1.0,
        mat_idx=M_CHASSIS,
        smooth=True,
        v_range=(0.02, 0.44),
    )

    # -- B. Pedales VERDES ajustables Sodikart (bien visibles en el vano delantero!) --
    # Guias deslizantes de aluminio ("Pull & adjust")
    add_tube(bm, (16.5, 6.4, 4.8), (31.5, 6.4, 4.8), radius=0.55, segments=8, mat_idx=M_CHASSIS, v_range=(0.56, 0.94))
    add_tube(bm, (16.5, -4.8, 4.8), (31.5, -4.8, 4.8), radius=0.55, segments=8, mat_idx=M_CHASSIS, v_range=(0.56, 0.94))
    # Pedal freno (izquierdo, verde Sodikart, v_range inferior del atlas accents!)
    add_beveled_box(bm, (28.5, 6.6, 9.2), (1.1, 4.2, 7.6), rot_deg=(0.0, 16.0, 0.0), bevel=0.22, mat_idx=M_ACCENTS, v_range=(0.04, 0.44))
    add_beveled_box(bm, (25.5, 6.6, 5.6), (5.4, 2.4, 1.6), bevel=0.2, mat_idx=M_ACCENTS, v_range=(0.04, 0.44))
    # Pedal acelerador (derecho, verde Sodikart, marco abierto bien visible desde el lateral!)
    add_beveled_box(bm, (28.5, -5.2, 9.4), (1.1, 4.2, 7.8), rot_deg=(0.0, 14.0, 0.0), bevel=0.22, mat_idx=M_ACCENTS, v_range=(0.04, 0.44))
    add_beveled_box(bm, (25.5, -5.2, 5.6), (5.4, 2.4, 1.6), bevel=0.2, mat_idx=M_ACCENTS, v_range=(0.04, 0.44))

    # -- C. Parachoques continuo 360 ProLine negro HDPE --
    add_proline_360_bumper(bm, mat_idx=M_RUBBER, broken=True)
    # Soportes metalicos que unen el parachoques al chasis
    for bx, by in ((32.0, 10.0), (32.0, -10.0), (0.0, 18.0), (0.0, -18.0), (-33.0, 14.0), (-33.0, -14.0)):
        add_tube(bm, (bx * 0.72, by * 0.65, 4.6), (bx, by * 1.15, 6.6), radius=0.65, segments=8, mat_idx=M_CHASSIS)

    # -- D. Capota delantera curva SR4 (#14) + aletas frontales + carenado trasero --
    add_curved_nose_hood(bm, mat_idx=M_HOOD, crushed=overturned)

    # Aletas laterales delanteras bajas delante de los pies (dejan ver los pedales verdes!)
    add_beveled_box(
        bm,
        center=(32.0, 15.2, 9.4),
        size=(8.5, 8.6, 3.2),
        rot_deg=(-10.0, 18.0, 12.0),
        taper_top=(0.82, 0.78),
        bevel=0.80,
        mat_idx=M_BODY,
        smooth=True,
    )
    add_beveled_box(
        bm,
        center=(31.5, -14.8, 9.6),
        size=(8.2, 8.2, 3.2),
        rot_deg=(14.0, 20.0, -16.0),
        taper_top=(0.82, 0.78),
        bevel=0.80,
        mat_idx=M_BODY,
        smooth=True,
    )

    # Carenado trasero envolvente curvo
    add_rear_cowling(bm, mat_idx=M_BODY)

    # Ponton delantero-derecho con grafico triangulo verde menta (delante del motor!)
    add_beveled_box(
        bm,
        center=(4.2, -16.2, 8.8),
        size=(14.5, 10.8, 5.2),
        rot_deg=(-6.0, 10.0, 8.0),
        taper_top=(0.86, 0.78),
        taper_front=(0.85, 0.62),
        bevel=0.95,
        mat_idx=M_BODY,
        smooth=True,
    )
    # Ponton izquierdo completo (+Y)
    add_beveled_box(
        bm,
        center=(-1.0, 17.5, 9.2),
        size=(32.0, 9.8, 6.2),
        taper_top=(0.86, 0.78),
        taper_front=(0.88, 0.75),
        bevel=1.1,
        mat_idx=M_BODY,
        smooth=True,
    )

    # -- E. Motor Honda GX270 ROJO + Tapa SR4 + Deposito negro con pegatina + Barra lateral --
    # Carcasa ROJA Honda GX270 con rejillas radiales (asoma bajo la tapa derecha, v < 0.48!)
    add_beveled_box(
        bm,
        center=(-9.5, -14.8, 8.8),
        size=(11.5, 8.8, 7.6),
        bevel=1.1,
        mat_idx=M_ENGINE,
        smooth=True,
        v_range=(0.04, 0.44),
    )
    add_cylinder(
        bm,
        center=(-9.5, -19.2, 8.8),
        r1=3.9,
        r2=3.4,
        depth=2.0,
        axis="Y",
        segments=20,
        mat_idx=M_ENGINE,
        v_range=(0.04, 0.44),
    )
    # Bloque de aluminio y culata con aletas (v > 0.52)
    add_beveled_box(bm, (-14.8, -13.5, 9.5), (9.5, 9.2, 7.8), bevel=0.5, mat_idx=M_ENGINE, v_range=(0.54, 0.96))
    for k in range(4):
        add_beveled_box(bm, (-14.2, -14.2, 12.6 + k * 0.8), (7.0, 7.4, 0.36), bevel=0.08, bevel_segs=1, mat_idx=M_ENGINE, v_range=(0.54, 0.96))
    # Silenciador de escape trasero
    add_tube(bm, (-16.0, -14.0, 12.5), (-25.0, -15.5, 11.8), radius=0.95, segments=10, mat_idx=M_ENGINE, v_range=(0.54, 0.96))
    add_cylinder(bm, (-27.8, -16.0, 11.4), 2.3, 2.3, 8.2, axis="X", segments=16, mat_idx=M_ENGINE, v_range=(0.54, 0.96))

    # Tapa superior inclinada del motor SR4 (antracita + graficos verde menta encima del Honda rojo!)
    add_beveled_box(
        bm,
        center=(-11.5, -15.2, 13.8),
        size=(21.5, 10.6, 2.8),
        rot_deg=(-10.0, 8.0, 0.0),
        taper_top=(0.90, 0.84),
        bevel=0.75,
        mat_idx=M_BODY,
        smooth=True,
    )

    # Deposito rectangular NEGRO con UNA sola pegatina de advertencia limpia en la cara exterior (-Y)!
    tank_tmp = bmesh.new()
    bmesh.ops.create_cube(tank_tmp, size=1.0)
    for tv in tank_tmp.verts:
        tv.co.x *= 8.4
        tv.co.y *= 8.8
        tv.co.z *= 6.2
    bmesh.ops.bevel(tank_tmp, geom=list(tank_tmp.edges), offset=1.05, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    tank_uv = tank_tmp.loops.layers.uv.verify()
    tank_tmp.normal_update()
    for tf in tank_tmp.faces:
        tf.material_index = M_ACCENTS
        tf.smooth = True
        if tf.normal.y < -0.75:
            # Cara exterior derecha (-Y): mapear exacta a la zona de la pegatina (u=0..1, v=0.52..0.98)
            for lp in tf.loops:
                tu = (lp.vert.co.x / 8.4) + 0.5
                tv_p = 0.52 + ((lp.vert.co.z / 6.2) + 0.5) * 0.46
                lp[tank_uv].uv = (tu, tv_p)
        else:
            # Resto de caras: plastico negro mate del deposito (esquina oscura del atlas)
            for lp in tf.loops:
                lp[tank_uv].uv = (0.06, 0.56)
    bmesh.ops.transform(
        tank_tmp,
        matrix=Matrix.Translation(Vector((-18.2, -15.5, 17.8))) @ Euler((math.radians(-3.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4(),
        verts=tank_tmp.verts,
    )
    merge_tmp_bmesh(bm, tank_tmp)
    add_cylinder(bm, (-18.2, -15.5, 21.2), 1.45, 1.35, 1.2, axis="Z", segments=14, mat_idx=M_CHASSIS, v_range=(0.02, 0.45))

    # Barra protectora tubular negra envolviendo el costado derecho del motor (identica a la foto!)
    add_tubular_polyline(
        bm,
        [
            (-23.0, -14.5, 14.0),
            (-23.5, -21.2, 14.0),
            (-16.5, -21.6, 13.5),
            (-6.5, -21.0, 11.2),
            (-3.2, -18.5, 9.2),
            (-3.8, -14.0, 8.6),
        ],
        radius=0.72,
        segments=10,
        mat_idx=M_CHASSIS,
    )

    # -- F. Asiento bucket curvo + Arco compacto trasero de cinturon + Carrete lateral --
    add_bucket_seat(bm, mat_idx=M_CHASSIS)

    # Arco/poste compacto de cinturon detras de los hombros (fiel al SR4 de la foto, no jaula gigante!)
    add_tubular_polyline(
        bm,
        [
            (-16.8, 7.6, 8.0),
            (-18.2, 7.8, 26.8),
            (-17.8, -3.2, 25.8),
            (-16.5, -3.5, 8.0),
        ],
        radius=0.82,
        segments=10,
        mat_idx=M_CHASSIS,
    )
    # Carrete retractil del cinturon montado en el lateral del poste (visible en la foto!)
    add_cylinder(bm, (-19.2, 8.8, 22.8), 2.1, 2.1, 2.4, axis="Y", segments=14, mat_idx=M_CHASSIS)
    # Cinta del cinturon de seguridad suelta/colgando hacia el asiento
    add_beveled_box(bm, (-13.5, 6.2, 20.5), (10.5, 1.8, 0.32), rot_deg=(12.0, 42.0, -18.0), bevel=0.05, bevel_segs=1, mat_idx=M_RUBBER)

    # -- G. Columna de direccion, varillas visibles, volante y cronometro --
    add_tube(bm, (21.5, 1.6, 6.2), (10.5, 1.8, 20.2), radius=0.68, segments=10, mat_idx=M_CHASSIS, v_range=(0.56, 0.94))
    # Varillas de direccion hacia las ruedas delanteras (aluminio cepillado)
    add_tube(bm, (21.0, 1.6, 6.2), (22.0, 16.5, 5.8), radius=0.42, segments=8, mat_idx=M_CHASSIS, v_range=(0.56, 0.94))
    add_tube(bm, (21.0, 1.6, 6.2), (22.5, -14.0, 5.2), radius=0.42, segments=8, mat_idx=M_CHASSIS, v_range=(0.56, 0.94))

    add_steering_and_dash(
        bm,
        center=(9.5, 1.9, 21.0),
        radius=5.5,
        rot_deg=(10.0, 36.0, -14.0),
        rubber_idx=M_RUBBER,
        chassis_idx=M_CHASSIS,
        accent_idx=M_ACCENTS,
    )

    # -- H. Eje trasero + disco de freno + 4 ruedas slick con llantas concavas aluminio --
    add_cylinder(bm, (-21.8, 0.0, 6.0), 0.95, 0.95, 45.0, axis="Y", segments=14, mat_idx=M_CHASSIS, v_range=(0.56, 0.94))
    add_cylinder(bm, (-21.8, 8.0, 6.0), 4.0, 4.0, 0.65, axis="Y", segments=20, mat_idx=M_CHASSIS, v_range=(0.56, 0.94))

    add_wheel(bm, center=(-21.8, 20.4, 5.9), radius=5.9, width=8.4, rot_deg=(0.0, 0.0, 0.0), rubber_idx=M_RUBBER, chassis_idx=M_CHASSIS)
    add_wheel(bm, center=(-21.8, -20.4, 5.9), radius=5.9, width=8.4, rot_deg=(6.0, 0.0, -4.0), rubber_idx=M_RUBBER, chassis_idx=M_CHASSIS)
    add_wheel(bm, center=(22.0, 19.2, 5.4), radius=5.4, width=6.4, rot_deg=(0.0, 0.0, 22.0), rubber_idx=M_RUBBER, chassis_idx=M_CHASSIS)

    if not overturned:
        apply_crash_deformation(bm)
        # Rueda delantera derecha ARRANCADA en el suelo separada limpiamente del parachoques partido
        add_wheel(
            bm,
            center=(27.0, -33.8, 3.2),
            radius=5.4,
            width=6.4,
            rot_deg=(90.0, 5.0, 24.0),
            rubber_idx=M_RUBBER,
            chassis_idx=M_CHASSIS,
        )
    else:
        add_wheel(
            bm,
            center=(21.5, -18.2, 6.4),
            radius=5.4,
            width=6.4,
            rot_deg=(24.0, 10.0, -30.0),
            rubber_idx=M_RUBBER,
            chassis_idx=M_CHASSIS,
        )
        apply_crash_deformation(bm)
        # Volcado realista sobre lateral izquierdo + arco compacto + carenado trasero
        flip_mat = Euler((math.radians(148.0), math.radians(-4.0), math.radians(10.0)), "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=flip_mat, verts=bm.verts)

    # Centrar X/Y en (0, 0) y apoyar exactamente en Z = 0.0
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    min_z = min(zs)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector((-cx, -cy, -min_z))), verts=bm.verts)

    clean_bmesh(bm)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    for m_key in MAT_ORDER:
        mesh.materials.append(mats[m_key])

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# 5. Exportacion .XMODEL_BIN (pv_blender_cod), verificacion PyCoD y GDT PBR
# ---------------------------------------------------------------------------
def get_pv_unit_scale():
    try:
        import _pv_blender_cod.shared as pv_shared
        return pv_shared.calculate_unit_scale_factor(bpy.context.scene)
    except Exception:
        return 0.0254


def export_xmodels(objects):
    import _pv_blender_cod.PyCoD.xmodel as pycod_xmodel

    os.makedirs(MODEL_OUT_DIR_BO3, exist_ok=True)
    os.makedirs(MODEL_OUT_DIR_REPO, exist_ok=True)

    unit_scale = get_pv_unit_scale()
    print(f"[EXPORT] global_scale compensado = {unit_scale:.6f} (exportacion 1:1 en pulgadas)")

    summary = []
    for obj in objects:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj

        out_bo3 = os.path.join(MODEL_OUT_DIR_BO3, f"{obj.name}.XMODEL_BIN")
        out_repo = os.path.join(MODEL_OUT_DIR_REPO, f"{obj.name}.XMODEL_BIN")

        res = bpy.ops.export_scene.xmodel(
            filepath=out_bo3,
            target_format="xmodel_bin",
            version="7",
            use_selection=True,
            global_scale=unit_scale,
            use_vertex_colors=False,
            apply_modifiers=True,
            use_armature=False,
        )
        if "FINISHED" not in res or not os.path.exists(out_bo3):
            raise RuntimeError(f"Error exportando {obj.name}: {res}")

        shutil.copy2(out_bo3, out_repo)

        xm = pycod_xmodel.Model()
        xm.LoadFile_Bin(out_bo3)
        pts = [v.offset for m in xm.meshes for v in m.verts]
        tris = sum(len(m.faces) for m in xm.meshes)
        verts = len(pts)
        mn = tuple(round(min(p[i] for p in pts), 2) for i in range(3))
        mx = tuple(round(max(p[i] for p in pts), 2) for i in range(3))
        dims = tuple(round(mx[i] - mn[i], 2) for i in range(3))
        bin_mats = [mt.name for mt in xm.materials]
        size_kb = os.path.getsize(out_bo3) / 1024.0

        print(
            f"[VERIFICADO] {obj.name}.XMODEL_BIN ({size_kb:.1f} KB) | "
            f"verts={verts:,} tris={tris:,} | dims={dims} | min={mn} | max={mx} | mats={bin_mats}"
        )
        summary.append((obj.name, bin_mats, verts, tris, dims, size_kb))
    return summary


def parse_existing_gdt_blocks(gdt_path):
    if not os.path.exists(gdt_path):
        return []
    with open(gdt_path, "r", encoding="utf-8") as fh:
        text = fh.read()
    pattern = re.compile(r'(\t"([^"]+)"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\})', re.DOTALL)
    return [(m.group(2), m.group(1)) for m in pattern.finditer(text)]


def build_image_block(asset_name, filename, kind="diffuse"):
    rel_path = f"texture_assets\\\\zm_montecalo\\\\{filename}"
    if kind == "normal":
        comp = "compressed"
        core_sem = "Normal"
        sem = "normalMap"
    elif kind == "gloss":
        comp = "compressed"
        core_sem = "Linear1ch"
        sem = "glossMap"
    else:
        comp = "compressed no alpha"
        core_sem = "sRGB3chAlpha"
        sem = "diffuseMap"

    return f'''\t"{asset_name}" ( "image.gdf" )
\t{{
\t\t"arabicUnsafe" "0"
\t\t"baseImage" "{rel_path}"
\t\t"clampU" "0"
\t\t"clampV" "0"
\t\t"colorSRGB" "0"
\t\t"compressionMethod" "{comp}"
\t\t"coreSemantic" "{core_sem}"
\t\t"doNotResize" "0"
\t\t"forceStreaming" "0"
\t\t"fromAlpha" "0"
\t\t"germanUnsafe" "0"
\t\t"glossVarianceScale" "1"
\t\t"himipStreaming" "0"
\t\t"imageType" "Texture"
\t\t"japaneseUnsafe" "0"
\t\t"legallyApproved" "0"
\t\t"matureContent" "0"
\t\t"mipBase" "1/1"
\t\t"mipMask" ""
\t\t"mipMode" "Average"
\t\t"mipNorm" "0"
\t\t"noMipMaps" "0"
\t\t"noPicMip" "0"
\t\t"premulAlpha" "0"
\t\t"semantic" "{sem}"
\t\t"streamable" "1"
\t\t"textureAtlasColumnCount" "1"
\t\t"textureAtlasRowCount" "1"
\t\t"type" "image"
\t}}'''


def build_pbr_material_block(mat_name, prefix, surface_type):
    return f'''\t"{mat_name}" ( "material.gdf" )
\t{{
\t\t"colorMap" "{prefix}_c"
\t\t"cosinePowerMap" "{prefix}_g"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit"
\t\t"normalMap" "{prefix}_n"
\t\t"surfaceType" "{surface_type}"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''


def build_prop_xmodel_block(model_name, mat_names, bullet_lod="High"):
    mats_field = "\\r\\n".join(mat_names) + "\\r\\n"
    return f'''\t"{model_name}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "{bullet_lod}"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\04_props\\\\{model_name}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats_field}"
\t\t"noCastShadow" "0"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''


def update_gdt(summary):
    existing = parse_existing_gdt_blocks(GDT_OUT_PATH)
    new_blocks = {}

    for mat_name in MAT_ORDER:
        prefix, _, surf = MATERIALS_SPEC[mat_name]
        new_blocks[f"{prefix}_c"] = build_image_block(f"{prefix}_c", f"{prefix}_c.tif", kind="diffuse")
        new_blocks[f"{prefix}_n"] = build_image_block(f"{prefix}_n", f"{prefix}_n.tif", kind="normal")
        new_blocks[f"{prefix}_g"] = build_image_block(f"{prefix}_g", f"{prefix}_g.tif", kind="gloss")
        new_blocks[mat_name] = build_pbr_material_block(mat_name, prefix, surf)

    for model_name, bin_mats, _, _, _, _ in summary:
        new_blocks[model_name] = build_prop_xmodel_block(model_name, bin_mats, bullet_lod="High")

    ordered = []
    seen = set()
    for name, block in existing:
        if name in new_blocks:
            ordered.append(new_blocks[name])
        else:
            ordered.append(block)
        seen.add(name)

    for name, block in new_blocks.items():
        if name not in seen:
            ordered.append(block)

    content = "{\n" + "\n".join(ordered) + "\n}\n"
    with open(GDT_OUT_PATH, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(content)

    print(
        f"[GDT] Actualizado: {GDT_OUT_PATH} "
        f"({len(ordered)} assets totales, {os.path.getsize(GDT_OUT_PATH)} bytes)"
    )


# ---------------------------------------------------------------------------
# 6. Renders de vista previa (general + primer plano lado derecho como la foto)
# ---------------------------------------------------------------------------
def setup_studio_scene():
    bpy.ops.mesh.primitive_plane_add(size=550.0, location=(0.0, 0.0, -0.05))
    floor = bpy.context.active_object
    floor_mat = bpy.data.materials.new("PreviewFloor")
    floor_mat.use_nodes = True
    bsdf = floor_mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.12, 0.125, 0.13, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    floor.data.materials.append(floor_mat)

    world = bpy.data.worlds.new("PreviewWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.09, 0.11, 0.14, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.4

    def add_light(name, energy, loc, size=90.0, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        direction = Vector((0.0, 0.0, 10.0)) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(lobj)

    add_light("KeyLight", 580000.0, (125.0, -135.0, 130.0), size=95.0, color=(1.0, 0.96, 0.92))
    add_light("FillLight", 260000.0, (-110.0, 120.0, 100.0), size=130.0, color=(0.76, 0.86, 1.0))
    add_light("RimLight", 240000.0, (-125.0, -70.0, 75.0), size=80.0, color=(1.0, 0.65, 0.45))


def render_shot(cam_loc, target, out_path, lens=42.0):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    cam_data = bpy.data.cameras.new("ShotCam")
    cam_data.lens = lens
    cam_data.clip_end = 5000.0
    cam_obj = bpy.data.objects.new("ShotCam", cam_data)
    cam_obj.location = cam_loc
    look_dir = Vector(target) - Vector(cam_loc)
    cam_obj.rotation_euler = look_dir.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(cam_obj)

    scene = bpy.context.scene
    scene.camera = cam_obj
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "CYCLES"
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = 36
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.filepath = out_path
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW] Render guardado en: {out_path}")


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def main():
    preview_path, closeup_path = parse_cli_args()

    clear_scene()
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    print("=" * 78)
    print(" SODIKART SR4 MONTECALO DESTRUIDO (PBR BO3: _c/_n/_g + 2 XMODEL_BIN)")
    print("=" * 78)

    pbr = generate_pbr_textures()
    mats = create_materials(pbr)

    kart_upright = build_sodikart_sr4("mc_prop_kart_destroyed", mats, overturned=False)
    kart_overturned = build_sodikart_sr4("mc_prop_kart_overturned", mats, overturned=True)

    summary = export_xmodels([kart_upright, kart_overturned])
    update_gdt(summary)

    if preview_path or closeup_path:
        setup_studio_scene()
        kart_upright.location = (0.0, -45.0, 0.0)
        kart_overturned.location = (0.0, 48.0, 0.0)
        if preview_path:
            render_shot((155.0, -135.0, 92.0), (0.0, 0.0, 12.0), preview_path, lens=42.0)
        if closeup_path:
            # Angulo lateral-derecho identico al de la foto real de Montecalo!
            render_shot((28.0, -140.0, 46.0), (2.0, -45.0, 12.0), closeup_path, lens=48.0)

    print("=" * 78)
    print(" EXPORTACION DE SODIKART SR4 MONTECALO COMPLETADA")
    print("=" * 78)


if __name__ == "__main__":
    main()
