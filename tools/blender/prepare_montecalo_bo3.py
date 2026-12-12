"""
prepare_montecalo_bo3.py
========================
Script base de preparacion y auditoria en Blender para adaptar el circuito
de Montecalo (Assetto Corsa) a Call of Duty: Black Ops III Mod Tools.

Funcionalidades:
  1. Inspecciona objetos (MESH, CURVE, EMPTY), dimensiones (circuito `1ROAD0`
     y escena global), escalas, modificadores activos, triangulos, materiales y
     texturas faltantes o en formato no ideal para APE (.dds, >4K).
  2. Detecta objetos auxiliares protegidos (`AUX_SUELO_KERB2`, `AUX_SUELO_KERB5`)
     y nombres con caracteres no recomendados para BO3.
  3. Escala de metros (Assetto Corsa) a pulgadas de Radiant (x 39.3701) de forma
     segura (escalando mallas, curvas, posiciones y offsets de modificadores como
     SHRINKWRAP/ARRAY sin romper objetos ocultos ni instancias), con modo prueba
     (DRY_RUN) y backup automatico del .blend antes de modificar.
  4. Clasifica y agrupa los objetos en colecciones por categoria para exportar
     el circuito por piezas hacia `model_export/` de BO3.

Uso desde Blender (pestana Scripting):
  - Abre `Montecalo_Zombies/Project/MONTECALO.blend`.
  - Carga este script, ajusta los flags de CONFIGURACION abajo y pulsa Run.
  - Por defecto `DRY_RUN = True` (solo lectura, no modifica nada).

Uso desde PowerShell (modo consola / headless):
  # Solo auditoria (dry-run, seguro):
  blender -b Montecalo_Zombies/Project/MONTECALO.blend --python tools/blender/prepare_montecalo_bo3.py -- --dry-run

  # Aplicar escala + organizar colecciones + guardar (crea backup automatico):
  blender -b Montecalo_Zombies/Project/MONTECALO.blend --python tools/blender/prepare_montecalo_bo3.py -- --apply --organize --save
"""

import os
import re
import shutil
import sys
from datetime import datetime

import bpy
from mathutils import Matrix, Vector

# =============================================================================
# CONFIGURACION POR DEFECTO (cuando se ejecuta desde la UI de Blender)
# =============================================================================
DRY_RUN = True                  # True = solo inspecciona, no modifica el .blend
DO_SCALE_TO_INCHES = True       # Escalar x 39.3701 (metros -> pulgadas BO3)
DO_APPLY_ROT_SCALE = True       # Aplicar rotacion y escala en mallas sin modificadores
DO_ORGANIZE_COLLECTIONS = True  # Agrupar objetos en colecciones BO3_*
DO_BACKUP = True                # Crear copia de seguridad .blend antes de editar
DO_SAVE = False                 # Guardar automaticamente al terminar (CLI: --save)

METERS_TO_INCHES = 39.3701
HIGH_TRI_WARNING = 30000        # Umbral orientativo por xmodel para avisar
MAX_VERTS_PER_MESH = 65000      # Limite practico cercano al tope de BO3
TRACK_REF_OBJECT = "1ROAD0"     # Objeto de referencia para detectar si ya esta en pulgadas
TRACK_ALREADY_SCALED_THRESHOLD = 2000.0  # 1ROAD0 mide ~127m (~5017 pulgadas al escalar)

# Objetos criticos documentados en LEEME.txt que nunca deben eliminarse
PROTECTED_EXACT_NAMES = {
    "AUX_SUELO_KERB2",
    "AUX_SUELO_KERB5",
}

