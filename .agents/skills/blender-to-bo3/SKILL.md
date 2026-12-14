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
Script de auditoría/escalado: [prepare_montecalo_bo3.py](../../../tools/blender/prepare_montecalo_bo3.py)  
Plantilla verificada de exportación (`00_test`): [export_block0_test.py](../../../tools/blender/export_block0_test.py)  
Plantilla modular con fusión GDT (`01_graybox`): [export_block1_graybox.py](../../../tools/blender/export_block1_graybox.py)  
Plantilla edificios y carpas (`02_edificios`): [export_block2_buildings.py](../../../tools/blender/export_block2_buildings.py)  
Plantilla barreras (`03_barreras`): [export_block3_barriers.py](../../../tools/blender/export_block3_barriers.py)  
Generador automático de *Terrain Patches* y `clip`: [generate_playable_ground_and_clips.py](../../../tools/blender/generate_playable_ground_and_clips.py)  
Catálogo de assets nativos BO3: [ASSETS_NATIVOS_BO3.md](../../../docs/ASSETS_NATIVOS_BO3.md)  
Plantilla edificios y carpas (`02_edificios`): [export_block2_buildings.py](../../../tools/blender/export_block2_buildings.py)  
Plantilla barreras (`03_barreras`): [export_block3_barriers.py](../../../tools/blender/export_block3_barriers.py)  
Generador automático de suelo jugable y clips (`iwmap 4`): [generate_playable_ground_and_clips.py](../../../tools/blender/generate_playable_ground_and_clips.py)  
Catálogo de assets nativos BO3 verificados: [ASSETS_NATIVOS_BO3.md](../../../docs/ASSETS_NATIVOS_BO3.md)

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
- Al convertir texturas en Blender headless por script, guardar siempre mediante `img.filepath_raw = out_path; img.file_format = "TIFF"; img.save()` (nunca `img.save_render()`, para evitar que el *View Transform* AgX/Filmic altere el albedo difuso).

## 3. Exportación por bloques (`pv_blender_cod` → `model_export\zm_montecalo\`)

> **Criterio Custom (Blender) vs. Nativo (BO3 Radiant):**
> Referencia del lugar real: `https://maps.app.goo.gl/W8uqh5Huys8PSYg16`.
> - **Exportar desde Blender (custom):** únicamente el **graybox de trazado/elevaciones** (para calcar el terreno jugable) y los **hitos identificativos del circuito de Montecalo** (`BAR`, carteles `KARTING MONTECALO` / `CARTEL_CORDON` / `PLACA_MONTECALO`, puente peatonal `bridge`, carpas `BOX` del paddock y señalética propia).
> - **Reaprovechar assets nativos de BO3 en Radiant:** cualquier prop genérico que solo aporte estética (árboles, setos/vegetación, neumáticos, farolas, barriles, vallas genéricas). Los modelos nativos de BO3 ofrecen mejor calidad PBR, *LODs*, *wind shaders* y menor consumo de memoria/GDT.
> - Si se exporta un bloque de AC con elementos genéricos (como `03_barreras`), tratarlo como **referencia temporal de colocación** y sustituir progresivamente los neumáticos/vallas genéricas por `misc_model` y `clip` nativos en Radiant.

> **Regla crítica de escala en `pv_blender_cod` v0.9.2:** `export_xmodel.py` divide `global_scale` entre `calculate_unit_scale_factor(scene)` (por defecto `0.0254`, lo que multiplica por `39.37`). Como `MONTECALO.blend` ya está escalado a pulgadas, al exportar desde scripts pasar `global_scale = _pv_blender_cod.shared.calculate_unit_scale_factor(bpy.context.scene)` (`0.0254` con escena en `METRIC 1.0`) o configurar en preferencias del add-on `Units = Meters` para exportar **1:1**. En los `.gdt`, usar `"BulletCollisionLOD" "High"` (o `"None"`), nunca `"LOD0"`.

