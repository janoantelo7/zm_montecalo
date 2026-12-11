"""
export_block1_graybox.py
========================
Exporta el Bloque 1 (`01_graybox`) de `MONTECALO.blend` hacia Call of Duty:
Black Ops III Mod Tools como referencia visual en Radiant Black (capa
`00_Graybox_Ref`) sin modificar ni guardar el `.blend` original:

  1. Convierte y optimiza las 9 texturas del circuito/terreno a `.tif` 8-bit
     (potencias de 2, <= 2048 px) en `<BO3_ROOT>/texture_assets/zm_montecalo/`
     mediante `img.save()` directo (sin View Transform AgX/Filmic).
  2. Genera 5 XModels modulares con origen compartido `(0, 0, 0)` (encajan
     exactos al colocarlos todos en `0 0 0` en Radiant) y escala 1:1
     compensando el factor `0.0254` de `pv_blender_cod`:
       - `mc_graybox_road_main.XMODEL_BIN` (`1ROAD0`)
       - `mc_graybox_road_ext.XMODEL_BIN`  (`1ROAD1`..`1ROAD5`, `1PIT0`)
       - `mc_graybox_kerbs.XMODEL_BIN`     (`1KERB*` evaluados + `stripes_01`, `bache`)
       - `mc_graybox_grass.XMODEL_BIN`     (`1GRASS1/2/3/6`, `TERRAPLEN_RECTA`)
       - `mc_graybox_terrain.XMODEL_BIN`   (`Terrain` recortado a +/-16,000 u. alrededor de la pista)
  3. Actualiza/fusiona `<BO3_ROOT>/source_data/zm_montecalo_assets.gdt`
     conservando los assets del Bloque 0 (`mc_test_bar`) y poniendo
     `BulletCollisionLOD = "None"` en los graybox de referencia.
  4. Verifica programaticamente los `.XMODEL_BIN` exportados con PyCoD.

Uso desde PowerShell (sin modificar MONTECALO.blend):
  & "E:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe" -b "Montecalo_Zombies\\Project\\MONTECALO.blend" --python "tools\\blender\\export_block1_graybox.py"
"""

import os
import re
import bmesh
import bpy
from mathutils import Matrix, Vector

BLEND_PATH = bpy.data.filepath
WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(BLEND_PATH), "..", ".."))
BO3_ROOT = os.path.abspath(os.path.join(WORKSPACE_DIR, "..", ".."))

TEX_SRC_DIR = os.path.join(WORKSPACE_DIR, "Montecalo_Zombies", "Texture")
TEX_OUT_DIR = os.path.join(BO3_ROOT, "texture_assets", "zm_montecalo")
MODEL_OUT_DIR = os.path.join(BO3_ROOT, "model_export", "zm_montecalo", "01_graybox")
GDT_OUT_PATH = os.path.join(BO3_ROOT, "source_data", "zm_montecalo_assets.gdt")

# Limites de recorte del terreno lejano respecto al circuito (dentro de +/-65,536 de Radiant)
TERRAIN_CROP_X = (-15500.0, 16500.0)
TERRAIN_CROP_Y = (-17500.0, 14500.0)

# Texturas a convertir: (archivo_origen, asset_name, target_w, target_h)
TEXTURES_SPEC = [
    ("Asphalt024A.dds", "mc_img_asphalt_main_c", 2048, 2048),
    ("Asphalt_color.dds", "mc_img_asphalt_alt_c", 1024, 2048),
    ("Retocado.png", "mc_img_kerb_retocado_c", 2048, 2048),
    ("Piano.dds", "mc_img_kerb_piano_c", 2048, 2048),
    ("arq2.jpg", "mc_img_kerb_arq_c", 512, 512),
    ("MAP.dds", "mc_img_grass_map_c", 2048, 1024),
    ("Grass004.dds", "mc_img_grass_main_c", 1024, 1024),
    ("Ground003_9K_Color.jpg", "mc_img_terraplen_c", 2048, 2048),
    ("Ground037_2K-PNG_Color.png", "mc_img_terrain_ground_c", 2048, 2048),
]