# Reglas de categorizacion por palabras clave en nombre de objeto o material
CATEGORY_RULES = [
    (
        "05_auxiliares_no_borrar",
        [
            "aux_", "ac_", "pit_", "start_", "hotlap_", "ab_start", "time_",
            "spawn", "cam", "camera", "empty", "dummy", "helper", "collider",
            "phys", "physics", "groove", "skid", "ai_", "nurbspath", "trackpath",
        ],
    ),
    (
        "01_asfalto_pianos",
        [
            "asphalt", "asfalto", "road", "pista", "track", "kerb", "curb",
            "piano", "suelo", "ground", "terrain", "terreno", "grass", "hierba",
            "cesped", "gravel", "grava", "sand", "arena", "line", "linea",
            "finish", "meta", "grid", "parrilla", "paint", "stripe", "dirt",
            "tierra", "mud", "barro", "concrete", "hormigon", "conc", "map",
            "retocado", "leaves", "hojas", "1pit", "bache", "terraplen",
        ],
    ),
    (
        "02_barreras_neumaticos",
        [
            "tyre", "tire", "neumatic", "rueda", "barrier", "barrera", "wall",
            "muro", "guardrail", "guardarrail", "fence", "valla", "rail",
            "proteccion", "plastic", "plastico", "cone", "cono", "bollard",
            "chicane", "net", "redwall", "grdr", "pila", "stack", "verja",
        ],
    ),
    (
        "03_edificios_carpa",
        [
            "building", "edificio", "bar", "carpa", "tent", "paddock", "box",
            "boxes", "garage", "garaje", "house", "casa", "caseta", "shed",
            "roof", "techo", "tejado", "window", "ventana", "glass", "cristal",
            "door", "puerta", "tower", "torre", "sign", "cartel", "advert",
            "banner", "monitor", "pantalla", "placa", "kart", "container",
            "contenedor", "corrugated", "chapa", "metal", "steel", "stand",
            "grada", "tribuna", "arq", "sitio", "bridge", "puente",
        ],
    ),
    (
        "04_entorno_arboles",
        [
            "tree", "arbol", "pino", "pine", "bush", "arbusto", "seto",
            "foliage", "veget", "forest", "bosque", "wood", "madera", "hill",
            "colina", "mountain", "montana", "sky", "cielo", "background",
            "fondo", "sat", "google", "lamp", "farola", "light", "luz",
            "pole", "poste", "carretera", "highway", "rock", "roca", "stone",
        ],
    ),
]

INVALID_BO3_NAME_RE = re.compile(r"[^a-zA-Z0-9_]")


# =============================================================================
# UTILIDADES
# =============================================================================

def parse_cli_args():
    """Permite sobreescribir la configuracion mediante argumentos tras `--`."""
    cfg = {
        "dry_run": DRY_RUN,
        "scale": DO_SCALE_TO_INCHES,
        "apply_rot_scale": DO_APPLY_ROT_SCALE,
        "organize": DO_ORGANIZE_COLLECTIONS,
        "backup": DO_BACKUP,
        "save": DO_SAVE,
        "force_scale": False,
    }

    if "--" not in sys.argv:
        return cfg

    args = sys.argv[sys.argv.index("--") + 1:]
    for arg in args:
        if arg == "--dry-run":
            cfg["dry_run"] = True
        elif arg == "--apply":
            cfg["dry_run"] = False
        elif arg == "--no-scale":
            cfg["scale"] = False
        elif arg == "--force-scale":
            cfg["force_scale"] = True
        elif arg == "--no-apply-transform":
            cfg["apply_rot_scale"] = False
        elif arg == "--organize":
            cfg["organize"] = True
        elif arg == "--no-organize":
            cfg["organize"] = False
        elif arg == "--no-backup":
            cfg["backup"] = False
        elif arg == "--save":
            cfg["save"] = True

    return cfg


def is_hidden(obj):
    """Comprueba si un objeto esta oculto en viewport o render."""
    return bool(obj.hide_viewport or obj.hide_get() or obj.hide_render)


def get_mesh_tri_count(mesh):
    """Calcula el numero aproximado de triangulos de un datablock Mesh."""
    tris = 0
    for poly in mesh.polygons:
        n = len(poly.vertices)
        if n >= 3:
            tris += n - 2
    return tris


