"""
export_block0_test.py
=====================
Automatiza los pasos 1, 2 y 3 del Bloque 0 (`00_test`) para validar escala,
materiales y normales en APE y Radiant Black sin modificar `MONTECALO.blend`:

  1. Convierte y optimiza las texturas fuente de `BAR` + `BAR2` a `.tif` 8-bit
     en `<BO3_ROOT>/texture_assets/zm_montecalo/`.
  2. Duplica en memoria `BAR` + `BAR2`, los une en `mc_test_bar`, renombra sus
     materiales a nombres limpios (`mc_mat_bar_*`), centra el pivote en la base
     `(0, 0, 0)`, comprueba normales y exporta `mc_test_bar.XMODEL_BIN` usando
     `pv_blender_cod` v0.9.2 en `<BO3_ROOT>/model_export/zm_montecalo/00_test/`.
  3. Genera `<BO3_ROOT>/source_data/zm_montecalo_assets.gdt` con los assets
     `image`, `material` y `xmodel` listos para APE.

Uso desde PowerShell (sin modificar MONTECALO.blend):
  & "E:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe" -b "Montecalo_Zombies\\Project\\MONTECALO.blend" --python "tools\\blender\\export_block0_test.py"
"""

import os
import bpy
from mathutils import Matrix, Vector

# Rutas BO3 Mod Tools (relativas a la raiz donde vive usermaps/zm_montecalo)
BLEND_PATH = bpy.data.filepath
WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(BLEND_PATH), "..", ".."))
BO3_ROOT = os.path.abspath(os.path.join(WORKSPACE_DIR, "..", ".."))

TEX_SRC_DIR = os.path.join(WORKSPACE_DIR, "Montecalo_Zombies", "Texture")
TEX_OUT_DIR = os.path.join(BO3_ROOT, "texture_assets", "zm_montecalo")
MODEL_OUT_DIR = os.path.join(BO3_ROOT, "model_export", "zm_montecalo", "00_test")
GDT_OUT_PATH = os.path.join(BO3_ROOT, "source_data", "zm_montecalo_assets.gdt")

MODEL_NAME = "mc_test_bar"
MODEL_OUT_FILE = os.path.join(MODEL_OUT_DIR, f"{MODEL_NAME}.XMODEL_BIN")

# Texturas a convertir: (archivo_origen, nombre_asset_imagen, max_size)
TEXTURES_TO_CONVERT = [
    ("BAR.tif", "mc_img_bar_front_c", 1024),
    ("CorrugatedSteel009_2k.dds", "mc_img_bar_chapa_c", 2048),
    ("Asphalt029A_4K-PNG_Color.png", "mc_img_bar_asphalt_c", 2048),
]

# Mapeo de nombres de material originales -> nombres BO3 limpios
MATERIAL_RENAME_MAP = {
    "Material.002": "mc_mat_bar_front",
    "BAR_chapa": "mc_mat_bar_chapa",
    "Material.023": "mc_mat_bar_asphalt",
}


def convert_textures():
    """Paso 1: Convierte y optimiza texturas a TIFF 8-bit RGB para BO3 APE."""
    os.makedirs(TEX_OUT_DIR, exist_ok=True)
    results = []

    for src_name, asset_name, max_dim in TEXTURES_TO_CONVERT:
        src_path = os.path.join(TEX_SRC_DIR, src_name)
        if not os.path.exists(src_path):
            raise FileNotFoundError(f"Textura origen no encontrada: {src_path}")

        img = bpy.data.images.load(src_path, check_existing=False)
        w, h = img.size[0], img.size[1]
        if w == 0 or h == 0:
            raise RuntimeError(f"No se pudo leer la imagen: {src_path}")

        target_w, target_h = w, h
        if max(w, h) > max_dim:
            scale = max_dim / float(max(w, h))
            target_w = max(1, int(round(w * scale)))
            target_h = max(1, int(round(h * scale)))
            img.scale(target_w, target_h)

        out_filename = f"{asset_name}.tif"
        out_path = os.path.join(TEX_OUT_DIR, out_filename)

        # Guardar directo desde el datablock Image sin pasar por View Transform (AgX/Filmic)
        img.filepath_raw = out_path
        img.file_format = "TIFF"
        img.save()

        size_kb = os.path.getsize(out_path) / 1024.0
        print(
            f"[TEXTURA] {src_name} ({w}x{h}) -> {out_filename} "
            f"({target_w}x{target_h}, {size_kb:.1f} KB)"
        )
        results.append((asset_name, out_filename, target_w, target_h, size_kb))
        bpy.data.images.remove(img)

    return results


