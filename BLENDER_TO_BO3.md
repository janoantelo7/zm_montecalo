# Guía Blender → Black Ops III (`zm_montecalo`)

Flujo de trabajo completo para preparar `Montecalo_Zombies/Project/MONTECALO.blend` (Assetto Corsa) y exportarlo por bloques modulares mediante **`pv_blender_cod` v0.9.2 → `model_export` → APE → Radiant Black**.

> **Regla de almacenamiento (Git vs. Google Drive):**
> `Montecalo_Zombies/` (~399 MB entre `.blend` y texturas) está ignorado en `.gitignore`. **Nunca** subas `.blend`, `.fbx`, `.dds`, `.tif`, `.png` ni `.tga` pesados a GitHub; compártelos por **Google Drive** y trabaja siempre sobre una copia con tu nombre (ej. `MONTECALO_jano.blend`).

---

## 1. Ejecutar `prepare_montecalo_bo3.py` (Dry-Run y Escalado Seguro)

El script [prepare_montecalo_bo3.py](./tools/blender/prepare_montecalo_bo3.py) arranca por defecto con `DRY_RUN = True` (solo auditoría).

### Opción A — Desde PowerShell (headless)
```powershell
# 1) Solo auditoría (no toca el archivo)
& "E:\SteamLibrary\steamapps\common\Blender\blender.exe" -b "Montecalo_Zombies\Project\MONTECALO.blend" --python "tools\blender\prepare_montecalo_bo3.py" -- --dry-run

# 2) Escalar a pulgadas (x39.3701), organizar colecciones BO3_* y guardar (crea backup automático)
& "E:\SteamLibrary\steamapps\common\Blender\blender.exe" -b "Montecalo_Zombies\Project\MONTECALO.blend" --python "tools\blender\prepare_montecalo_bo3.py" -- --apply --organize --save
```

### Opción B — Desde Blender (pestaña *Scripting*)
1. Abre tu copia de `MONTECALO.blend` (Blender 5.x con `pv_blender_cod` v0.9.2).
2. Carga `tools/blender/prepare_montecalo_bo3.py` y ejecútalo primero con `DRY_RUN = True` mirando **Window → Toggle System Console**.
3. Cambia a `DRY_RUN = False` para ejecutar sobre la escena. El script creará automáticamente `MONTECALO_backup_YYYYMMDD_HHMMSS.blend` antes de modificar nada.

### Qué hace exactamente con `DRY_RUN = False`
- **Backup automático:** Copia el `.blend` actual con timestamp antes de cualquier cambio.
- **Escalado de datos (sin `bpy.ops`):** Multiplica posiciones, `matrix_parent_inverse.translation`, mallas `MESH`, curvas `CURVE` (`NurbsPath*`, `kerb*`, `TrackPath`, incluyendo `bevel_depth`/`extrude`) y parámetros de distancia de modificadores (`SHRINKWRAP.offset`, `SOLIDIFY.thickness`, `BEVEL.width`, `ARRAY.constant_offset_displace` / `fit_length` / `merge_threshold`) por **`39.3701`**.
  - Los objetos ocultos protegidos (`AUX_SUELO_KERB2`, `AUX_SUELO_KERB5`) se escalan de forma coherente y **nunca se borran**.
  - `SUBSURF` es adimensional y no necesita reescalado.
- **Rotación/escala y escalas negativas (`1WALL28`, `KSTREE_GROUP_C_0.009`):** Aplica rotación y escala solo en mallas `single-user` sin modificadores activos ni hijos. Si el determinante es negativo (`det < 0`), invierte normales con `flip_normals()` y avisa para comprobar **Face Orientation**. Si algún objeto con escala negativa tiene modificadores activos o hijos, el script lo omite y lo lista explícitamente para corrección manual (`Ctrl+A` → `Shift+N`).
- **Nombres con puntos/espacios:** El script **solo los audita** (no los renombra automáticamente) para no romper targets de modificadores. El renombrado limpio (`mc_*`) se hace por bloque antes de exportar.