def get_scene_bounds():
    """Calcula el bounding box global en espacio de mundo de todas las mallas."""
    min_co = Vector((float("inf"), float("inf"), float("inf")))
    max_co = Vector((float("-inf"), float("-inf"), float("-inf")))
    found = False

    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.data or len(obj.data.vertices) == 0:
            continue
        found = True
        for corner in obj.bound_box:
            world_pt = obj.matrix_world @ Vector(corner)
            min_co.x = min(min_co.x, world_pt.x)
            min_co.y = min(min_co.y, world_pt.y)
            min_co.z = min(min_co.z, world_pt.z)
            max_co.x = max(max_co.x, world_pt.x)
            max_co.y = max(max_co.y, world_pt.y)
            max_co.z = max(max_co.z, world_pt.z)

    if not found:
        return Vector((0, 0, 0)), Vector((0, 0, 0)), Vector((0, 0, 0))

    return min_co, max_co, (max_co - min_co)


def is_track_likely_scaled():
    """Usa 1ROAD0 (si existe) para evitar falsos positivos con el terreno de fondo."""
    ref = bpy.data.objects.get(TRACK_REF_OBJECT)
    if ref is not None:
        return max(ref.dimensions.x, ref.dimensions.y) > TRACK_ALREADY_SCALED_THRESHOLD
    _, _, dims = get_scene_bounds()
    return max(dims.x, dims.y) > 20000.0


def classify_object(obj):
    """Clasifica un objeto en una categoria BO3 segun tipo, nombre y materiales."""
    if obj.name in PROTECTED_EXACT_NAMES or obj.name.upper().startswith("AUX_"):
        return "05_auxiliares_no_borrar"

    if obj.type != "MESH":
        return "05_auxiliares_no_borrar"

    name_lower = obj.name.lower()
    mat_names = " ".join(
        slot.material.name.lower()
        for slot in obj.material_slots
        if slot.material is not None
    )

    for category, keywords in CATEGORY_RULES:
        for kw in keywords:
            if kw in name_lower:
                return category

    for category, keywords in CATEGORY_RULES:
        if category == "05_auxiliares_no_borrar":
            continue
        for kw in keywords:
            if kw in mat_names:
                return category

    return "99_otros_revisar"


def create_blend_backup():
    """Crea una copia de seguridad del .blend actual antes de modificarlo."""
    filepath = bpy.data.filepath
    if not filepath:
        print("[AVISO] El archivo .blend no esta guardado en disco; no se puede crear backup.")
        return None

    base, ext = os.path.splitext(filepath)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"{base}_backup_{stamp}{ext}"
    shutil.copy2(filepath, backup_path)
    print(f"[BACKUP] Copia de seguridad creada en: {backup_path}")
    return backup_path


# =============================================================================
# 1. AUDITORIA DE LA ESCENA
# =============================================================================

