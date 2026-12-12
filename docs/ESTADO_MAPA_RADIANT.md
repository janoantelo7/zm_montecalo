# Estado actual del `.map` en Radiant — `zm_montecalo`

Documento vivo: **cada cambio de diseño del mapa se apunta aquí** (y en el GDD / `RADIANT_CHECKLIST.md` si afecta a ellos), para que los dos sepamos qué hay en el `.map` sin tener que abrir Radiant.

Última actualización: 2026-12-12 (Fase 2, rama `feat/radiant-fase2-loop`: 5 zonas, 7 escombros, spawners, perks, cajas y wallbuys).

---

## 1. Capas del `.map`

| Capa | Contenido | Cómo se genera |
| :--- | :--- | :--- |
| `000_Global/00_Graybox_Ref` (`hidden ignore`) | 5 XModels graybox del Bloque 1 (solo referencia, no se compilan) | `tools/blender/export_block1_graybox.py` |
| `000_Global/01_Suelo_Jugable` | 32 Terrain Patches 9×9 (25 asfalto + 7 césped), `X -2048..2944`, `Y -2432..-128` | `tools/blender/generate_playable_ground_and_clips.py` |
| `000_Global/01_Colisiones_Clip` | 5 clips base (4 muros perimetrales + cartel del cordón) **+ 1032 clips de la Fase 1** | base: `generate_playable_ground_and_clips.py`; Fase 1: `tools/fase1/gen_fase1_clips.py` |
| `000_Global/02_Edificios` | `mc_bldg_cartel_bar`, `mc_bldg_cartel_cordon`, `mc_bldg_placa_montecalo`, `mc_bldg_bridge`, `mc_bldg_box_west`, `mc_bldg_box_east` | `export_block2_buildings.py` |
| `000_Global/03_Barreras` | 9 XModels de barreras (`BulletCollisionLOD None`: la colisión la dan los clips) | `export_block3_barriers.py` |
| `000_Global/04_Entorno_Nativo` | Árboles, setos y neumáticos nativos de muestra | a mano |
| `000_Global/05_Interior_Bar` | Edificio del Bar hecho con brushes nativos + interior (barra, taburetes, mesas, nevera, 5 luces) | `tools/bar_interior/gen_bar_interior.py` |
| `000_Global/06_Fase2_Zonas` | Volúmenes de las 5 zonas, 2 sellos de clip invisibles y los brushes (trigger + clip) de los 7 escombros | `tools/fase2/gen_fase2.py` |
| `000_Global/No Comp` (`hidden ignore`) | Actor `actor_zm_nuked_basic_01` del template (no se compila) | — |

**El modelo `mc_bldg_bar` ya NO está en el `.map`** (sigue en el GDT): el Bar es ahora de brushes (capa 05). Su `XMODEL_BIN` está restaurado al original. Si se reexporta el Bar desde Blender, no volver a colocarlo encima de los brushes.

### Bar (capa `05_Interior_Bar`)
- Paredes de 8 u. hacia fuera (chapa `t7_metal_corrugated_01` por fuera, yeso `core_plaster_light` por dentro), zócalo, techo a z=364 y tejado a z=372 con alero y vigas.
- Suelo interior a z=222. Puerta original en el lado noroeste (`x 1700–1764`, `y ≈ -752`), **pero da contra la valla norte** (neumáticos y `fence_a`), así que no sirve para entrar.
- **Puerta sur (Fase 2, decisión de Álvaro "abre el bar"):** hueco de 64 u. en la pared sur, a 40–104 u. de la esquina suroeste (junto a los spawns), con dintel a suelo+96. Además se abrió un hueco de unas 110 u. en el guardarrail que encerraba el Bar por el sur (`(1866,-1350)–(1975,-1322)`), porque el Bar y su explanada estaban rodeados de guardarraíles y la rampa este del puente. El Bar forma parte de `start_zone`.
- Cristalera de 6 paños (`com_glass_clear` + `glass_clip`) en la fachada oeste, 9 u. hacia dentro para quedar detrás del cartel.
- Eje del edificio girado −11,85°. Cara exterior de la pared sur: de `(1839.8, -1130.7)` a `(2355.5, -1238.8)`.
- Sin reflection probe propio (lo cubre el probe general, ver §3).

---

## 2. Orden de los generadores (todos idempotentes)

Ejecutar con el Python de Blender (el `python` de la Microsoft Store no funciona):

```powershell
$py = "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
```