1. **Bloque 0 (`00_test/`):** Exportar 1 edificio/prop mediano (ej. `BAR` → `mc_test_bar.XMODEL_BIN`), importarlo en APE y validar escala (jugador = 72 u.), materiales y colisiones en Radiant antes de exportar el resto.
2. **Bloque 1 (`01_graybox/`):** Exportar `1ROAD0`, `1ROAD1..5`/`1PIT0`, copias evaluadas de `1KERB*`, `1GRASS*`/`TERRAPLEN_RECTA` y `Terrain` **recortado dentro de `±16,000` u.** (el `Terrain` completo de `160k` u. rebasa el límite `±65,536` u. de Radiant), todos en espacio de mundo con **origen compartido `(0, 0, 0)`**, `BulletCollisionLOD = "None"` y `noCastShadow = "1"` como referencia visual en la capa `00_Graybox_Ref`.
3. **Bloque 2 (`02_edificios/`):** `BAR`, `BAR2*`, `CARTEL_*`, `bridge` y `BOX` dividido si pasa de ~30k tris.
4. **Bloque 3 (`03_barreras/` — referencia/híbrido):** Mantener solo barreras específicas del trazado o usar los XModels de AC como guía posicional; sustituir pilas de neumáticos y props genéricos por modelos nativos de BO3 + `clip` simple en Radiant.
5. **Bloque 4 (`04_entorno/` — nativo BO3 en Radiant):** **No exportar** `KSTREE_*`, `SETO_RECTA` ni `light*` desde Blender. Vestir la vegetación, setos y farolas directamente en Radiant con modelos nativos de BO3 (`foliage` / `street_light` / props de entorno) tomando como referencia visual el lugar real (`https://maps.app.goo.gl/W8uqh5Huys8PSYg16`).

## 4. Generación de GDT, validación automática y Radiant

