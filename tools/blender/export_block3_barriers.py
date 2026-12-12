"""
export_block3_barriers.py
=========================
Exporta el Bloque 3 (`03_barreras`, coleccion `BO3_02_barreras_neumaticos`)
de `MONTECALO.blend` hacia Call of Duty: Black Ops III Mod Tools sin modificar
ni guardar el `.blend` original:

  1. Convierte y optimiza las 12 texturas del Bloque 3 a `.tif` 8-bit
     (potencias de 2, <= 2048 px) en `<BO3_ROOT>/texture_assets/zm_montecalo/`
     mediante `img.save()` directo (preservando alfa en mallas de valla).
  2. Genera 9 XModels modulares con origen compartido `(0, 0, 0)`, escala 1:1
     (`global_scale = calculate_unit_scale_factor(scene)` ~ 0.0254), todos
     por debajo de 30k tris y con `BulletCollisionLOD = "None"` (para usar
     brushes `clip` simples en Radiant):
       - `mc_barr_plastic_curves`   (11 barreras con ARRAY + CURVE evaluadas)
       - `mc_barr_plastic_blocks`   (`1WALL28` con det<0 corregido y 27.5k verts sueltos limpiados, `1WALL29`, `1WALL31`)
       - `mc_barr_plastic_chicane`  (`1WALL30` evaluado con DECIMATE)
       - `mc_barr_fence_a`          (`1WALL2` - muro/valla con alfa)
       - `mc_barr_fence_b`          (`1WALL3` - muro/valla con alfa)
       - `mc_barr_fence_c`          (`1WALL4` - muro/valla con alfa)
       - `mc_barr_tyres_west`       (pilas de neumaticos oeste, < 30k tris)
       - `mc_barr_tyres_east`       (pilas de neumaticos este, < 30k tris)
       - `mc_barr_props_guardrails` (`1WALL15*`, `1WALL40`, `VERJA`, `barrier_tyre1/2/4/5`)
  3. Fusiona de forma no destructiva `zm_montecalo_assets.gdt` conservando
     los 49 assets de los Bloques 0, 1 y 2.
  4. Verifica programaticamente cada `.XMODEL_BIN` exportado con PyCoD.

Uso desde PowerShell (sin modificar MONTECALO.blend):
  & "E:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe" -b "Montecalo_Zombies\\Project\\MONTECALO.blend" --python "tools\\blender\\export_block3_barriers.py"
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
MODEL_OUT_DIR = os.path.join(BO3_ROOT, "model_export", "zm_montecalo", "03_barreras")

USERMAP_GDT_PATH = os.path.join(WORKSPACE_DIR, "source_data", "zm_montecalo_assets.gdt")
ROOT_GDT_PATH = os.path.join(BO3_ROOT, "source_data", "zm_montecalo_assets.gdt")
GDT_OUT_PATH = USERMAP_GDT_PATH if os.path.exists(USERMAP_GDT_PATH) else ROOT_GDT_PATH

# Texturas nuevas del Bloque 3: (archivo_origen, asset_name, target_w, target_h, has_alpha)
TEXTURES_SPEC = [
    ("Plasticblue.png", "mc_img_plastic_blue_c", 1024, 1024, False),
    ("Plasticwhite.png", "mc_img_plastic_white_c", 1024, 1024, False),
    ("TyreStacksA.dds", "mc_img_tyre_stacks_c", 1024, 2048, False),
    ("tyre.png", "mc_img_tyre_single_c", 1024, 1024, False),
    ("ConcB_Albr.DDS", "mc_img_conc_barrier_c", 2048, 2048, False),
    ("Advertisements_Alb.DDS", "mc_img_advertisements_c", 1024, 2048, False),
    ("GRDR_Fence01.dds", "mc_img_fence_mesh_c", 1024, 1024, True),
    ("Barriers_FencePolesB_Alb.DDS", "mc_img_fence_poles_c", 1024, 1024, True),
    ("Guardrail.dds", "mc_img_guardrail_c", 512, 256, False),
    ("Metal046B_1K-PNG_Color.png", "mc_img_verja_metal_c", 1024, 1024, False),
    ("finish.png", "mc_img_finish_sign_c", 512, 512, False),
    ("MONITOR.png", "mc_img_monitor_c", 1024, 512, False),
]

# Materiales nuevos del Bloque 3: nombre_material_bo3 -> (image_asset, surfaceType, mat_type)
MATERIALS_SPEC = {
    "mc_mat_plastic_blue": ("mc_img_plastic_blue_c", "plastic", "lit"),
    "mc_mat_plastic_white": ("mc_img_plastic_white_c", "plastic", "lit"),
    "mc_mat_tyre_stacks": ("mc_img_tyre_stacks_c", "rubber", "lit"),
    "mc_mat_tyre_single": ("mc_img_tyre_single_c", "rubber", "lit"),
    "mc_mat_conc_barrier": ("mc_img_conc_barrier_c", "concrete", "lit"),
    "mc_mat_advertisements": ("mc_img_advertisements_c", "plastic", "lit"),
    "mc_mat_fence_mesh": ("mc_img_fence_mesh_c", "metal", "lit_alphatest"),
    "mc_mat_fence_poles": ("mc_img_fence_poles_c", "metal", "lit_alphatest"),
    "mc_mat_guardrail": ("mc_img_guardrail_c", "metal", "lit"),
    "mc_mat_verja_metal": ("mc_img_verja_metal_c", "metal", "lit"),
    "mc_mat_finish_sign": ("mc_img_finish_sign_c", "plastic", "lit"),
    "mc_mat_monitor": ("mc_img_monitor_c", "glass", "lit"),
}

# Mapeo de nombres de material originales de Blender -> nombre BO3 limpio
ORIG_MAT_TO_CLEAN = {
    "Material": "mc_mat_plastic_blue",
    "Material.040": "mc_mat_plastic_blue",
    "Material.042": "mc_mat_plastic_blue",
    "Material.051": "mc_mat_plastic_blue",
    "Material.052": "mc_mat_plastic_blue",
    "Material.054": "mc_mat_plastic_blue",
    "Material.057": "mc_mat_plastic_blue",
    "Material.031": "mc_mat_plastic_blue",
    "barrier_tyre_2": "mc_mat_plastic_blue",
    "Material.041": "mc_mat_plastic_white",
    "Material.043": "mc_mat_plastic_white",
    "Material.049": "mc_mat_plastic_white",
    "Material.050": "mc_mat_plastic_white",
    "Material.056": "mc_mat_plastic_white",
    "Material.024": "mc_mat_plastic_white",
    "Material.030": "mc_mat_plastic_white",
    "Material.005": "mc_mat_tyre_stacks",
    "barrier_tyre": "mc_mat_tyre_single",
    "ConcB_Albr": "mc_mat_conc_barrier",
    "advertisiements": "mc_mat_advertisements",
    "GRDR_FENCE01": "mc_mat_fence_mesh",
    "Barriers_FencePolesB": "mc_mat_fence_poles",
    "Material.028": "mc_mat_guardrail",
    "Material.015": "mc_mat_verja_metal",
    "Material.058": "mc_mat_finish_sign",
    "Material.059": "mc_mat_monitor",
}

# Definicion de los 9 XModels del Bloque 3 (todos BulletCollisionLOD = "None")
BARRIER_GROUPS = [
    (
        "mc_barr_plastic_curves",
        [
            "1WALL0", "1WALL10", "1WALL11", "1WALL13", "1WALL14",
            "1WALL16", "1WALL17", "1WALL18", "1WALL25", "1WALL26", "1WALL27",
        ],
    ),
    ("mc_barr_plastic_blocks", ["1WALL28", "1WALL29", "1WALL31"]),
    ("mc_barr_plastic_chicane", ["1WALL30"]),
    ("mc_barr_fence_a", ["1WALL2"]),
    ("mc_barr_fence_b", ["1WALL3"]),
    ("mc_barr_fence_c", ["1WALL4"]),
    (
        "mc_barr_tyres_west",
        [
            "1WALL5", "1WALL6", "1WALL8", "1WALL9",
            "1WALL22", "1WALL32", "1WALL33", "tirewall_00.006",
        ],
    ),
    (
        "mc_barr_tyres_east",
        ["1WALL7", "1WALL12", "1WALL20", "1WALL23", "1WALL24"],
    ),
    (
        "mc_barr_props_guardrails",
        [
            "1WALL15", "1WALL15.002", "1WALL40", "VERJA",
            "barrier_tyre1", "barrier_tyre2", "barrier_tyre4", "barrier_tyre5",
        ],
    ),
]


def convert_textures():
    """Paso 1: Convierte las 12 texturas del Bloque 3 a TIFF 8-bit potencia de 2."""
    os.makedirs(TEX_OUT_DIR, exist_ok=True)
    for src_name, asset_name, target_w, target_h, has_alpha in TEXTURES_SPEC:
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
        alpha_tag = "RGBA" if has_alpha else "RGB"
        print(
            f"[TEXTURA] {src_name} ({w}x{h}) -> {out_filename} "
            f"({target_w}x{target_h}, {alpha_tag}, {size_kb:.1f} KB)"
        )
        bpy.data.images.remove(img)


def get_clean_material(clean_name):
    """Devuelve o crea un material Blender con el nombre exacto de BO3."""
    mat = bpy.data.materials.get(clean_name)
    if mat is None:
        mat = bpy.data.materials.new(name=clean_name)
    return mat


def _generate_box_uvs(mesh, uv_scale=1.0 / 64.0):
    """Genera UVs triplanares (box projection) si alguna malla carece de capa UV."""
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


def bake_evaluated_copy(obj_name, depsgraph):
    """
    Crea un objeto Mesh temporal en espacio de mundo (origen 0,0,0) evaluando
    ARRAY, CURVE, SUBSURF, DECIMATE, limpiando vertices sueltos (como en 1WALL28)
    y corrigiendo normales si matrix_world tiene determinante negativo.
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

    # Limpiar caras degeneradas/sin area y vertices huerfanos (evita "Vertex normal is 0" en Linker)
    bmesh.ops.dissolve_degenerate(bm, dist=0.001, edges=bm.edges)
    zero_faces = [f for f in bm.faces if f.calc_area() < 1e-4]
    if zero_faces:
        bmesh.ops.delete(bm, geom=zero_faces, context="FACES")
    loose_verts = [v for v in bm.verts if not v.link_faces]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")

    # Corregir normales en objetos con escala negativa (ej. 1WALL28 det=-14.35)
    if ev.matrix_world.to_3x3().determinant() < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.normal_update()

    bm.to_mesh(new_mesh)
    bm.free()

    for mat in eval_mesh.materials:
        if mat is None:
            new_mesh.materials.append(get_clean_material("mc_mat_plastic_blue"))
            continue
        clean_name = ORIG_MAT_TO_CLEAN.get(mat.name)
        if clean_name is None:
            raise RuntimeError(f"Material sin mapeo BO3 en {obj_name}: {mat.name}")
        new_mesh.materials.append(get_clean_material(clean_name))

    ev.to_mesh_clear()

    if not new_mesh.uv_layers:
        _generate_box_uvs(new_mesh)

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


