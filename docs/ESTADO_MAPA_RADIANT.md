# Estado actual del `.map` en Radiant — `zm_montecalo`

Documento vivo: **cada cambio de diseño del mapa se apunta aquí** (y en el GDD / `RADIANT_CHECKLIST.md` si afecta a ellos), para que los dos sepamos qué hay en el `.map` sin tener que abrir Radiant.

Última actualización: 2026-12-15 (rama `feat/north-road-blockades`): ampliada la carretera perimetral norte-oeste (`carretera_heli_zone`) siguiendo la foto aérea/satélite de Karting Montecalo (`tools/entorno/gen_north_road.py` + `north_road_geom.py`). Terreno `01_Suelo_Jugable` ampliado a 180 Terrain Patches 17×17 (`X -2672..2944`, `Y -2432..448`, con talud arbolado exterior, skybox/volúmenes/`reflection_probe` ampliados), calzada `mc_env_north_road`, arcenes `mc_env_north_shoulder`, **pila altísima de 18 coches en 4 niveles (~6,2 m)** cerrando el extremo NE junto al Bar, **pila altísima de 87 troncos (~6,2 m, `mc_env_log_pile_west`)** cerrando el extremo Oeste/SO, 4 coches abandonados junto a la valla, 67 árboles/arbustos nativos en el talud, 58 brushes `clip` de contención y 3 farolas nuevas en la carretera (`11` activas + `6` apagadas).

---

## 1. Capas del `.map`

