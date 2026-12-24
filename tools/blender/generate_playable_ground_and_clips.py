"""
generate_playable_ground_and_clips.py
=====================================
Genera automaticamente el suelo jugable nativo de BO3 (Terrain Patches `mesh`)
y las colisiones base (`clip` brushes) directamente en `<BO3_ROOT>/map_source/zm/zm_montecalo.map`
calcando las alturas Z reales de la pista en `MONTECALO.blend` sin modificar el `.blend`:

  - Capa `000_Global/01_Suelo_Jugable`:
      128 Terrain Patches (cuadricula 16x8 de parches 17x17 vertices sin costuras,
      malla global 257x129 con paso ~19.5x18.0 u. y UV_SCALE = 8.0) cubriendo todo
      el circuito jugable (`X: -2048..2944`, `Y: -2432..-128`).
      Muestrea exclusivamente pista/pit/pianos (`ROAD_OBJECTS`), rellena huecos y
      zonas verdes mediante inpainting armonico (Laplace SOR) y aplica suavizado
      laplaciano acotado para eliminar baches y saltos con `1GRASS*`, con
      materiales nativos de BO3 (`t7_asphalt_damaged_dark_wet_nw` en pista/paddock
      y `t7_grass_lawn_medium_small_green` en zonas de cesped).
  - Capa `000_Global/01_Colisiones_Clip`:
      4 muros perimetrales `clip` cerrando el circuito + hull `clip` simple
      para `CARTEL_CORDON` para evitar atascos de zombis/NavMesh.
  - Idempotente: si se vuelve a ejecutar, reemplaza limpiamente el bloque
    generado anterior sin duplicar brushes ni tocar el resto del `.map`.

Uso desde PowerShell:
  & "E:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe" -b "Montecalo_Zombies\\Project\\MONTECALO.blend" --python "tools\\blender\\generate_playable_ground_and_clips.py"
"""

import os
import re
import sys
import bpy
import numpy as np
from mathutils import Vector

BLEND_PATH = bpy.data.filepath
WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(BLEND_PATH), "..", ".."))
BO3_ROOT = os.path.abspath(os.path.join(WORKSPACE_DIR, "..", ".."))
MAP_PATH = os.path.join(BO3_ROOT, "map_source", "zm", "zm_montecalo.map")

sys.path.insert(0, os.path.join(WORKSPACE_DIR, "tools", "entorno"))
import north_road_geom as NRG  # noqa: E402

# Area jugable del circuito + carretera perimetral norte-oeste (Zona 5)
# Mantiene paso exacto de 312x288 u./parche (+2 tiles al oeste, +2 tiles al norte)
X_MIN, X_MAX = -2672.0, 2944.0
Y_MIN, Y_MAX = -2432.0, 448.0
TILES_X = 18
TILES_Y = 10
PATCH_VERTS = 17  # 17x17 vertices por parche (16x16 quads)
Z_OFFSET = 0.5    # +0.5 u. sobre el graybox para evitar z-fighting al previsualizar
UV_SCALE = 8.0    # Densidad UV estandar de BO3 (texels/unidad)

# Parametros de inpainting armonico (SOR) y suavizado laplaciano acotado
SOR_ITERS = 1200
SOR_OMEGA = 1.85
SMOOTH_ITERS = 2
SMOOTH_ALPHA = 0.35
ROAD_CLAMP = 1.5

MAT_ASPHALT = "t7_asphalt_damaged_dark_wet_nw"
MAT_GRASS = "t7_grass_lawn_medium_small_green"
MAT_FOREST = "t7_dirt_grassy_forest_ground"

# Solo pista, pitlane y pianos (excluye 1GRASS*, TERRAPLEN_RECTA y Terrain para evitar caidas y n-gons)
ROAD_OBJECTS = [
    "1ROAD0", "1PIT0", "1ROAD1", "1ROAD2", "1ROAD3", "1ROAD4", "1ROAD5",
    "1KERB1", "1KERB2", "1KERB3", "1KERB4", "1KERB5", "1KERB6",
    "1KERB7", "1KERB8", "1KERB9", "1KERB10", "1KERB11", "1KERB20", "1KERB21",
]

