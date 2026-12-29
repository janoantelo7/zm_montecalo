---
name: bo3-map-atmosphere
description: >-
  Author or troubleshoot environmental detailing and native vegetation in
  zm_montecalo .map generators (deferred mesh decals, tire mark ribbons,
  misc_volume_decal, FXAnim props, ambient FX structs, native p7_foliage_*
  shoulders/slopes, and gdt.db asset verification). Use when adding surface
  weathering, wall grime, floor debris, volumetric decals, mud puddles,
  animated ambient props, or roadside/forest foliage inspired by official BO3
  maps (zm_giant, mp_combine).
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

## 5. Vegetación nativa en arcenes, taludes y bordes (`p7_foliage_*`)
- **Paleta europea húmeda nocturna validada (`col=0` pisable en `gdt.db`, salvo indicación):**
  - **Rastreras/suelo:** `p7_foliage_vines_floor_128/192/128x32_sway`, `p7_foliage_plant_clover_patch_01/02`, `p7_foliage_plant_heartleaf_03_low`, `p7_foliage_leaves_ivy_dead_128x64`.
  - **Pradera con volumen (preferida frente a `grass_02_small`/`weed_cluster_sml_b`, que se ven demasiado planos en juego):** `p7_foliage_grass_tall_cluster_sml/med/lrg_sway`, `p7_foliage_grass_large_sway`, `p7_foliage_grass_02_sway`, `p7_foliage_weed_cluster_med_sway`, `p7_foliage_grass_tussock_green_1/2_sway`.
  - **Flores ancladas al suelo:** `p7_foliage_grass_flowers`, `p7_foliage_plant_lupine_2/3`, `p7_foliage_distictis_flowers_ground_128x32_yellow`.
  - **Sotobosque denso (`col=0`):** helechos `p7_foliage_fern_sword_small/medium/large`, `p7_foliage_plant_fern_01/02/sword_sway`; arbustos `p7_foliage_bush_sakaki_wall_01_sway/02`, `thick_01/02_sway`, `small_01_sway`, `bush_02_dead`.
  - **Árboles en talud exterior:** `p7_foliage_tree_elm_english_tall`, `p7_foliage_tree_elm_english_dead_tall` (`col=0`) y `p7_foliage_tree_spruce_norway_medium` (`col=1`, siempre detrás del clip exterior `d >= 248`).
- **Modelos de vegetación a evitar:**
  - `p7_foliage_distictis_flowers_ground_192_violet`: overlay vertical para setos/muros; colocado sobre suelo o pradera deja **flores rosas flotando en el aire**.
  - `p7_foliage_tree_gnarled`: raíces horizontales enormes (~140 u.) pensadas para suelo plano; en taludes inclinados (p. ej. ~43° en Zona 5) quedan **colgando en el aire**.
  - `p7_foliage_tree_olive_small`: ~14k triángulos; no usar en rellenos masivos.
- **Trampa de cota `Z` sobre la carretera norte (`mc_env_north_shoulder` `+0.72 u.`, `mc_env_north_road` `+0.90 u.` sobre `01_Suelo_Jugable`):**
  - Los decals de hojas/musgo en esos arcenes requieren `z_delta >= +1.06 u.` (si no, quedan ocultos bajo el mesh del arcén).
  - En **charcos de barro multicapa** delante de barreras/sacos: apilar `t7_mud_footprints_blend` (`+1.08`, `tile_uv=True`, `grid_n=7`), `t7_decal_grunge_dirt_erosion` (`+1.10`), `t7_decal_grunge_water_stain_04` (`+1.12`), `t7_decal_grunge_water_puddle_blend` (`+1.14`, `Water`, `tile_uv=True`, `grid_n=7`) y `t7_decal_grunge_water_puddle_02` (`+1.18`, `Water`).
  - Las rastreras y hierbas sobre el arcén deben usar `z_sink` negativo (elevarlas sobre `Ground.z`, p. ej. `[-1.20, -0.85]` en rastreras, `[-0.95, 0.2]` en hierba alta y `[-0.75, 0.15]` en flores) para no hundirse bajo el arcén.
- **Anclaje en taludes pronunciados (`ground_z_min` + `root_radius`):**
  - En taludes ~1:1 (`d = 260..380` en Zona 5 sube ~113 u.), hundir solo respecto a `Ground.z(x, y)` del centro deja raíces y esquinas al aire cuesta abajo.
  - Muestrear la cota mínima alrededor del perímetro a radio `root_radius * scale` (8 puntos en el borde + 4 a medio radio; `root_radius = 52` en árboles con `z_sink [10, 18]`, `root_radius = 28` en arbustos grandes `sakaki`) y restar `z_sink` a esa cota mínima.
- **Recorte a la valla, exclusiones y flujo de iteración:**
  - En arcenes pegados a la valla, usar el límite real `gen_north_road.build_fence_inner_limit(pts, out_n)` (`in_lim + 10`) en vez de una `d` fija para cubrir el ancho real sin atravesar la valla.
  - Usar semillas RNG independientes por lado/perfil (`seed + 101` vs `seed`) para retocar un arcén sin mover el opuesto.
  - En vegetación pisable (`walkable_low`, `col=0`), evitar recortes masivos (`160×180`) que dejan tramos vacíos; usar radios ajustados para umbrales/ventanas/armas/sondas/coches y cajas rectangulares orientadas (`barrier_puddles`) delante de barreras comprables.
  - Los cambios puros de vegetación nativa (`misc_model`) y decals `mesh` **no requieren `-ledSilent`**: basta `-SyncMap ToBO3 -CompileMap -Link -Deploy`.
