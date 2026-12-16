---
name: bo3-radiant-lighting
description: >-
  Calibrate, audit, or troubleshoot nighttime lighting in Radiant Black for zm_montecalo
  (BO3 Mod Tools, SSI zm_factory). Use when editing light generators (gen_lighting.py,
  gen_bar_interior.py, gen_fase3_3.py, fase2_config.json), adjusting worldspawn/volume_sun
  exposure or SSI keys, diagnosing overexposure, reflection probe clipping, or distance
  light pop-in ("light following the player").
---

# Iluminación Nocturna en Radiant Black (`zm_montecalo` / `zm_factory`)

## 1. Referencia oficial (`zm_giant` / `zm_factory`)
En `source_data/ssi.gdt`, `zm_factory` define luz lunar a `stops = -2` y autoexposición `evmin = 0.5`, `evmax = 3.5`, `evcmp = 4`. En el mapa oficial `zm_giant.map` / `zm_giant_light.map`:
- `worldspawn` acota la autoexposición (`evauto 1`, `evmin 2.5–3.0`, `evmax 3.5`, `evcmp 2.5`, `secondsLerpToDarker/Lighter 1`) para evitar bombeos bruscos de brillo al mover la cámara.
- `volume_sun` fija `ssi`, `ssi1`, `ssi2`, `ssi3`, `ssi4` a `zm_factory` (crítico porque `zm_usermap.gsc` ejecuta `level util::set_lighting_state( 1 )`, que activa `ssi2`).
- Las luces usan casi universalmente `falloffdistance "12"` y `bulbRadius "0.01"`, y las `PRIMARY_OMNI` grandes (`radius >= 350`) **omiten** `culling_cutoff` y `culling_falloff`.

## 2. Tabla de calibración validada en `zm_montecalo`

| Grupo | Archivo | Tipo | `stops` | `radius` | `falloffdistance` | `bulbRadius` | `spawnflags` | `angles` | `culling_*` |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Farolas circuito (`mc_env_farola_on`, 8 activas + 6 `off`) | `gen_lighting.py` | `PRIMARY_SPOT` | `9.9` | `680` | `12` | `0.01` | `84` | *(omitir = `-Z`)* | *(omitir)* |
| Focos pared/alero/puente (`mc_env_foco_led_on`, `mc_env_foco_puente_on`) | `gen_lighting.py` | `PRIMARY_SPOT` | `8.5–8.7` | `350–380` | `12` | `0.01` | `84` | *(omitir = `-Z`)* | *(omitir)* |
| Techo Bar (`p7_light_metal_recessed_led`, 3) + muro norte (`mc_env_foco_led_on`) | `gen_bar_interior.py` | `PRIMARY_SPOT` | `9.0–9.3` | `230–270` | `12` | `0.01` | `68` / `84` | *(omitir = `-Z`)* | *(omitir)* |
| Farol repisa Bar (`p7_zm_der2_light_hurricane_lamp`) | `gen_bar_interior.py` | `PRIMARY_OMNI` | `8.8` | `200` | `12` | `0.01` | `82` | — | *(omitir)* |

### Bitmask oficial de `spawnflags` en BO3
- `bit 1 (2)` = `PRIMARY_OMNI`
- `bit 2 (4)` = `PRIMARY_SPOT`
- `bit 4 (16)` = `PRIMARY_NOSHADOWMAP` (`1`)
- `bit 6 (64)` = `ENABLE_FALLOFF` (`1`)

### Asfalto húmedo, paleta cálida y sondas locales (issue #33)
- Paleta exterior validada en `tools/fase2/fase2_config.json` para contrastar con el cielo nocturno frío de `zm_factory`: `pole_color "1.0 0.80 0.54"`, `bar_spot_color "1.0 0.86 0.64"`, `spot_color "0.96 0.88 0.74"`.
- 4 `reflection_probe` locales en `tools/entorno/gen_road_puddles_fx.py` (`box 1`, `blend 96 96 64`, sin solapar) para reflejos localizados sobre charcos y asfalto húmedo.
- Decals conformados sobre la pista: usar `mesh` dentro de `worldspawn` con `contents nonColliding;` y alfa radial por vértice; para las líneas blancas de pista (`t7_decal_signage_street_lines_white`), añadir `decalLayerSort "Signage - Old"`.

## 3. Diagnóstico rápido de fallos comunes
1. **«Una luz parece seguir al jugador» o las luces lejanas salen apagadas:** comprobar `culling_cutoff` / `culling_falloff` en las entidades `light`. Son umbrales de píxeles en pantalla, no pulgadas: eliminarlos en luces principales/exteriores.
2. **Escena quemada / blancos saturados en suelo, puente o zombis:**
   - Revisar que `stops` no supere `10.5` en farolas ni `9.0` en focos cercanos (cada `+1 stop` duplica la intensidad).
   - Verificar `falloffdistance "12"` y `bulbRadius "0.01"`.
   - Evitar apilar más de 2–3 luces en un mismo punto y preferir `PRIMARY_SPOT` hacia abajo frente a `PRIMARY_OMNI` 360° en focos y farolas.
   - Re-hornear siempre la `reflection_probe` (`-ledSilent +low +localprobes`) tras bajar luces: una probe horneada con luces quemadas seguirá reflejando blanco sobre el asfalto húmedo.
3. **Los cambios de iluminación no se ven in-game tras usar `build_and_deploy.ps1`:** el script compila BSP y ejecuta el Linker, pero **no** ejecuta `radiant_modtools.exe -ledSilent`.
4. **Sombras negras duras o luces «saliendo de la nada»:** no usar rellenos invisibles flotantes (`fill_enabled: false`); toda luz debe ir emparejada con una luminaria física con material emisivo (`mc_env_farola_on`, `mc_env_foco_led_on`, `mc_env_foco_puente_on`). Si un modelo tiene pivote desplazado (`p7_zm_der_light_spot_housing`, `X=18..43`) o jaula (`p7_zm_der2_light_hurricane_lamp`), usar `spawnflags 82` (`PRIMARY_OMNI` sin sombras) o sustituirlo por un proyector LED.

## 4. Flujo de regeneración, compilación y prueba
1. Regenerar `.map` en raíz de BO3 con el Python de Blender (o `uv run --offline --with numpy python ...` si no está Blender instalado) y copiar al repo:
   - `tools/bar_interior/gen_bar_interior.py` (si se tocó el Bar)
   - `tools/fase2/gen_lighting.py` (actualiza luces exteriores, `worldspawn` y `volume_sun`)
   - Copiar `BO3_ROOT\map_source\zm\zm_montecalo.map` → `map_source\zm\zm_montecalo.map`.
2. Compilar BSP + NavMesh desde `BO3_ROOT\bin`:
   ```powershell
   .\cod2map64.exe -platform pc -navmesh -navvolume -loadFrom "..\map_source\zm\zm_montecalo.map" "..\share\raw\maps\zm\zm_montecalo.d3dbsp"
   ```
3. Re-iluminar manualmente (el usuario debe pulsar **No** en el diálogo *"Save?"*):
   ```powershell
   .\radiant_modtools.exe -ledSilent +low +localprobes "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III 455130\map_source\zm\zm_montecalo.map"
   ```
4. Enlazar, desplegar y lanzar el juego:
   ```powershell
   .\tools\build_and_deploy.ps1 -Link -Deploy -Launch
   ```