---

## 2. Plan de Texturas para APE

Las texturas originales de `Montecalo_Zombies/Texture/` se quedan en **Google Drive**. Solo las versiones convertidas y optimizadas se copian en `<BO3_ROOT>\texture_assets\zm_montecalo\`:

| Elemento | Acción obligatoria para BO3 APE |
| :--- | :--- |
| **`Map__10_Raytrace.tga`** (ruta rota `C:\Users\alvar\Downloads\...`) | Sustituir en Blender por una textura propia de cristal/ventana (`mc_img_window_glass_c.png` / `.tif`, 512 o 1024 px) o por un material nativo de cristal de BO3 en APE. |
| **24 texturas `.dds`** referenciadas | APE requiere **`.tif`, `.tga` o `.png`** (8-bit, potencias de 2: 512 / 1024 / 2048 / máx. 4096), nunca `.dds` directo. Convierte solo las que uses (aprovechando las variantes `_opt.dds` existentes cuando tengan buena calidad). |
| **`Asphalt024A.dds` (64 MB, 8K)** y **`Ground003_9K_Color.jpg` (32,7 MB, 8K)** | Redimensionar a **2048×2048** (o **4096×4096** máximo para el asfalto principal) en `.tif`/`.png` antes de importar en APE. |
| **Mapas PBR de Assetto Corsa (`*_maps.dds`, `*_NM.dds`)** | Separar a los mapas estándar de BO3: **Color** (`_c`, sRGB), **Normal** (`_n`, linear; revisar orientación del canal verde Y) y **Gloss / Specular** (`_g` / `_s`). |

---

## 3. Flujo de Exportación por Bloques (`pv_blender_cod` → `model_export`)

### Rutas destino en BO3 Mod Tools
- Modelos exportados (`.XMODEL_BIN` recomendado con `pv_blender_cod` v0.9.2, o `.XMODEL_EXPORT`):
  `<BO3_ROOT>\model_export\zm_montecalo\<bloque>\`
- Texturas fuente convertidas:
  `<BO3_ROOT>\texture_assets\zm_montecalo\`
- Archivo GDT en APE:
  `<BO3_ROOT>\source_data\zm_montecalo_assets.gdt`

### Orden recomendado de exportación por bloques

1. **Bloque 0 — Prueba piloto de escala y materiales (`00_test/`):**
   - Exportar **una pieza piloto pequeña/mediana** (ej. `BAR` → `mc_test_bar.XMODEL_BIN`, fachada de 4 tris y `157.4` u. de altura; o el conjunto `BAR` + `BAR2` si se quiere volumen cerrado) con nombres limpios (`mc_mat_*`) y normales revisadas.
   - Texturas a preparar para el piloto `BAR`: `BAR.tif` (1024×1024, re-guardar como `.tif`/`.png` plano 8-bit para bajar de 9,4 MB) y `CorrugatedSteel009_2k.dds` (convertir de `.dds` a `.png`/`.tif` 2048×1024; opcionalmente convertir también `CorrugatedSteel009_NM.dds` y `CorrugatedSteel009_maps.dds`). Si se incluye `Window`, sustituir antes la referencia rota `Map__10_Raytrace.tga` (`C:\Users\alvar\Downloads\...`).
   - Importarlo en APE y colocarlo en Radiant junto a un `info_player_start` (altura de jugador = `72` u.) para validar escala, orientación, texturas y colisiones antes de exportar el resto del circuito.
2. **Bloque 1 — *Graybox* de pista y elevaciones (`01_graybox/`):**
   - Duplicar `1ROAD0` (37k tris), `Terrain` (46k tris) y `1KERB*` (convirtiendo `SUBSURF`/`SHRINKWRAP` a malla solo en las copias, manteniendo `AUX_SUELO_KERB2`/`AUX_SUELO_KERB5` intactos).
   - Exportar como referencia visual en Radiant (`capa 00_Graybox_Ref`) para construir el suelo jugable encima con *Brushes* y *Terrain Patches* nativos de BO3 (imprescindible para que el **NavMesh** de zombis funcione bien). Ocultar/quitar el graybox en el compilado final.
3. **Bloque 2 — Edificios y Paddock (`02_edificios/`):**
   - Exportar por separado `BAR`, `BAR2*`, `CARTEL_*`, `bridge` y dividir `BOX` (41,8k tris) en 2–3 subpiezas si supera los 30k tris o necesita culling independiente.
4. **Bloque 3 — Barreras y neumáticos (`03_barreras/`):**
   - Convertir modificadores `ARRAY + CURVE` a malla sobre copias y separar por tramos/curvas (`curva_sur`, `recta_meta`, `chicane`).
   - **Obligatorio dividir/decimar `1WALL30` (126k verts / 247k tris)** en piezas de < 20k–30k tris cada una (BO3 falla por encima de ~65k vértices por xmodel).
   - Revisar `1WALL28` (67k tris y escala negativa): dividir en 2+ bloques y verificar normales azules en **Face Orientation**.
5. **Bloque 4 — Entorno y vegetación (`04_entorno/`):**
   - Corregir escala negativa en `KSTREE_GROUP_C_0.009` y exportar solo **2–3 árboles/setos individuales** con el pivote en la base para instanciarlos como `misc_model` en Radiant en vez de exportar todo el bosque unido.

### Checklist rápida por pieza antes de pulsar Export en `pv_blender_cod`
- Trabajar sobre una copia con modificadores convertidos (**Object → Convert → Mesh**).
- **Ctrl+A → Rotation & Scale** aplicado (`scale = 1,1,1`).
- **Face Orientation** todo azul (sin caras rojas; si las hay, *Edit Mode* → `Shift+N`).
- Nombres de objeto y material en ASCII minúsculas (`mc_prop_*`, `mc_mat_*`), sin espacios ni puntos.
- Pivote en la base del prop (para objetos repetibles) o en `(0, 0, 0)` (para secciones encajadas del circuito).
- **Escala en `pv_blender_cod` (CRÍTICO — evitar doble `×39.37`):** Como `MONTECALO.blend` ya está escalado a pulgadas (`1 BU = 1 u. Radiant`) pero mantiene `METRIC (scale_length=1.0)`, `pv_blender_cod` por defecto (unidad `Inches = 0.0254`) vuelve a multiplicar por `39.3701` al exportar. Para exportar **1:1**, usa **`Scale = 0.0254`** en el diálogo de exportación (o cambia en *Edit → Preferences → Add-ons → pv_blender_cod → Units* a **`Meters`**). En el GDT de BO3, `BulletCollisionLOD` usa `"High"` (para LOD 0) o `"None"`, nunca `"LOD0"`.

---

## 4. Validación del Bloque 0 en APE y Radiant Black

1. **APE (`zm_montecalo_assets.gdt`):**
   - Crear las **imágenes (`image`)** desde `<BO3_ROOT>\texture_assets\zm_montecalo\` (`color` sRGB para difuso, `normalMap` linear para normales).
   - Crear los **materiales (`material`)** con el **nombre exacto** asignado en Blender (`mc_mat_*`, tipo `lit` o `lit_alphatest`).
   - Crear el **`xmodel`** apuntando a `model_export\zm_montecalo\00_test\mc_test_bar.XMODEL_BIN` (LOD0).
   - En props complejos (neumáticos, vallas, árboles), **desactivar la colisión por polígonos** en el xmodel para sustituirla por `clip` simple en Radiant.
2. **Radiant Black:**
   - Insertar el `misc_model` del Bloque 0 junto al `info_player_start` y comprobar proporciones (puertas ~80–96 u., altura de jugador 72 u.).
   - Envolver barreras y paredes del prop con brushes `clip` simples y comprobar que no haya huecos donde se atasquen los zombis.
   - Compilar en el Launcher (**Compile + Light + Link**) con el separador decimal de Windows en `.` (ver skill `bo3-linker-troubleshooting`) y validar en **Run**.