BEGIN_MARKER = "// === BEGIN_AUTO_MONTECALO_GROUND_AND_CLIPS ==="
END_MARKER = "// === END_AUTO_MONTECALO_GROUND_AND_CLIPS ==="


def sample_road_surface(x, y, eval_objs):
    """Lanza un rayo vertical desde Z=1200 hacia abajo sobre ROAD_OBJECTS. Devuelve Z+offset o None."""
    origin = Vector((x, y, 1200.0))
    best_z = None

    for _name, ev, inv, ld in eval_objs:
        lo = inv @ origin
        hit, loc, _norm, _idx = ev.ray_cast(lo, ld)
        if hit:
            wz = (ev.matrix_world @ loc).z
            if best_z is None or wz > best_z:
                best_z = wz

    if best_z is None:
        return None
    return best_z + Z_OFFSET


def fmt(val):
    return f"{val:.3f}".rstrip("0").rstrip(".")


def build_terrain_patch_block(idx, x0, x1, y0, y1, grid_z, mat_name):
    """
    Construye un bloque `mesh` (iwmap 4 Terrain Patch) con normal hacia +Z.
    Columnas recorren Y de y1 -> y0 (decreciente) y filas recorren X de x0 -> x1 (creciente),
    de modo que dP/dcol (-Y) x dP/drow (+X) = +Z (arriba).
    """
    guid = f"{{C101{idx:04X}-F5B1-11F1-9084-50BBB5EE4073}}"
    lines = [
        f"// auto_ground_patch {idx}",
        "{",
        f' guid "{guid}"',
        " mesh",
        " {",
        'layer "000_Global/01_Suelo_Jugable"',
        " contents detail;",
        " toolFlags;",
        f"  {mat_name}",
        "  lightmap_gray",
        f"  {PATCH_VERTS} {PATCH_VERTS} 0 8",
    ]

    for col in range(PATCH_VERTS):
        # col 0 -> y1 (norte), col N-1 -> y0 (sur)
        ty = col / float(PATCH_VERTS - 1)
        y = y1 + (y0 - y1) * ty
        lines.append("  (")
        for row in range(PATCH_VERTS):
            tx = row / float(PATCH_VERTS - 1)
            x = x0 + (x1 - x0) * tx
            z = grid_z[(col, row)]
            u = x * UV_SCALE
            v = -y * UV_SCALE
            lmu = x / 128.0
            lmv = -y / 128.0
            lines.append(
                f"\tv {fmt(x)} {fmt(y)} {fmt(z)} t {fmt(u)} {fmt(v)} {fmt(lmu)} {fmt(lmv)}"
            )
        lines.append("  )")

    lines.append(" }")
    lines.append("}")
    return "\n".join(lines)


def build_clip_quad_brush(idx, corners, z0, z1, label):
    """Prisma `clip` en iwmap 4. corners: 4 puntos (x, y) en orden antihorario visto desde arriba."""
    guid = f"{{C202{idx:04X}-F5B1-11F1-9084-50BBB5EE4073}}"
    s = "clip 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0"
    p = lambda c, z: f"( {fmt(c[0])} {fmt(c[1])} {fmt(z)} )"
    sw, se, ne, nw = corners
    # Caras orientadas hacia fuera (regla mano izquierda iwmap 4, igual que brushes 0..23)
    faces = [
        f" {p(ne, z0)} {p(nw, z0)} {p(sw, z0)} {s}",
        f" {p(sw, z1)} {p(nw, z1)} {p(ne, z1)} {s}",
    ]
    for c, d in ((sw, se), (se, ne), (ne, nw), (nw, sw)):
        faces.append(f" {p(c, z1)} {p(d, z1)} {p(d, z0)} {s}")
    return "\n".join([
        f"// auto_clip {idx} ({label})",
        "{",
        f' guid "{guid}"',
        ' layer "000_Global/01_Colisiones_Clip"',
        *faces,
        "}",
    ])


def build_clip_box_brush(idx, x0, x1, y0, y1, z0, z1, label):
    """Construye un brush AABB solido con material `clip` en iwmap 4."""
    return build_clip_quad_brush(idx, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), z0, z1, label)


# El cartel del cordon esta en diagonal: clip orientado de 12 u. siguiendo el marco (24-dic-2026).
# La caja alineada a los ejes que habia antes (1488..1685, -1646..-1584) dejaba dos muros invisibles.
CARTEL_CORDON_CLIP = ((1489, -1652), (1687, -1592), (1684, -1580), (1486, -1640))