| Capa | Contenido | Cómo se genera |
| :--- | :--- | :--- |
| `000_Global/00_Graybox_Ref` (`hidden ignore`) | 4 XModels graybox del Bloque 1 (carretera, hierba, terreno: solo referencia, no se compilan) | `tools/blender/export_block1_graybox.py` |
| `000_Global/01_Pianos` *(15-dic)* | `mc_graybox_kerbs`: pianos azul/blanco del circuito (texturas `Retocado.png` / `Piano.dds` del Blender original). `origin 0 0 3.5` (`CLEARANCE = 1.6 u.`) para quedar por encima del terreno y del infield (sin colisión, se pisa el terreno); bloque `BEGIN/END_AUTO_MONTECALO_KERBS` | `tools/entorno/place_kerbs.py` |
| `000_Global/01_Infield` *(15-dic)* | `mc_env_infield_grass` (`t7_grass_lawn_medium_small_green_vibrant`, `+0.95 u.`) y `mc_env_infield_concrete` (`t7_concrete_bare_weathered_01`, `+0.85 u.`): superficies interiores de césped y hormigón conformadas con subdivisión adaptativa a `01_Suelo_Jugable` (sin colisión, `noCastShadow 1`), bloque `BEGIN/END_AUTO_MONTECALO_INFIELD` | `tools/entorno/place_infield_surfaces.py` |
| `000_Global/01_Suelo_Jugable` | 180 Terrain Patches 17×17 (122 asfalto + 27 césped + 31 bosque; malla 289×161, `UV_SCALE = 8.0`, inpainting armónico + talud arbolado exterior norte-oeste), `X -2672..2944`, `Y -2432..448` | `tools/blender/generate_playable_ground_and_clips.py` |
| `000_Global/01_Colisiones_Clip` | 5 clips base (4 muros perimetrales + cartel del cordón) **+ 3895 clips de barreras (Fase 1 + 2.5 + valla de madera) + 58 clips de carretera norte-oeste (talud exterior, pila de coches NE, pila de troncos Oeste y 4 coches aparcados)** | base: `generate_playable_ground_and_clips.py`; Fase 1/2.5: `tools/fase1/gen_fase1_clips.py`; carretera: `tools/entorno/gen_north_road.py` |
| `000_Global/02_Edificios` | `mc_bldg_cartel_bar`, `mc_bldg_cartel_cordon` (cartel de Vimianzo; lona añadida el 15-dic con `tools/entorno/fix_cartel_cordon.py`, ver §8), `mc_bldg_placa_montecalo`, `mc_bldg_bridge`, `mc_bldg_box_west`, `mc_bldg_box_east` | `export_block2_buildings.py` |
| `000_Global/03_Barreras` | 9 XModels de barreras (`BulletCollisionLOD None`: la colisión la dan los clips; recortados en puertas 3/6, Bar y 3 barricadas sur). **Desde el 13-dic, `mc_barr_fence_a/b/c` ya no tienen malla ni postes metálicos** (solo muro de hormigón y publicidad) + 3 XModels de **valla de tablones de madera** `mc_env_fence_wood_a/b/c` (norte, oeste, sur) | `export_block3_barriers.py` + `tools/fase2/cut_barriers.py`; valla: `tools/entorno/gen_fence_wood.py` |
| `000_Global/04_Entorno_Nativo` | Árboles, setos y neumáticos nativos + **carretera perimetral norte-oeste** (`mc_env_north_road`, `mc_env_north_shoulder`, pila altísima de **18 coches nativos** en NE, pila altísima de **87 troncos `mc_env_log_pile_west`** en Oeste/SO, 4 coches abandonados aparcados y 67 árboles/arbustos del talud, bloque `BEGIN/END_AUTO_MONTECALO_NORTH_ROAD_ENTS`) + **5 karts destruidos** (`mc_prop_kart_destroyed`) con `kart_engine_fx` + **escalera metálica Puerta 3** | a mano + `tools/entorno/gen_north_road.py` + `place_infield_surfaces.py` + `place_door3_stairs.py` |
| `000_Global/04_Charcos_FX` *(issue #33, 16-dic)* | **61 decals conformados** de charcos/asfalto húmedo/aceite/erosión tierra-césped + **84 cintas de líneas blancas de límite de pista** (`t7_decal_signage_street_lines_white`, extraídas de `mc_graybox_road_main`, `BEGIN/END_AUTO_MONTECALO_PUDDLES_WORLD`), **41 microdetalles de margen**, **76 mechones 3D de hierba**, **escena narrativa en escapatoria Z1** (`mc_prop_kart_overturned`, 3 cajas `p7_crate_wood_01*` + 2 sacos, extintor, bengala roja `8.4` stops, neumáticos) + **7 clips sólidos NavMesh** (5 karts destruidos + kart volcado + cajas Z1), **4 `reflection_probe` locales** y **34 `script_struct` `montecalo_ambient_fx`** | `tools/entorno/gen_road_puddles_fx.py` |
| `000_Global/05_Interior_Bar` | Edificio del Bar hecho con brushes nativos + interior rediseñado como el bar real (PR #29: barra en L al fondo, mural `mc_mat_bar_mural` con logo oficial, 2 TVs, 3 mesas con sillas junto a la cristalera, taburetes, nevera, 3 focos LED de techo, foco de pared `mc_env_foco_led_on` en muro norte y farol `p7_zm_der2_light_hurricane_lamp` en la repisa de bebidas) | `tools/bar_interior/gen_bar_interior.py` |
| `000_Global/06_Fase2_Zonas` | Volúmenes de las 5 zonas (`carretera_heli_zone` ampliada a toda la carretera norte-oeste con 8 risers y 3 perros), 3 sellos visuales (`s1`, `s2`, `s3`), 3 barricadas reparables en valla sur y 7 escombros | `tools/fase2/gen_fase2.py` |
| `000_Global/07_Iluminacion` | 17 farolas custom reales del circuito (`mc_env_farola_on/off`: 11 activas —incluidas 4 a lo largo de la carretera norte-oeste— + 6 apagadas para penumbra/contraste), 5 proyectores de pared/alero `mc_env_foco_led_on` (2 en fachada sur del Bar, 3 en aleros de carpas) y 2 postes de barandilla `mc_env_foco_puente_on` en el puente; **sin luces flotantes ni rellenos invisibles** | `tools/entorno/gen_farolas.py` + `tools/fase2/gen_lighting.py` |
| `000_Global/08_Volumenes_Tecnicos` | Brushes de `volume_sun`, `umbra_volume` y `volume_fpstool` | `tools/fase2/hide_helper_layers.py` |
| `000_Global/09_Fase3_Mecanicas` *(aplicado el 13-dic)* | 3 cristales `aether_crystal`, torre de vigilancia (brushes en el worldspawn) con foco `watchtower_spotlight` y compuerta `pap_gate` (clip + 8 barreras) | `tools/fase3/gen_fase3_1.py` |
| `000_Global/10_Fase3_Trampa_Trials` *(aplicado el 13-dic)* | Trampa eléctrica de la chicane (`chicane_trap_damage`, 2 paneles `chicane_trap_trigger`, 6 arcos `chicane_trap_arc`) + terminal de Desafíos (`montecalo_trial_terminal`) y zona "Control de curva" (`montecalo_trial_zone`) | `tools/fase3/gen_fase3_2.py` |
| `000_Global/11_Fase3_Extraccion` *(aplicado el 13-dic)* | Helicóptero estrellado de brushes + luz de fuego `heli_wreck_fire_light`, radio `heli_exfil_trigger`, zona de aterrizaje (`heli_exfil_land` + `heli_exfil_zone` + 4 sacos), helicóptero de rescate `heli_exfil_rescue`/`_rotor` aparcado en el cielo y marcadores `montecalo_fx_marker` (sus FX los enciende `_zm_montecalo_carretera.gsc` desde el 16-dic: no hacen falta exploders) | `tools/fase3/gen_fase3_3.py` |
| `000_Global/No Comp` (`hidden ignore`) | Actor `actor_zm_nuked_basic_01` del template (no se compila) | — |

**El modelo `mc_bldg_bar` ya NO está en el `.map`** (sigue en el GDT): el Bar es ahora de brushes (capa 05). Su `XMODEL_BIN` está restaurado al original. Si se reexporta el Bar desde Blender, no volver a colocarlo encima de los brushes.

### Bar (capa `05_Interior_Bar`)
- Paredes de 8 u. hacia fuera (chapa `t7_metal_corrugated_01` por fuera, yeso `core_plaster_light` por dentro), zócalo, techo a z=364 y tejado a z=372 con alero y vigas.
- Suelo interior a z=222. Puerta original en el lado noroeste (`x 1700–1764`, `y ≈ -752`), **pero da contra la valla norte** (neumáticos y `fence_a`), así que no sirve para entrar.
- **Puerta sur (Fase 2, decisión de Álvaro "abre el bar"):** hueco de 64 u. en la pared sur, a 40–104 u. de la esquina suroeste (junto a los spawns), con dintel a suelo+96. Además se abrió un hueco de unas 110 u. en el guardarrail que encerraba el Bar por el sur (`(1866,-1350)–(1975,-1322)`), porque el Bar y su explanada estaban rodeados de guardarraíles y la rampa este del puente. El Bar forma parte de `start_zone`.
- **Spawns iniciales dentro del Bar (2026-12-14):** `player_respawn_point` (`2143.6, -995.1, 224.0`) y los 8 `initial_spawn_points` (cuadrícula 4×2 en `s=180..372`, `t=155..219`, `z=224.0`) movidos al centro libre del interior del Bar (entre los taburetes de la barra y las mesas), mirando hacia la puerta sur.
- Cristalera de 6 paños (`com_glass_clear` + `glass_clip`) en la fachada oeste, 9 u. hacia dentro para quedar detrás del cartel.
- **Distribución interior (rediseño 2026-12-15, foto de referencia del Bar real de Karting Montecalo).** Coordenadas locales `(s, t)` de `gen_bar_interior.py` (`s` a lo largo de la pared sur desde la esquina SO, `t` hacia la pared norte; pared este en `s≈525.5`, pared norte en `t=371`):
  - **Barra en L al fondo (pared este):** tramo principal `s 436–456`, `t 60–296` + brazo hacia el oeste `s 344–436`, `t 276–296`. Cuerpo de chapa antideslizante `t7_metal_diamond_plate_worn`, encimera roja `t7_acrylic_red_flake` (z suelo+40..43, vuelo de 4 u.) y reposapiés cromado. Pasillo del camarero `s 460–503` abierto por el sur (`t<56`) y por el oeste del rincón norte, así que no hay callejón sin salida para el NavMesh.
  - **Detrás de la barra:** mueble bajo `s 503–523`, `t 24–318` (botellas, vasos, radio `p7_zm_der_radio_receiver`), nevera `p7_cai_fridge_metal_plant` en la esquina NE (`s 508`, `t 350`) y estantería oscura con dos baldas y botellas en la pared norte (`s 345–485`, `t 349–369`).
  - **Pared del fondo:** cara interior con el material custom `mc_mat_bar_mural` (damero blanco/negro + imagotipo oficial de Karting Montecalo `tools/bar_interior/assets/logo_karting_montecalo.png` sobre panel negro + lema "PURE RACE EXPERIENCE"; textura `mc_img_bar_mural_c.tif` de `tools/bar_interior/gen_bar_textures.py`; provisional, Álvaro quiere cambiarla por texturas del Blender original) y 2 pantallas `p7_consumer_grade_monitor_wall_medium` a suelo+92 (`t 55` y `t 300`). Si el logo sale desplazado, en Radiant seleccionar esa cara y pulsar **Fit** en el Surface Inspector.
  - **6 taburetes** `p7_barstool_modern_02_red`: 4 frente al tramo principal (`s 414`, `t 85–220`, cada 45 u.) y 2 frente al brazo (`t 252`).
  - **3 mesas blancas junto a la cristalera** (tablero `t7_metal_painted_clean_white` alineado con el cristal, a 45 u. de él, al 22/39/56 % de su longitud) con 2 sillas `p7_chair_wood_fancy_01` cada una, en el lado de dentro y mirando al circuito. Las puertas sur (`s 40–104`) y noroeste quedan libres, igual que el centro (spawns).
  - **Suelo** de cemento sellado oscuro con franjas de chapa (`t7_metal_diamond_plate_worn`, 0,5 u.) delante de la barra y en el pasillo del camarero. **Vigas rojas** (`t7_acrylic_red_flake`) en `s = 60, 190, 320, 410`. Papelera `p7_trashcan_metal_modern_paper` en la esquina de la cristalera junto a la puerta sur.
  - Vista en planta: `/mnt/project-files/bar/bar_interior_planta.png` (carpeta compartida del proyecto).
- Eje del edificio girado −11,85°. Cara exterior de la pared sur: de `(1839.8, -1130.7)` a `(2355.5, -1238.8)`.
- **Iluminación nocturna (calibrada Issue #22, actualizada el 2026-12-15):** 3 focos `PRIMARY_SPOT` en el techo (`p7_light_metal_recessed_led`, `stops` 9.0–9.3, `falloffdistance 12`, `bulbRadius 0.01`, `spawnflags 68`, sin `culling_cutoff`) — `bar_light_barra` cálido sobre la barra (`s 430`, `t 180`), `bar_light_centro` neutro sobre los spawns (`s 235`, `t 190`) y `bar_light_entrada` sobre las mesas de la cristalera (`s -20`, `t 165`) —, un **foco LED de pared `mc_env_foco_led_on`** en el muro norte (`s 135`, `t 370.8`, `z + 114`) con `bar_light_pared_norte` (`PRIMARY_SPOT`, `stops 9.0`, radio `250`, `spawnflags 84`) y un **farol de tormenta `p7_zm_der2_light_hurricane_lamp`** (`scale 0.78`) sobre la repisa superior de las bebidas (`balda_2`, `s 415`, `z + 84`) con luz cálida `bar_light_hurricane` (`PRIMARY_OMNI`, `stops 8.8`, radio `200`, `spawnflags 82` sin sombras). Se retiraron los dos focos de obra del suelo que proyectaban sombras duras contra la pared.
- Sin reflection probe propio (lo cubre el probe general, ver §3).

---

## 2. Orden de los generadores (todos idempotentes)

Ejecutar con el Python de Blender (el `python` de la Microsoft Store no funciona):

```powershell
$py = "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
```

1. `generate_playable_ground_and_clips.py` (dentro de Blender, con `MONTECALO.blend`) → suelo + clips base.
2. `tools/bar_interior/gen_bar_interior.py` → Bar. Su mural necesita `mc_img_bar_mural_c.tif` (`tools/bar_interior/gen_bar_textures.py`, lo regenera `build_and_deploy.ps1` si falta) y `gdtdb /update` tras añadir `mc_mat_bar_mural` al GDT.
2b. `& $py tools\entorno\place_kerbs.py` → *(15-dic)* **pianos azul/blanco visibles**: saca `mc_graybox_kerbs` de `00_Graybox_Ref` y lo escribe en `BEGIN/END_AUTO_MONTECALO_KERBS` (capa `01_Pianos`) con `origin 0 0 <dz>` (`CLEARANCE = 1.6 u.`, hoy `+3.5 u.`). Sin colisión (`BulletCollisionLOD None`), no afecta al NavMesh. Re-ejecutar siempre tras regenerar `01_Suelo_Jugable`.
2c. `& $py tools\entorno\place_infield_surfaces.py` → *(15/16-dic)* **césped/hormigón interior y karts destruidos**: genera `mc_env_infield_grass.XMODEL_BIN` (`t7_dirt_grassy_forest_ground`, `+0.95 u.`) y `mc_env_infield_concrete.XMODEL_BIN` (`t7_concrete_bare_weathered_01`, `+0.85 u.`) con subdivisión adaptativa, corte recto en el triángulo central y remate en esquina SW bajo neumáticos/valla; coloca 5 `mc_prop_kart_destroyed` alineados a la pendiente + 5 `script_struct` `kart_engine_fx` en `BEGIN/END_AUTO_MONTECALO_INFIELD` (vista previa en `tools/entorno/infield_preview.png`).
2d. `& $py tools\entorno\place_door3_stairs.py` → *(15-dic)* **escalera metálica en Puerta 3**: inserta 28 brushes (`BEGIN/END_AUTO_MONTECALO_DOOR3_STAIRS`, capa `04_Entorno_Nativo`) cubriendo el desnivel entre `curva_sur_zone` y `recta_meta_zone` y reubica de forma idempotente la barrera `debris_3` (4 sacos + clip) al pie de la escalera (`d = -26 u.`). Ejecutar después de `gen_fase2.py`.
3. `& $py tools\fase2\cut_barriers.py` → abre los huecos de las puertas 3 y 6 y el del guardarrail del Bar en los modelos de barrera (`tyres_west`, `plastic_*`, `fence_a`, `props_guardrails`) y, con `strip_materials` de `fase2_config.json`, **quita la malla y los postes metálicos** de `mc_barr_fence_a/b/c` (valla de madera, 13-dic). Guarda los originales en `Documentos\zm_montecalo_backups\model_originals` y siempre corta a partir de ellos. *Ojo:* el `mc_barr_plastic_curves` del repo (de Jano) no coincide con el que sale del original: si el script lo cambia, restaurarlo con `git checkout` y copiarlo a la raíz de BO3.
3b. `& $py tools\entorno\gen_fence_wood.py` → *(13-dic)* **valla de tablones de madera** en todo el perímetro: lee los postes de las vallas originales, deja libres los huecos `breach` (3 ventanas sur y puerta 6), escribe `mc_env_fence_wood_a/b/c` en `model_export\zm_montecalo\05_entorno\` (sin Blender: `tools/entorno/xbin_write.py`), 3 texturas `.tif` en `texture_assets\zm_montecalo\`, el GDT y 3 `misc_model` (bloque `BEGIN/END_AUTO_MONTECALO_FENCE_WOOD`, capa `03_Barreras`). Medidas y estilo en `tools/entorno/fence_wood_config.json`. Opciones `--dry-run`, `--no-map`, `--obj <carpeta>` (vista previa en metros). Después: `gdtdb /update` y el paso 4.
4. `& $py tools\fase1\gen_fase1_clips.py` → clips de barreras, carpas y puente (filtra automáticamente celdas enterradas `<= ground_z + 2.5` para evitar paredes invisibles en barreras bajas como `mc_barr_plastic_blocks` en `curva_sur`; deja vista previa en `tools/fase1/fase1_clips_preview.png`). Opciones: `--dry-run`, `--bridge walkable|blocked`, `--map`, `--model-dir`.
5. ~~`gen_fase1_base.py`~~ → **ya no se ejecuta**: era la colocación provisional de la Fase 1 y ahora se para sola si ve la Fase 2 en el `.map`.
6. `& $py tools\fase2\gen_fase2.py` → puerta sur del Bar, comprobación de fugas entre zonas, volúmenes, sellos, 7 escombros, perks, PaP, cajas, wallbuys y spawners. Todo sale de `tools/fase2/fase2_config.json`. Opción `--dry-run`. Si detecta que dos zonas se tocan sin puerta, **no escribe nada** y deja el dibujo en `tools/fase2/fase2_zonas.png`.
7. `& $py tools\fase2\gen_lighting.py` → farolas cálidas (`1.0 0.80 0.54`, solo fuera de la pista), focos cálidos en Bar/carpas/puente y sincronización `worldspawn`/`volume_sun` (`zm_factory`). Todo en `fase2_config.json` → `lighting`. No toca la luz interior del Bar (la lleva `gen_bar_interior.py`). Opción `--dry-run`.
7a. `& $py tools\entorno\gen_road_puddles_fx.py` → *(issue #33, 16-dic)* **charcos, líneas blancas, escapatorias realistas, probes locales y FX ambientales**: genera 61 decals `mesh` conformados + 84 cintas de líneas blancas (`t7_decal_signage_street_lines_white`, `Signage - Old`) + 7 clips NavMesh (5 karts destruidos, 1 kart volcado y cajas/sacos Z1) + cilindro de bengala (`BEGIN/END_AUTO_MONTECALO_PUDDLES_WORLD`), 41 microdetalles de margen, 76 mechones 3D de hierba, escena de escapatoria Z1 (kart volcado, cajas de armas, sacos, extintor, bengala roja con luz), 4 `reflection_probe` locales y 34 `montecalo_ambient_fx` (`BEGIN/END_AUTO_MONTECALO_PUDDLES_ENTS`, capa `04_Charcos_FX`). Ejecutar después de `place_infield_surfaces.py` y `gen_lighting.py`. Opción `--dry-run`.
7a2. `python tools\entorno\gen_loading_screen.py <imagen_origen>` → *(17-dic)* **pantalla de carga Zombies BO3**: genera `zone/loadingimage.png` (`1920×1080` 24-bit RGB), `zone/previewimage.png` (`600×340` 24-bit RGB), `zone/workshop.json` y `zone/video/zm_montecalo_load.mkv` (`H.264 Main@4.0` remuxado a cabecera EBML `Lavf57` sin `CRC32` ni bloque `Colour`, compatible con el demuxer 2015 de BO3). Desplegar con `.\tools\build_and_deploy.ps1 -Deploy` y probar menú con `-LaunchMenu`.
7b. `& $py tools\fase2\gen_window_fill.py` → *(Fase 2.7, 13-dic; **desde la valla de madera `window_fills` está vacío y el bloque queda vacío**: la valla nueva llega hasta el marco de cada ventana)* tapa con paneles de tablones (`core_wood_dark`) los huecos triangulares que `cut_barriers.py` deja a los lados de las 3 ventanas sur. Ejecutar **después** de `gen_fase2.py` (necesita los marcos de las ventanas). Medidas en `fase2_config.json` → `window_fills`. Opción `--dry-run`.
8. `& $py tools\fase2\hide_helper_layers.py` → oculta en Radiant (solo a la vista, se siguen compilando) las capas 01 (clips), 06 (zonas) y 08 (volúmenes técnicos), que tapan la cámara con brushes rojos "VOLUME". Con `--show` vuelven a verse. **Cerrar Radiant sin guardar antes.**

7. *(Fase 3.1, **aplicado al `.map` el 13-dic**, compilado, iluminado y linkeado; falta probar en partida)* `& $py tools\fase3\gen_fase3_1.py` → 3 cristales de Éter, torre de vigilancia con foco y compuerta del PaP. Todo sale de `tools/fase3/fase3_1_config.json` (cristal provisional: roca `p7_sin_rock_park_01_cluster_a`). Opción `--dry-run`. Deja el dibujo en `tools/fase3/fase3_1_preview.png`. Pasos completos en `docs/FASE3_1_GUIA.md`.
8. *(Fase 3.2, **aplicado al `.map` el 13-dic**, compilado; falta iluminar, linkear y probar en partida)* `& $py tools\fase3\gen_fase3_2.py` → trampa de la chicane y terminal de Desafíos. Todo sale de `tools/fase3/fase3_2_config.json`. Opción `--dry-run`. Se puede ejecutar antes o después de `gen_fase3_1.py` (Issue #15); no dependen el uno del otro.
9. *(Fase 3.3, **aplicado al `.map` el 13-dic**, compilado; falta iluminar, linkear y probar en partida)* `& $py tools\fase3\gen_fase3_3.py` → extracción en helicóptero en `carretera_heli_zone`: helicóptero estrellado (graybox), radio de la extracción, zona de aterrizaje y helicóptero de rescate. Todo sale de `tools/fase3/fase3_3_config.json`. Opción `--dry-run`. Deja el dibujo en `tools/fase3/fase3_3_preview.png`. Pasos completos en `docs/FASE3_3_GUIA.md`. Independiente de la Fase 3.1 (se pueden aplicar en cualquier orden).

Cada script reescribe solo su bloque (`BEGIN_/END_AUTO_MONTECALO_*`) o las entidades que identifica por `guid`, así que se pueden repetir sin duplicar nada. Antes de tocar el `.map`, copia de seguridad en `Documentos\zm_montecalo_backups`.

---

## 3. Cielo, sol e iluminación

| Elemento | Valor |
| :--- | :--- |
| `worldspawn` `skyboxmodel` / exposición | `skybox_zm_factory`, `ssi zm_factory` (sin `wsi default_day`), `evauto 1`, `evmin 2.5`, `evmax 3.5`, `evcmp 2.5`, `secondsLerpToDarker/Lighter 1` |
| `volume_sun` `ssi` | `ssi` y `ssi1`..`ssi4` = `zm_factory` (imprescindible porque `zm_usermap.gsc` llama a `util::set_lighting_state(1)` → `ssi2`) |
| Caja de cielo | 6 brushes `sky` en `-2400..3300, -2800..900, -256..1200` |
| `volume_sun`, `umbra_volume`, `volume_fpstool` | `-2250..3150, -2650..750, -128..1024` (el volumen gigante de `start_zone` se quitó en la Fase 2) |
| `reflection_probe` | 1 global en caja (`box 1`: `150 -1000 300`, `size 2950 1550 600/450`, `in_play_space 0`) + 1 interior Bar (`probe_bar`) + **4 locales** (`probe_terraza_bar`, `probe_recta_paddock`, `probe_curva_oeste`, `probe_carretera_norte`, blending `96 96 64`) para reflejos cálidos con paralaje sobre los charcos |

**Por qué el cielo del bosque no:** `cp_mi_cairo_infection_bastogne_night` (Infection) está en `ssi.gdt`, pero su modelo `skybox_infection_bastogne_night` no viene en los Mod Tools y el Linker falla con `xmodel ... is missing`. Lo mismo pasa con `skybox_default_night`. El único cielo nocturno con modelo disponible es `skybox_zm_factory`.

**Causa del parpadeo negro/amarillo del cielo (resuelta):** el mapa nunca llegó a iluminarse. El `reflection_probe` del template (caja de 144 u. en `4 4 132`) daba **`Invalid Setup`** al exportar la luz, el Light se cancelaba (`LED Export Canceled`) y el juego cargaba un BSP sin datos de luz. Con el probe en caja que cubre el circuito, el Light termina y genera `share/raw/maps/zm/zm_montecalo.led`.

**Iluminación exterior (calibrada a `zm_giant` / `zm_factory`, rediseñada el 2026-12-15 según la foto real del circuito, 100 % fuentes físicas sin luces flotantes):** `tools/entorno/gen_farolas.py` genera los 4 XModels en `05_entorno` (`mc_env_farola_on`, `mc_env_farola_off`, `mc_env_foco_led_on`, `mc_env_foco_puente_on`) + 4 texturas `.tif` integradas en `build_and_deploy.ps1` + material emisivo `mc_mat_farola_led_on` (`lit_emissive`, `scaleRGB 7`). `gen_lighting.py` (con `fase2_config.json`) distribuye:
- **14 farolas perimetrales reales** (mástil galvanizado recto + refuerzo inferior + brazo inclinado + proyector LED rectangular) siguiendo el circuito real (4 curva oeste, 4 recta norte + 1 carretera NE, 5 recta sur): **8 activas** (`mc_env_farola_on` + `PRIMARY_SPOT` justo bajo el panel LED, `_color 0.82 0.90 1`, `9.9 stops`, radio `680`, `fov 114/45`) y **6 apagadas** (`mc_env_farola_off`, cristal oscuro sin entidad `light`) para crear contraste y penumbra entre curvas.
- **5 proyectores LED anclados** (`mc_env_foco_led_on` + `PRIMARY_SPOT`): 2 a ras de la fachada sur del Bar (`8.7 stops`, radio `380`, `0.86 0.90 0.94`) y 3 en los aleros reales de las carpas (`8.6 stops`, radio `380`, `0.80 0.88 0.96`).
- **2 postes compactos de barandilla** (`mc_env_foco_puente_on` + `PRIMARY_SPOT`) montados en la barandilla norte del puente (`8.5 stops`, radio `350`, `0.80 0.88 0.96`).
- **0 rellenos lunares invisibles** (`fill_enabled: false`): toda la luz del mapa emana de una luminaria física visible con panel LED emisivo; la penumbra nocturna la aporta únicamente el cielo/luna de `zm_factory`. Todas las luces usan `falloffdistance 12`, `bulbRadius 0.01`, sin `culling_cutoff`/`culling_falloff`, sin sombras (`spawnflags 84`) y con `worldspawn`/`volume_sun` sincronizados a `zm_factory`.

**Niebla:** el banco 2 (Luna de Sangre) sigue pendiente de definir en la configuración de niebla (ver `RADIANT_CHECKLIST.md` §8). El cambio de cielo no lo toca.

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
| `start_zone` | Spawn junto al Bar, el Bar por dentro y el tablero del puente (cerrada al sur por la valla + 3 barricadas reparables y al este por el sello `s3`) | 38 brushes `volume` + rodajas sobre el tablero del puente |
| `recta_meta_zone` | La recta norte (paralela a la carretera) y la esquina noroeste | 52 brushes |
| `curva_sur_zone` | Las curvas oeste y la banda sur (Juggernog) | 35 brushes |
| `paddock_central_zone` | El centro: carpas, PaP, interruptor | 42 brushes; bajo el tablero del puente termina a z≈265 |
| `carretera_heli_zone` | Fuera de la valla norte (carretera y helicóptero) | 27 brushes |

Cada zona es **un** `info_volume` (`targetname` = zona, `script_noteworthy player_volume`, `target <zona>_spawners`) hecho de muchas cajas de 32 u. que siguen el área de la zona, desde suelo−64 hasta suelo+320.

### Escombros comprables (`zombie_debris`)

Cada uno es un `trigger_use` (`targetname zombie_debris`, `zombie_cost`, `script_flag`) + un `script_brushmodel` de clip (`script_noteworthy clip`, se borra al comprar) + un muro de **sacos terreros** `p7_sandbag_stack_44_middle` (una fila que cubre todo el hueco, y **una sola pila en la puerta 7 del puente**; el lado largo sigue la puerta para que el frente se vea desde los dos lados; elección de Álvaro 2026-12-13) cuyas piezas salen volando hacia un `script_struct`. Estilo en `fase2_config.json` → `debris_style`.

| # | Une | `script_flag` | Precio | Dónde |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `start_zone` ↔ `curva_sur_zone` | `enter_curva_sur` | 750 | Pista sur, `x 800`, `y -1594..-1830` |
| 2 | `start_zone` ↔ `recta_meta_zone` | `enter_recta_meta` | 750 | Pista norte, `x 1250`, `y -612..-896` |
| 3 | `curva_sur_zone` ↔ `recta_meta_zone` | `enter_curva_recta_link` | 1000 | Hueco en el muro de neumáticos diagonal, `(-1611,-1118)–(-1489,-1186)` |
| 4 | `curva_sur_zone` ↔ `paddock_central_zone` | `enter_paddock_from_curva` | 1250 | `(-267,-1506)–(-205,-1816)` |
| 5 | `recta_meta_zone` ↔ `paddock_central_zone` | `enter_paddock_from_recta` | 1250 | `x -700`, `y -1314..-1566` |
| 6 | `recta_meta_zone` ↔ `carretera_heli_zone` | `enter_carretera_heli` | 1500 | Hueco en la valla norte, `(291,-340)–(445,-371)` |
| 7 | `start_zone` ↔ `paddock_central_zone` | `enter_paddock_from_bridge` | 1500 | Arriba de la rampa oeste del puente (u = −300), a z=289 |

### Perks, caja, armas e interruptor

| Entidad | Zona | Posición (x y) | Notas |
| :--- | :--- | :--- | :--- |
| Spawns de jugador (8) + `info_player_start` | `start_zone` | 1556 -1335 | Sin cambios (junto al Bar). |
| Quick Revive | `start_zone` | 1556 -852 | **Reubicada 2026-12-16:** pared norte de la zona de salida, en el paso del Bar a la puerta 2. |
| Escopeta de pared | `start_zone` | pared sur del Bar, al 57 % | Movida para dejar sitio a la puerta sur. |
| Juggernog | `curva_sur_zone` | -1548 -2316 | **Reubicada 2026-12-16:** muro del fondo sur de la curva (rincón tipo Kino). |
| Subfusil de pared (`smg_standard`) | `curva_sur_zone` | -1364 -1764 | Pegado a una barrera. |
| Fusil de pared (`ar_standard`) | `curva_sur_zone` | -1716 -1916 | Pegado a una barrera. |
| Speed Cola | `recta_meta_zone` | 180 -580 | **Reubicada 2026-12-16:** muro interior (lado Paddock) de la recta. |
| **Stamin-Up** | `recta_meta_zone` | -1164 -268 | Prefab `vending_marathon_struct`. **Reubicada 2026-12-16:** muro norte de la recta, lado oeste. |
| Double Tap 2 | `paddock_central_zone` | 100 -1492 | **Reubicada 2026-12-16:** muro sur del Paddock, al oeste del PaP. |
| Pack-a-Punch | `paddock_central_zone` | 476 -1348 | Se queda en abierto: la compuerta de la Fase 3 necesita un anillo libre de 160 u. alrededor. |
| Interruptor de electricidad | `paddock_central_zone` | 78 -1019 | Sin cambios. |
| Caja misteriosa `start_chest` | `paddock_central_zone` | 684 -1324 | **Caja real** (`zbarrier_zmcore_MagicBox` + struct `treasure_chest_use`). El prefab de bloques de hormigón queda debajo. |
| Caja `chest_curva` | `curva_sur_zone` | -1100 -1852 | Para cuando la caja se mueva / Fire Sale. |
| Caja `chest_recta` | `recta_meta_zone` | -1500 -452 | Ídem. |

**Perks pegadas a paredes (2026-12-16):** antes las perks salían en mitad de las zonas (`gen_fase2.py` buscaba el hueco libre más cercano con 40 u. de margen alrededor). Ahora las perks con `"wall": true` en `fase2_config.json` usan `wall_spot()`: a 24–40 u. de la barrera más cercana, de espaldas a ella, con ≥ 160 u. libres delante (no estrechan el paso ni el NavMesh) y a más de 140 u. de las puertas, 120 u. de otras máquinas y 100 u. de los spawners. Para moverlas sin regenerar toda la Fase 2: `& $py tools\fase2\move_perks.py` (solo toca `origin`/`angles` de las 5 perks; plano en `tools/fase2/perks_preview.png`).

**Por qué la caja no funcionaba:** el prefab `buyable_magic_box_start` solo trae los bloques de hormigón; la caja de verdad es un `zbarrier_zmcore_MagicBox` con `script_noteworthy <nombre>_zbarrier` más un struct `treasure_chest_use` con `script_noteworthy <nombre>` en el mismo sitio (patrón de `zm_giant`).

### Spawners

`script_struct` con `targetname <zona>_spawners`: `riser_location` (+ `script_string find_flesh`) para zombis y `dog_location` para perros. Se reparten lo más separados posible, lejos de las puertas, las perks y el spawn de jugadores.

| Zona | Risers | Perros | Notas |
| :--- | :--- | :--- | :--- |
| `start_zone` | 4 interiores + 3 exteriores (barricadas) | 3 | Los 3 risers exteriores (`script_string start_south_barricades`) están 130 u. tras las 3 barricadas reparables (`barricade_reciever_wood.map`) de la valla sur. |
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
| `mc_bldg_box_west` / `mc_bldg_box_east` | 84 / 71 | Solo patas y lonas laterales (por debajo de z 230/250): **el interior de las carpas y su lado abierto se pueden recorrer**. |
| Barreras (`tyres_*`, `plastic_*`, `fence_*` (solo muro de hormigón), `props_guardrails`) | 3119 |
| Valla de madera `mc_env_fence_wood_a/b/c` | 288 / 42 / 221 | Siguen los tablones, postes y espino (tope = alambre + 48 u., unas 125 u. sobre el suelo: no se salta). Huecos en las 3 ventanas sur y la puerta 6. | Solo dentro del muro perimetral. Las celdas que caen sobre las rampas del puente se omiten y las de debajo del tablero topan en `z = 281` para no bloquear las escaleras ni el tablero. |
| `mc_bldg_bridge` | 6 | **Transitable** (decisión de Álvaro): rampa oeste (u -505..-300), tablero a z=289 (8 u. de grosor) con barandillas de 44 u., rampa este (u 320..495), y el pilar central. Por debajo del tablero quedan unas 85–95 u., así que también se pasa por debajo. Eje del puente: centro `1365.6 -1160`, −5,08°, 68 u. de ancho. |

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
- **Modelos de luces de circuito** (torres de focos): Álvaro los hará en Blender; ahora la luz es funcional.
