# Estado actual del `.map` en Radiant — `zm_montecalo`

Documento vivo: **cada cambio de diseño del mapa se apunta aquí** (y en el GDD / `RADIANT_CHECKLIST.md` si afecta a ellos), para que los dos sepamos qué hay en el `.map` sin tener que abrir Radiant.

Última actualización: 2026-12-12 (Fase 1, rama `feat/radiant-fase1-base`).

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
| `000_Global/No Comp` (`hidden ignore`) | Actor `actor_zm_nuked_basic_01` del template (no se compila) | — |

**El modelo `mc_bldg_bar` ya NO está en el `.map`** (sigue en el GDT): el Bar es ahora de brushes (capa 05). Su `XMODEL_BIN` está restaurado al original. Si se reexporta el Bar desde Blender, no volver a colocarlo encima de los brushes.

### Bar (capa `05_Interior_Bar`)
- Paredes de 8 u. hacia fuera (chapa `t7_metal_corrugated_01` por fuera, yeso `core_plaster_light` por dentro), zócalo, techo a z=364 y tejado a z=372 con alero y vigas.
- Suelo interior a z=222. Puerta en el lado noroeste (`x 1700–1764`, `y ≈ -752`).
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
3. `& $py tools\fase1\gen_fase1_clips.py` → clips de barreras, carpas y puente (deja una vista previa en `tools/fase1/fase1_clips_preview.png`). Opciones: `--dry-run`, `--bridge walkable|blocked`.
4. `& $py tools\fase1\gen_fase1_base.py` → cielo, limpieza del template y colocación de entidades (usa los clips del paso 3 para buscar sitios libres). Opción `--dry-run`.

Cada script reescribe solo su bloque (`BEGIN_/END_AUTO_MONTECALO_*`) o las entidades que identifica por `guid`, así que se pueden repetir sin duplicar nada. Antes de tocar el `.map`, copia de seguridad en `Documentos\zm_montecalo_backups`.

---

## 3. Cielo, sol e iluminación

| Elemento | Valor |
| :--- | :--- |
| `worldspawn` `skyboxmodel` | `skybox_zm_factory` |
| `worldspawn` / `volume_sun` `ssi` (y `ssi1`) | `zm_factory` (noche de Der Riese) |
| Caja de cielo | 6 brushes `sky` en `-2400..3300, -2800..900, -256..1200` |
| `volume_sun`, `umbra_volume`, `volume_fpstool`, `start_zone` | `-2250..3150, -2650..750, -128..1024` |
| `reflection_probe` | **uno solo**, en caja (`box 1`): origen `450 -1300 300`, `size_min 2600 1250 450`, `size_max 2600 1250 600` (cubre `-2150..3050, -2550..-50, -150..900`), `in_play_space 0` |

**Por qué el cielo del bosque no:** `cp_mi_cairo_infection_bastogne_night` (Infection) está en `ssi.gdt`, pero su modelo `skybox_infection_bastogne_night` no viene en los Mod Tools y el Linker falla con `xmodel ... is missing`. Lo mismo pasa con `skybox_default_night`. El único cielo nocturno con modelo disponible es `skybox_zm_factory`.

**Causa del parpadeo negro/amarillo del cielo (resuelta):** el mapa nunca llegó a iluminarse. El `reflection_probe` del template (caja de 144 u. en `4 4 132`) daba **`Invalid Setup`** al exportar la luz, el Light se cancelaba (`LED Export Canceled`) y el juego cargaba un BSP sin datos de luz. Con el probe en caja que cubre el circuito, el Light termina y genera `share/raw/maps/zm/zm_montecalo.led`.

**Niebla:** el banco 2 (Luna de Sangre) sigue pendiente de definir en la configuración de niebla (ver `RADIANT_CHECKLIST.md` §8). El cambio de cielo no lo toca.

---

## 4. Sala de pruebas del template

- **Quitado:** 14 brushes (`script_wall` + suelo `script_floor_ceiling` de 3072×3072 en z=0) alrededor de `0,0,0`, y el prefab `barricade_reciever_wood` (era una ventana de barricada sin pared).
- **Conservado y recolocado** (ver §5): spawner de zombis, risers, `dog_location`, intermission, perks, PaP, caja, escopeta e interruptor.

---

## 5. Entidades jugables (posiciones provisionales de la Fase 1)

Ahora mismo **todo está dentro de `start_zone`** (aún no hay más zonas). Las perks llevan `script_string zclassic_perks_start_room` (comprables desde el principio, con electricidad).

| Entidad | Posición (x y z) | Notas |
| :--- | :--- | :--- |
| Spawns de jugador (8 `initial_spawn_points`) | x 1460/1524/1588/1652 · y -1300/-1370 · z suelo+2 | **Junto al Bar** (decisión de Álvaro), al sur del puente. Antes estaban debajo del tablero del puente. |
| `info_player_start` + `player_respawn_point` | 1556 -1335 | Centro de los spawns, mirando al Bar. |
| Quick Revive | 1150 -1300 | Junto al spawn. |
| Caja misteriosa (inicial) | 1150 -990 | Junto al spawn (el GDD la quiere en el Paddock más adelante). |
| Escopeta de pared | 1968 -1159 | En la cara exterior de la pared sur del Bar. |
| Juggernog | -1650 -1350 | Zona 2 (oeste), junto al muro de neumáticos. |
| Speed Cola | 158 -468 | Zona 3, recta principal (norte del circuito, paralela a la carretera). |
| Double Tap | 2500 -1700 | Lado este, provisional ("a repartir" en el GDD). |
| Pack-a-Punch | 480 -1350 | Zona 4, Paddock, al sur de las carpas. |
| Interruptor de electricidad | 78 -1019 | Lona oeste de la carpa oeste (no hay caseta militar todavía). |
| Risers de zombis (8, `start_zone_spawners`) | 929 -375 · 2600 -700 · 2600 -1750 · 805 -1665 · -298 -868 · -1200 -2100 · -1700 -700 · 298 -2148 | Antes estaban en la sala del template, fuera del muro perimetral: los zombis no podían llegar. |
| `dog_location` (3) | 2300 -1900 · -591 -1487 · 1032 -400 | |
| `actor_spawner_zm_factory_zombie` | 929 -375 | Solo plantilla; los zombis salen de los risers. |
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

**Accesos entre zonas:** las barreras siguen el trazado y dejan libre la pista. Las puertas o escombros comprables de la Fase 2 se colocarán en la pista; si alguna cae encima de un clip, se quita ese clip del generador (lista `MODELS` o filtro por posición).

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