def build_and_export_xmodel():
    """Paso 2: Duplica BAR + BAR2, centra pivote en base (0,0,0) y exporta XMODEL_BIN."""
    os.makedirs(MODEL_OUT_DIR, exist_ok=True)

    src_names = ["BAR", "BAR2"]
    dupes = []
    scene_col = bpy.context.scene.collection

    for name in src_names:
        src = bpy.data.objects.get(name)
        if src is None:
            raise RuntimeError(f"Objeto origen no encontrado en el .blend: {name}")
        dup = src.copy()
        dup.data = src.data.copy()
        scene_col.objects.link(dup)
        dup.hide_viewport = False
        dup.hide_set(False)
        dupes.append(dup)

    # Deseleccionar todo y unir duplicados en mc_test_bar
    bpy.ops.object.select_all(action="DESELECT")
    for d in dupes:
        d.select_set(True)
    bpy.context.view_layer.objects.active = dupes[0]
    bpy.ops.object.join()

    obj = bpy.context.view_layer.objects.active
    obj.name = MODEL_NAME
    obj.data.name = f"{MODEL_NAME}_mesh"

    # Aplicar transformacion actual al mesh para trabajar en espacio de mundo puro
    world_mat = obj.matrix_world.copy()
    obj.data.transform(world_mat)
    obj.matrix_world = Matrix.Identity(4)

    # Calcular bounding box y trasladar vertices para que el pivote quede en la base centro (0,0,0)
    verts = obj.data.vertices
    min_x = min(v.co.x for v in verts)
    max_x = max(v.co.x for v in verts)
    min_y = min(v.co.y for v in verts)
    max_y = max(v.co.y for v in verts)
    min_z = min(v.co.z for v in verts)
    max_z = max(v.co.z for v in verts)

    offset = Vector((-(min_x + max_x) * 0.5, -(min_y + max_y) * 0.5, -min_z))
    obj.data.transform(Matrix.Translation(offset))
    obj.data.update()

    # Renombrar/duplicar materiales a nombres BO3 limpios sin afectar los originales
    used_mat_names = []
    for slot in obj.material_slots:
        if slot.material is None:
            continue
        orig_name = slot.material.name
        clean_name = MATERIAL_RENAME_MAP.get(orig_name)
        if clean_name is None:
            raise RuntimeError(f"Material inesperado en {MODEL_NAME}: {orig_name}")
        clean_mat = bpy.data.materials.get(clean_name)
        if clean_mat is None:
            clean_mat = slot.material.copy()
            clean_mat.name = clean_name
        slot.material = clean_mat
        if clean_name not in used_mat_names:
            used_mat_names.append(clean_name)

    # Verificar dimensiones finales, triangulos y normales
    dims = (max_x - min_x, max_y - min_y, max_z - min_z)
    tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    print(
        f"[MODELO] {obj.name}: {len(obj.data.vertices)} verts | {len(obj.data.polygons)} polys | "
        f"{tris} tris | dims={dims[0]:.1f} x {dims[1]:.1f} x {dims[2]:.1f} u."
    )
    print(f"[MODELO] Materiales asignados: {used_mat_names}")

    for i, poly in enumerate(obj.data.polygons):
        mname = obj.material_slots[poly.material_index].material.name
        n = poly.normal
        print(
            f"    poly {i}: center=({poly.center.x:.1f}, {poly.center.y:.1f}, {poly.center.z:.1f}) "
            f"normal=({n.x:.2f}, {n.y:.2f}, {n.z:.2f}) mat={mname}"
        )

    # Seleccionar solo mc_test_bar y exportar via pv_blender_cod
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    # Compensar el factor de unidades de pv_blender_cod (por defecto divide entre 0.0254 -> x39.37)
    # para exportar 1:1 ya que MONTECALO.blend ya esta escalado a pulgadas Radiant.
    export_global_scale = 0.0254
    try:
        import _pv_blender_cod.shared as pv_shared
        export_global_scale = pv_shared.calculate_unit_scale_factor(bpy.context.scene)
    except Exception:
        pass
    print(f"[EXPORT] Compensando unidad de pv_blender_cod con global_scale={export_global_scale:.6f} (1:1)")

    res = bpy.ops.export_scene.xmodel(
        filepath=MODEL_OUT_FILE,
        target_format="xmodel_bin",
        version="7",
        use_selection=True,
        global_scale=export_global_scale,
        use_vertex_colors=True,
        apply_modifiers=True,
        use_armature=False,
    )
    if "FINISHED" not in res or not os.path.exists(MODEL_OUT_FILE):
        raise RuntimeError(f"Fallo al exportar XMODEL_BIN: res={res}")

    size_kb = os.path.getsize(MODEL_OUT_FILE) / 1024.0
    print(f"[EXPORT] Exportado correctamente: {MODEL_OUT_FILE} ({size_kb:.1f} KB)")
    return used_mat_names, dims, tris