1. `generate_playable_ground_and_clips.py` (dentro de Blender, con `MONTECALO.blend`) → suelo + clips base.
2. `tools/bar_interior/gen_bar_interior.py` → Bar.
3. `& $py tools\fase2\cut_barriers.py` → abre los huecos de las puertas 3 y 6 y el del guardarrail del Bar en los modelos de barrera (`tyres_west`, `plastic_*`, `fence_a`, `props_guardrails`). Guarda los originales en `Documentos\zm_montecalo_backups\model_originals` y siempre corta a partir de ellos.
4. `& $py tools\fase1\gen_fase1_clips.py` → clips de barreras, carpas y puente (deja una vista previa en `tools/fase1/fase1_clips_preview.png`). Opciones: `--dry-run`, `--bridge walkable|blocked`.
5. ~~`gen_fase1_base.py`~~ → **ya no se ejecuta**: era la colocación provisional de la Fase 1 y ahora se para sola si ve la Fase 2 en el `.map`.
6. `& $py tools\fase2\gen_fase2.py` → puerta sur del Bar, comprobación de fugas entre zonas, volúmenes, sellos, 7 escombros, perks, PaP, cajas, wallbuys y spawners. Todo sale de `tools/fase2/fase2_config.json`. Opción `--dry-run`. Si detecta que dos zonas se tocan sin puerta, **no escribe nada** y deja el dibujo en `tools/fase2/fase2_zonas.png`.

Cada script reescribe solo su bloque (`BEGIN_/END_AUTO_MONTECALO_*`) o las entidades que identifica por `guid`, así que se pueden repetir sin duplicar nada. Antes de tocar el `.map`, copia de seguridad en `Documentos\zm_montecalo_backups`.

---

## 3. Cielo, sol e iluminación

| Elemento | Valor |
| :--- | :--- |
| `worldspawn` `skyboxmodel` | `skybox_zm_factory` |
| `worldspawn` / `volume_sun` `ssi` (y `ssi1`) | `zm_factory` (noche de Der Riese) |
| Caja de cielo | 6 brushes `sky` en `-2400..3300, -2800..900, -256..1200` |
| `volume_sun`, `umbra_volume`, `volume_fpstool` | `-2250..3150, -2650..750, -128..1024` (el volumen gigante de `start_zone` se quitó en la Fase 2) |
| `reflection_probe` | **uno solo**, en caja (`box 1`): origen `450 -1300 300`, `size_min 2600 1250 450`, `size_max 2600 1250 600` (cubre `-2150..3050, -2550..-50, -150..900`), `in_play_space 0` |

**Por qué el cielo del bosque no:** `cp_mi_cairo_infection_bastogne_night` (Infection) está en `ssi.gdt`, pero su modelo `skybox_infection_bastogne_night` no viene en los Mod Tools y el Linker falla con `xmodel ... is missing`. Lo mismo pasa con `skybox_default_night`. El único cielo nocturno con modelo disponible es `skybox_zm_factory`.

**Causa del parpadeo negro/amarillo del cielo (resuelta):** el mapa nunca llegó a iluminarse. El `reflection_probe` del template (caja de 144 u. en `4 4 132`) daba **`Invalid Setup`** al exportar la luz, el Light se cancelaba (`LED Export Canceled`) y el juego cargaba un BSP sin datos de luz. Con el probe en caja que cubre el circuito, el Light termina y genera `share/raw/maps/zm/zm_montecalo.led`.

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
| `start_zone` | Spawn junto al Bar, el Bar por dentro, el tablero del puente y la franja sur detrás de la valla | 56 brushes `volume` + rodajas sobre el tablero del puente |
| `recta_meta_zone` | La recta norte (paralela a la carretera) y la esquina noroeste | 51 brushes |
| `curva_sur_zone` | Las curvas oeste y la banda sur (Juggernog) | 52 brushes |
| `paddock_central_zone` | El centro: carpas, PaP, interruptor | 41 brushes; bajo el tablero del puente termina a z≈265 |
| `carretera_heli_zone` | Fuera de la valla norte (carretera y helicóptero) | 27 brushes |

Cada zona es **un** `info_volume` (`targetname` = zona, `script_noteworthy player_volume`, `target <zona>_spawners`) hecho de muchas cajas de 32 u. que siguen el área de la zona, desde suelo−64 hasta suelo+320.

### Escombros comprables (`zombie_debris`)

