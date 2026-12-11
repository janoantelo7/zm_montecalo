# Guía Blender → Black Ops III (`zm_moontecalo`)

Flujo de trabajo para preparar el circuito `Montecalo_Zombies/Project/MONTECALO.blend` (procedente de Assetto Corsa) y pasarlo a **APE** y **Radiant Black** de forma modular y segura.

> **Regla de almacenamiento (Git vs. Google Drive):**
> `Montecalo_Zombies/` (~399 MB entre `.blend` y texturas) está ignorado en `.gitignore`. **Nunca** subas `.blend`, `.fbx`, `.dds`, `.tif`, `.png` ni `.tga` pesados a GitHub; compártelos por **Google Drive** y trabaja siempre sobre una copia con tu nombre (por ejemplo `MONTECALO_jano.blend`).

---

## 1. Ejecutar el script de auditoría y preparación

El script [prepare_montecalo_bo3.py](./tools/blender/prepare_montecalo_bo3.py) soporta modo prueba (`--dry-run`, por defecto) y modo aplicación con backup automático.

### Opción A — Desde PowerShell (recomendado para auditar rápido)
```powershell
# 1) Auditoría sin modificar nada (dry-run)
& "E:\SteamLibrary\steamapps\common\Blender\blender.exe" -b "Montecalo_Zombies\Project\MONTECALO.blend" --python "tools\blender\prepare_montecalo_bo3.py" -- --dry-run

# 2) Escalar a pulgadas (x39.3701), organizar colecciones BO3_* y guardar (crea backup automático)
& "E:\SteamLibrary\steamapps\common\Blender\blender.exe" -b "Montecalo_Zombies\Project\MONTECALO.blend" --python "tools\blender\prepare_montecalo_bo3.py" -- --apply --organize --save
```

### Opción B — Desde la interfaz de Blender (pestaña *Scripting*)
1. Abre tu copia de `MONTECALO.blend` (Blender 5.x con `pv_blender_cod` instalado).
2. Abre `tools/blender/prepare_montecalo_bo3.py` en *Scripting*.
3. Déjalo con `DRY_RUN = True` la primera vez y revisa el informe en **Window → Toggle System Console**.
4. Cuando quieras aplicar cambios, pon `DRY_RUN = False` y ejecuta de nuevo (se genera automáticamente `*_backup_YYYYMMDD_HHMMSS.blend`).

---

## 2. Checklist en Blender antes de exportar a `model_export/`

1. **No borrar objetos auxiliares:** Mantén intactos `AUX_SUELO_KERB2` y `AUX_SUELO_KERB5` (sostienen modificadores `SHRINKWRAP` de los pianos) y los helpers `AC_*` mientras sigas editando la pista.
2. **Modificadores activos (34 objetos):** Los pianos (`1KERB*`) usan `SUBSURF`/`SHRINKWRAP` y varios muros (`1WALL*`) usan `ARRAY`/`CURVE`. Antes de exportar cada pieza individual, duplica o convierte a malla (**Object → Convert → Mesh**) y aplica **Ctrl+A → Rotation & Scale**.
3. **Normales y escala negativa:** Activa el overlay **Face Orientation** (todo lo visible debe verse azul, nunca rojo). Presta especial atención a `1WALL28` y `KSTREE_GROUP_C_0.009` (tienen escala negativa en el `.blend` original): aplica escala y ejecuta **Shift+N (Recalculate Outside)** en *Edit Mode*.
4. **Dividir mallas demasiado densas:** BO3 sufre o falla si un único `xmodel` supera ~65k vértices o es demasiado grande para el culling. Divide en piezas modulares:
   - `1WALL30` (~126k verts / 247k tris) → **obligatorio** dividir/optimizar (ej. tramos de neumáticos).
   - `Plane.002`, `1WALL28`, `Plane`, `1WALL29`, `BOX`, `1ROAD0` → separar por sectores/curvas o usar `1ROAD0`/`Terrain` solo como **Graybox** de referencia en Radiant y reconstruir el suelo jugable con *Brushes/Terrain Patches* nativos para que el **NavMesh** de zombis funcione al 100%.