def write_gdt(material_names):
    """Paso 3: Genera source_data/zm_montecalo_assets.gdt para APE."""
    os.makedirs(os.path.dirname(GDT_OUT_PATH), exist_ok=True)

    def image_block(asset_name, filename):
        rel_path = f"texture_assets\\\\zm_montecalo\\\\{filename}"
        return f'''\t"{asset_name}" ( "image.gdf" )
\t{{
\t\t"arabicUnsafe" "0"
\t\t"baseImage" "{rel_path}"
\t\t"clampU" "0"
\t\t"clampV" "0"
\t\t"colorSRGB" "0"
\t\t"compressionMethod" "compressed no alpha"
\t\t"coreSemantic" "sRGB3chAlpha"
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
\t\t"semantic" "diffuseMap"
\t\t"streamable" "1"
\t\t"textureAtlasColumnCount" "1"
\t\t"textureAtlasRowCount" "1"
\t\t"type" "image"
\t}}'''

    def material_block(mat_name, color_img, surface_type):
        return f'''\t"{mat_name}" ( "material.gdf" )
\t{{
\t\t"colorMap" "{color_img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit"
\t\t"surfaceType" "{surface_type}"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''

    mats_field = "\\r\\n".join(material_names) + "\\r\\n"
    xmodel_block = f'''\t"{MODEL_NAME}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "High"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\00_test\\\\{MODEL_NAME}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats_field}"
\t\t"noCastShadow" "0"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''

    blocks = [
        image_block("mc_img_bar_front_c", "mc_img_bar_front_c.tif"),
        image_block("mc_img_bar_chapa_c", "mc_img_bar_chapa_c.tif"),
        image_block("mc_img_bar_asphalt_c", "mc_img_bar_asphalt_c.tif"),
        material_block("mc_mat_bar_front", "mc_img_bar_front_c", "metal"),
        material_block("mc_mat_bar_chapa", "mc_img_bar_chapa_c", "metal"),
        material_block("mc_mat_bar_asphalt", "mc_img_bar_asphalt_c", "asphalt"),
        xmodel_block,
    ]

    content = "{\n" + "\n".join(blocks) + "\n}\n"
    with open(GDT_OUT_PATH, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(content)

    print(f"[GDT] Generado correctamente: {GDT_OUT_PATH} ({os.path.getsize(GDT_OUT_PATH)} bytes)")


def main():
    print("=" * 78)
    print(" BLOQUE 0 (00_test): TEXTURAS + XMODEL_BIN + GDT PARA BO3 APE")
    print("=" * 78)
    print(f"BO3_ROOT      : {BO3_ROOT}")
    print(f"TEX_OUT_DIR   : {TEX_OUT_DIR}")
    print(f"MODEL_OUT_FILE: {MODEL_OUT_FILE}")
    print(f"GDT_OUT_PATH  : {GDT_OUT_PATH}")

    convert_textures()
    mat_names, _, _ = build_and_export_xmodel()
    write_gdt(mat_names)
    print("=" * 78)
    print(" COMPLETADO (MONTECALO.blend original NO fue modificado)")
    print("=" * 78)


if __name__ == "__main__":
    main()
