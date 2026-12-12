"""
export_block2_buildings.py
==========================
Exporta el Bloque 2 (`02_edificios`) de `MONTECALO.blend` hacia Call of Duty:
Black Ops III Mod Tools sin modificar ni guardar el `.blend` original:

  1. Convierte y optimiza las 6 texturas nuevas del Bloque 2 a `.tif` 8-bit
     (potencias de 2, <= 2048 px) en `<BO3_ROOT>/texture_assets/zm_montecalo/`
     mediante `img.save()` directo (sin View Transform AgX/Filmic), reutilizando
     las 3 texturas del Bar ya convertidas en el Bloque 0 (`mc_img_bar_*`):
       - `Plastic013B_2K-PNG_Color.png` -> `mc_img_box_plastic_c.tif` (2048x2048)
       - `Metal.dds`                    -> `mc_img_metal_c.tif` (2048x2048)
       - `sitio.jpg` (771x483 no-PoT)   -> `mc_img_bar_sitio_c.tif` (1024x512)
       - `kartdetalle_2k.dds`           -> `mc_img_cartel_cordon_c.tif` (2048x1024)
       - `PlacaCalo_1k.dds`             -> `mc_img_placa_montecalo_c.tif` (1024x1024)
       - `glass.dds` (sustituye `Map__10_Raytrace.tga` roto) -> `mc_img_window_glass_c.tif` (256x256)
  2. Genera 7 XModels modulares con origen compartido `(0, 0, 0)` (encajan
     exactos sobre el Bloque 1 al colocarlos todos en `0 0 0` en Radiant) y
     escala 1:1 compensando el factor `0.0254` de `pv_blender_cod`:
       - `mc_bldg_bar.XMODEL_BIN`            (`BAR`, `BAR2`, `BAR2.001`, `BAR2.002`, `Window` con UVs box)
       - `mc_bldg_cartel_bar.XMODEL_BIN`     (`CARTEL_BAR_LETRAS`, `CARTEL_BAR_LOGO`)
       - `mc_bldg_cartel_cordon.XMODEL_BIN`  (`CARTEL_CORDON`, `CARTEL_MARCO`)
       - `mc_bldg_placa_montecalo.XMODEL_BIN`(`PLACA_MONTECALO`)
       - `mc_bldg_bridge.XMODEL_BIN`         (`bridge` horneado desde su parent `null`)
       - `mc_bldg_box_west.XMODEL_BIN`       (`BOX` mitad oeste, componentes con cx <= 470, < 25k tris)
       - `mc_bldg_box_east.XMODEL_BIN`       (`BOX` mitad este, componentes con cx > 470, < 25k tris)
  3. Fusiona de forma no destructiva `<BO3_ROOT>/source_data/zm_montecalo_assets.gdt`
     conservando los 30 assets de los Bloques 0 y 1, con `BulletCollisionLOD`
     en `"High"` (piezas simples) o `"None"` (mallas complejas para usar `clip`).
  4. Verifica programaticamente cada `.XMODEL_BIN` exportado con PyCoD.

Uso desde PowerShell (sin modificar MONTECALO.blend):
  & "E:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe" -b "Montecalo_Zombies\\Project\\MONTECALO.blend" --python "tools\\blender\\export_block2_buildings.py"
"""

import os
import re
import bmesh
import bpy
from mathutils import Matrix

BLEND_PATH = bpy.data.filepath
WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(BLEND_PATH), "..", ".."))
BO3_ROOT = os.path.abspath(os.path.join(WORKSPACE_DIR, "..", ".."))

TEX_SRC_DIR = os.path.join(WORKSPACE_DIR, "Montecalo_Zombies", "Texture")
TEX_OUT_DIR = os.path.join(BO3_ROOT, "texture_assets", "zm_montecalo")
MODEL_OUT_DIR = os.path.join(BO3_ROOT, "model_export", "zm_montecalo", "02_edificios")
USERMAP_GDT_PATH = os.path.join(WORKSPACE_DIR, "source_data", "zm_montecalo_assets.gdt")
ROOT_GDT_PATH = os.path.join(BO3_ROOT, "source_data", "zm_montecalo_assets.gdt")
GDT_OUT_PATH = USERMAP_GDT_PATH if os.path.exists(USERMAP_GDT_PATH) else ROOT_GDT_PATH

# Umbral X en espacio de mundo para dividir las 4 carpas de BOX en 2 + 2 sin cortar piezas
BOX_SPLIT_X = 470.0

# Texturas nuevas del Bloque 2: (archivo_origen, asset_name, target_w, target_h)
TEXTURES_SPEC = [
    ("Plastic013B_2K-PNG_Color.png", "mc_img_box_plastic_c", 2048, 2048),
    ("Metal.dds", "mc_img_metal_c", 2048, 2048),
    ("sitio.jpg", "mc_img_bar_sitio_c", 1024, 512),
    ("kartdetalle_2k.dds", "mc_img_cartel_cordon_c", 2048, 1024),
    ("PlacaCalo_1k.dds", "mc_img_placa_montecalo_c", 1024, 1024),
    ("glass.dds", "mc_img_window_glass_c", 256, 256),
]