- **Esquema verificado en `<BO3_ROOT>\source_data\zm_montecalo_assets.gdt`:**
  - `image.gdf`: `"baseImage"` relativo a `<BO3_ROOT>` (`texture_assets\\zm_montecalo\\<archivo>.tif`), `"colorSRGB" "0"`, `"coreSemantic" "sRGB3chAlpha"`, `"semantic" "diffuseMap"`, `"compressionMethod"` en `"compressed no alpha"` (opacas) o `"compressed high color"` (con alfa para `lit_alphatest`; **nunca `"compressed"`**, que falla en el Linker con `mismatch Image Format 'compressed'` y deja el modelo sin *techset*), `"streamable" "1"`.
  - `material.gdf`: `"materialCategory" "Geometry"`, `"materialType" "lit"`, `"template" "material.template"`, `"usage" "<not in editor>"`, `"glossSurfaceType" "<custom>"`, `"surfaceType"` válido (`metal`, `asphalt`, `concrete`, `plastic`, `foliage`, etc.).
  - `xmodel.gdf`: `"filename"` relativo a `<BO3_ROOT>\model_export\` (`zm_montecalo\\<bloque>\\<nombre>.XMODEL_BIN`), `"type" "rigid"`, `"BulletCollisionLOD"` en `"High"` (LOD 0) o `"None"` (**nunca `"LOD0"`**).
- **Limpieza obligatoria de geometría antes de exportar `.XMODEL_BIN`:** ejecutar `bmesh.ops.dissolve_degenerate(bm, dist=0.001, edges=bm.edges)`, borrar caras con área `< 1e-4` y vértices huérfanos (`not v.link_faces`, como tras `DECIMATE` en `1WALL28`), corregir normales si `det < 0` y llamar `bm.normal_update()` para evitar `Vertex normal is 0` (`bad static model`) en el Linker.
- **Verificación obligatoria antes de abrir APE/Radiant:**
  1. Comprobar dimensiones reales y materiales embebidos leyendo el binario con `_pv_blender_cod.PyCoD.xmodel.Model().LoadFile_Bin(...)` (confirmar escala 1:1 sin doble `×39.37`).
  2. Indexar y validar el GDT ejecutando:
     ```powershell
     & "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III 455130\gdtdb\gdtdb.exe" /update
     ```
- **Colocación en Radiant Black:** buscar los `.xmodel` en la pestaña **`Models`** (arriba izquierda, junto a `Camera`), no en el *Entity Browser* (que solo lista clases de entidad como `misc_model` o `info_player_start`).
- **Fusión segura de GDT por bloques:** los scripts de exportación deben fusionar/actualizar entradas por nombre en `zm_montecalo_assets.gdt` sin sobrescribir bloques anteriores. **No duplicar** `zm_montecalo_assets.gdt` simultáneamente en `<BO3_ROOT>\source_data\` y en `usermaps\zm_montecalo\source_data\`: `gdtdb.exe` escanea ambas rutas y falla con `ERROR: Duplicate ... asset`.
- **Sintaxis `iwmap 4` al generar *Terrain Patches* (`mesh`) por script:** la directiva `layer "..."` debe ir **dentro** del bloque `mesh { ... }` (nunca antes de `mesh`); colocarla fuera provoca `SANITY CHECK FAILURE (eclass.cpp:1615)` al abrir el `.map` en Radiant.
- **Verificación y control de Radiant Black (`Radiant_modtools.exe`, Qt5):**
  - Para comprobar alineación exacta de piezas encajadas (`origin = 0 0 0`) o capa activa (`"000_Global" flags expanded active` frente a `"000_Global/00_Graybox_Ref"`), leer directamente `<BO3_ROOT>\map_source\zm\zm_montecalo.map` (`iwmap 4`). Si Radiant marca `Saved.`, corregir el `.map` en disco y recargarlo desde Radiant.
  - Al usar `cua-driver` sobre Radiant (Qt5): pasar siempre `screenshot_out_file` en `get_window_state`, usar `list_windows({pid})` para detectar diálogos modales (`Open Map`, `Qt5QWindowIcon` sin UIA) y preferir `bring_to_front` + `delivery_mode: "foreground"` con coordenadas de captura (ya que UIA en segundo plano es *no-op* en pestañas Qt5 y bloquea en diálogos modales).
  - **Cámara y filtros del visor 3D al inspeccionar bloques:** la cámara libre en Radiant se alterna con **un solo clic derecho** en `Camera` (sin mantenerlo pulsado; mover con flechas/`D`/`C` o `WASD`, o saltar a vista aérea con `Go to Position/Orientation` → `400 -2600 1200 -35 90`). En el **Filter Window (`F`)**, `[X]` = visible: desmarcar `Volumes`, `Triggers` y `Geometry → Sky` quita las cajas de la sala inicial, y seleccionar **`Render Method → Fullbright`** (1.er icono de `Camera`) evita la pantalla negra de `F8` (`LEVEL CONTAINS NO SUN VOLUME...`) cuando `SunVolumes` está oculto.

## 5. Suelo jugable (`generate_playable_ground_and_clips.py`) y cascada Fase 2/3

- **Muestrear solo pista/pit/pianos (`ROAD_OBJECTS`):** nunca incluir `1GRASS*`, `TERRAPLEN_RECTA` ni `Terrain` en el raycast del suelo jugable (`1GRASS1` cae 30–95 u. bajo la pista creando zanjas y muros flotantes, y `1GRASS2/3` son n-gons no planares de 1 polígono). Rellenar huecos y zonas verdes con *inpainting* armónico (Laplace SOR) + suavizado laplaciano acotado (`±1.5 u.` sobre pista).
- **Resolución y densidad UV estándar BO3:** usar `16×8` parches `17×17` (`257×129`, ~19.5×18.0 u.) y `UV_SCALE = 8.0` (`u = x * 8.0, v = -y * 8.0`), acorde a los mapas stock de BO3 (`8–16` texels/u.); `UV_SCALE = 2.0` estira 4× el normal map de `t7_asphalt_damaged_dark_wet_nw` y convierte las grietas en cráteres.
- **Cascada obligatoria tras regenerar `01_Suelo_Jugable`:** `gen_fase2.py`, `gen_lighting.py`, `gen_fase3_1.py`, `gen_fase3_2.py` y `gen_fase3_3.py` leen la altura `Ground(map_text).z(x, y)`. Tras ejecutar `generate_playable_ground_and_clips.py`, re-ejecutarlos todos en ese orden + `hide_helper_layers.py`, sincronizar con `.\tools\build_and_deploy.ps1 -SyncMap FromBO3 -ValidateOnly` y recompilar con `-CompileMap`.