# Materiales limpios: nombre_material_bo3 -> (image_asset, surfaceType)
MATERIALS_SPEC = {
    "mc_mat_asphalt_main": ("mc_img_asphalt_main_c", "asphalt"),
    "mc_mat_asphalt_alt": ("mc_img_asphalt_alt_c", "asphalt"),
    "mc_mat_kerb_retocado": ("mc_img_kerb_retocado_c", "concrete"),
    "mc_mat_kerb_piano": ("mc_img_kerb_piano_c", "concrete"),
    "mc_mat_kerb_arq": ("mc_img_kerb_arq_c", "concrete"),
    "mc_mat_grass_map": ("mc_img_grass_map_c", "grass"),
    "mc_mat_grass_main": ("mc_img_grass_main_c", "grass"),
    "mc_mat_terraplen": ("mc_img_terraplen_c", "dirt"),
    "mc_mat_terrain_ground": ("mc_img_terrain_ground_c", "dirt"),
}

# Mapeo de nombres de material originales de Blender -> nombre BO3 limpio
ORIG_MAT_TO_CLEAN = {
    "Material.008": "mc_mat_asphalt_main",
    "Material.014": "mc_mat_asphalt_main",
    "Material.018": "mc_mat_asphalt_main",
    "Material.039": "mc_mat_asphalt_main",
    "Material.007": "mc_mat_asphalt_alt",
    "Material.034": "mc_mat_asphalt_alt",
    "Material.038": "mc_mat_asphalt_alt",
    "Material.003": "mc_mat_kerb_retocado",
    "Material.009": "mc_mat_kerb_retocado",
    "Material.011": "mc_mat_kerb_retocado",
    "Material.012": "mc_mat_kerb_retocado",
    "Material.016": "mc_mat_kerb_retocado",
    "Material.017": "mc_mat_kerb_retocado",
    "Material.019": "mc_mat_kerb_retocado",
    "Material.020": "mc_mat_kerb_retocado",
    "Material.021": "mc_mat_kerb_retocado",
    "Material.032": "mc_mat_kerb_retocado",
    "Material.033": "mc_mat_kerb_retocado",
    "Material.025": "mc_mat_kerb_piano",
    "Material.035": "mc_mat_kerb_piano",
    "Material.036": "mc_mat_kerb_piano",
    "Material.037": "mc_mat_kerb_piano",
    "Material.026": "mc_mat_kerb_arq",
    "Material.027": "mc_mat_kerb_arq",
    "Material.001": "mc_mat_grass_map",
    "Material.010": "mc_mat_grass_main",
    "Material.013": "mc_mat_grass_main",
    "Material.022": "mc_mat_grass_main",
    "TERRAPLEN_PROV": "mc_mat_terraplen",
    "Material.060": "mc_mat_terrain_ground",
}

# Definicion de los 5 XModels del Bloque 1
GRAYBOX_GROUPS = [
    ("mc_graybox_road_main", ["1ROAD0"], False),
    ("mc_graybox_road_ext", ["1ROAD1", "1ROAD2", "1ROAD3", "1ROAD4", "1ROAD5", "1PIT0"], False),
    (
        "mc_graybox_kerbs",
        [
            "1KERB1", "1KERB2", "1KERB3", "1KERB4", "1KERB5", "1KERB6",
            "1KERB7", "1KERB8", "1KERB9", "1KERB10", "1KERB11",
            "1KERB20", "1KERB21", "stripes_01", "bache",
        ],
        False,
    ),
    ("mc_graybox_grass", ["1GRASS1", "1GRASS2", "1GRASS3", "1GRASS6", "TERRAPLEN_RECTA"], False),
    ("mc_graybox_terrain", ["Terrain"], True),
]


def convert_textures():
    """Paso 1: Convierte las texturas del Bloque 1 a TIFF 8-bit potencia de 2."""
    os.makedirs(TEX_OUT_DIR, exist_ok=True)
    for src_name, asset_name, target_w, target_h in TEXTURES_SPEC:
        src_path = os.path.join(TEX_SRC_DIR, src_name)
        if not os.path.exists(src_path):
            raise FileNotFoundError(f"Textura origen no encontrada: {src_path}")

        img = bpy.data.images.load(src_path, check_existing=False)
        w, h = img.size[0], img.size[1]
        if w == 0 or h == 0:
            raise RuntimeError(f"No se pudo leer la imagen: {src_path}")

        if w != target_w or h != target_h:
            img.scale(target_w, target_h)

        out_filename = f"{asset_name}.tif"
        out_path = os.path.join(TEX_OUT_DIR, out_filename)
        img.filepath_raw = out_path
        img.file_format = "TIFF"
        img.save()

        size_kb = os.path.getsize(out_path) / 1024.0
        print(f"[TEXTURA] {src_name} ({w}x{h}) -> {out_filename} ({target_w}x{target_h}, {size_kb:.1f} KB)")
        bpy.data.images.remove(img)


