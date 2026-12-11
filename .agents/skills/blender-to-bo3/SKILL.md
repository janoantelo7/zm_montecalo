---
name: blender-to-bo3
description: >-
  Use this skill when auditing, scaling, organizing, or preparing the Montecalo
  Assetto Corsa Blender scene (`Montecalo_Zombies/Project/MONTECALO.blend`) for
  export to Call of Duty: Black Ops III Mod Tools (Blender-CoD / `model_export`,
  APE GDT assets, and Radiant Black).
---

# Blender to BO3 Pipeline (`zm_moontecalo`)

Guía operativa del pipeline 3D para adaptar `Montecalo_Zombies/Project/MONTECALO.blend` a Call of Duty: Black Ops III Mod Tools.

Referencia completa para el equipo: [BLENDER_TO_BO3.md](../../../BLENDER_TO_BO3.md)  
Script principal: [prepare_montecalo_bo3.py](../../../tools/blender/prepare_montecalo_bo3.py)

## Procedimiento Rápido

1. **Auditar sin modificar (dry-run):**
   ```powershell
   & "E:\SteamLibrary\steamapps\common\Blender\blender.exe" -b "Montecalo_Zombies\Project\MONTECALO.blend" --python "tools\blender\prepare_montecalo_bo3.py" -- --dry-run
   ```
2. **Revisar alertas críticas del circuito `MONTECALO.blend`:**
   - **Escala:** `1ROAD0` mide ~127.4 m × 55.6 m (metros); multiplicar por `39.3701` para pulgadas de Radiant (~5017 × 2188 u.).
   - **Objetos protegidos:** No borrar `AUX_SUELO_KERB2` ni `AUX_SUELO_KERB5` (sostienen `SHRINKWRAP` de los pianos).
   - **Escala negativa / normales:** Corregir `1WALL28` y `KSTREE_GROUP_C_0.009` (aplicar escala y recalcular normales hacia fuera).
   - **Modificadores activos (34 objetos):** Convertir a malla (`ARRAY`/`CURVE`/`SHRINKWRAP`) antes de exportar cada pieza.
   - **Mallas densas:** Dividir/optimizar `1WALL30` (~126k verts / 247k tris) y usar `1ROAD0`/`Terrain` como *Graybox* en Radiant.
   - **Texturas:** Reemplazar `Map__10_Raytrace.tga`, convertir `.dds` a `.tif`/`.png` y bajar texturas 8K (`Asphalt024A.dds`, `Ground003_9K_Color.jpg`) a ≤4K.
3. **Aplicar preparación segura (con backup automático):**
   ```powershell
   & "E:\SteamLibrary\steamapps\common\Blender\blender.exe" -b "Montecalo_Zombies\Project\MONTECALO.blend" --python "tools\blender\prepare_montecalo_bo3.py" -- --apply --organize --save
   ```
4. **Exportación e importación:**
   - Renombrar objetos y materiales a ASCII minúsculas (`mc_*`) sin espacios ni puntos.
   - Exportar piezas modulares con `pv_blender_cod` (`.XMODEL_BIN`/`.XMODEL_EXPORT`) a `<BO3_ROOT>/model_export/zm_moontecalo/`.
   - Registrar imágenes, materiales y xmodels en un `.gdt` en **APE** y usar `clip` brushes simples en **Radiant** para colisiones.
5. **Control de versiones:**
   - Mantener `Montecalo_Zombies/` (`.blend` y texturas pesadas) en **Google Drive**, nunca en Git.