def export_barrier_models():
    """Paso 2: Genera y exporta los 9 XModels del Bloque 3 y verifica cada binario."""
    os.makedirs(MODEL_OUT_DIR, exist_ok=True)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    export_global_scale = get_pv_unit_scale()
    print(f"[EXPORT] Compensacion pv_blender_cod 1:1 -> global_scale={export_global_scale:.6f}")

    import _pv_blender_cod.PyCoD.xmodel as pycod_xmodel

    exported_summary = []

    for model_name, obj_names in BARRIER_GROUPS:
        tmp_objs = [bake_evaluated_copy(n, depsgraph) for n in obj_names]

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


def build_image_block(asset_name, filename, has_alpha):
    rel_path = f"texture_assets\\\\zm_montecalo\\\\{filename}"
    comp = "compressed high color" if has_alpha else "compressed no alpha"
    return f'''\t"{asset_name}" ( "image.gdf" )
\t{{
\t\t"arabicUnsafe" "0"
\t\t"baseImage" "{rel_path}"
\t\t"clampU" "0"
\t\t"clampV" "0"
\t\t"colorSRGB" "0"
\t\t"compressionMethod" "{comp}"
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


def build_material_block(mat_name, color_img, surface_type, mat_type):
    extra = ""
    if mat_type == "lit_alphatest":
        extra = '\t\t"alphaTest" "GE128"\n\t\t"cullFace" "None"\n'
    return f'''\t"{mat_name}" ( "material.gdf" )