def generate_blocks():
    depsgraph = bpy.context.evaluated_depsgraph_get()
    down = Vector((0.0, 0.0, -1.0))
    eval_objs = []
    for name in ROAD_OBJECTS:
        o = bpy.data.objects.get(name)
        if o is None:
            continue
        ev = o.evaluated_get(depsgraph)
        inv = ev.matrix_world.inverted()
        ld = (inv.to_3x3() @ down).normalized()
        eval_objs.append((name, ev, inv, ld))

    print(f"[GROUND] Superficies de pista cargadas: {len(eval_objs)}")

    NX = TILES_X * (PATCH_VERTS - 1) + 1
    NY = TILES_Y * (PATCH_VERTS - 1) + 1
    xs = np.linspace(X_MIN, X_MAX, NX)
    ys = np.linspace(Y_MIN, Y_MAX, NY)

    z_raw = np.full((NY, NX), np.nan, dtype=np.float64)
    fixed = np.zeros((NY, NX), dtype=bool)
    for iy, y in enumerate(ys):
        fy = float(y)
        for ix, x in enumerate(xs):
            z = sample_road_surface(float(x), fy, eval_objs)
            if z is not None:
                z_raw[iy, ix] = z
                fixed[iy, ix] = True

    if not np.any(fixed):
        raise RuntimeError("No se muestreo ningun vertice de pista en ROAD_OBJECTS")

    # Inpainting armonico (Laplace) por SOR rojo-negro para rellenar huecos y cesped sin saltos
    z_fill = np.where(fixed, z_raw, float(np.nanmean(z_raw[fixed])))
    rb = (np.arange(NY)[:, None] + np.arange(NX)[None, :]) % 2
    mask0 = (~fixed) & (rb == 0)
    mask1 = (~fixed) & (rb == 1)
    for _ in range(SOR_ITERS):
        for m in (mask0, mask1):
            zp = np.pad(z_fill, 1, mode="edge")
            avg = 0.25 * (zp[:-2, 1:-1] + zp[2:, 1:-1] + zp[1:-1, :-2] + zp[1:-1, 2:])
            z_fill[m] = (1.0 - SOR_OMEGA) * z_fill[m] + SOR_OMEGA * avg[m]

    zp = np.pad(z_fill, 1, mode="edge")
    avg = 0.25 * (zp[:-2, 1:-1] + zp[2:, 1:-1] + zp[1:-1, :-2] + zp[1:-1, 2:])
    max_residual = float(np.max(np.abs(z_fill[~fixed] - avg[~fixed]))) if np.any(~fixed) else 0.0

    # Suavizado laplaciano acotado (suaviza micro-aristas manteniendo la pista a +/- ROAD_CLAMP u.)
    for _ in range(SMOOTH_ITERS):
        zp = np.pad(z_fill, 1, mode="edge")
        avg = 0.25 * (zp[:-2, 1:-1] + zp[2:, 1:-1] + zp[1:-1, :-2] + zp[1:-1, 2:])
        z_next = z_fill + SMOOTH_ALPHA * (avg - z_fill)
        z_fill = np.where(
            fixed,
            np.clip(z_next, z_raw - ROAD_CLAMP, z_raw + ROAD_CLAMP),
            z_next,
        )

    # Proyectar malla sobre la carretera norte-oeste (Zona 5) para talud arbolado y materiales
    road_pts, _rtang, road_out_n, road_s = NRG.sample_centerline(32)
    gx_m, gy_m = np.meshgrid(xs, ys)
    signed_d, abs_d, nearest_s = NRG.project_grid_to_road(gx_m, gy_m, road_pts, road_out_n, road_s)

    # Elevar suavemente el talud boscoso exterior SOLO fuera del clip de la carretera (d > BANK_START_OFF)
    # y fuera de la pista interior (~fixed). En el extremo sur-oeste (Y < -1250), atenuar hacia 0.
    end_fade = np.clip((gy_m - (-1450.0)) / 300.0, 0.0, 1.0)
    bank_t = np.clip((signed_d - NRG.BANK_START_OFF) / NRG.BANK_RAMP_W, 0.0, 1.0)
    bank_smooth = bank_t * bank_t * (3.0 - 2.0 * bank_t)
    # Solo aplicar talud en el flanco exterior de la carretera (signed_d > BANK_START_OFF, sin corte brusco)
    bank_mask = (~fixed) & (signed_d > NRG.BANK_START_OFF)
    z_fill = z_fill + np.where(bank_mask, NRG.BANK_MAX_H * bank_smooth * end_fade, 0.0)

    road_corridor = (~fixed) & (abs_d <= NRG.ROAD_HALF_W) & (nearest_s <= road_s[-1] - 10.0)
    forest_bank = bank_mask & (signed_d > NRG.BANK_START_OFF + 20.0)

    dx_step = float(np.max(np.abs(np.diff(z_fill, axis=1))))
    dy_step = float(np.max(np.abs(np.diff(z_fill, axis=0))))
    zp = np.pad(z_fill, 1, mode="edge")
    max_lap = float(
        np.max(np.abs(z_fill - 0.25 * (zp[:-2, 1:-1] + zp[2:, 1:-1] + zp[1:-1, :-2] + zp[1:-1, 2:])))
    )

    tile_w = (X_MAX - X_MIN) / float(TILES_X)
    tile_h = (Y_MAX - Y_MIN) / float(TILES_Y)
    stride = PATCH_VERTS - 1

    blocks = []
    patch_idx = 0
    asphalt_tiles = 0
    grass_tiles = 0
    forest_tiles = 0

    for ty_i in range(TILES_Y):
        y0 = Y_MIN + ty_i * tile_h
        y1 = y0 + tile_h
        iy_top = (ty_i + 1) * stride
        for tx_i in range(TILES_X):
            x0 = X_MIN + tx_i * tile_w
            x1 = x0 + tile_w
            ix_left = tx_i * stride

            grid_z = {}
            road_hits = 0
            north_road_hits = 0
            forest_hits = 0
            for col in range(PATCH_VERTS):
                iy = iy_top - col
                for row in range(PATCH_VERTS):
                    ix = ix_left + row
                    grid_z[(col, row)] = float(z_fill[iy, ix])
                    if fixed[iy, ix]:
                        road_hits += 1
                    if road_corridor[iy, ix]:
                        north_road_hits += 1
                    if forest_bank[iy, ix]:
                        forest_hits += 1

            # Si toca pista/pit/piano o la carretera perimetral norte-oeste, asignar asfalto
            if road_hits >= 50 or north_road_hits >= 40:
                mat = MAT_ASPHALT
                asphalt_tiles += 1
            elif forest_hits >= 90:
                mat = MAT_FOREST
                forest_tiles += 1
            else:
                mat = MAT_GRASS
                grass_tiles += 1

            blocks.append(build_terrain_patch_block(patch_idx, x0, x1, y0, y1, grid_z, mat))
            patch_idx += 1

    print(
        f"[GROUND] Generados {patch_idx} Terrain Patches {PATCH_VERTS}x{PATCH_VERTS} "
        f"({asphalt_tiles} asfalto, {grass_tiles} cesped, {forest_tiles} bosque)"
    )
    print(
        f"[GROUND] Malla {NX}x{NY}: residual_inpaint={max_residual:.4f}u | "
        f"Z=[{float(z_fill.min()):.1f}, {float(z_fill.max()):.1f}] | "
        f"max_step=({dx_step:.2f}, {dy_step:.2f})u | max_lap={max_lap:.2f}u"
    )

    # Colisiones clip base (perimetro del circuito + BAR + CARTEL_CORDON)
    clip_specs = [
        ("perimetro_sur", X_MIN - 32, X_MAX + 32, Y_MIN - 32, Y_MIN, -128, 640),
        ("perimetro_norte", X_MIN - 32, X_MAX + 32, Y_MAX, Y_MAX + 32, -128, 640),
        ("perimetro_oeste", X_MIN - 32, X_MIN, Y_MIN, Y_MAX, -128, 640),
        ("perimetro_este", X_MAX, X_MAX + 32, Y_MIN, Y_MAX, -128, 640),
        # ("bar_edificio", ...) eliminado: el interior del bar tiene sus propios clips (tools/bar_interior/gen_bar_interior.py)
    ]
    for ci, (label, x0, x1, y0, y1, z0, z1) in enumerate(clip_specs):
        blocks.append(build_clip_box_brush(ci, x0, x1, y0, y1, z0, z1, label))

    blocks.append(build_clip_quad_brush(len(clip_specs), CARTEL_CORDON_CLIP, 180, 320, "cartel_cordon"))

    print(f"[CLIP] Generados {len(clip_specs) + 1} brushes clip")
    return "\n".join([BEGIN_MARKER, *blocks, END_MARKER])


