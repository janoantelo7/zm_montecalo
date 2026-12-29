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
- `worldspawn` acota la autoexposición (`evauto 1`, `evmin 3`, `evmax 3.5`, `evcmp 2.5`, `lutmaterial "luts_t7_default"`, `secondsLerpToDarker/Lighter 1`) para mantener contraste nocturno sin bombeos bruscos de brillo al mover la cámara.
- `volume_sun`: **cero solapes 3D** entre volúmenes de sol (cajas de 6 caras alineadas a ejes), **`grid_density` en `[4..64]`** (`32` en circuito, `64` en castillo/nacional; nunca `256`), `ssi` y `ssi1..4` a `zm_factory` (crítico porque `zm_usermap.gsc` ejecuta `level util::set_lighting_state( 1 )`, que activa `ssi2`), y **`target` hacia un `info_null` propio** en espacio abierto dentro del volumen (validado automáticamente por `tools/fase2/sync_lighting_base.py --check-only`).
- Las luces usan casi universalmente `falloffdistance "12"` y `bulbRadius "0.01"`, y las luces exteriores/principales **omiten** `culling_cutoff` y `culling_falloff`.

## 2. Tabla de calibración validada en `zm_montecalo`

| Grupo | Archivo | Tipo | `stops` | `radius` | `falloffdistance` | `bulbRadius` | `spawnflags` | `shadowUpdate` | `fov_outer` | `culling_*` |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Farolas circuito (`mc_env_farola_calle_on`, las 26 del blend; no añadir más) | `gen_lighting.py` | `PRIMARY_SPOT` | `8.9` (foco a 247 u.) | `760` | `12` | `0.01` | **`68`** (`cut_on 4`) | `Never` (4 combate: `Always`) | `120` | *(omitir)* |
| Farolas carretera Zona 5 (`mc_env_farola_on/off`, 4; 2 con `power_on`) | `gen_lighting.py` | `PRIMARY_SPOT` | `9.9` (foco a 331 u.) | `680` | `12` | `0.01` | **`68`** (`cut_on 4`) | `Never` | `104` | *(omitir)* |
| Focos fachada Bar (`mc_env_foco_led_on`, `bar_sur_*`) | `gen_lighting.py` | `PRIMARY_SPOT` | `8.7` | `380` | `12` | `0.01` | **`68`** (`cut_on 4`) | `Never` | `102` | *(omitir)* |
| Focos carpas/puente (`mc_env_foco_led_on`, `mc_env_foco_puente_on`) | `gen_lighting.py` | `PRIMARY_SPOT` | `8.5–8.6` | `350–380` | `12` | `0.01` | **`68`** (`cut_on 4`) | `Never` | `102` | *(omitir)* |
| Interior Bar y baño (plafones LED emisivos `mc_mat_farola_led_on` + pared norte) | `gen_bar_interior.py` | `PRIMARY_SPOT` | `8.8–9.2` | `155–275` | `12` | `0.01` | **`68`** | `Never` | `<=115` | *(omitir)* |
| Farol repisa Bar (`p7_zm_der2_light_hurricane_lamp`) | `gen_bar_interior.py` | `PRIMARY_OMNI` | `8.5` | `86` (`< d_tabique`) | `12` | `0.01` | `82` | `Never` | — | *(omitir)* |
| Fachada exterior Castillo (`mc_light_castillo_0..2`) | `vista_config.json` / `gen_vista.py` | `PRIMARY_OMNI` | `9.4` | `1500` | `12` | `0.01` | **`66`** | `Never` | — | *(omitir)* |

### Modelado del haz y presupuesto de sombras (`docs_modtools/Lighting_Parameters.pdf`)
- **Sombras en farolas, focos, interiores y castillo:** usar `spawnflags 68` (`66` en omni), `PRIMARY_NOSHADOWMAP "0"`, `cut_on "4"` bajo carcasas y `shadowUpdate "Never"` por defecto (sombra estática barata). Reservar `shadowUpdate "Always"` para **≤ 4 farolas de combate** (`blend_10`, `blend_27`, `blend_17`, `blend_20`), muy por debajo del presupuesto de **12 shadowmaps vivos** a `shadowmapScale "1"`.
- **Conos suaves sin manchas circulares duras:** usar `superellipse "0.1 1 0.1 1"` (nunca `"0.75 1 0.75 1"`), `roundness "1"` (`"0.35"` en tubos fluorescentes rectangulares), `far_edge "0.5"` (nunca `"0.95"`), `fov_outer` `102–105` en exteriores (`<= 115` en interiores) y `cut_on "2"`–`"4"`.
- **`PRIMARY_OMNI` sin sombras (`82`):** solo cuando la jaula del modelo impide usar shadowmap; fijar `radius` estrictamente menor que la distancia al tabique contiguo (`radius < d_tabique`) para impedir físicamente fugas a otra habitación.

### Bitmask oficial de `spawnflags` en BO3
- `bit 1 (2)` = `PRIMARY_OMNI`
- `bit 2 (4)` = `PRIMARY_SPOT`
- `bit 4 (16)` = `PRIMARY_NOSHADOWMAP` (`1`)
- `bit 6 (64)` = `ENABLE_FALLOFF` (`1`)

