# Estado actual del `.map` en Radiant — `zm_montecalo`

Documento vivo: **cada cambio de diseño del mapa se apunta aquí** (y en el GDD / `RADIANT_CHECKLIST.md` si afecta a ellos), para que los dos sepamos qué hay en el `.map` sin tener que abrir Radiant.

Última actualización: 2026-12-24 (mejoras inspiradas en *The Giant*, **sin probar en partida**): capa nueva `15_Mejoras_Giant` (`tools/entorno/place_giant_f5.py`) y 5 de las 11 farolas activas esperan a la electricidad. Detalle y pruebas en `RADIANT_CHECKLIST.md` §14c.

Anterior: 2026-12-24 (rama `feat/ambientacion-entorno-giant`): ortocolor RGB 1 m + 260 arbustos perimetrales extraídos del LiDAR PNOA 2024 (`extract_lidar_extras.py`, `gen_vista.py`), barrera azul paralela en el lado interior de la valla sur (`gen_fence_low.py`), deterioro apocalíptico con decals 5×5 *feathered* y plaquetas rotas en Bar y Baño (`gen_bar_interior.py`, `gen_bar_textures.py`), ajuste de neumáticos en `start_zone` (`gen_start_zone_props.py`), y **ambientación completa en 4 fases inspirada en *The Giant*** (`place_giant_f1..f4.py`: 199 decals + 19 `misc_volume_decal`, 138 props 3D/muros vestidos, 48 FX vivos/FXAnim y +12 `reflection_probe` locales = 17 en total, compilado, horneado y probado in-game).