def get_clean_material(clean_name):
    """Devuelve o crea un material Blender con el nombre exacto de BO3."""
    mat = bpy.data.materials.get(clean_name)
    if mat is None:
        mat = bpy.data.materials.new(name=clean_name)
    return mat


def bake_evaluated_copy(obj_name, depsgraph, crop_terrain=False):
    """
    Crea un objeto Mesh temporal en espacio de mundo (origen 0,0,0) con todos
    los modificadores evaluados (SUBSURF, SHRINKWRAP, NODES, etc.), dejando
    intacto el objeto original y los auxiliares AUX_SUELO_KERB*.
    """
    src = bpy.data.objects.get(obj_name)
    if src is None:
        raise RuntimeError(f"Objeto no encontrado en MONTECALO.blend: {obj_name}")

    ev = src.evaluated_get(depsgraph)
    eval_mesh = ev.to_mesh()
    new_mesh = bpy.data.meshes.new(name=f"_tmp_{obj_name}")
    new_mesh.from_pydata([], [], [])

    # Copiar geometria completa incluyendo UVs y slots de material
    bm = bmesh.new()
    bm.from_mesh(eval_mesh)
    bm.transform(ev.matrix_world)

    # Si es Terrain, recortar caras fuera del entorno cercano al circuito
    if crop_terrain:
        faces_to_del = []
        for f in bm.faces:
            c = f.calc_center_median()
            if not (TERRAIN_CROP_X[0] <= c.x <= TERRAIN_CROP_X[1] and TERRAIN_CROP_Y[0] <= c.y <= TERRAIN_CROP_Y[1]):
                faces_to_del.append(f)
        if faces_to_del:
            bmesh.ops.delete(bm, geom=faces_to_del, context="FACES")

    bm.to_mesh(new_mesh)
    bm.free()

    # Mapear materiales del objeto evaluado a nombres BO3 limpios
    for mat in eval_mesh.materials:
        if mat is None:
            new_mesh.materials.append(get_clean_material("mc_mat_asphalt_main"))
            continue
        clean_name = ORIG_MAT_TO_CLEAN.get(mat.name)
        if clean_name is None:
            raise RuntimeError(f"Material sin mapeo BO3 en {obj_name}: {mat.name}")
        new_mesh.materials.append(get_clean_material(clean_name))

    ev.to_mesh_clear()

    # Asegurar que exista al menos una capa UV (pv_blender_cod lo exige)
    if not new_mesh.uv_layers:
        uv_layer = new_mesh.uv_layers.new(name="UVMap")
        for poly in new_mesh.polygons:
            for li in poly.loop_indices:
                v = new_mesh.vertices[new_mesh.loops[li].vertex_index].co
                uv_layer.data[li].uv = (v.x * 0.005, v.y * 0.005)

    new_mesh.update()
    tmp_obj = bpy.data.objects.new(name=f"_tmp_{obj_name}", object_data=new_mesh)
    bpy.context.scene.collection.objects.link(tmp_obj)
    tmp_obj.matrix_world = Matrix.Identity(4)
    return tmp_obj


def get_pv_unit_scale():
    """Compensa el factor de unidades de pv_blender_cod para exportar 1:1."""
    try:
        import _pv_blender_cod.shared as pv_shared
        return pv_shared.calculate_unit_scale_factor(bpy.context.scene)
    except Exception:
        return 0.0254