# Texturas del Bloque 0 reutilizadas por BAR/BAR2 (se verifican y generan solo si faltan)
REUSED_BLOCK0_TEXTURES = [
    ("BAR.tif", "mc_img_bar_front_c", 1024, 1024),
    ("CorrugatedSteel009_2k.dds", "mc_img_bar_chapa_c", 2048, 1024),
    ("Asphalt029A_4K-PNG_Color.png", "mc_img_bar_asphalt_c", 2048, 2048),
]

# Materiales nuevos del Bloque 2: nombre_material_bo3 -> (image_asset, surfaceType)
MATERIALS_SPEC = {
    "mc_mat_box_plastic": ("mc_img_box_plastic_c", "plastic"),
    "mc_mat_metal": ("mc_img_metal_c", "metal"),
    "mc_mat_bar_sitio": ("mc_img_bar_sitio_c", "concrete"),
    "mc_mat_cartel_cordon": ("mc_img_cartel_cordon_c", "metal"),
    "mc_mat_placa_montecalo": ("mc_img_placa_montecalo_c", "metal"),
    "mc_mat_window_glass": ("mc_img_window_glass_c", "glass"),
}

# Mapeo de nombres de material originales de Blender -> nombre BO3 limpio
ORIG_MAT_TO_CLEAN = {
    # Reutilizados del Bloque 0
    "Material.002": "mc_mat_bar_front",
    "CARTEL_BAR_LUZ": "mc_mat_bar_front",
    "BAR_chapa": "mc_mat_bar_chapa",
    "Material.023": "mc_mat_bar_asphalt",
    # Nuevos del Bloque 2
    "Material.004": "mc_mat_box_plastic",
    "Material.006": "mc_mat_metal",
    "Material.062": "mc_mat_metal",
    "Material__11": "mc_mat_metal",
    "Material.048": "mc_mat_bar_sitio",
    "Material.061": "mc_mat_cartel_cordon",
    "PLACA_MONTECALO": "mc_mat_placa_montecalo",
    "vidrio": "mc_mat_window_glass",
}

# Definicion de los 7 XModels del Bloque 2:
# (model_name, obj_names, bullet_collision_lod, box_split_side)
# box_split_side: None | "west" (cx <= BOX_SPLIT_X) | "east" (cx > BOX_SPLIT_X)
BUILDING_GROUPS = [
    ("mc_bldg_bar", ["BAR", "BAR2", "BAR2.001", "BAR2.002", "Window"], "High", None),
    ("mc_bldg_cartel_bar", ["CARTEL_BAR_LETRAS", "CARTEL_BAR_LOGO"], "None", None),
    ("mc_bldg_cartel_cordon", ["CARTEL_CORDON", "CARTEL_MARCO"], "High", None),
    ("mc_bldg_placa_montecalo", ["PLACA_MONTECALO"], "High", None),
    ("mc_bldg_bridge", ["bridge"], "None", None),
    ("mc_bldg_box_west", ["BOX"], "None", "west"),
    ("mc_bldg_box_east", ["BOX"], "None", "east"),
]


def _save_texture_tif(src_name, asset_name, target_w, target_h):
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


def convert_textures():
    """Paso 1: Convierte las texturas del Bloque 2 a TIFF 8-bit potencia de 2."""
    os.makedirs(TEX_OUT_DIR, exist_ok=True)
    for src_name, asset_name, target_w, target_h in TEXTURES_SPEC:
        _save_texture_tif(src_name, asset_name, target_w, target_h)

    for src_name, asset_name, target_w, target_h in REUSED_BLOCK0_TEXTURES:
        out_path = os.path.join(TEX_OUT_DIR, f"{asset_name}.tif")
        if not os.path.exists(out_path):
            _save_texture_tif(src_name, asset_name, target_w, target_h)
        else:
            print(f"[TEXTURA] Reutilizada del Bloque 0: {asset_name}.tif")


def get_clean_material(clean_name):
    """Devuelve o crea un material Blender con el nombre exacto de BO3."""
    mat = bpy.data.materials.get(clean_name)
    if mat is None:
        mat = bpy.data.materials.new(name=clean_name)
    return mat


def _filter_bmesh_by_component_x(bm, side, split_x):
    """Mantiene solo los componentes conectados cuyo centroide X cae en el lado indicado."""
    bm.verts.ensure_lookup_table()
    visited = set()
    verts_to_delete = []

    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp_verts = []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp_verts.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)

        cx = sum(cv.co.x for cv in comp_verts) / float(len(comp_verts))
        keep = (cx <= split_x) if side == "west" else (cx > split_x)
        if not keep:
            verts_to_delete.extend(comp_verts)

    if verts_to_delete:
        bmesh.ops.delete(bm, geom=verts_to_delete, context="VERTS")