Anterior: 2026-12-24 (rama `chore/probar-seis-pr`): integradas y probadas las 6 PRs (#54–#59); añadida barrera azul corrugada paralela por el lado pista a `mc_env_fence_low` (`tools/entorno/gen_fence_low.py`, `3091` clips) y corregidas normales nulas de esquina en `mc_env_vista_terrain_{01,04,05,08}` (`tools/entorno/gen_vista.py`).

Anterior: 2026-12-24 (rama `feature/redisenar-boxes`): las carpas del Paddock (boxes) pasan a lona vieja, remendada y descosida, y se añaden cajas viejas en su extremo oeste (`tools/entorno/gen_paddock_tents.py`, `place_box_crates.py`).

Anterior: 2026-12-24 (rama `feature/vallas-madera-pista`): las mini barreras azules del lado norte pasan a ser una valla de madera a media altura (`mc_env_fence_low`, `tools/entorno/gen_fence_low.py`).

Anterior: 2026-12-24 (rama `feature/vallas-altas-entradas-zombis`): toda la valla de madera a la misma altura sobre el suelo (112 u.) y las 3 ventanas de zombis integradas en ella (`mc_env_fence_window`, `tools/fase2/place_fence_windows.py`).

Anterior: 2026-12-15 (rama `feat/north-road-blockades`): ampliada la carretera perimetral norte-oeste (`carretera_heli_zone`) siguiendo la foto aérea/satélite de Karting Montecalo (`tools/entorno/gen_north_road.py` + `north_road_geom.py`). Terreno `01_Suelo_Jugable` ampliado a 180 Terrain Patches 17×17 (`X -2672..2944`, `Y -2432..448`, con talud arbolado exterior, skybox/volúmenes/`reflection_probe` ampliados), calzada `mc_env_north_road`, arcenes `mc_env_north_shoulder`, **pila altísima de 18 coches en 4 niveles (~6,2 m)** cerrando el extremo NE junto al Bar, **pila altísima de 87 troncos (~6,2 m, `mc_env_log_pile_west`)** cerrando el extremo Oeste/SO, 4 coches abandonados junto a la valla, 67 árboles/arbustos nativos en el talud, 58 brushes `clip` de contención y 3 farolas nuevas en la carretera (`11` activas + `6` apagadas).

---

## 1. Capas del `.map`

| Capa | Contenido | Cómo se genera |
| :--- | :--- | :--- |
| `000_Global/00_Graybox_Ref` (`hidden ignore`) | 4 XModels graybox del Bloque 1 (carretera, hierba, terreno: solo referencia, no se compilan) | `tools/blender/export_block1_graybox.py` |
| `000_Global/01_Pianos` *(23-dic)* | **278 brushes `mesh` *deferred decal*** (`t7_decal_signage_street_lines_white`, `contents nonColliding`, `decalLayerSort "Signage - Old"`, bloque `BEGIN/END_AUTO_MONTECALO_KERBS_WORLD`) conformados vértice a vértice sobre `01_Suelo_Jugable` (retirado el `misc_model` rígido `mc_graybox_kerbs`): **213 franjas alternas azul/blanco** de los 13 pianos (`+0.42 u.` en asfalto, rampa suave hasta `+1.12`/`+1.42 u.` sobre hormigón/césped del infield) + **16 cuadros blancos de meta** (asfalto en los huecos oscuros) + **parrilla real de 3 carriles** (`+0.38 u.`, recta a `15.81°`: 2 líneas longitudinales continuas de `5.2 u.` + **15 cajones escalonados en `⊓`**, 5 por carril, `54×26 u.`, desfase `44 u.`) | `tools/entorno/place_kerbs.py` |
| `000_Global/01_Infield` *(15-dic)* | `mc_env_infield_grass` (`t7_grass_lawn_medium_small_green_vibrant`, `+0.95 u.`) y `mc_env_infield_concrete` (`t7_concrete_bare_weathered_01`, `+0.85 u.`): superficies interiores de césped y hormigón conformadas con subdivisión adaptativa a `01_Suelo_Jugable` (sin colisión, `noCastShadow 1`), bloque `BEGIN/END_AUTO_MONTECALO_INFIELD` | `tools/entorno/place_infield_surfaces.py` |
| `000_Global/01_Suelo_Jugable` | 180 Terrain Patches 17×17 (122 asfalto + 27 césped + 31 bosque; malla 289×161, `UV_SCALE = 8.0`, inpainting armónico + talud arbolado exterior norte-oeste), `X -2672..2944`, `Y -2432..448` | `tools/blender/generate_playable_ground_and_clips.py` |
| `000_Global/01_Colisiones_Clip` | 5 clips base (4 muros perimetrales + cartel del cordón) **+ 3091 clips de barreras (Fase 1 + 2.5 + vallas de madera) + 58 clips de carretera norte-oeste (talud exterior, pila de coches NE, pila de troncos Oeste y 4 coches aparcados)** | base: `generate_playable_ground_and_clips.py`; Fase 1/2.5: `tools/fase1/gen_fase1_clips.py`; carretera: `tools/entorno/gen_north_road.py` |
| `000_Global/02_Edificios` | `mc_bldg_cartel_bar`, `mc_bldg_cartel_cordon` (cartel de Vimianzo; lona añadida el 15-dic con `tools/entorno/fix_cartel_cordon.py`, ver §8), `mc_bldg_placa_montecalo`, `mc_bldg_bridge` (regenerado en acero oxidado con `tools/entorno/gen_bridge.py`, origen `1365.6 -1160 0`, yaw `-5.08°`), `mc_bldg_box_west`, `mc_bldg_box_east` *(24-dic: 4 módulos `191.25×208 u.`, `T -94..+114`, de lona vieja con parches, costuras abiertas y postes oxidados; cumbrera a `66 u.` sobre el alero; paredes de la carpa este sin agujeros; `tools/entorno/gen_paddock_tents.py`)*, `mc_env_box_crates` *(cajas viejas del extremo oeste, `place_box_crates.py`)* | `export_block2_buildings.py` + `gen_bridge.py` + `gen_paddock_tents.py` + `place_box_crates.py` |
| `000_Global/03_Barreras` | 9 XModels de barreras (`BulletCollisionLOD None`: la colisión la dan los clips; recortados en puertas 3/6, Bar y 3 barricadas sur). **Desde el 13-dic, `mc_barr_fence_a/b/c` ya no tienen malla ni postes metálicos** (solo muro de hormigón y publicidad) + 3 XModels de **valla de tablones de madera** `mc_env_fence_wood_a/b/c` (norte, oeste, sur) + 3 `mc_env_fence_window` (marcos de las entradas de zombis, 24-dic) + `mc_env_fence_low` (valla a media altura entre carriles con barrera azul corrugada paralela en ambos tramos + barrera azul interior `valla_sur_interior` pegada a la valla sur `X -1495..1175`, 24-dic; `mc_barr_plastic_curves` ya no trae `1WALL0`, `11`, `17`, `18` ni `26`) | `export_block3_barriers.py` + `tools/fase2/cut_barriers.py`; valla: `tools/entorno/gen_fence_wood.py`; valla a media altura: `tools/entorno/gen_fence_low.py` |
| `000_Global/04_Entorno_Nativo` | Árboles, setos y neumáticos nativos + **carretera perimetral norte-oeste** (`mc_env_north_road`, `mc_env_north_shoulder`, pila altísima de **18 coches nativos** en NE, pila altísima de **87 troncos `mc_env_log_pile_west`** en Oeste/SO, 4 coches abandonados aparcados y 67 árboles/arbustos del talud, bloque `BEGIN/END_AUTO_MONTECALO_NORTH_ROAD_ENTS`) + **5 karts destruidos** (`mc_prop_kart_destroyed`) con `kart_engine_fx` + **escalera metálica Puerta 3** | a mano + `tools/entorno/gen_north_road.py` + `place_infield_surfaces.py` + `place_door3_stairs.py` |
| `000_Global/04_Charcos_FX` *(issue #33, 16-dic)* | **61 decals conformados** de charcos/asfalto húmedo/aceite/erosión tierra-césped + **84 cintas de líneas blancas de límite de pista** (`t7_decal_signage_street_lines_white`, extraídas de `mc_graybox_road_main`, `BEGIN/END_AUTO_MONTECALO_PUDDLES_WORLD`), **41 microdetalles de margen**, **76 mechones 3D de hierba**, **escena narrativa en escapatoria Z1** (`mc_prop_kart_overturned`, 3 cajas `p7_crate_wood_01*` + 2 sacos, extintor, bengala roja `8.4` stops, neumáticos) + **7 clips sólidos NavMesh** (5 karts destruidos + kart volcado + cajas Z1), **4 `reflection_probe` locales** y **34 `script_struct` `montecalo_ambient_fx`** | `tools/entorno/gen_road_puddles_fx.py` |
| `000_Global/05_Interior_Bar` | Edificio del Bar hecho con brushes nativos + interior rediseñado como el bar real (PR #29: barra en L al fondo, mural `mc_mat_bar_mural` y damero envejecidos, 2 TVs, 3 mesas con sillas junto a la cristalera, taburetes, nevera, 3 focos LED de techo empotrados, foco de pared `mc_env_foco_led_on` en muro norte, farol `p7_zm_der2_light_hurricane_lamp`, falso techo desmontable apocalíptico con 6 huecos rotos en 3D, 5 placas colgando y tuberías en el plenum, 22 decals nativos de sangre, *(24-dic)* **suciedad/humedad orgánica en mallas 5×5 *feathered*** `t7_decal_grunge_water_stain_01/04`, basura/tablones sin colisión y **plaquetas rotas con mortero y cascotes 3D** en Bar y Baño) | `tools/bar_interior/gen_bar_interior.py` + `gen_bar_textures.py` |
| `000_Global/06_Fase2_Zonas` | Volúmenes de las 5 zonas (`carretera_heli_zone` ampliada a toda la carretera norte-oeste con 8 risers y 3 perros), 3 sellos visuales (`s1`, `s2`, `s3`), 3 barricadas reparables en valla sur (sus marcos son `clip` desde el 24-dic; lo visible es `mc_env_fence_window`) y 7 escombros | `tools/fase2/gen_fase2.py`; ventanas: `tools/fase2/place_fence_windows.py` |
| `000_Global/07_Iluminacion` | 17 farolas custom reales del circuito (`mc_env_farola_on/off`: 11 activas —incluidas 4 a lo largo de la carretera norte-oeste— + 6 apagadas para penumbra/contraste), 5 proyectores de pared/alero `mc_env_foco_led_on` (2 en fachada sur del Bar, 3 en aleros de carpas), 2 postes de barandilla `mc_env_foco_puente_on` en el puente y **+12 `reflection_probe` locales rectangulares** (`BEGIN/END_AUTO_MONTECALO_GIANT_F4_ENTS`, 17 probes en total cubriendo Bar, Baño, Cabina PaP, Boxes y 7 sectores exteriores); **sin luces flotantes ni rellenos invisibles** | `tools/entorno/gen_farolas.py` + `tools/fase2/gen_lighting.py` + `tools/entorno/place_giant_f4.py` |
| `000_Global/08_Volumenes_Tecnicos` | Brushes de `volume_sun`, `umbra_volume` y `volume_fpstool` | `tools/fase2/hide_helper_layers.py` |
| `000_Global/09_Fase3_Mecanicas` *(aplicado el 13-dic; `pap_gate` retirado 22-dic; torre de vigilancia retirada 23-dic)* | 3 cristales `aether_crystal`. La torre de vigilancia y la compuerta se activan con `enabled` en `fase3_1_config.json` (ahora `false`) | `tools/fase3/gen_fase3_1.py` |
| `000_Global/13_Kartodromo` *(22-dic, retocado 23-dic)* | 6 lonas `mc_sign_ad_banner_01..06` en las vallas, sin clips ni luces. Las torres de focos, los carteles de zona, las flechas de curva y la torre de vigilancia se quitaron el 23-dic tras las pruebas de Jano (PR 52); sus modelos siguen en el repo, sin colocar. | `tools/entorno/place_circuit_props.py` |
| `000_Global/14_Ambientacion` *(24-dic)* | Ambientación zombies + **Fases 1–3 estilo *The Giant***: base (`place_ambientacion.py`, neumáticos tumbados, garrafas, botellas rotas, 11 bidones con clip, hoguera SO, 3 bidones ardiendo, 7 manchas) + **Fase 1** (`place_giant_f1.py`: 199 `mesh` decals —65 cintas curvas de goma/frenada de 2 ruedas en los 13 ápices/meta/carretera, grietas, blends de grava/barro/papeles, 8 drenajes, 6 bandas de precaución, 35 decals de zócalo/moho/escorrentías en fachadas del Bar y casetas de perks, 4 micro-historias de huellas de sangre— y 19 `misc_volume_decal`) + **Fase 2** (`place_giant_f2.py`: 138 props 3D sin estorbar paso —69 micro-escombros, 14 cristales rotos, 22 madera/palés/sacos, 20 bajantes/conductos/cajas eléctricas/tablón en paredes, 5 muebles de taller en boxes y 8 alambres de espino `p7_barbed_wire`—) + **Fase 3** (`place_giant_f3.py`: 33 FX `montecalo_ambient_fx` —5 goteras en huecos del falso techo, motas bajo plafones/focos, polvo cayendo, chispas eléctricas, luz dinámica de fuego en bidones/hoguera, brasas, ceniza, humo— y 15 `FXAnim`: 10 papeles al viento, 4 cadenas colgando, 1 cable chispeando). Bloques `BEGIN/END_AUTO_MONTECALO_AMBIENTACION_*` y `GIANT_F1..F3_*`. | `tools/entorno/place_ambientacion.py` + `place_giant_f1.py` + `place_giant_f2.py` + `place_giant_f3.py` |
| `000_Global/12_Cabina_PaP` *(22-dic)* | Cabina de Dirección de Carrera encima del Bar (`s 4..244, t 24..348, z 374..496`, ventanales abiertos con `clip_player` sin cristal para disparar, consola, monitores, radio, **reloj analógico 3D** `mc_prop_pap_clock_face` + aguja giratoria `mc_prop_pap_clock_hand`, sillas, 2 plafones LED `sf=68`), pad de enlace en Bar NO (`1934.8, -841.0, 222`), pad principal en `mc_bldg_box_west` (`296.3, -1001.3, 147` con rampas suaves), 3 paneles `p7_zm_der2_teleporter_control_panel`, `info_volume pap_cabin_zone` y prefab Pack-a-Punch | `tools/pap_cabin/gen_pap_cabin.py` + `gen_pap_clock.py` |
| `000_Global/10_Fase3_Trampa_Trials` *(aplicado el 13-dic)* | Trampa eléctrica de la chicane (`chicane_trap_damage`, 2 paneles `chicane_trap_trigger`, 6 arcos `chicane_trap_arc`) + terminal de Desafíos (`montecalo_trial_terminal`) y zona "Control de curva" (`montecalo_trial_zone`) | `tools/fase3/gen_fase3_2.py` |
| `000_Global/11_Fase3_Extraccion` *(aplicado el 13-dic)* | Helicóptero estrellado de brushes + luz de fuego `heli_wreck_fire_light`, radio `heli_exfil_trigger`, zona de aterrizaje (`heli_exfil_land` + `heli_exfil_zone` + 4 sacos), helicóptero de rescate `heli_exfil_rescue`/`_rotor` aparcado en el cielo y marcadores `montecalo_fx_marker` (sus FX los enciende `_zm_montecalo_carretera.gsc` desde el 16-dic: no hacen falta exploders) | `tools/fase3/gen_fase3_3.py` |
| `000_Global/15_Mejoras_Giant` *(24-dic, sin probar)* | 112 entidades y **ninguna luz**: reaparición por zona, Taller de Boxes (2 mesas, torreta, 18 sitios de piezas), 3 objetos de la canción, 4 radios, `chest_carretera`, 4 armas de pared, `road_trap` en la puerta 6, 7 altavoces, 13 emisores de sonido, generador, niebla (`volume_worldfog`, `volume_litfog`), 2 `volume_exposure` y 3 zonas de reverberación | `tools/entorno/place_giant_f5.py` |
| `000_Global/14_Fondo_Real` *(24-dic, probado in-game)* | **Fondo real con el LiDAR PNOA 2024 del IGN:** `mc_env_vista_terrain_01..08` (relieve con **ortocolor RGB real a 1 m** `mc_mat_vista_terrain` / `mc_img_vista_terrain_c.tif` + sombreado lunar), `mc_env_vista_trees_01..08` (4.476 árboles en planos), `mc_env_vista_road` (carretera nacional real, al **sur** del mapa), 104 `p7_foliage_tree_albizia_tall_full` y **260 arbustos nativos** en posiciones reales de matorral LiDAR (`matorral.csv`) priorizando el perímetro exterior de vallas y talud. Todo sin colisión propia y con `noCastShadow 1` (menos los nativos). ~56.000 triángulos en total | `tools/entorno/extract_lidar_extras.py` + `tools/entorno/gen_vista.py` + `vista_config.json` + datos en `tools/entorno/lidar/` |
| `000_Global/No Comp` (`hidden ignore`) | Actor `actor_zm_nuked_basic_01` del template (no se compila) | — |

**El modelo `mc_bldg_bar` ya NO está en el `.map`** (sigue en el GDT): el Bar es ahora de brushes (capa 05). Su `XMODEL_BIN` está restaurado al original. Si se reexporta el Bar desde Blender, no volver a colocarlo encima de los brushes.

### Bar (capa `05_Interior_Bar`) — Remodelado 2026-12-18 (estética brote zombi)
- Paredes de 8 u. hacia fuera (chapa `t7_metal_corrugated_01` por fuera; **damero inclinado sin costuras `mc_mat_bar_checker`** en todas las paredes interiores de la zona principal del Bar, mural `mc_mat_bar_mural` detrás de la barra y yeso `core_plaster_light` en los aseos), zócalo, techo a z=364, tejado oxidado a z=372 (terraza sur **descubierta**, sin tejado, como en la realidad) y vigas rojas interiores + franja roja en fachada sur.
- Suelo interior a z=222 de **plaqueta cerámica blanca** (`t7_ceramic_tile_large_white_wide_grout`, y `t7_ceramic_tile_small_white` en aseos) y pavimento exterior de terraza sur a z=219 en plaqueta blanca cubriendo toda la terraza hasta la barandilla oeste y la valla diagonal (`terraza_suelo_plaqueta`, sin setos/ramas en la terraza) con **3 accesos amplios 100 % funcionales y rampas suaves** para el NavMesh:
  - **Puerta Sur 1 (principal, terraza SO):** `s = 32–104` (72 u. de ancho).
  - **Puerta Sur 2 (aseos, terraza SE):** `s = 412–480` (68 u. de ancho), despejada en `mc_barr_props_guardrails` mediante el corte `bar_terrace_se`. Entre ambas queda la escopeta de pared (`s ≈ 300`).
  - **Puerta NO ("salida a general", Zona 5):** `x 1700–1764, y ≈ -752` (~64 u.), conectada directamente con `carretera_heli_zone` mediante la **Puerta 8 comprable por 750 pts** (`enter_carretera_bar`, hueco recortado en `mc_barr_fence_a` y `mc_env_fence_wood_a`).
- **Distribución interior (plano de referencia + fotos reales del Bar de Montecalo):**
  - **Aseos / lavabo con espejo ampliados (fondo Este, `s 385–525.5`, 132 u. libres):** separados por tabique con paso interior (`t 24–96`, 72 u.) y puerta exterior funcional a la terraza SE; mueble de lavabo, espejo con marco y vidrio cromado (`aseo_espejo_marco/vidrio`), grifo, dispensadores separados (`s 418` y `498`), cristales rotos y fluorescente emisivo centrado en techo (`panel_led_aseos`).
  - **Barra en L abierta con inglete exacto:** tramo largo paralelo al muro trasero (`s 294–314, t 110–260`) + brazo corto hacia NO (`-s, +t`, ángulo `148°`, `74 u.`), chapa `t7_metal_diamond_plate_worn`, encimera roja `t7_acrylic_red_flake`, 5 taburetes (1 volcado), mural `mc_mat_bar_mural` al derecho (`w = -275`) y 2 TVs sobre la cara oeste del tabique de aseos, nevera, barril y radio detrás.
  - **Hueco Quick Revive (`s 120–210, t 304–371`, pared Norte):** nicho enmarcado donde se ha ubicado **Quick Revive** (`2067.2, -818.7, 222.0`, `yaw 348.16`, `start_zone`), con luz focal `bar_light_qr`. El **Pack-a-Punch** vuelve al **Paddock Central** (`476, -1348`) con su compuerta en anillo `pap_gate`.
  - **Cristalera oeste limpia y mobiliario descolocado:** 6 paños de cristal `com_glass_clear` sin tablas clavadas, 3 mesas blancas giradas, sillas `p7_chair_wood_fancy_01` (2 volcadas) y 2 sofás `p7_couch_modern_leather`.
- **Terraza exterior sur y entorno `start_zone` (`tools/bar_interior/gen_start_zone_props.py`):** 45 props nativos apoyados con `Ground.z` (3 sombrillas `p7_cai_umbrella_large_solid_closed_01` —1 caída—, 3 mesas `p7_cai_table_cafe_01` con clips sencillos, sillas plegables volcadas, barriles, papeleras, neumáticos/bloques guiando a Puertas 1 y 2, y detalle junto a las bases del puente sin tapar spawns, `intermission` ni el vano bajo el puente). Vista previa: `tools/bar_interior/bar_startzone_preview.png`.
  - **Spawn de jugadores dentro del Bar (`move_player_spawns`):** `info_player_start`, `player_respawn_point` (`s=142, t=140, z=223`) y los 8 `initial_spawn_points` en cuadrícula 2×4 despejada (`s 110–175, t 65–215, z=223`, `yaw 353.16°` mirando a la barra, mural y Quick Revive).
- **Iluminación nocturna interior y fachada (calibrada a `zm_factory`, `falloffdistance 12`, `bulbRadius 0.01`, sin `culling_cutoff`, `superellipse 0.2 1 0.2 1`, `far_edge 0.45`):** cada luz va emparejada 1:1 con su luminaria emisiva visible (`panel_led_barra`, `panel_led_mural`, `panel_led_centro`, `panel_led_qr`, `panel_led_aseos` con difusor saliente `mc_mat_farola_led_on`, y `mc_env_foco_led_on`). Las 6 `PRIMARY_SPOT` interiores (`bar_light_barra`, `bar_light_mural`, `bar_light_centro`, `bar_light_qr` bajo el dintel rojo, `bar_light_aseos` rectangular `roundness 0.35`, `bar_light_pasillo_no`) y los 2 focos exteriores de la fachada sur (`foco_bar_sur_32/78` en `gen_lighting.py`) llevan **sombras reales (`spawnflags 68`, `PRIMARY_NOSHADOWMAP 0`)** para impedir fugas entre baño, salón y exterior (8 shadowmaps totales, límite BO3 = 12). Farol `bar_light_hurricane` (`PRIMARY_OMNI`, `spawnflags 82`) en `s=298` con `radius 86` (`298+86=384 < tabique 385`). Sin reflection probe propio (lo cubre el `reflection_probe` único `box 1`).

---

## 2. Orden de los generadores (todos idempotentes)

Ejecutar con el Python de Blender (el `python` de la Microsoft Store no funciona):

```powershell
$py = "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
```

1. `generate_playable_ground_and_clips.py` (dentro de Blender, con `MONTECALO.blend`) → suelo + clips base.
2. `tools/bar_interior/gen_bar_interior.py` → Bar. Sus paredes y mural necesitan `mc_img_bar_mural_c.tif` y `mc_img_bar_checker_c.tif` (`tools/bar_interior/gen_bar_textures.py`, los regenera `build_and_deploy.ps1` si faltan) y `gdtdb /update` tras añadir `mc_mat_bar_mural` / `mc_mat_bar_checker` al GDT.
2b. `uv run --offline --with numpy python tools/entorno/place_kerbs.py` → *(23-dic)* **pianos azul/blanco, meta y parrilla real como *deferred decals* conformados al terreno**: retira el `misc_model` rígido `mc_graybox_kerbs` y genera en `BEGIN/END_AUTO_MONTECALO_KERBS_WORLD` (capa `01_Pianos`) **278 brushes `mesh`** con `t7_decal_signage_street_lines_white` (213 franjas azul/blanco de los 13 pianos con holgura suave sobre `mc_env_infield_concrete`/`mc_env_infield_grass`, 16 cuadros blancos de meta dejando el asfalto en los huecos oscuros y la parrilla real de 3 carriles: 2 líneas divisorias continuas + 15 cajones escalonados en `⊓` de `54×26 u.`, sin solapamientos). Sin colisión, no afecta al NavMesh. Re-ejecutar siempre tras regenerar `01_Suelo_Jugable` o `place_infield_surfaces.py`.
2c. `& $py tools\entorno\place_infield_surfaces.py` → *(15/16-dic)* **césped/hormigón interior y karts destruidos**: genera `mc_env_infield_grass.XMODEL_BIN` (`t7_dirt_grassy_forest_ground`, `+0.95 u.`) y `mc_env_infield_concrete.XMODEL_BIN` (`t7_concrete_bare_weathered_01`, `+0.85 u.`) con subdivisión adaptativa, corte recto en el triángulo central y remate en esquina SW bajo neumáticos/valla; coloca 5 `mc_prop_kart_destroyed` alineados a la pendiente + 5 `script_struct` `kart_engine_fx` en `BEGIN/END_AUTO_MONTECALO_INFIELD` (vista previa en `tools/entorno/infield_preview.png`).
2d. `& $py tools\entorno\place_door3_stairs.py` → *(15-dic)* **escalera metálica en Puerta 3**: inserta 28 brushes (`BEGIN/END_AUTO_MONTECALO_DOOR3_STAIRS`, capa `04_Entorno_Nativo`) cubriendo el desnivel entre `curva_sur_zone` y `recta_meta_zone` y reubica de forma idempotente la barrera `debris_3` (4 sacos + clip) al pie de la escalera (`d = -26 u.`). Ejecutar después de `gen_fase2.py`.
3. `& $py tools\fase2\cut_barriers.py` → abre los huecos de las puertas 3 y 6 y el del guardarrail del Bar en los modelos de barrera (`tyres_west`, `plastic_*`, `fence_a`, `props_guardrails`) y, con `strip_materials` de `fase2_config.json`, **quita la malla y los postes metálicos** de `mc_barr_fence_a/b/c` (valla de madera, 13-dic). Guarda los originales en `Documentos\zm_montecalo_backups\model_originals` y siempre corta a partir de ellos. *Ojo:* el `mc_barr_plastic_curves` del repo (de Jano) no coincide con el que sale del original: si el script lo cambia, restaurarlo con `git checkout` y copiarlo a la raíz de BO3 (la versión del repo ya trae quitados los tramos de la valla a media altura).
3b. `& $py tools\entorno\gen_fence_wood.py` → *(13-dic)* **valla de tablones de madera** en todo el perímetro: lee los postes de las vallas originales, deja libres los huecos `breach` (3 ventanas sur y puerta 6), escribe `mc_env_fence_wood_a/b/c` en `model_export\zm_montecalo\05_entorno\` (sin Blender: `tools/entorno/xbin_write.py`), 3 texturas `.tif` en `texture_assets\zm_montecalo\`, el modelo `mc_env_fence_window`, el GDT y 6 `misc_model` (3 vallas + 3 ventanas; bloque `BEGIN/END_AUTO_MONTECALO_FENCE_WOOD`, capa `03_Barreras`). Medidas y estilo en `tools/entorno/fence_wood_config.json`. Opciones `--dry-run`, `--no-map`, `--obj <carpeta>` (vista previa en metros). *(24-dic)* Las alturas se miden desde el suelo jugable (`heights`), así que hay que repetirlo si cambia el terreno. Después: `gdtdb /update` y el paso 4.
3b-bis. `& $py tools\entorno\gen_fence_low.py` → *(24-dic)* **valla de madera a media altura con barrera azul paralela**: quita de `mc_barr_plastic_curves` los tramos `remove_axes` de `tools/entorno/fence_low_config.json`, escribe `mc_env_fence_low` (tablones a 46 u., postes a 57-62 u., un hilo de espino y barrera azul corrugada `mc_mat_plastic_blue` de 12 u. paralela por el lado pista en ambos tramos), su entrada del GDT, su `misc_model` (bloque `BEGIN/END_AUTO_MONTECALO_FENCE_LOW`, capa `03_Barreras`) y cambia solo los clips afectados. Repetirlo si cambia el terreno. Opción `--dry-run`. Después: `gdtdb /update`.
3c. `& $py tools\fase2\place_fence_windows.py` → *(24-dic)* lleva las 3 ventanas de zombis al plano de la valla (`fence_shift` en `fase2_config.json`): 12 clips de marco, 3 prefabs y 3 risers. Solo toca esas líneas; `gen_fase2.py` usa las mismas medidas. Opción `--dry-run`.
3d. `& $py tools\entorno\gen_paddock_tents.py` → *(24-dic)* **boxes viejos**: genera `mc_bldg_box_west/east`, `mc_env_box_crates`, sus texturas `mc_img_box_*` en `texture_assets\zm_montecalo\` (no van en Git) y el GDT; tarda unos dos minutos y medio. Comprueba que nada baje de `z 306` sobre el hueco de Double Tap 2 (ejes de la carpa: `S 618..702`, `T -90..-33`). Con `--only-textures` solo genera las texturas. Los clips de las carpas de la Fase 1 siguen valiendo, porque las paredes no se mueven.
3e. `& $py tools\entorno\place_box_crates.py` → *(24-dic)* coloca las cajas y 4 clips (bloques `BEGIN/END_AUTO_MONTECALO_BOX_CRATES_WORLD/ENTS`). Opciones `--map` y `--dry-run`.
4. `& $py tools\fase1\gen_fase1_clips.py` → clips de barreras, carpas y puente (`metal_clip_catwalk` en tablero/rampas del puente para pisadas metálicas y `metal_clip` en barandillas/pilar; filtra automáticamente celdas enterradas `<= ground_z + 2.5` para evitar paredes invisibles en barreras bajas como `mc_barr_plastic_blocks` en `curva_sur`; deja vista previa en `tools/fase1/fase1_clips_preview.png`). Opciones: `--dry-run`, `--bridge walkable|blocked`, `--map`, `--model-dir`.
5. ~~`gen_fase1_base.py`~~ → **ya no se ejecuta**: era la colocación provisional de la Fase 1 y ahora se para sola si ve la Fase 2 en el `.map`.
6. `& $py tools\fase2\gen_fase2.py` → puerta sur del Bar, comprobación de fugas entre zonas, volúmenes, sellos, 7 escombros, perks, PaP, cajas, wallbuys y spawners. Todo sale de `tools/fase2/fase2_config.json`. Opción `--dry-run`. Si detecta que dos zonas se tocan sin puerta, **no escribe nada** y deja el dibujo en `tools/fase2/fase2_zonas.png`.
7. `& $py tools\fase2\gen_lighting.py` → farolas cálidas (`1.0 0.80 0.54`, solo fuera de la pista), focos cálidos en Bar/carpas/puente y sincronización `worldspawn`/`volume_sun` (`zm_factory`). Todo en `fase2_config.json` → `lighting`. No toca la luz interior del Bar (la lleva `gen_bar_interior.py`). Opción `--dry-run`.
7a0. `& $py tools\entorno\place_circuit_props.py` → *(22-dic)* **lonas del kartódromo** (bloques `BEGIN/END_AUTO_MONTECALO_CIRCUIT_PROPS_WORLD/ENTS`). Posiciones, clips y luz en `tools/entorno/circuit_props_config.json`. Opción `--dry-run`; no escribe si alguna zona o puerta deja de estar bien. Los modelos y texturas los genera `& $py tools\blender\gen_circuit_props.py` (Blender): los XMODEL_BIN están en el repo y las 8 texturas `.tif` las crea `build_and_deploy.ps1` si faltan. La dirección de la flecha de cada cartel de zona va en el modelo (`ARROW_RIGHT` en `circuit_paint.py`): si se vuelve a colocar alguno, comprobarla.
7a1. `uv run --offline --with numpy python tools/entorno/gen_vista.py` → *(24-dic)* **fondo real (LiDAR)**: relieve, árboles y nacional alrededor del circuito, y caja de cielo. Bloque `BEGIN/END_AUTO_MONTECALO_VISTA_ENTS`. Opciones `--dry-run` y `--no-bo3`. **Repetir tras regenerar `01_Suelo_Jugable`**: el relieve arranca en la cota de su borde.
7a. `& $py tools\entorno\gen_road_puddles_fx.py` → *(issue #33, 16-dic)* **charcos, líneas blancas, escapatorias realistas, probes locales y FX ambientales**: genera 61 decals `mesh` conformados + 84 cintas de líneas blancas (`t7_decal_signage_street_lines_white`, `Signage - Old`) + 7 clips NavMesh (5 karts destruidos, 1 kart volcado y cajas/sacos Z1) + cilindro de bengala (`BEGIN/END_AUTO_MONTECALO_PUDDLES_WORLD`), 41 microdetalles de margen, 76 mechones 3D de hierba, escena de escapatoria Z1 (kart volcado, cajas de armas, sacos, extintor, bengala roja con luz), 4 `reflection_probe` locales y 34 `montecalo_ambient_fx` (`BEGIN/END_AUTO_MONTECALO_PUDDLES_ENTS`, capa `04_Charcos_FX`). Ejecutar después de `place_infield_surfaces.py` y `gen_lighting.py`. Opción `--dry-run`.
7a1. `& $py tools\entorno\place_ambientacion.py --map <ruta del .map>` → *(24-dic)* **ambientación zombies** (capa `14_Ambientacion`): tumba los neumáticos que estén de pie y coloca props, clips, manchas y FX de `tools/entorno/ambientacion_config.json`. Opción `--dry-run`; no escribe si algo pisa un spawn, perk, puerta, ventana, caja o barrera baja, o si una zona deja de estar bien. **Ejecutarlo siempre después de `gen_start_zone_props.py` y `gen_road_puddles_fx.py`**, que vuelven a dejar sus neumáticos de pie. Los modelos los genera `& $py tools\entorno\gen_ambientacion_models.py` (garrafa y botella rota, sin texturas nuevas; los XMODEL_BIN están en el repo).
7a1-b. `uv run --offline --with numpy python tools/entorno/place_giant_f1.py` → *(24-dic)* **Fase 1 estilo *The Giant***: 199 `mesh` decals (65 cintas curvas de goma/frenada de 2 ruedas en los 13 ápices/meta/carretera, grietas, blends de grava/barro/papeles, drenajes, bandas de precaución, zócalos/escorrentías/moho en fachadas del Bar y casetas de perks, y 4 rastros de sangre) + 19 `misc_volume_decal` (`BEGIN/END_AUTO_MONTECALO_GIANT_F1_WORLD/ENTS`). Sin colisión.
7a1-c. `uv run --offline --with numpy python tools/entorno/place_giant_f2.py` → *(24-dic)* **Fase 2 estilo *The Giant***: 138 props 3D en bordes/esquinas/muros (micro-escombros, cristales rotos, palés/madera/sacos, bajantes/conductos/cajas eléctricas/tablón en Bar/perks/puente, mobiliario de taller oxidado en boxes y 8 tramos de `p7_barbed_wire`, bloque `BEGIN/END_AUTO_MONTECALO_GIANT_F2_ENTS`). La estantería de la carpa este va en `S=453`: no poner nada en la pared norte entre `S=498` y `S=562`, que es el sitio del interruptor.
7a1-d. `uv run --offline --with numpy python tools/entorno/place_giant_f3.py` → *(24-dic)* **Fase 3 estilo *The Giant***: 33 FX `montecalo_ambient_fx` (goteras en huecos del falso techo, motas bajo plafones/focos, polvo cayendo, chispas eléctricas, parpadeo de fuego en bidones/hoguera, brasas, ceniza, humo) + 15 `FXAnim` (papeles al viento, cadenas colgando y cable chispeando; bloque `BEGIN/END_AUTO_MONTECALO_GIANT_F3_ENTS`).
7a1-e. `uv run --offline --with numpy python tools/entorno/place_giant_f4.py` → *(24-dic)* **Fase 4 estilo *The Giant***: +12 `reflection_probe` locales rectangulares (`BEGIN/END_AUTO_MONTECALO_GIANT_F4_ENTS`, capa `07_Iluminacion`: 5 interiores + 7 exteriores = 17 probes en total). Requiere re-hornear con `-ledSilent +low +localprobes`.
7a1-f. `uv run --offline --with numpy python tools/entorno/place_giant_f5.py` → *(24-dic)* **mejoras de The Giant** (bloque `BEGIN/END_AUTO_MONTECALO_GIANT_F5`, capa `15_Mejoras_Giant`). **Siempre el último**, después de Fase 2, 3 y `gen_lighting.py`: busca sitio libre alrededor de lo que ya hay. Los sitios se cambian en las tablas del principio del script. Opciones `--dry-run`, `--map` y `--png <dibujo>`.
7a2. `python tools\entorno\gen_loading_screen.py <imagen_origen>` → *(17-dic)* **pantalla de carga Zombies BO3**: genera `zone/loadingimage.png` (`1920×1080` 24-bit RGB), `zone/previewimage.png` (`600×340` 24-bit RGB), `zone/workshop.json` y `zone/video/zm_montecalo_load.mkv` (`H.264 Main@4.0` remuxado a cabecera EBML `Lavf57` sin `CRC32` ni bloque `Colour`, compatible con el demuxer 2015 de BO3). Desplegar con `.\tools\build_and_deploy.ps1 -Deploy` y probar menú con `-LaunchMenu`.
7b. `& $py tools\fase2\gen_window_fill.py` → *(Fase 2.7, 13-dic; **desde la valla de madera `window_fills` está vacío y el bloque queda vacío**: la valla nueva llega hasta el marco de cada ventana)* tapa con paneles de tablones (`core_wood_dark`) los huecos triangulares que `cut_barriers.py` deja a los lados de las 3 ventanas sur. Ejecutar **después** de `gen_fase2.py` (necesita los marcos de las ventanas). Medidas en `fase2_config.json` → `window_fills`. Opción `--dry-run`.
8. `& $py tools\fase2\hide_helper_layers.py` → oculta en Radiant (solo a la vista, se siguen compilando) las capas 01 (clips), 06 (zonas) y 08 (volúmenes técnicos), que tapan la cámara con brushes rojos "VOLUME". Con `--show` vuelven a verse. **Cerrar Radiant sin guardar antes.**

7. *(Fase 3.1, **aplicado al `.map` el 13-dic**, compilado, iluminado y linkeado; falta probar en partida)* `& $py tools\fase3\gen_fase3_1.py` → 3 cristales de Éter (torre de vigilancia y compuerta del PaP desactivadas en el config). Todo sale de `tools/fase3/fase3_1_config.json` (cristal provisional: roca `p7_sin_rock_park_01_cluster_a`). Opción `--dry-run`. Deja el dibujo en `tools/fase3/fase3_1_preview.png`. Pasos completos en `docs/FASE3_1_GUIA.md`.
8. *(Fase 3.2, **aplicado al `.map` el 13-dic**, compilado; falta iluminar, linkear y probar en partida)* `& $py tools\fase3\gen_fase3_2.py` → trampa de la chicane y terminal de Desafíos. Todo sale de `tools/fase3/fase3_2_config.json`. Opción `--dry-run`. Se puede ejecutar antes o después de `gen_fase3_1.py` (Issue #15); no dependen el uno del otro.
9. *(Fase 3.3, **aplicado al `.map` el 13-dic**, compilado; falta iluminar, linkear y probar en partida)* `& $py tools\fase3\gen_fase3_3.py` → extracción en helicóptero en `carretera_heli_zone`: helicóptero estrellado (graybox), radio de la extracción, zona de aterrizaje y helicóptero de rescate. Todo sale de `tools/fase3/fase3_3_config.json`. Opción `--dry-run`. Deja el dibujo en `tools/fase3/fase3_3_preview.png`. Pasos completos en `docs/FASE3_3_GUIA.md`. Independiente de la Fase 3.1 (se pueden aplicar en cualquier orden).

Cada script reescribe solo su bloque (`BEGIN_/END_AUTO_MONTECALO_*`) o las entidades que identifica por `guid`, así que se pueden repetir sin duplicar nada. Antes de tocar el `.map`, copia de seguridad en `Documentos\zm_montecalo_backups`.

---

## 3. Cielo, sol e iluminación

| Elemento | Valor |
| :--- | :--- |
| `worldspawn` `skyboxmodel` / exposición | `skybox_zm_factory`, `ssi zm_factory` (sin `wsi default_day`), `evauto 1`, `evmin 2.5`, `evmax 3.5`, `evcmp 2.5`, `secondsLerpToDarker/Lighter 1` |
| `worldspawn` color y cielo *(24-dic)* | `bloom`, `vcolor` = `zm_factory`, `vsky` = `zm_factory_lightning_ukko`, `lutmaterial` = `luts_t7_zm_factory`, `fogtime 1` (los escribe `gen_lighting.py`) |
| `volume_sun` `ssi` | `ssi` y `ssi1`..`ssi4` = `zm_factory` (imprescindible porque `zm_usermap.gsc` llama a `util::set_lighting_state(1)` → `ssi2`) |
| Caja de cielo | 6 brushes `sky` en `-22528..22912, -24064..21504, -1280..7168` *(ampliada el 24-dic para el fondo real; antes `-3164..3364, -2864..964, -320..1264`)*. Los límites salen de `tools/entorno/vista_config.json` |
| `volume_sun`, `umbra_volume`, `volume_fpstool` | `-2250..3150, -2650..750, -128..1024` (el volumen gigante de `start_zone` se quitó en la Fase 2) |
| `reflection_probe` | 1 global en caja (`box 1`: `150 -1000 300`, `radius 2048`, `in_play_space 0`) + 4 exteriores base (`gen_road_puddles_fx.py`) + **12 locales rectangulares (`place_giant_f4.py`, 17 en total)**: 5 de interior ajustadas (`bar_salon`, `bar_bano`, `pap_cabin`, `box_west`, `box_east`) y 7 exteriores (`bar_terrace`, `bridge_area`, `recta_meta`, `recta_sur`, `curva_oeste`, `recta_norte`, `carretera_este`) |

**Fondo real (24-dic):** el mapa está a escala 1:1 y girado 90° respecto al mundo (el `+X` del mapa es el norte real y el `+Y`, el oeste). Hasta 300 m el relieve y los árboles están en su sitio exacto; más lejos se acercan y se reducen a la vez para verse con el mismo ángulo desde la pista. `volume_sun`, `umbra_volume` y `volume_fpstool` **no se han ampliado**: en los ejemplos de Treyarch, `umbra_volume` y `volume_fpstool` tampoco cubren el fondo (`mp_combine.map`), y en `zm_giant` el `volume_sun` tampoco llega a él. Si el fondo saliera negro del todo, el plan B es ampliar `volume_sun` hasta los límites del fondo con `grid_density 64`, como hace `mp_combine`.

**Por qué el cielo del bosque no:** `cp_mi_cairo_infection_bastogne_night` (Infection) está en `ssi.gdt`, pero su modelo `skybox_infection_bastogne_night` no viene en los Mod Tools y el Linker falla con `xmodel ... is missing`. Lo mismo pasa con `skybox_default_night`. El único cielo nocturno con modelo disponible es `skybox_zm_factory`.

**Causa del parpadeo negro/amarillo del cielo (resuelta):** el mapa nunca llegó a iluminarse. El `reflection_probe` del template (caja de 144 u. en `4 4 132`) daba **`Invalid Setup`** al exportar la luz, el Light se cancelaba (`LED Export Canceled`) y el juego cargaba un BSP sin datos de luz. Con el probe en caja que cubre el circuito, el Light termina y genera `share/raw/maps/zm/zm_montecalo.led`.

**Iluminación exterior (calibrada a `zm_giant` / `zm_factory`, rediseñada el 2026-12-15 según la foto real del circuito, 100 % fuentes físicas sin luces flotantes):** `tools/entorno/gen_farolas.py` genera los 4 XModels en `05_entorno` (`mc_env_farola_on`, `mc_env_farola_off`, `mc_env_foco_led_on`, `mc_env_foco_puente_on`) + 4 texturas `.tif` integradas en `build_and_deploy.ps1` + material emisivo `mc_mat_farola_led_on` (`lit_emissive`, `scaleRGB 7`). `gen_lighting.py` (con `fase2_config.json`) distribuye:
- **14 farolas perimetrales reales** (mástil galvanizado recto + refuerzo inferior + brazo inclinado + proyector LED rectangular) siguiendo el circuito real (4 curva oeste, 4 recta norte + 1 carretera NE, 5 recta sur): **8 activas** (`mc_env_farola_on` + `PRIMARY_SPOT` justo bajo el panel LED, `_color 0.82 0.90 1`, `9.9 stops`, radio `680`, `fov 114/45`) y **6 apagadas** (`mc_env_farola_off`, cristal oscuro sin entidad `light`) para crear contraste y penumbra entre curvas.
- **5 proyectores LED anclados** (`mc_env_foco_led_on` + `PRIMARY_SPOT`): 2 a ras de la fachada sur del Bar (`8.7 stops`, radio `380`, `0.86 0.90 0.94`) y 3 en los aleros reales de las carpas (`8.6 stops`, radio `380`, `0.80 0.88 0.96`).
- **2 postes compactos de barandilla** (`mc_env_foco_puente_on` + `PRIMARY_SPOT`) montados en la barandilla norte del puente (`8.5 stops`, radio `350`, `0.80 0.88 0.96`).
- **0 rellenos lunares invisibles** (`fill_enabled: false`): toda la luz del mapa emana de una luminaria física visible con panel LED emisivo; la penumbra nocturna la aporta únicamente el cielo/luna de `zm_factory`. Todas las luces usan `falloffdistance 12`, `bulbRadius 0.01`, sin `culling_cutoff`/`culling_falloff`, sin sombras (`spawnflags 84`) y con `worldspawn`/`volume_sun` sincronizados a `zm_factory`.

**Niebla (24-dic):** bancos 1 (normal) y 2 (Luna de Sangre) definidos en `volume_worldfog` y `volume_litfog` por `place_giant_f5.py`. Sin probar en partida.

**Electricidad:** el estado de luz inicial es el 2 (`set_lighting_state( 1 )`) y al dar la corriente pasa al 1. Las farolas con `"power": true` en `fase2_config.json` solo lucen en el estado 1.

---

## 4. Sala de pruebas del template

- **Quitado:** 14 brushes (`script_wall` + suelo `script_floor_ceiling` de 3072×3072 en z=0) alrededor de `0,0,0`, y el prefab `barricade_reciever_wood` (era una ventana de barricada sin pared).
- **Conservado y recolocado** (ver §5): spawner de zombis, risers, `dog_location`, intermission, perks, PaP, caja, escopeta e interruptor.

---

## 5. Zonas y entidades jugables (Fase 2)

Plano: `docs/img/fase2_zonas_final.png` (azul `start_zone`, naranja `recta_meta_zone`, verde `curva_sur_zone`, morado `paddock_central_zone`, amarillo `carretera_heli_zone`; blanco = escombros, rojo = sellos). Todas las coordenadas salen de `tools/fase2/fase2_config.json`.

### Zonas

| Zona | Qué abarca | Volumen |
| :--- | :--- | :--- |
| `start_zone` | Spawn interior del Bar, terraza sur y tablero del puente inclinado (cerrada al sur por la valla + 3 barricadas reparables y al este por el sello `s3`) | 43 brushes `volume` + rodajas siguiendo la pendiente del puente (`u = -300..+488`) |
| `recta_meta_zone` | La recta norte (paralela a la carretera) y la esquina noroeste | 52 brushes |
| `curva_sur_zone` | Las curvas oeste y la banda sur (Juggernog) | 35 brushes |
| `paddock_central_zone` | El centro: carpas, PaP, interruptor | 43 brushes; bajo el tablero del puente termina bajo la pendiente (`deck_z - 24`) |
| `carretera_heli_zone` | Fuera de la valla norte (carretera y helicóptero) | 27 brushes |
| `pap_cabin_zone` *(22-dic)* | Cabina de Dirección de Carrera (PaP) encima del Bar | 1 `info_volume` sin `target` (0 spawners), adyacente `always_on` a `start_zone` |

Cada zona es **un** `info_volume` (`targetname` = zona, `script_noteworthy player_volume`, `target <zona>_spawners`) hecho de muchas cajas de 32 u. que siguen el área de la zona, desde suelo−64 hasta suelo+320.

### Escombros comprables (`zombie_debris`)

Cada uno es un `trigger_use` (`targetname zombie_debris`, `zombie_cost`, `script_flag`) + un `script_brushmodel` de clip (`script_noteworthy clip`, se borra al comprar) + un muro de **sacos terreros** `p7_sandbag_stack_44_middle` (una fila que cubre todo el hueco; el lado largo sigue la puerta para que el frente se vea desde los dos lados; elección de Álvaro 2026-12-13) cuyas piezas salen volando hacia un `script_struct`. Estilo en `fase2_config.json` → `debris_style`. La antigua **Puerta 7** del puente se sustituyó por **compuertas eléctricas `bridge_power_gate`** en ambos extremos (`u = -495` oeste y `u = +488` este) que bajan automáticamente al activar `power_on` (ver `RADIANT_CHECKLIST.md` §3).

| # | Une | `script_flag` | Precio | Dónde |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `start_zone` ↔ `curva_sur_zone` | `enter_curva_sur` | 750 | Pista sur, `x 800`, `y -1594..-1830` |
| 2 | `start_zone` ↔ `recta_meta_zone` | `enter_recta_meta` | 750 | Pista norte, `x 1250`, `y -612..-896` |
| 3 | `curva_sur_zone` ↔ `recta_meta_zone` | `enter_curva_recta_link` | 1000 | Hueco en el muro de neumáticos diagonal, `(-1611,-1118)–(-1489,-1186)` |
| 4 | `curva_sur_zone` ↔ `paddock_central_zone` | `enter_paddock_from_curva` | 1250 | `(-267,-1506)–(-205,-1816)` |
| 5 | `recta_meta_zone` ↔ `paddock_central_zone` | `enter_paddock_from_recta` | 1250 | `x -700`, `y -1314..-1566` |
| 6 | `recta_meta_zone` ↔ `carretera_heli_zone` | `enter_carretera_heli` | 1500 | Hueco en la valla norte, `(291,-340)–(445,-371)` |
| *(Puente)* | `start_zone` ↔ `paddock_central_zone` | `enter_paddock_from_bridge` | `power_on` | Compuertas eléctricas `mc_env_bridge_gate` (`bridge_power_gate`) en ambos extremos (`u = −495` z=184 y `u = +488` z=219) |

### Perks, caja, armas e interruptor

| Entidad | Zona | Posición (x y) | Notas |
| :--- | :--- | :--- | :--- |
| Spawns de jugador (8) + `info_player_start` | `start_zone` | 1556 -1335 | Sin cambios (junto al Bar). |
| Quick Revive | `start_zone` | 2067.2 -818.7 (z 222, yaw 348.16) | **Reubicada 2026-12-18:** nicho de la pared norte **dentro del Bar** (ver §Bar). Posición fija (`fixed_pos` en `fase2_config.json`): ni `gen_fase2.py` ni `place_perk_nooks.py` la mueven. |
| Escopeta de pared | `start_zone` | pared sur del Bar, al 57 % | Movida para dejar sitio a la puerta sur. |
| Juggernog | `curva_sur_zone` | -2028.1 -1629.7 | Caseta de madera contra la valla oeste, junto a la lona publicitaria. |
| Subfusil de pared (`smg_standard`) | `curva_sur_zone` | -1364 -1764 | Pegado a una barrera. |
| Fusil de pared (`ar_standard`) | `curva_sur_zone` | -1716 -1916 | Pegado a una barrera. |
| Speed Cola | `recta_meta_zone` | 131.6 -366.2 | Caseta de madera contra la valla norte, al oeste de la puerta 6. |
| **Stamin-Up** | `recta_meta_zone` | -1173.8 -203.1 | Prefab `vending_marathon_struct`. Caseta de madera contra la valla norte, lado oeste. |
| Double Tap 2 | `paddock_central_zone` | 739.6 -1164.9 | Dentro de la carpa este, de espaldas a la lona sur (módulo sin rotos), sobre una tarima. |
| Pack-a-Punch | `pap_cabin_zone` | 2082.71 -983.36 (z 374, yaw 348.16) | **Reubicado 2026-12-22:** dentro de la Cabina de Dirección de Carrera encima del Bar; accesible por teletransporte de doble enlace (carpa oeste ↔ Bar). Sin `pap_gate`. |
| Interruptor de electricidad | `paddock_central_zone` | 644 -975 (z 167.5, yaw 348.5) | **Reubicado 2026-12-18:** dentro de `mc_bldg_box_east`, pegado a la pared interior norte (entre dos patas) mirando al pasillo. |
| Caja misteriosa `start_chest` | `paddock_central_zone` | 684 -1324 | **Caja real** (`zbarrier_zmcore_MagicBox` + struct `treasure_chest_use`). El prefab de bloques de hormigón queda debajo. |
| Caja `chest_curva` | `curva_sur_zone` | -1100 -1852 | Para cuando la caja se mueva / Fire Sale. |
| Caja `chest_recta` | `recta_meta_zone` | -1500 -452 | Ídem. |
| Caja `chest_carretera` *(24-dic)* | `carretera_heli_zone` | -1692 116 | Ídem (`place_giant_f5.py`). |
| Granada `frag_grenade` *(24-dic)* | `start_zone` (dentro del Bar) | 2284 -1012 | `place_giant_f5.py`. |
| Subfusil `smg_fastfire` *(24-dic)* | `recta_meta_zone` | -652 -236 | Ídem, valla norte. |
| Fusil `ar_longburst` *(24-dic)* | `paddock_central_zone` | 436 -956 | Ídem, lona norte de las carpas. No usar `ar_cqb`: su dibujo de tiza no viene en las Mod Tools. |
| Fusil `ar_marksman` *(24-dic)* | `carretera_heli_zone` | -604 -124 | Ídem, valla norte por fuera. |

**Perks integradas en vallas y lonas (2026-12-24):** la recolocación del 16-dic medía contra los clips invisibles, más anchos que la valla, y dejaba las máquinas a 1–3 m de ella o detrás de un simple bordillo, con la trasera a la vista. Ahora `tools/fase2/place_perk_nooks.py` las apoya en la malla visible y levanta alrededor de Juggernog, Speed Cola y Stamin-Up una caseta (fondo, laterales, dintel rojo y techo de chapa; bloque `PERK_NOOKS`, capa `06_Fase2_Zonas`, 46 brushes con las tarimas). Las posiciones salen de `"nook"` en `fase2_config.json`. Orden: `gen_fase2.py` → `place_perk_nooks.py`; repetirlo también si se mueve la valla. Sustituye a `move_perks.py`.

**Por qué la caja no funcionaba:** el prefab `buyable_magic_box_start` solo trae los bloques de hormigón; la caja de verdad es un `zbarrier_zmcore_MagicBox` con `script_noteworthy <nombre>_zbarrier` más un struct `treasure_chest_use` con `script_noteworthy <nombre>` en el mismo sitio (patrón de `zm_giant`).

### Spawners

`script_struct` con `targetname <zona>_spawners`: `riser_location` (+ `script_string find_flesh`) para zombis y `dog_location` para perros. Se reparten lo más separados posible, lejos de las puertas, las perks y el spawn de jugadores.

| Zona | Risers | Perros | Notas |
| :--- | :--- | :--- | :--- |
| `start_zone` | 4 interiores + 3 exteriores (barricadas) | 3 | Los 3 risers exteriores (`script_string start_south_barricades`) están 90 u. tras las 3 barricadas reparables (`barricade_reciever_wood.map`) de la valla sur. |
| `recta_meta_zone` | 6 | 3 | |
| `curva_sur_zone` | 8 | 3 | |
| `paddock_central_zone` | 6 | 3 | |
| `carretera_heli_zone` | 5 | 2 | |

Plantillas (una para todo el mapa): `actor_spawner_zm_factory_zombie` en 929 -375 y el nuevo `actor_spawner_zm_factory_zombie_dog` (`script_noteworthy zombie_dog_spawner`, `targetname special_dog_spawner`) junto al spawn de jugadores. Las rondas de perros ya están activadas en `_zm_montecalo_rounds.gsc`.

| Otros | Posición | |
| :--- | :--- | :--- |
| `intermission` | 1000 -1650 520 → mira al Bar | Cámara de fin de partida. |
| `intermission_b` | 2750 -450 500 → mira al puente y al Paddock | |

Orientación de los prefabs (deducida de la sala del template): perks y Quick Revive `yaw = frente + 90`; caja `yaw = frente - 90`; PaP `yaw = frente + 180`; escopeta de pared `yaw = frente - 90`; interruptor `yaw = frente + 90`.

---

## 6. Colisiones (Fase 1 + Fase 2.5)

`tools/fase1/gen_fase1_clips.py` lee los triángulos reales de cada `.XMODEL_BIN`, los proyecta en planta (celdas de 8 u.) y los convierte en prismas `clip` orientados que siguen las curvas (`FILL = 0.78`, `MIN_LONG = 28`, `PAD = 1`, `TOP_EXTRA = 48` en Fase 2.5 para eliminar los bloques invisibles en esquinas y vallas).

| Modelo | Clips | Notas |
| :--- | :--- | :--- |
| `mc_bldg_box_west` / `mc_bldg_box_east` | 33 / 49 | Elevadas **+32 u.** (`tools/entorno/raise_paddock_tents.py`, pies en suelo y ~111–115 u. libres bajo cenefas). Clips filtrados respecto al suelo local (`zmin <= gz + 45`): **sin clips aéreos bloqueando el paso interior** (solo patas y lonas laterales). |
| Barreras (`tyres_*`, `plastic_*`, `fence_*` (solo muro de hormigón), `props_guardrails`) | 2225 |
| Valla de madera `mc_env_fence_wood_a/b/c` | 270 / 72 / 200 | Siguen los tablones, postes y espino (tope = punta del poste + 48 u., unas 175-185 u. sobre el suelo: no se salta). Huecos en las 3 ventanas sur y la puerta 6. | Solo dentro del muro perimetral. Las celdas que caen sobre las rampas del puente se omiten y las de debajo del tablero topan en `z = 281` para no bloquear las escaleras ni el tablero. |
| Valla a media altura `mc_env_fence_low` | 234 | Tablones a 46 u., postes a 57-62 u.; tope del clip a punta del poste + 48 u.: no se salta. Sustituye a los clips de `1WALL0` y `1WALL26`. |
| `mc_bldg_bridge` | 10 | **Transitable y recreado desde cero (`tools/entorno/gen_bridge.py`, 2026-12-18):** pendiente real `290 → 312 u.` (`u = -300..+320`, `7.5 u.` grosor, `85,2–107 u.` libres por debajo), escalera oeste (`u -495..-300`, z `184..290`), escalera este (`u 320..488`, z `312..219`), barandillas inclinadas de `44 u.` y pilar central (`u = 14`). **Malla oxidada** `mc_mat_bridge_mesh` (`lit_alphatest`), acero oxidado (`mc_mat_bridge_rust`), chapa lagrimada (`mc_mat_bridge_deck`), marco de cartel central vacío oxidado y aberturas laterales deformadas (barrotes doblados, tirantes partidos y malla rasgada). Cerrado en ambos extremos con `mc_env_bridge_gate` hasta activar `power_on`. |

**Accesos, sellos y pantalla de meta (Fase 2 + 2.5):**
- Las puertas 1, 2, 4 y 5 cortan la pista; las 3 y 6, el guardarrail del Bar y las 3 ventanas reparables de la valla sur se recortan con `cut_barriers.py` (importante sincronizar `model_export/zm_montecalo/03_barreras/*.XMODEL_BIN` con la raíz de BO3 tras un pull).
- Los sellos `s1` y `s2` (junto al pilar del puente) topan ahora en `z = 281` (nunca atraviesan el tablero) y llevan barreras de hormigón visuales `p7_barricade_concrete_modular_01`. El sello `s3` cierra con el mismo modelo el boquete al este de la valla sur (`X 2735..2960`).
- **Huecos laterales de las 3 ventanas sur (Fase 2.7, 13-dic) — sustituido por la valla de madera el mismo día (el bloque `WINDOW_FILL` queda vacío):** la malla de `mc_barr_fence_c` tiene triángulos muy grandes y `cut_barriers.py` quita triángulos enteros, así que al abrir cada ventana desaparecía también valla a los lados del marco (hueco triangular desde el suelo al pasamanos, de 70–150 u.; el derecho de `barricade_south_1` cae bajo el arco de meta). `tools/fase2/gen_window_fill.py` añade a cada lado un panel de tablones `core_wood_dark` (`contents detail`, con colisión) en el plano real de la valla, a la altura de su pasamanos, con una junta hasta el poste del marco y un poste de remate. Bloque `BEGIN/END_AUTO_MONTECALO_WINDOW_FILL` dentro del worldspawn, capa `06_Fase2_Zonas`. Pendiente de probar en partida.
- **Pantalla / arco de meta (`mc_barr_props_guardrails`, `X 1315..1430, Y -1675..-1390`):** `cut_barriers.py` eleva visualmente la pantalla `+36 u.` (`Z 271 → 307`, ~113 u. libres sobre el suelo) y `gen_fase1_clips.py` ignora los triángulos aéreos (`zmin ≥ 255`) para conservar solo el clip de los dos postes laterales.

**NavMesh:** se genera con `cod2map64 -navmesh` (unos 16.700 triángulos de entrada). Importante: hay que lanzar `cod2map64.exe` **desde la carpeta `bin`**. Si no, sale `Unable to load navigation mesh generation settings` y el navmesh queda casi vacío (pasaba antes de la Fase 1).

---

## 7. Compilar, iluminar y linkear por línea de comandos

En este PC Mod Tools y juego están en la **misma** carpeta (`E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III`), así que no hace falta copiar la zone a ningún sitio.

```powershell
cd "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III\bin"
.\cod2map64.exe -platform pc -navmesh -navvolume -loadFrom "..\map_source\zm\zm_montecalo.map" "..\share\raw\maps\zm\zm_montecalo.d3dbsp"
.\radiant_modtools.exe -ledSilent +low +localprobes "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III\map_source\zm\zm_montecalo.map"
.\linker_modtools.exe -language english -modsource zm_montecalo
.\linker_modtools.exe -language spanish -modsource zm_montecalo
cd ..; .\BlackOps3.exe +set fs_game zm_montecalo +devmap zm_montecalo
```

- El Light (`-ledSilent`) termina en unos segundos y escribe `share\raw\maps\zm\zm_montecalo.led`. Al acabar, Radiant pregunta si guardar el mapa: **No**. Si aparece "Error Report", lo que salga en "Object Errors" es lo que hay que arreglar.
- Después de cambiar `ssi` o `skyboxmodel` hay que **volver a iluminar** antes de linkear: el `.led` guarda el cielo.
- Conocido: el Linker avisa de `unable to load file 'sound/zone//zm_montecalo.*.alias.sz'`, pero escribe igualmente los `.ff`/`.xpak` (ver la skill `bo3-linker-troubleshooting`).
- Aviso inofensivo: `Material 'jun_art_wood_plywood_dark03' is missing` sale del prefab estándar de la caja misteriosa.

---

## 8. Pendientes visuales (apuntados para otro día)

- **Cartel "Karting MonteCalo - Vimianzo, A Coruña" junto a la valla (arreglado 15-dic):** era `mc_bldg_cartel_cordon` (`X 1490..1684`, `Y -1645..-1584`). El XMODEL_BIN de Blender solo traía el marco (con todas las UV en un punto amarillo de la textura) y los postes; la lona no se exportó. `tools/entorno/fix_cartel_cordon.py` añade la lona por las dos caras con `mc_mat_cartel_cordon` (textura `mc_img_cartel_cordon_c.tif`, ya existente = `kartdetalle.jpg`). Idempotente. Hay que copiar el XMODEL_BIN a `<BO3>\model_export\zm_montecalo\02_edificios\`.
- **Modelos de luces de circuito** (torres de focos): hechos el 22-dic y retirados del mapa el 23-dic (PR 52): a Jano no le convencen en medio de la pista. Si se recuperan, será para sustituir a los focos exteriores actuales, no para añadir más, y mejorando antes el modelo y la luz.
- **Compilar en el PC de Álvaro (22-dic):** `cod2map64` se para porque en sus Mod Tools faltan 16 modelos nativos que el mapa ya usaba (`p7_chair_folding`, `p7_barrel_keg_beer_metal`, `p7_cai_table_cafe_01`, `p7_cai_umbrella_*`, `p7_sandbag_civilian_01/02`, `p7_3arc_park_trashcan`, `p7_clipboard_01_wpaper`…). Una copia sin ellos compila con NavMesh.