def inspect_scene():
    """Inspecciona objetos, escalas, modificadores, poligonos, materiales y riesgos BO3."""
    print("\n" + "=" * 78)
    print(" AUDITORIA DE ESCENA: MONTECALO -> CALL OF DUTY BLACK OPS III")
    print("=" * 78)
    print(f"Blender version : {bpy.app.version_string}")
    print(f"Archivo .blend  : {bpy.data.filepath or '(sin guardar)'}")
    unit = bpy.context.scene.unit_settings
    print(f"Unidades escena : system={unit.system}, scale_length={unit.scale_length}")

    type_counts = {}
    for obj in bpy.data.objects:
        type_counts[obj.type] = type_counts.get(obj.type, 0) + 1
    print(f"Objetos totales : {len(bpy.data.objects)} -> {type_counts}")

    _, _, dims = get_scene_bounds()
    print(f"Escena global   : {dims.x:.2f} x {dims.y:.2f} x {dims.z:.2f} u. (incluye terreno lejano)")

    ref_road = bpy.data.objects.get(TRACK_REF_OBJECT)
    if ref_road is not None:
        rd = ref_road.dimensions
        if is_track_likely_scaled():
            print(
                f"Pista ({TRACK_REF_OBJECT})  : {rd.x:.2f} x {rd.y:.2f} x {rd.z:.2f} u. "
                "(ya escalada a pulgadas BO3)"
            )
        else:
            print(
                f"Pista ({TRACK_REF_OBJECT})  : {rd.x:.2f} x {rd.y:.2f} x {rd.z:.2f} m "
                f"-> BO3 estimado: {rd.x * METERS_TO_INCHES:.1f} x "
                f"{rd.y * METERS_TO_INCHES:.1f} x {rd.z * METERS_TO_INCHES:.1f} pulgadas"
            )

    total_verts = 0
    total_tris = 0
    unapplied_scale = []
    negative_scale = []
    heavy_meshes = []
    bad_names = []
    hidden_objs = []
    protected_found = []
    objs_with_modifiers = []
    multi_user_meshes = set()
    categories = {}

    for obj in bpy.data.objects:
        cat = classify_object(obj)
        categories.setdefault(cat, []).append(obj)

        if obj.name in PROTECTED_EXACT_NAMES or obj.name.upper().startswith("AUX_"):
            protected_found.append(obj.name)

        if is_hidden(obj):
            hidden_objs.append(obj.name)

        if INVALID_BO3_NAME_RE.search(obj.name):
            bad_names.append(obj.name)

        if obj.modifiers:
            objs_with_modifiers.append((obj.name, [m.type for m in obj.modifiers]))

        if obj.type != "MESH" or not obj.data:
            continue

        mesh = obj.data
        verts = len(mesh.vertices)
        tris = get_mesh_tri_count(mesh)
        total_verts += verts
        total_tris += tris

        if mesh.users > 1:
            multi_user_meshes.add(mesh.name)

        sx, sy, sz = obj.scale
        if abs(sx - 1.0) > 1e-3 or abs(sy - 1.0) > 1e-3 or abs(sz - 1.0) > 1e-3:
            unapplied_scale.append((obj.name, (round(sx, 3), round(sy, 3), round(sz, 3))))
        if sx < 0 or sy < 0 or sz < 0:
            negative_scale.append((obj.name, (round(sx, 3), round(sy, 3), round(sz, 3))))

        if tris >= HIGH_TRI_WARNING or verts >= MAX_VERTS_PER_MESH:
            heavy_meshes.append((obj.name, verts, tris))

    print(f"Geometria total : {total_verts:,} vertices | {total_tris:,} triangulos")
    print(f"Mallas instanciadas (users > 1): {len(multi_user_meshes)}")
    print(f"Objetos con modificadores activos: {len(objs_with_modifiers)}")

    missing_images = []
    dds_images = []
    oversized_images = []
    bad_mat_names = []

    for mat in bpy.data.materials:
        if INVALID_BO3_NAME_RE.search(mat.name):
            bad_mat_names.append(mat.name)

    for img in bpy.data.images:
        if img.source != "FILE":
            continue
        abs_path = bpy.path.abspath(img.filepath)
        exists = bool(img.packed_file) or (abs_path and os.path.exists(abs_path))
        if not exists:
            missing_images.append((img.name, img.filepath))
        if img.filepath.lower().endswith(".dds"):
            dds_images.append(img.name)
        w, h = img.size[0], img.size[1]
        if max(w, h) > 4096:
            oversized_images.append((img.name, f"{w}x{h}"))

    print(f"Materiales      : {len(bpy.data.materials)} | Imagenes: {len(bpy.data.images)}")

    print("\n--- CLASIFICACION POR CATEGORIA (PARA EXPORTACION MODULAR BO3) ---")
    for cat in sorted(categories.keys()):
        objs = categories[cat]
        cat_tris = sum(
            get_mesh_tri_count(o.data) for o in objs if o.type == "MESH" and o.data
        )
        print(f"  {cat:<26} : {len(objs):>4} objetos | {cat_tris:>9,} tris")
        sample = ", ".join(o.name for o in objs[:8])
        if len(objs) > 8:
            sample += f", ... (+{len(objs) - 8})"
        print(f"      Ejemplos: {sample}")

    print("\n--- ALERTAS Y RIESGOS DETECTADOS ---")
    if is_track_likely_scaled():
        print(
            f"  [!] ESCALA: `{TRACK_REF_OBJECT}` ya supera {TRACK_ALREADY_SCALED_THRESHOLD:.0f} u. "
            "Verifica que NO este ya escalado a pulgadas."
        )
    if protected_found:
        print(f"  [!] PROTEGIDOS (no borrar): {', '.join(sorted(protected_found))}")
    if hidden_objs:
        print(
            f"  [i] Objetos ocultos ({len(hidden_objs)}): "
            + ", ".join(hidden_objs[:12])
            + (f" (+{len(hidden_objs) - 12})" if len(hidden_objs) > 12 else "")
        )
    if objs_with_modifiers:
        mod_type_counts = {}
        for _, mtypes in objs_with_modifiers:
            for mt in mtypes:
                mod_type_counts[mt] = mod_type_counts.get(mt, 0) + 1
        summary = ", ".join(f"{k}={v}" for k, v in sorted(mod_type_counts.items()))
        print(
            f"  [!] Modificadores activos ({len(objs_with_modifiers)} objetos: {summary}): "
            "aplicar/revisar (y comprobar normales Shift+N si aplica) antes de exportar cada pieza a xmodel."
        )
        for name, mtypes in objs_with_modifiers:
            print(f"      - {name}: {', '.join(mtypes)}")
    if negative_scale:
        print(
            f"  [!] ESCALA NEGATIVA (riesgo normales invertidas; revisar Face Orientation / Shift+N): "
            f"{len(negative_scale)} objetos"
        )
        for name, sc in negative_scale[:10]:
            print(f"      - {name}: scale={sc}")
    if unapplied_scale:
        print(f"  [!] Escala sin aplicar (!= 1.0): {len(unapplied_scale)} objetos")
        for name, sc in unapplied_scale[:10]:
            print(f"      - {name}: scale={sc}")
    if heavy_meshes:
        print(f"  [!] Mallas muy densas (>={HIGH_TRI_WARNING:,} tris o >={MAX_VERTS_PER_MESH:,} verts): {len(heavy_meshes)}")
        for name, v, t in sorted(heavy_meshes, key=lambda x: x[2], reverse=True)[:15]:
            print(f"      - {name}: {v:,} verts | {t:,} tris")
    if bad_names:
        print(f"  [!] Nombres de objeto con caracteres especiales/espacios/puntos ({len(bad_names)}):")
        print(f"      Ejemplos: {', '.join(bad_names[:10])}")
    if bad_mat_names:
        print(f"  [!] Nombres de material con caracteres especiales/espacios/puntos ({len(bad_mat_names)}):")
        print(f"      Ejemplos: {', '.join(bad_mat_names[:10])}")
    if missing_images:
        print(f"  [!] Texturas faltantes ({len(missing_images)}):")
        for name, path in missing_images:
            print(f"      - {name} -> {path}")
    if dds_images:
        print(f"  [!] Texturas en formato .DDS ({len(dds_images)}): APE de BO3 requiere .tif/.tga/.png como fuente.")
    if oversized_images:
        print(f"  [!] Texturas >4K ({len(oversized_images)}): reducir a 2K/4K antes de importar en APE:")
        for name, res in oversized_images:
            print(f"      - {name} ({res})")

    print("=" * 78)
    return {
        "dims": dims,
        "categories": categories,
        "negative_scale": negative_scale,
    }


