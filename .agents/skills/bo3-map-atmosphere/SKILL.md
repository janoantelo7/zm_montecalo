---
name: bo3-map-atmosphere
description: >-
  Author or troubleshoot environmental detailing in zm_montecalo .map generators
  (deferred mesh decals, tire mark ribbons, misc_volume_decal, FXAnim props,
  ambient FX structs, and gdt.db asset verification). Use when adding surface
  weathering, wall grime, floor debris, volumetric decals, or animated ambient
  props inspired by official BO3 maps (zm_giant, mp_combine).
---

# Ambientación en `.map` de BO3 (`zm_montecalo`)

## 1. Verificación previa de assets nativos (`gdt.db` y `share/raw/fx`)
- **Nunca adivinar nombres de materiales/modelos:** antes de escribir un generador, comprobar que cada asset exista en `..\..\gdtdb\gdt.db` y cada FX en `..\..\share\raw\fx\<ruta>.efx`.
- **Cómo consultar `gdt.db` desde Python:** `sqlite3` estándar falla con `too many columns on scriptbundle`; hacer búsqueda binaria directa de bytes (`name.encode() in data`) sobre `gdt.db` (tarda <0.5 s).

## 2. Decals `mesh` sin cortes rectangulares ni Z-fighting
- **Paredes interiores/exteriores:** evitar quads 2×2 y evitar `t7_decal_grunge_dirt_erosion` en paredes (produce bordes duros y relieve tipo terreno). Usar mallas **5×5 *feathered*** con `alpha = 0` en los bordes (o solo arriba/lados en zócalos `bottom_01/02`) y materiales orgánicos (`t7_decal_grunge_water_stain_01/04`, `wall_stain_01_blend`, `grunge_bottom_01/02`, `leaking_01/03`, `damage_mold_02`, `rust_04/05`).
- **Jerarquía `Z` sobre `01_Suelo_Jugable`:**
  - Base visible: asfalto `+0.00`, hormigón infield `+0.85`, carretera norte `+0.90`, césped infield `+0.95`, terraza Bar `219.0`.
  - Delta por capa de decal sobre la base visible: charcos `+0.25`, `_blend` de grava/barro/escombros `+0.27`, grietas/quemados `+0.30`, drenajes/precaución `+0.34..0.35`, frenadas `+0.35`, líneas pista `+0.36`, pianos `+0.42`, huellas/sangre `+0.44`.
- **Cintas de goma / frenadas (`t7_decal_tire_marks_01..03`, formato `mp_combine`):** son tiras verticales continuas para **una sola rueda** (`N × 2` vértices): `U = 0..-1024` a lo ancho (`10–16 u.`), `V = -dist * 16` a lo largo de la curva, `alpha = 0` solo en los extremos y `215–250` en el cuerpo. Para karts, emitir 2 cintas paralelas separadas `~32 u.`; para coches, `~56 u.`.

## 3. Decals volumétricos (`misc_volume_decal` + `vol_decal_cube`)
- Usar en esquinas de 90°, pilares, marcos de puertas, barricadas y fuego donde un `mesh` plano no envuelve bien.
- **`decalLayerSortEnum` oficiales (`zm_giant`):** `"Damage - New" = "1"`, `"Water" = "3"`, `"Snow" = "4"`, `"Sand" = "9"`, `"Grunge" = "14"`, `"Signage - Old" = "16"`.
- **Eje de proyección:** el primer componente de `"decalsize" "depth width height"` es el espesor de proyección (`X`). Con `angles "0 yaw 0"` proyecta horizontal sobre paredes; con `angles "90 yaw 0"` proyecta hacia abajo sobre el suelo. Añadir `"edgeFeatherX/Y/Z"` (`0.15`–`0.25`) para difuminado suave.

## 4. FX ambientales y `FXAnim` (sin coste de script extra)
- **FX ambientales:** colocar `script_struct` con `"targetname" "montecalo_ambient_fx"` y `"script_string" "<clave>"`, registrar `fx,<ruta>` en `zone_source/zm_montecalo.zone` y precachear en `scripts/zm/_zm_montecalo_fx.gsc`.
- **`FXAnim` de viento:** papeles (`p7_fxanim_gp_trash_*`) como `misc_model` con `"static" "1"` (animación por shader); cadenas (`p7_fxanim_gp_chain_metal_hang_03_smod`) como `misc_model` con `"siege_anim" "p7_fxanim_gp_chain_metal_hang_03_s3_sanim"`; cables chispeantes como `scriptbundle_scene` con `"auto-run" "init"` y `"spawnflags" "1"`.
- **Neumáticos `p7_tire_rubber_worn`:** salen de pie por defecto; tras tocar `gen_start_zone_props.py` o `gen_road_puddles_fx.py`, re-ejecutar siempre `tools/entorno/place_ambientacion.py --map map_source/zm/zm_montecalo.map` para tumbarlos sobre la pendiente real.