def _generate_box_uvs(mesh, uv_scale=1.0 / 64.0):
    """Genera UVs triplanares (box projection) para mallas sin capa UV como Window."""
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        nx, ny, nz = abs(poly.normal.x), abs(poly.normal.y), abs(poly.normal.z)
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            if nz >= nx and nz >= ny:
                u, w = v.x * uv_scale, v.y * uv_scale
            elif nx >= ny and nx >= nz:
                u, w = v.y * uv_scale, v.z * uv_scale
            else:
                u, w = v.x * uv_scale, v.z * uv_scale
            uv_layer.data[li].uv = (u, w)


def bake_evaluated_copy(obj_name, depsgraph, box_split_side=None):
    """
    Crea un objeto Mesh temporal en espacio de mundo (origen 0,0,0) con
    transformaciones y modificadores evaluados, dejando intacto el .blend.
    """
    src = bpy.data.objects.get(obj_name)
    if src is None:
        raise RuntimeError(f"Objeto no encontrado en MONTECALO.blend: {obj_name}")

    ev = src.evaluated_get(depsgraph)
    eval_mesh = ev.to_mesh()
    new_mesh = bpy.data.meshes.new(name=f"_tmp_{obj_name}")
    new_mesh.from_pydata([], [], [])

    bm = bmesh.new()
    bm.from_mesh(eval_mesh)
    bm.transform(ev.matrix_world)

    if ev.matrix_world.to_3x3().determinant() < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    if box_split_side is not None:
        _filter_bmesh_by_component_x(bm, box_split_side, BOX_SPLIT_X)

    bm.to_mesh(new_mesh)
    bm.free()

    for mat in eval_mesh.materials:
        if mat is None:
            new_mesh.materials.append(get_clean_material("mc_mat_metal"))
            continue
        clean_name = ORIG_MAT_TO_CLEAN.get(mat.name)
        if clean_name is None:
            raise RuntimeError(f"Material sin mapeo BO3 en {obj_name}: {mat.name}")
        new_mesh.materials.append(get_clean_material(clean_name))

    ev.to_mesh_clear()

    if not new_mesh.uv_layers:
        _generate_box_uvs(new_mesh)

    # Renombrar la capa UV activa a "UVMap" para que el join() no genere multiples canales
    if new_mesh.uv_layers:
        new_mesh.uv_layers[0].name = "UVMap"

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


def export_building_models():
    """Paso 2: Genera y exporta los 7 XModels del Bloque 2 y verifica cada binario."""
    os.makedirs(MODEL_OUT_DIR, exist_ok=True)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    export_global_scale = get_pv_unit_scale()
    print(f"[EXPORT] Compensacion pv_blender_cod 1:1 -> global_scale={export_global_scale:.6f}")

    import _pv_blender_cod.PyCoD.xmodel as pycod_xmodel

    exported_summary = []

    for model_name, obj_names, bullet_lod, box_split_side in BUILDING_GROUPS:
        tmp_objs = [
            bake_evaluated_copy(n, depsgraph, box_split_side=box_split_side)
            for n in obj_names
        ]

        bpy.ops.object.select_all(action="DESELECT")
        for o in tmp_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = tmp_objs[0]
        if len(tmp_objs) > 1:
            bpy.ops.object.join()

        merged = bpy.context.view_layer.objects.active
        merged.name = model_name
        merged.data.name = f"{model_name}_mesh"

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
            f"verts={verts:,} tris={tris:,} | collision={bullet_lod} | "
            f"dims={dims} | min={mn} | mats={bin_mats}"
        )
        exported_summary.append((model_name, bin_mats, bullet_lod, verts, tris, dims, size_kb))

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


def build_building_xmodel_block(model_name, mat_names, bullet_lod):
    mats_field = "\\r\\n".join(mat_names) + "\\r\\n"
    return f'''\t"{model_name}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "{bullet_lod}"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\02_edificios\\\\{model_name}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats_field}"
\t\t"noCastShadow" "0"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''


def update_gdt(exported_summary):
    """Paso 3: Fusiona los assets del Bloque 2 en zm_montecalo_assets.gdt sin borrar Bloques 0 y 1."""
    existing = parse_existing_gdt_blocks(GDT_OUT_PATH)

    new_blocks = {}
    for _, asset_name, _, _ in TEXTURES_SPEC:
        new_blocks[asset_name] = build_image_block(asset_name, f"{asset_name}.tif")
    for mat_name, (img_name, surf) in MATERIALS_SPEC.items():
        new_blocks[mat_name] = build_material_block(mat_name, img_name, surf)
    for model_name, bin_mats, bullet_lod, _, _, _, _ in exported_summary:
        new_blocks[model_name] = build_building_xmodel_block(model_name, bin_mats, bullet_lod)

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
    print(" BLOQUE 2 (02_edificios): TEXTURAS + 7 XMODEL_BIN + GDT PARA BO3 APE")
    print("=" * 78)
    convert_textures()
    summary = export_building_models()
    update_gdt(summary)
    print("=" * 78)
    print(" BLOQUE 2 COMPLETADO (MONTECALO.blend original NO fue modificado)")
    print("=" * 78)


if __name__ == "__main__":
    main()
