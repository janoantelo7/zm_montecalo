---
name: blender-to-bo3
description: >-
  Use this skill when auditing, scaling, organizing, or preparing the Montecalo
  Assetto Corsa Blender scene (`Montecalo_Zombies/Project/MONTECALO.blend`) for
  export to Call of Duty: Black Ops III Mod Tools (`pv_blender_cod` v0.9.2,
  `model_export`, APE GDT assets, and Radiant Black).
---

# Blender to BO3 Pipeline (`zm_montecalo`)

Guía operativa del pipeline 3D para adaptar `Montecalo_Zombies/Project/MONTECALO.blend` a Call of Duty: Black Ops III Mod Tools.

Referencia completa para el equipo: [BLENDER_TO_BO3.md](../../../BLENDER_TO_BO3.md)  
Script principal: [prepare_montecalo_bo3.py](../../../tools/blender/prepare_montecalo_bo3.py)

## 1. Auditoría y escalado seguro (`prepare_montecalo_bo3.py`)

1. **Auditar sin modificar (`--dry-run`):**
   ```powershell
   & "E:\SteamLibrary\steamapps\common\Blender\blender.exe" -b "Montecalo_Zombies\Project\MONTECALO.blend" --python "tools\blender\prepare_montecalo_bo3.py" -- --dry-run
   ```
2. **Escalado a pulgadas (`× 39.3701`) con backup automático:**
   ```powershell
   & "E:\SteamLibrary\steamapps\common\Blender\blender.exe" -b "Montecalo_Zombies\Project\MONTECALO.blend" --python "tools\blender\prepare_montecalo_bo3.py" -- --apply --organize --save
   ```
   - Crea copia `*_backup_YYYYMMDD_HHMMSS.blend` antes de editar.
   - Escala `MESH`, `CURVE` (`NurbsPath*`, `kerb*`, `TrackPath`, `bevel_depth`, `extrude`), posiciones, `matrix_parent_inverse.translation` y parámetros de modificadores (`SHRINKWRAP.offset`, `SOLIDIFY.thickness`, `BEVEL.width`, `ARRAY.constant_offset_displace`/`fit_length`/`merge_threshold`) sin romper objetos ocultos protegidos (`AUX_SUELO_KERB2`, `AUX_SUELO_KERB5`).
   - Aplica rotación/escala solo en mallas `single-user` sin modificadores ni hijos; corrige normales si `det < 0` y lista explícitamente cualquier objeto con escala negativa omitido (`1WALL28`, `KSTREE_GROUP_C_0.009`) para revisión manual (`Face Orientation` + `Shift+N`).
   - No renombra objetos/materiales automáticamente para no romper targets de modificadores.

## 2. Texturas para APE (`<BO3_ROOT>\texture_assets\zm_montecalo\`)

- Reemplazar `Map__10_Raytrace.tga` (ruta rota de otro PC) por un cristal propio o material nativo de BO3.
- Convertir solo las texturas `.dds` usadas a `.tif`/`.tga`/`.png` (8-bit, potencias de 2, ≤ 4096 px); reducir `Asphalt024A.dds` (8K) y `Ground003_9K_Color.jpg` (8K) a 2K/4K.
- Separar mapas Assetto Corsa (`*_maps.dds`, `*_NM.dds`) a Color (`_c`), Normal (`_n`) y Gloss/Specular (`_g`/`_s`).
- Mantener `Montecalo_Zombies/` (`.blend` y texturas pesadas) en **Google Drive**, nunca en Git.

## 3. Exportación por bloques (`pv_blender_cod` → `model_export\zm_montecalo\`)

> **Regla crítica de escala en `pv_blender_cod` v0.9.2:** `export_xmodel.py` divide `global_scale` entre `calculate_unit_scale_factor(scene)` (por defecto `0.0254`, lo que multiplica por `39.37`). Como `MONTECALO.blend` ya está escalado a pulgadas, al exportar desde scripts pasar `global_scale = _pv_blender_cod.shared.calculate_unit_scale_factor(bpy.context.scene)` (`0.0254` con escena en `METRIC 1.0`) o configurar en preferencias del add-on `Units = Meters` para exportar **1:1**. En los `.gdt`, usar `"BulletCollisionLOD" "High"` (o `"None"`), nunca `"LOD0"`.

1. **Bloque 0 (`00_test/`):** Exportar 1 edificio/prop mediano (ej. `BAR` → `mc_test_bar.XMODEL_BIN`), importarlo en APE y validar escala (jugador = 72 u.), materiales y colisiones en Radiant antes de exportar el resto.
2. **Bloque 1 (`01_graybox/`):** Exportar `1ROAD0`, `Terrain` y copias convertidas de `1KERB*` solo como referencia visual en Radiant; construir el suelo jugable con Brushes/Terrain Patches nativos para el NavMesh.
3. **Bloque 2 (`02_edificios/`):** `BAR`, `BAR2*`, `CARTEL_*`, `bridge` y `BOX` dividido si pasa de ~30k tris.
4. **Bloque 3 (`03_barreras/`):** Convertir copias con `ARRAY + CURVE`, dividir obligatoriamente `1WALL30` (126k verts / 247k tris) y `1WALL28` (67k tris, escala negativa) en piezas < 20k–30k tris, desactivar colisión por polígonos en APE y usar `clip` simple en Radiant.
5. **Bloque 4 (`04_entorno/`):** Exportar 2–3 árboles/setos individuales (`KSTREE_*`) con pivote en la base para instanciarlos en Radiant.