def inject_into_map(generated_text):
    if not os.path.exists(MAP_PATH):
        raise FileNotFoundError(f"No se encontro el mapa: {MAP_PATH}")

    with open(MAP_PATH, "r", encoding="utf-8") as fh:
        text = fh.read()

    # Asegurar que las capas existan en la cabecera del .map
    for layer_line in (
        '"000_Global/01_Suelo_Jugable" flags ',
        '"000_Global/01_Colisiones_Clip" flags ',
    ):
        if layer_line.strip() not in text:
            text = text.replace(
                '"000_Global/00_Graybox_Ref" flags ',
                '"000_Global/00_Graybox_Ref" flags \n' + layer_line,
                1,
            )

    # Reemplazar bloque previo si ya existia
    marker_pat = re.compile(
        re.escape(BEGIN_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    if marker_pat.search(text):
        text = marker_pat.sub(generated_text, text, count=1)
    else:
        # Insertar al final de entity 0 (justo antes de "// entity 1")
        idx_ent1 = text.find("// entity 1")
        if idx_ent1 == -1:
            raise RuntimeError("No se encontro '// entity 1' en zm_montecalo.map")
        close_ent0 = text.rfind("}", 0, idx_ent1)
        if close_ent0 == -1:
            raise RuntimeError("No se encontro el cierre '}' de entity 0")
        text = text[:close_ent0] + generated_text + "\n" + text[close_ent0:]

    # Asegurar que el skybox, los volumenes tecnicos y la reflection_probe cubran X_MIN=-2672..2944, Y=-2432..448
    # Skybox oeste: -2464 / -2400 -> -3164 / -3100 (solo en cabecera antes del terreno)
    hdr_end = text.find(BEGIN_MARKER)
    if hdr_end != -1:
        hdr = text[:hdr_end]
        hdr = hdr.replace("( -2464 ", "( -3164 ").replace("( -2400 ", "( -3100 ")
        text = hdr + text[hdr_end:]
    # Volumenes tecnicos (volume_sun, umbra_volume, volume_fpstool): cara oeste -2250 -> -2950
    for vol_tex in ("sun_volume", "umbra_volume", "volume_fpstool"):
        text = re.sub(
            rf"([^\n]*-2250[^\n]*{vol_tex}[^\n]*)",
            lambda m: m.group(1).replace("-2250", "-2950"),
            text,
        )
    # reflection_probe: ampliar caja para incluir la carretera norte-oeste
    probe_pat = re.compile(
        r'(\{[^\}]*guid "\{DFF2674E-2853-4ED2-BECD-BEEEC244455E\}"[^\}]*\})',
        re.DOTALL,
    )
    def _expand_probe(m):
        blk = m.group(1)
        blk = re.sub(r'"origin" "[^"]+"', '"origin" "150 -1000 300"', blk)
        blk = re.sub(r'"size_min" "[^"]+"', '"size_min" "2950 1550 450"', blk)
        blk = re.sub(r'"size_max" "[^"]+"', '"size_max" "2950 1550 600"', blk)
        return blk
    text = probe_pat.sub(_expand_probe, text, count=1)

    with open(MAP_PATH, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(text)

    print(f"[MAP] Actualizado correctamente: {MAP_PATH} ({os.path.getsize(MAP_PATH):,} bytes)")


def main():
    print("=" * 78)
    print(" GENERADOR AUTOMATICO DE SUELO JUGABLE (TERRAIN PATCHES) + CLIPS BO3")
    print("=" * 78)
    generated = generate_blocks()
    inject_into_map(generated)
    print("=" * 78)
    print(" COMPLETADO (MONTECALO.blend original NO fue modificado)")
    print("=" * 78)


if __name__ == "__main__":
    main()