# =============================================================================
# 2. ESCALADO SEGURO METROS -> PULGADAS (39.3701)
# =============================================================================

def _scale_curve_datablock(curve, factor):
    """Escala puntos de control, manejadores y grosor/extrusion de un datablock Curve."""
    if getattr(curve, "bevel_depth", 0.0):
        curve.bevel_depth *= factor
    if getattr(curve, "extrude", 0.0):
        curve.extrude *= factor

    for spline in curve.splines:
        if spline.type == "BEZIER":
            for pt in spline.bezier_points:
                pt.co *= factor
                pt.handle_left *= factor
                pt.handle_right *= factor
        else:
            for pt in spline.points:
                pt.co.x *= factor
                pt.co.y *= factor
                pt.co.z *= factor


def _scale_object_modifiers(obj, factor):
    """Ajusta parametros en unidades de distancia en modificadores activos."""
    for mod in obj.modifiers:
        if mod.type == "SHRINKWRAP" and hasattr(mod, "offset"):
            mod.offset *= factor
        elif mod.type == "SOLIDIFY" and hasattr(mod, "thickness"):
            mod.thickness *= factor
        elif mod.type == "BEVEL" and hasattr(mod, "width"):
            mod.width *= factor
        elif mod.type == "ARRAY":
            if getattr(mod, "use_constant_offset", False):
                mod.constant_offset_displace = Vector(mod.constant_offset_displace) * factor
            if getattr(mod, "fit_type", None) == "FIXED_LENGTH" and hasattr(mod, "fit_length"):
                mod.fit_length *= factor
            if getattr(mod, "use_merge_vertices", False) and hasattr(mod, "merge_threshold"):
                mod.merge_threshold *= factor