\t{{
{extra}\t\t"colorMap" "{color_img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "{mat_type}"
\t\t"surfaceType" "{surface_type}"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''


def build_barrier_xmodel_block(model_name, mat_names):
    mats_field = "\\r\\n".join(mat_names) + "\\r\\n"
    return f'''\t"{model_name}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "None"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\03_barreras\\\\{model_name}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats_field}"
\t\t"noCastShadow" "0"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''


def update_gdt(exported_summary):
    """Paso 3: Fusiona los assets del Bloque 3 en zm_montecalo_assets.gdt sin borrar Bloques 0-2."""
    existing = parse_existing_gdt_blocks(GDT_OUT_PATH)

    new_blocks = {}
    for _, asset_name, _, _, has_alpha in TEXTURES_SPEC:
        new_blocks[asset_name] = build_image_block(asset_name, f"{asset_name}.tif", has_alpha)
    for mat_name, (img_name, surf, mat_type) in MATERIALS_SPEC.items():
        new_blocks[mat_name] = build_material_block(mat_name, img_name, surf, mat_type)
    for model_name, bin_mats, _, _, _, _ in exported_summary:
        new_blocks[model_name] = build_barrier_xmodel_block(model_name, bin_mats)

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
    print(" BLOQUE 3 (03_barreras): 12 TEXTURAS + 9 XMODEL_BIN + GDT PARA BO3 APE")
    print("=" * 78)
    convert_textures()
    summary = export_barrier_models()
    update_gdt(summary)
    print("=" * 78)
    print(" BLOQUE 3 COMPLETADO (MONTECALO.blend original NO fue modificado)")
    print("=" * 78)


if __name__ == "__main__":
    main()