5. **Nombres limpios (ASCII minúsculas sin espacios ni puntos):** Renombra objetos y materiales antes de exportar (evitar `Material.001`, `Dots Stroke`, `1WALL15.002`, `Piano - copia.dds`). Usa prefijos claros del proyecto, por ejemplo:
   - Objetos/xmodels: `mc_prop_tyrestack_01`, `mc_bld_bar_main`, `mc_kerb_curva_sur`
   - Materiales: `mc_mat_asphalt_01`, `mc_mat_tyre_stack`, `mc_mat_piano_redwhite`
6. **Texturas para APE:**
   - Sustituir la textura faltante `Map__10_Raytrace.tga` (ventana).
   - Convertir las texturas `.dds` usadas por el modelo a **`.tif` o `.png` (sin compresión rara, potencias de 2: 1024 / 2048 / máximo 4096)**.
   - Reducir las texturas 8K (`Asphalt024A.dds`, `Ground003_9K_Color.jpg`) a **2048×2048** (o 4096 máx.) antes de meterlas en APE.
   - Separar mapas PBR de Assetto Corsa (`*_maps.dds`) a los canales que espera BO3 (*Color*, *Normal*, *Gloss*, *Specular*, *AO*).
7. **Exportación modular con `pv_blender_cod`:**
   - Selecciona solo los props de una pieza (con su pivote centrado en la base si es un prop repetible, o en `(0,0,0)` si es una sección encajada del circuito).
   - Exporta en formato **`.XMODEL_BIN`** (o `.XMODEL_EXPORT`) dentro de `<BO3_ROOT>/model_export/zm_moontecalo/<categoria>/`.

---

## 3. Importación en APE (Asset Property Editor)

1. Copia las texturas convertidas (`.tif`/`.png`) en `<BO3_ROOT>/texture_assets/zm_moontecalo/`.
2. Abre **APE** desde el Launcher de BO3 y crea (o abre) un GDT dedicado, por ejemplo `zm_moontecalo_assets.gdt`.
3. **Imágenes (`image`):** Crea cada imagen (`mc_img_<nombre>_c`, `_n`, `_g`) con el `imageType` adecuado (`2d`), formato `color` (sRGB) para difuso y `normalMap` (linear) para normales.
4. **Materiales (`material`):** Crea cada material con el **mismo nombre exacto** que tenía en Blender (`mc_mat_*`), tipo `lit` (o `lit_alphatest` para vallas/árboles) y asigna Color, Normal y Gloss.
5. **Modelos (`xmodel`):** Crea cada `xmodel` apuntando al `.XMODEL_BIN` / `.XMODEL_EXPORT` en `model_export/zm_moontecalo/...` (LOD0).
   - Para pilas de neumáticos, árboles y mallas complejas, **desactiva colisión por polígonos** en el xmodel y coloca `clip` brushes simples en Radiant para evitar que los zombis o el jugador se atasquen.

---

## 4. Colocación y prueba en Radiant Black

1. Coloca el bloque base del circuito (`1ROAD0` / `Terrain` exportado como referencia) en una capa temporal (`00_Graybox_Ref`) y alinéalo a la rejilla.
2. Construye el suelo jugable con *Brushes* y *Terrain Patches* nativos de BO3 sobre la referencia, coloca *skybox*, `nav_mesh` / `info_volume` (ver [RADIANT_CHECKLIST.md](./RADIANT_CHECKLIST.md)) y oculta/elimina el graybox antes de compilar la versión jugable.
3. Añade los props exportados (`misc_model`) por zonas y envuelve barreras/neumáticos con `clip` simple.
4. Compila en el Launcher con **Compile + Light + Link** (recordando la regla del separador decimal `.` en Windows para `snd_convert.exe`).