Cada uno es un `trigger_use` (`targetname zombie_debris`, `zombie_cost`, `script_flag`) + un `script_brushmodel` de clip (`script_noteworthy clip`, se borra al comprar) + barricadas de madera `p7_zm_der_barricade_wall_main` que salen volando hacia un `script_struct`.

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
| Quick Revive | `start_zone` | 1500 -1180 | Junto al spawn. |
| Escopeta de pared | `start_zone` | pared sur del Bar, al 57 % | Movida para dejar sitio a la puerta sur. |
| Juggernog | `curva_sur_zone` | -1652 -1348 | Junto al muro de neumáticos. |
| Subfusil de pared (`smg_standard`) | `curva_sur_zone` | -1364 -1764 | Pegado a una barrera. |
| Fusil de pared (`ar_standard`) | `curva_sur_zone` | -1716 -1916 | Pegado a una barrera. |
| Speed Cola | `recta_meta_zone` | 156 -468 | Recta norte. |
| **Stamin-Up** (nueva) | `recta_meta_zone` | 652 -620 | Prefab `vending_marathon_struct`. |
| Double Tap 2 | `paddock_central_zone` | 196 -1300 | Antes estaba en la franja sur, inalcanzable. |
| Pack-a-Punch | `paddock_central_zone` | 476 -1348 | |
| Interruptor de electricidad | `paddock_central_zone` | 78 -1019 | Sin cambios. |
| Caja misteriosa `start_chest` | `paddock_central_zone` | 684 -1324 | **Caja real** (`zbarrier_zmcore_MagicBox` + struct `treasure_chest_use`). El prefab de bloques de hormigón queda debajo. |
| Caja `chest_curva` | `curva_sur_zone` | -1100 -1852 | Para cuando la caja se mueva / Fire Sale. |
| Caja `chest_recta` | `recta_meta_zone` | -1500 -452 | Ídem. |

**Por qué la caja no funcionaba:** el prefab `buyable_magic_box_start` solo trae los bloques de hormigón; la caja de verdad es un `zbarrier_zmcore_MagicBox` con `script_noteworthy <nombre>_zbarrier` más un struct `treasure_chest_use` con `script_noteworthy <nombre>` en el mismo sitio (patrón de `zm_giant`).

### Spawners

`script_struct` con `targetname <zona>_spawners`: `riser_location` (+ `script_string find_flesh`) para zombis y `dog_location` para perros. Se reparten lo más separados posible, lejos de las puertas, las perks y el spawn de jugadores.

| Zona | Risers | Perros |
| :--- | :--- | :--- |
| `start_zone` | 6 | 3 |
| `recta_meta_zone` | 6 | 3 |
| `curva_sur_zone` | 8 | 3 |
| `paddock_central_zone` | 6 | 3 |
| `carretera_heli_zone` | 5 | 2 |

Plantillas (una para todo el mapa): `actor_spawner_zm_factory_zombie` en 929 -375 y el nuevo `actor_spawner_zm_factory_zombie_dog` (`script_noteworthy zombie_dog_spawner`, `targetname special_dog_spawner`) junto al spawn de jugadores. Las rondas de perros ya están activadas en `_zm_montecalo_rounds.gsc`.

| Otros | Posición | |
| :--- | :--- | :--- |
| `intermission` | 1000 -1650 520 → mira al Bar | Cámara de fin de partida. |
| `intermission_b` | 2750 -450 500 → mira al puente y al Paddock | |

Orientación de los prefabs (deducida de la sala del template): perks y Quick Revive `yaw = frente + 90`; caja `yaw = frente - 90`; PaP `yaw = frente + 180`; escopeta de pared `yaw = frente - 90`; interruptor `yaw = frente + 90`.

---

## 6. Colisiones (Fase 1)

`tools/fase1/gen_fase1_clips.py` lee los triángulos reales de cada `.XMODEL_BIN`, los proyecta en planta (celdas de 8 u.) y los convierte en prismas `clip` orientados que siguen las curvas (sin escalones). Cada clip sube 56 u. por encima de la barrera, para que no se pueda saltar.

| Modelo | Clips | Notas |
| :--- | :--- | :--- |
| `mc_bldg_box_west` / `mc_bldg_box_east` | 24 / 34 | Solo patas y lonas laterales (por debajo de z 230/250): **el interior de las carpas y su lado abierto se pueden recorrer**. |
| Barreras (`tyres_*`, `plastic_*`, `fence_*`, `props_guardrails`) | 968 | Solo lo que cae dentro del muro perimetral. |
| `mc_bldg_bridge` | 6 | **Transitable** (decisión de Álvaro): rampa oeste (u -505..-300), tablero a z=289 (8 u. de grosor) con barandillas de 44 u., rampa este (u 320..495), y el pilar central. Por debajo del tablero quedan unas 85–95 u., así que también se pasa por debajo. Eje del puente: centro `1365.6 -1160`, −5,08°, 68 u. de ancho. |

**Accesos entre zonas (Fase 2):** las puertas 1, 2, 4 y 5 cortan la pista; las 3 y 6 atraviesan una barrera, así que `cut_barriers.py` quita esos triángulos del modelo y `gen_fase1_clips.py` deja de generar clip ahí. Los sellos `s1` y `s2` (clip invisible junto al pilar del puente) evitan que `start_zone` y el Paddock se toquen por debajo del puente.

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