def scale_scene_to_inches(apply_rot_scale=True, force_scale=False):
    """
    Escala toda la escena de metros a pulgadas (x 39.3701) sin depender de
    operadores de seleccion (`bpy.ops`), para no fallar con objetos ocultos
    (AUX_SUELO_KERB2 / AUX_SUELO_KERB5), curvas ni mallas instanciadas.
    """
    if is_track_likely_scaled() and not force_scale:
        print(
            f"[ERROR] Escalado cancelado por seguridad: `{TRACK_REF_OBJECT}` ya supera "
            f"{TRACK_ALREADY_SCALED_THRESHOLD:.0f} unidades. Usa --force-scale si confirmas que sigue en metros."
        )
        return False

    scale_mat = Matrix.Scale(METERS_TO_INCHES, 4)

    # 1) Escalar posiciones, parent-inverse y offsets de modificadores
    for obj in bpy.data.objects:
        obj.location = obj.location * METERS_TO_INCHES
        if obj.parent is not None:
            obj.matrix_parent_inverse.translation = (
                obj.matrix_parent_inverse.translation * METERS_TO_INCHES
            )
        _scale_object_modifiers(obj, METERS_TO_INCHES)

    # 2) Escalar cada datablock Mesh y Curve una sola vez (conserva instancias)
    scaled_meshes = set()
    scaled_curves = set()
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.data and obj.data.name not in scaled_meshes:
            obj.data.transform(scale_mat)
            obj.data.update()
            scaled_meshes.add(obj.data.name)
        elif obj.type == "CURVE" and obj.data and obj.data.name not in scaled_curves:
            _scale_curve_datablock(obj.data, METERS_TO_INCHES)
            scaled_curves.add(obj.data.name)

    print(
        f"[ESCALA] {len(scaled_meshes)} mallas, {len(scaled_curves)} curvas y "
        f"{len(bpy.data.objects)} posiciones escaladas x{METERS_TO_INCHES}."
    )

    # 3) Aplicar rotacion y escala en mallas single-user sin modificadores ni hijos
    if apply_rot_scale:
        applied = 0
        skipped_multi = 0
        skipped_mods = 0
        skipped_parents = 0
        flipped_normals = []
        skipped_negative = []

        for obj in bpy.data.objects:
            if obj.type != "MESH" or not obj.data:
                continue
            has_neg_scale = obj.scale.x < 0 or obj.scale.y < 0 or obj.scale.z < 0

            if obj.data.users > 1:
                skipped_multi += 1
                if has_neg_scale:
                    skipped_negative.append((obj.name, "multi-user"))
                continue
            if obj.modifiers:
                skipped_mods += 1
                if has_neg_scale:
                    skipped_negative.append((obj.name, "modificadores activos"))
                continue
            if obj.children:
                skipped_parents += 1
                if has_neg_scale:
                    skipped_negative.append((obj.name, "tiene hijos"))
                continue

            rot_mat = obj.rotation_euler.to_matrix().to_4x4()
            scl_mat = Matrix.Diagonal((obj.scale.x, obj.scale.y, obj.scale.z, 1.0))
            local_rs = rot_mat @ scl_mat

            if local_rs != Matrix.Identity(4):
                det = local_rs.determinant()
                obj.data.transform(local_rs)
                if det < 0:
                    obj.data.flip_normals()
                    flipped_normals.append(obj.name)
                obj.data.update()
                obj.rotation_euler = (0.0, 0.0, 0.0)
                obj.scale = (1.0, 1.0, 1.0)
                applied += 1

        print(
            f"[TRANSFORM] Rotacion/escala aplicadas en {applied} mallas single-user "
            f"(omitidas {skipped_multi} instancias, {skipped_mods} con modificadores, "
            f"{skipped_parents} con hijos)."
        )
        if flipped_normals:
            print(
                f"[NORMALES] Se invirtieron normales tras escala negativa en "
                f"{len(flipped_normals)} objetos ({', '.join(flipped_normals)}); "
                "revisar Face Orientation en viewport."
            )
        if skipped_negative:
            print(
                "[!] ATENCION: Objetos con escala negativa omitidos (corregir manualmente "
                "con Ctrl+A y Shift+N tras aplicar/revisar sus dependencias):"
            )
            for name, reason in skipped_negative:
                print(f"      - {name} ({reason})")

    # Ajustar clip_end del viewport para trabajar comodamente en pulgadas BO3
    for area in getattr(bpy.context.screen, "areas", []) or []:
        if area.type == "VIEW_3D":
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.clip_start = 1.0
                    space.clip_end = 100000.0

    bpy.context.view_layer.update()
    ref_road = bpy.data.objects.get(TRACK_REF_OBJECT)
    if ref_road is not None:
        rd = ref_road.dimensions
        print(f"[ESCALA] Nuevas dimensiones `{TRACK_REF_OBJECT}`: {rd.x:.1f} x {rd.y:.1f} x {rd.z:.1f} pulgadas")
    return True