### Asfalto húmedo, paleta cálida y sondas locales (issue #33)
- Paleta exterior validada en `tools/fase2/fase2_config.json` para contrastar con el cielo nocturno frío de `zm_factory`: `pole_color "1.0 0.74 0.44"`, `bar_spot_color "1.0 0.86 0.64"`, `spot_color "1.0 0.84 0.62"`.
- **`reflection_probe` sin duplicados ni intrusiones (`tools/entorno/place_giant_f4.py`, `place_castillo.py`, `sync_lighting_base.py`):** todas las sondas llevan **`ao_power "1"`** y **sin `evcomp`**; las sondas de la nacional quedan estrictamente fuera del circuito jugable; `gen_road_puddles_fx.py` ya no emite sondas duplicadas y la sonda gigante legada fue retirada (reversible con `--restore-giant-probe`).
- **Interiores con `targetPlane0..5`:** para Bar, Baño y carpas de Boxes usar 1 sonda ajustada por sala sin invadir salas contiguas, `box "1"`, `blend` corto (`10–24 u.`) y los **6 `targetPlane0..5`** en coordenadas de mundo (`nx ny nz w`, normal unitaria hacia dentro, `w = n · p`, inset 2 u.). En exteriores usar `blend_mins`/`blend_maxs` amplios (`112–176 u.`) y verificar que el origen quede en espacio abierto.
- Decals conformados sobre la pista: usar `mesh` dentro de `worldspawn` con `contents nonColliding;` y alfa radial por vértice; para las líneas blancas de pista (`t7_decal_signage_street_lines_white`), añadir `decalLayerSort "Signage - Old"`.

## 3. Diagnóstico rápido de fallos comunes
1. **«Una luz parece seguir al jugador» o las luces lejanas salen apagadas:** comprobar `culling_cutoff` / `culling_falloff` en las entidades `light`. Son umbrales de píxeles en pantalla, no pulgadas: eliminarlos en luces principales/exteriores.
2. **Escena quemada / blancos saturados en suelo, puente o zombis:**
   - Revisar que `stops` no supere `10.5` en farolas ni `9.0` en focos cercanos (cada `+1 stop` duplica la intensidad).
   - Verificar `falloffdistance "12"` y `bulbRadius "0.01"`.
   - Evitar apilar más de 2–3 luces en un mismo punto y preferir `PRIMARY_SPOT` hacia abajo frente a `PRIMARY_OMNI` 360° en focos y farolas.
   - Re-hornear siempre la `reflection_probe` (`-ledSilent +low +localprobes +forceclean +recompute`) tras cambiar luces, volúmenes o sondas: una probe horneada con datos antiguos seguirá reflejando blanco o artefactos.
3. **Los cambios de iluminación no se ven in-game o aparecen «luces fantasma» tras mover focos:**
   - En BO3 (`docs_modtools/Generate_LED.pdf`), **todas las entidades `light` se leen del `.led`, no del `.d3dbsp`**. `build_and_deploy.ps1` no ejecuta `-ledSilent`. **También salen del `.led` los volúmenes `volume_worldfog`, `volume_litfog` y `volume_exposure`**: si se añaden, cambian o quitan, compilar y enlazar no basta, hay que repetir `-ledSilent`. Para comprobarlo, buscar su `name` como texto dentro del `.led`.
   - Ejecutar `radiant_modtools.exe -ledSilent` desde `usermaps\zm_montecalo` con ruta relativa falla silenciosamente sin sobrescribir `zm_montecalo.led`. Comprobar siempre `LastWriteTime` de `share\raw\maps\zm\zm_montecalo.led` antes de linkear.
4. **Fugas de luz entre habitaciones o desde la fachada exterior:** activar `spawnflags 68` (`PRIMARY_NOSHADOWMAP "0"`) en las `PRIMARY_SPOT` interiores y de fachada, y acotar el `radius` de cualquier `PRIMARY_OMNI` sin sombras (`82`) por debajo de la distancia al tabique.
5. **Sombras negras duras o luces «saliendo de la nada»:** no usar rellenos invisibles (`fill_enabled: false`); toda luz debe ir emparejada 1:1 con una luminaria física **emisiva** visible. Props nativos como `p7_light_metal_recessed_led` o `p7_light_fluorescent_subway_01` no son emisivos (se ven oscuros y pueden tener pivote descentrado): sustituirlos por `mc_env_foco_led_on` o plafones de 2 piezas (carcasa `MAT_TRIM` + difusor saliente con `mc_mat_farola_led_on` en base y laterales). Si un modelo tiene jaula (`p7_zm_der2_light_hurricane_lamp`), usar `spawnflags 82` con `radius` acotado.

## 4. Flujo de regeneración, compilación y prueba
1. Regenerar `.map` en el repo (o raíz de BO3) y sincronizar con `build_and_deploy.ps1 -SyncMap ToBO3`:
   - `tools/bar_interior/gen_bar_interior.py` (si se tocó el Bar)
   - `tools/fase2/gen_lighting.py` (actualiza luces exteriores, `worldspawn` y `volume_sun`)
2. Compilar BSP + NavMesh (`.\tools\build_and_deploy.ps1 -SyncMap ToBO3 -CompileMap`, que lanza `cod2map64.exe` desde `BO3_ROOT\bin`).
3. Re-iluminar manualmente **desde `BO3_ROOT\bin` con ruta absoluta** (el usuario debe pulsar **No** en *"Save?"*; usar `+medium` en lugar de `+low` para la pasada definitiva) y verificar que `LastWriteTime` del `.led` se haya actualizado:
   ```powershell
   Push-Location ..\..\bin
   .\radiant_modtools.exe -ledSilent +low +localprobes +forceclean +recompute "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III 455130\map_source\zm\zm_montecalo.map"
   Pop-Location
   Get-Item ..\..\share\raw\maps\zm\zm_montecalo.led | Select-Object Name, LastWriteTime
   ```
4. Enlazar, desplegar y lanzar el juego:
   ```powershell
   .\tools\build_and_deploy.ps1 -Link -Deploy -Launch
   ```