def export_graybox_models():
    """Paso 2: Genera y exporta los 5 XModels del Bloque 1 y verifica cada binario."""
    os.makedirs(MODEL_OUT_DIR, exist_ok=True)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    export_global_scale = get_pv_unit_scale()
    print(f"[EXPORT] Compensacion pv_blender_cod 1:1 -> global_scale={export_global_scale:.6f}")

    import _pv_blender_cod.PyCoD.xmodel as pycod_xmodel

    exported_summary = []

    for model_name, obj_names, is_terrain in GRAYBOX_GROUPS:
        tmp_objs = [bake_evaluated_copy(n, depsgraph, crop_terrain=is_terrain) for n in obj_names]

        bpy.ops.object.select_all(action="DESELECT")
        for o in tmp_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = tmp_objs[0]
        if len(tmp_objs) > 1:
            bpy.ops.object.join()

        merged = bpy.context.view_layer.objects.active
        merged.name = model_name
        merged.data.name = f"{model_name}_mesh"

        # Deduplicar slots de material si el join produjo repetidos
        unique_mats = []
        for slot in merged.material_slots:
            if slot.material and slot.material.name not in unique_mats:
                unique_mats.append(slot.material.name)

        verts = len(merged.data.vertices)
        tris = sum(max(0, len(p.vertices) - 2) for p in merged.data.polygons)
        if verts >= 65000:
            raise RuntimeError(f"{model_name} supera 65k vertices ({verts}); dividir antes de exportar.")

        out_path = os.path.join(MODEL_OUT_DIR, f"{model_name}.XMODEL_BIN")
        bpy.ops.object.select_all(action="DESELECT")
        merged.select_set(True)
        bpy.context.view_layer.objects.active = merged

        res = bpy.ops.export_scene.xmodel(
            filepath=out_path,
            target_format="xmodel_bin",
            version="7",
            use_selection=True,
            global_scale=export_global_scale,
            use_vertex_colors=True,
            apply_modifiers=True,
            use_armature=False,
        )
        if "FINISHED" not in res or not os.path.exists(out_path):
            raise RuntimeError(f"Error al exportar {model_name}: res={res}")

        # Verificacion programatica directa del .XMODEL_BIN con PyCoD
        xm = pycod_xmodel.Model()
        xm.LoadFile_Bin(out_path)
        pts = [v.offset for m in xm.meshes for v in m.verts]
        mn = tuple(round(min(p[i] for p in pts), 1) for i in range(3))
        mx = tuple(round(max(p[i] for p in pts), 1) for i in range(3))
        dims = tuple(round(mx[i] - mn[i], 1) for i in range(3))
        bin_mats = [mt.name for mt in xm.materials]
        size_kb = os.path.getsize(out_path) / 1024.0

        print(
            f"[VERIFICADO] {model_name}.XMODEL_BIN ({size_kb:.1f} KB) | "
            f"verts={verts:,} tris={tris:,} | dims={dims} | min={mn} | mats={bin_mats}"
        )
        exported_summary.append((model_name, bin_mats, verts, tris, dims, size_kb))

        # Limpiar objeto temporal de la escena en memoria
        mesh_data = merged.data
        bpy.data.objects.remove(merged, do_unlink=True)
        bpy.data.meshes.remove(mesh_data, do_unlink=True)

    return exported_summary


def parse_existing_gdt_blocks(gdt_path):
    """Lee bloques de primer nivel de un .gdt existente para fusionar sin duplicar."""
    if not os.path.exists(gdt_path):
        return []
    with open(gdt_path, "r", encoding="utf-8") as fh:
        text = fh.read()

    pattern = re.compile(r'(\t"([^"]+)"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\})', re.DOTALL)
    return [(m.group(2), m.group(1)) for m in pattern.finditer(text)]


def build_image_block(asset_name, filename):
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


def build_material_block(mat_name, color_img, surface_type):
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


def build_graybox_xmodel_block(model_name, mat_names):
    mats_field = "\\r\\n".join(mat_names) + "\\r\\n"
    return f'''\t"{model_name}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "None"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\01_graybox\\\\{model_name}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats_field}"
\t\t"noCastShadow" "1"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''


def update_gdt(exported_summary):
    """Paso 3: Fusiona los assets del Bloque 1 en zm_montecalo_assets.gdt sin borrar Bloque 0."""
    existing = parse_existing_gdt_blocks(GDT_OUT_PATH)

    new_blocks = {}
    for _, asset_name, _, _ in TEXTURES_SPEC:
        new_blocks[asset_name] = build_image_block(asset_name, f"{asset_name}.tif")
    for mat_name, (img_name, surf) in MATERIALS_SPEC.items():
        new_blocks[mat_name] = build_material_block(mat_name, img_name, surf)
    for model_name, bin_mats, _, _, _, _ in exported_summary:
        new_blocks[model_name] = build_graybox_xmodel_block(model_name, bin_mats)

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


def main():
    print("=" * 78)
    print(" BLOQUE 1 (01_graybox): TEXTURAS + 5 XMODEL_BIN + GDT PARA BO3 APE")
    print("=" * 78)
    convert_textures()
    summary = export_graybox_models()
    update_gdt(summary)
    print("=" * 78)
    print(" BLOQUE 1 COMPLETADO (MONTECALO.blend original NO fue modificado)")
    print("=" * 78)


if __name__ == "__main__":
    main()