# =============================================================================
# 3. ORGANIZACION EN COLECCIONES POR CATEGORIA BO3
# =============================================================================

def organize_into_collections(categories):
    """Crea colecciones BO3_<categoria> bajo la escena y enlaza cada objeto."""
    root_col_name = "BO3_Montecalo_Export"
    root_col = bpy.data.collections.get(root_col_name)
    if root_col is None:
        root_col = bpy.data.collections.new(root_col_name)
        bpy.context.scene.collection.children.link(root_col)

    moved = 0
    for cat_name in sorted(categories.keys()):
        col_name = f"BO3_{cat_name}"
        col = bpy.data.collections.get(col_name)
        if col is None:
            col = bpy.data.collections.new(col_name)
            root_col.children.link(col)

        for obj in categories[cat_name]:
            if obj.name not in col.objects:
                col.objects.link(obj)
                moved += 1
            for old_col in list(obj.users_collection):
                if old_col != col:
                    old_col.objects.unlink(obj)

    print(f"[COLECCIONES] {moved} objetos organizados bajo '{root_col_name}'.")


# =============================================================================
# MAIN
# =============================================================================

def main():
    cfg = parse_cli_args()
    report = inspect_scene()

    if cfg["dry_run"]:
        print("\n[MODO PRUEBA / DRY-RUN] No se realizo ninguna modificacion en el archivo.")
        print("Para aplicar cambios usa `--apply` por CLI o cambia `DRY_RUN = False` en el script.")
        return

    print("\n[EJECUCION REAL] Aplicando preparacion para BO3...")
    if cfg["backup"]:
        create_blend_backup()

    if cfg["scale"]:
        scaled_ok = scale_scene_to_inches(
            apply_rot_scale=cfg["apply_rot_scale"],
            force_scale=cfg["force_scale"],
        )
        if not scaled_ok:
            print("[AVISO] Ejecucion detenida porque el escalado fue cancelado por seguridad.")
            return

    if cfg["organize"]:
        organize_into_collections(report["categories"])

    if cfg["save"]:
        if bpy.data.filepath:
            bpy.ops.wm.save_mainfile()
            print(f"[GUARDADO] Archivo guardado: {bpy.data.filepath}")
        else:
            print("[AVISO] No se guardo porque el .blend no tiene ruta asignada.")
    else:
        print("[AVISO] Cambios aplicados en memoria. Guarda manualmente (Ctrl+S) o usa --save.")


if __name__ == "__main__":
    main()
