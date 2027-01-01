# Radiant Checklist — `zm_montecalo`

> **Para probar todo lo del 25-dic de una vez (neumáticos, ventanas, carretera, castillo y nacional):** seguir [`docs/PRUEBA_25_DIC.md`](docs/PRUEBA_25_DIC.md). Tiene los pasos seguidos y qué mirar.

Guía de referencia exacta de entidades, `targetname` y `script_flag` que deben colocarse en **Radiant Black** para que los scripts GSC de `zm_montecalo` funcionen sin errores.

> **Qué hay ya colocado en el `.map`** (capas, generadores, posiciones provisionales, cielo, probe y clips): ver [`docs/ESTADO_MAPA_RADIANT.md`](docs/ESTADO_MAPA_RADIANT.md). Actualízalo cada vez que cambies el diseño del mapa.

---

## 1. Zonas del Circuito (`_zm_montecalo_zones.gsc`)

Cada zona debe estar cubierta por uno o varios volúmenes `info_volume` conectados a sus spawners (`actor_spawner_zm_factory` / `struct` de spawn).

| Zona | Tipo de Entidad | `targetname` | `script_noteworthy` | Observaciones |
| :--- | :--- | :--- | :--- | :--- |
| **Spawn Inicial** | `info_volume` | `start_zone` | `player_volume` | Zona inicial activa desde el comienzo (`always_on`). |
| **Curva Sur / Curvas Técnicas** | `info_volume` | `curva_sur_zone` | `player_volume` | Ruta oeste del circuito (muros de neumáticos / Juggernog). |
| **Recta de Meta / Boxes** | `info_volume` | `recta_meta_zone` | `player_volume` | Ruta este paralela a la carretera (Speed Cola). |
| **Paddock Central** | `info_volume` | `paddock_central_zone` | `player_volume` | Centro del circuito (Electricidad, Caja Misteriosa, Pack-a-Punch). |
| **Carretera Norte (Zona 5)** | `info_volume` | `carretera_heli_zone` | `player_volume` | Carretera exterior tras la valla norte (se conserva el nombre interno). |
| **Castillo (25-dic)** | `info_volume` | `castillo_zone` | `player_volume` | Patio, escalera y muralla. Sin `target`: no salen zombis. Con alguien allí `start_zone` sigue activa. La escribe `place_castillo.py`. |

### Puertas / Escombros Comprables (Debris / Doors)

Los triggers de compra de puertas (`trigger_use`) deben tener el `script_flag` exacto correspondiente a la conexión que desbloquean:

| # | Conexión entre Zonas | Tipo de Entidad | `script_flag` | Precio | Estado |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `start_zone` ↔ `curva_sur_zone` | `trigger_use` `zombie_debris` | `enter_curva_sur` | 750 | ✅ Fase 2 |
| 2 | `start_zone` ↔ `recta_meta_zone` | `trigger_use` `zombie_debris` | `enter_recta_meta` | 750 | ✅ Fase 2 |
| 3 | `curva_sur_zone` ↔ `recta_meta_zone` | `trigger_use` `zombie_debris` (hueco en el muro de neumáticos) | `enter_curva_recta_link` | 1000 | ✅ Fase 2 |
| 4 | `curva_sur_zone` ↔ `paddock_central_zone` | `trigger_use` `zombie_debris` | `enter_paddock_from_curva` | 1250 | ✅ Fase 2 |
| 5 | `recta_meta_zone` ↔ `paddock_central_zone` | `trigger_use` `zombie_debris` | `enter_paddock_from_recta` | 1250 | ✅ Fase 2 |
| 6 | `recta_meta_zone` ↔ `carretera_heli_zone` | `trigger_use` `zombie_debris` (hueco en la valla norte) | `enter_carretera_heli` | 1500 | ✅ Fase 2 |
| 7 | `start_zone` ↔ `paddock_central_zone` | Compuertas eléctricas `bridge_power_gate` (`mc_env_bridge_gate` + `trigger_use` `bridge_power_hint`) en ambos extremos del puente (`u = -495`, `u = +488`) | `enter_paddock_from_bridge` | `power_on` | ✅ Desbloqueado con electricidad (2026-12-18, sin puerta comprable) |
| 8 | `start_zone` ↔ `carretera_heli_zone` | `trigger_use` `zombie_debris` (puerta NO del Bar a carretera general) | `enter_carretera_bar` | 750 | ✅ Fase 2 (remodelación Bar 2026-12-18) |

Cada escombro es: `trigger_use` (`targetname zombie_debris`, `target debris_N`, `script_flag`, `zombie_cost`) + `script_brushmodel` de clip (`targetname debris_N`, `script_noteworthy clip`) + muro de sacos terreros `p7_sandbag_stack_44_middle` (`targetname debris_N`, `target` = struct al que salen volando). Posiciones exactas en `docs/ESTADO_MAPA_RADIANT.md` §5. **No los muevas a mano en Radiant:** cambia `tools/fase2/fase2_config.json` y vuelve a ejecutar `tools/fase2/gen_fase2.py`, que comprueba que no queden huecos entre zonas.

> **Spawners y barricadas (Fase 2 + 2.5):** `script_struct` con `targetname` = `<nombre_zona>_spawners` y `script_noteworthy` = `riser_location` o `dog_location` para perros (siempre interiores). **Desde el 25-dic, dentro del circuito solo hay risers por fuera de la valla**, uno por cada ventana `barricade_reciever_wood.map`, con el mismo `script_string` que ella. **Ese nombre es único por ventana** (`ventana_sur_1`, `ventana_curva_1`, `ventana_recta_1`…): si dos lo comparten, el juego solo usa la primera. `script_string find_flesh` (salir del suelo) queda solo en `carretera_heli_zone`. Hay un `actor_spawner_zm_factory_zombie_dog` (`script_noteworthy zombie_dog_spawner`) para todo el mapa.

---

## 2. Copas Pistón (`_zm_montecalo_crystals.gsc`)

> **24-dic (Álvaro):** los cristales de Éter Oscuro pasan a ser tres trofeos con forma de pistón (oro, plata y bronce). La mecánica no cambia. El script, la flag `crystals_destroyed` y el `targetname` `aether_crystal` conservan el nombre antiguo.

| Elemento | Tipo de Entidad | `targetname` | Propiedades opcionales | Comportamiento |
| :--- | :--- | :--- | :--- | :--- |
| **Copas destructibles** | `script_model` | `aether_crystal` | `script_int`: vida (def. `100`). `script_count`: id `1..63` del FX de rotura (si falta, se usa el orden de aparición) | Al romperse: 40% puntos propios (`500` + `100` por copa ya rota), 35% Power-Up (full_ammo/double_points/insta_kill/carpenter, nuke raro), 25% premio de equipo de `+250` pts para todo el equipo. La última copa siempre suelta Max Ammo. Al destruir todas, se activa `crystals_destroyed` (el Easter Egg "Gran Premio" no la usa). |

**Colocación automática (Fase 3.1, Issue #15):** `tools/fase3/gen_fase3_1.py` coloca las 3 copas junto a las barreras y apoyadas en el suelo: `mc_prop_copa_piston_bronce` (-892, -2012) y `mc_prop_copa_piston_plata` (-1892, -1204, apartada 48 u. del punto de salida de zombis) en `curva_sur_zone`, y `mc_prop_copa_piston_oro` (-804, -404) en `recta_meta_zone`, con `script_count` 1, 2 y 3. El modelo de cada una se cambia en `model` de `tools/fase3/fase3_1_config.json`. Tienen **colisión de bala** (`BulletCollisionLOD High`), sin la que no se podrían romper; los jugadores las atraviesan.

**Modelos:** `tools/blender/gen_piston_cup.py` (necesita Blender). Los `XMODEL_BIN` están en el repo; las 12 texturas `mc_img_copa_*` las genera `build_and_deploy.ps1` si faltan.

**Para probarlo:** pasos de §14c. En partida: las tres se ven metálicas (ni negras ni blancas), no flotan, se rompen a tiros con sonido de metal, sale `Copa Piston destruida (n/3)` y la tercera suelta Max Ammo. Ver `docs/FASE3_1_GUIA.md`.

---

## 3. Electricidad, Focos y Pack-a-Punch (`_zm_montecalo_power.gsc`)

| Elemento | Tipo de Entidad | `targetname` | Propiedades opcionales | Comportamiento |
| :--- | :--- | :--- | :--- | :--- |
| **Interruptor de Electricidad** | Prefab estándar `power_switch` | *(del prefab)* | Activa el flag global `power_on` | Requerido para focos, trampa y transportador. |
| **Focos de Torres de Vigilancia** | `script_model` | `watchtower_spotlight` | — | Al activarse `power_on` barren en bucle **90° de arco centrados** en la orientación que tienen en Radiant (de −45° a +45° en Yaw). Orienta el foco hacia el centro de lo que tiene que iluminar. Es solo el modelo: no lleva luz real (una luz de Radiant no gira con él). **Ahora no hay ninguno en el mapa** (retirado el 23-dic, PR 52); el script funciona igual sin él. |
| **Compuerta del Pack-a-Punch** *(desactivada 22-dic)* | `script_brushmodel` o `script_model` | `pap_gate` | `script_vector`: desplazamiento en unidades (por defecto `0 0 128`) | El Pack-a-Punch está en el patio del castillo (`place_castillo.py`). `fase3_1_config.json` deja `"enabled": false`. |
| **Transportador al castillo (principal)** | `trigger_use` | `mc_tp_main_trigger` | — | En `mc_bldg_box_west` (Paddock). Tras `power_on`, inicia el enlace hacia el Bar (sin límite de tiempo); una vez enlazado teletransporta al grupo cercano (`<= 125 u.`) a `mc_tp_castle_dest`. |
| **Transportador al castillo (enlace Bar)** | `trigger_use` | `mc_tp_link_trigger` | — | En esquina NO del Bar (`1934.8, -841.0`). Completa el enlace (sin temporizador). |
| **Vuelta desde el castillo** | `trigger_use` | `mc_tp_exit_trigger` | — | Panel junto al pad del patio. Devuelve al equipo a `mc_tp_bar_dest` antes de que la aguja del reloj complete los 35 s. |
| **Aguja del reloj físico PaP** | `script_model` | `mc_tp_clock_hand` | `model: mc_prop_pap_clock_hand` | Montada sobre `mc_prop_pap_clock_face` encima del PaP; gira `360°` en sentido horario durante 35 s con tictac en los últimos 10 s. |
| **Destinos / FX teletransporte** | `script_struct` | `mc_tp_castle_dest` (×4), `mc_tp_bar_dest` (×4), `mc_tp_main_fx`, `mc_tp_link_fx`, `mc_tp_castle_fx` | — | Puntos de llegada/regreso sin solape y anclajes para los FX `dlc0/factory/fx_teleporter_*` y luces verde/roja. |
| **Compuertas del Puente Peatonal** | `script_brushmodel` + `script_model` (`mc_env_bridge_gate`) | `bridge_power_gate` | `script_vector`: `0 0 -84` | Bloquean ambos extremos del puente (`u = -495` oeste y `u = +488` este) hasta activar `power_on`. Al encender la electricidad activan `enter_paddock_from_bridge`, bajan, eliminan los `trigger_use` `bridge_power_hint` y llaman a `ConnectPaths()`. |
| **Aviso de Puente Bloqueado** | `trigger_use` | `bridge_power_hint` | — | Muestra *"Activa la electricidad para abrir el puente"* antes de `power_on` y se elimina al abrirse. |

**Colocación automática (Fase 3.1, Issue #15):** `tools/fase3/gen_fase3_1.py` añade (capa `000_Global/09_Fase3_Mecanicas`):
- La **torre de vigilancia** está retirada desde el 23-dic (PR 52): `watchtower.enabled` es `false` en `fase3_1_config.json`. No tiene que haber torre, clip ni foco en `curva_sur_zone`.
- La **compuerta del PaP**: anillo cuadrado de 160 u. alrededor del Pack-a-Punch con un `script_brushmodel` de clip (`DYNAMICPATH 1`) y 8 barreras `p7_barricade_concrete_modular_01`, todo con `script_vector 0 0 -136` (se hunde en el suelo al abrirse).

**Lonas del kartódromo (22-dic, retocado 23-dic):** `tools/entorno/place_circuit_props.py` las pone en la capa `000_Global/13_Kartodromo` según `circuit_props_config.json`; no hay que colocar nada a mano. Las torres de focos, los carteles de zona, las flechas de curva y la torre de vigilancia se quitaron el 23-dic tras las pruebas de Jano (PR 52); sus modelos siguen en el repo, sin colocar. Qué mirar en Radiant y en partida:
- [ ] No queda ninguna torre de focos, torre de vigilancia, cartel de zona ni flecha de curva, ni clips o luces sueltos donde estaban.
- [ ] Las 6 lonas quedan pegadas a la valla y se leen desde la pista.

**Vallas altas y entradas de zombis integradas (24-dic):** no hay que colocar nada a mano. Copiar `map_source` y `model_export` a la raíz de BO3 y ejecutar `build_and_deploy.ps1 -UpdateGdt -CompileMap`, luz (`-ledSilent`) y `-Link`. En partida:
- [ ] La valla llega a la misma altura en el norte, el oeste y el sur, y no se puede saltar.
- [ ] En las 3 entradas de la valla sur los zombis arrancan los tablones, saltan el alféizar y entran a la pista sin quedarse atascados.
- [ ] Los tablones se reparan desde dentro y el jugador no puede salir por el hueco.
- [ ] Las lonas 04, 05 y 06 (sur y oeste) quedan a media valla, como las del norte.

**Valla de madera a media altura en el lado norte (24-dic):** no hay que colocar nada a mano; el modelo `mc_env_fence_low` y sus clips ya están en el `.map` (capas `000_Global/03_Barreras` y `01_Colisiones_Clip`). Copiar `map_source` y `model_export` a la raíz de BO3 y ejecutar `build_and_deploy.ps1 -UpdateGdt -CompileMap`, luz (`-ledSilent`) y `-Link`. En partida:
- [ ] La valla separa la recta norte del césped y sigue por detrás de los boxes; ya no hay barreras azules en ese recorrido ni pegadas a la valla del perímetro.
- [ ] No se puede saltar, y no queda ninguna pared invisible donde estaban las barreras quitadas.
- [ ] Los zombis la rodean sin quedarse atascados, sobre todo en la unión de la valla corta con la larga y detrás de los boxes.
- [ ] Se ve y se dispara bien por encima.

**Muros de neumáticos apilados (25-dic):** no hay que colocar nada a mano; `mc_env_tyre_stacks_sur` y `mc_env_tyre_stacks_escapatoria` y sus clips ya están en el `.map` (capas `000_Global/03_Barreras` y `01_Colisiones_Clip`). Copiar `map_source` y `model_export` a la raíz de BO3 y ejecutar `build_and_deploy.ps1 -UpdateGdt -CompileMap`, luz (`-ledSilent`) y `-Link`. En partida:
- [ ] Hay pilas de neumáticos entre la recta sur y la curva sur, y en el borde norte de la escapatoria de los karts accidentados; ya no están la barrera azul baja ni los neumáticos a medio enterrar.
- [ ] No se pueden saltar ni hay huecos por los que colarse, sobre todo junto a la puerta 4.
- [ ] Los zombis las rodean sin quedarse atascados.
- [ ] Las cajas de la escapatoria siguen en su sitio, sin los dos montones de sacos de detrás.

**Todos los muros de neumáticos con el neumático de BO3 (27-dic):** no hay que colocar nada a mano; los 11 `mc_env_tyre_wall_*`, `mc_env_tyre_stacks_isleta_sur` y sus clips ya están en el `.map`. Ejecutar `build_and_deploy.ps1 -SyncMap ToBO3 -UpdateGdt -CompileMap`, luz (`-ledSilent`) y `-Link -Deploy`. En partida:
- [ ] Los neumáticos de todos los muros se ven marrones y gastados, como los sueltos del suelo, y por dentro tienen goma.
- [ ] En la isleta de césped de la curva sur ya no está el plástico blanco arrugado: hay una hilera de pilas en forma de L.
- [ ] No se puede saltar ni cruzar ningún muro, y no hay paredes invisibles donde estaba el plástico blanco.
- [ ] La puerta 3 (hueco en el muro de neumáticos) se abre y se cruza bien, sin neumáticos en medio.
- [ ] No bajan los FPS en la Recta ni en la Curva Sur, y los neumáticos no cambian de forma a la vista al alejarse.

**Dos islas entre los kerbs 2, 3 y 5 (27-dic):** no hay que colocar nada a mano, ya están en el `.map` (capa `14_Ambientacion`). Ejecutar `build_and_deploy.ps1 -SyncMap ToBO3 -UpdateGdt -CompileMap` (con NavMesh), luz (`-ledSilent`) y `-Link -Deploy`. En partida:
- [ ] Hay cuatro karts apilados, uno boca abajo, medio quemados y oxidados, rodeados de bidones, palés, tablones, chapas onduladas, asientos y garrafas, y al lado un montón de neumáticos. Nada flota ni sale con la textura de error.
- [ ] No se puede saltar ni subir a ninguna de las dos, y no se notan paredes invisibles al rodearlas.
- [ ] La horda pasa por el hueco entre las dos islas y por los lados sin atascarse, también con muchos zombis.
- [ ] El Piloto (kart) persigue por esa zona sin quedarse enganchado.
- [ ] Ya no se puede dar una vuelta ancha: hay que hacer el 8 o girar más cerrado. Si sigue siendo fácil o queda agobiante, mover las islas en `islas_kerbs_config.json`.

**Barrera azul saltable y gran hoguera del Paddock (24-dic):** no hay que colocar nada a mano, ya está en el `.map`. Copiar `map_source` a la raíz de BO3 y ejecutar `build_and_deploy.ps1 -CompileMap -Link -Deploy`. No cambia ninguna luz de Radiant, pero conviene repetir la luz (`-ledSilent`) para que los neumáticos nuevos entren en el horneado. En partida:
- [ ] La barrera azul al oeste de los boxes (de `x -186` a `x 130`, `y ≈ -865`) para al jugador andando y corriendo, y se pasa con un salto normal desde los dos lados.
- [ ] Los zombis la rodean como antes y no se quedan parados cuando el jugador salta de un lado a otro.
- [ ] La hoguera (`-60, -1150`) arde por la cima y los costados y echa humo negro; no se ven neumáticos flotando.
- [ ] No se puede entrar ni subir a la hoguera, y nadie se queda atascado en el hueco que tapa.
- [ ] El humo no molesta para ver a los zombis en la curva de al lado y no bajan los FPS.

---

## 4. Trampas: Barrera Eléctrica de la Chicane y Barrera de Fuego (`_zm_montecalo_traps.gsc`)

> **Fase 3.2 (Issue #16):** todo esto lo coloca `tools/fase3/gen_fase3_2.py` en la capa `000_Global/10_Fase3_Trampa_Trials`. Guía: `docs/FASE3_2_GUIA.md`.

| Elemento | Tipo de Entidad | `targetname` | Detalles |
| :--- | :--- | :--- | :--- |
| **Botón / Panel de compra** | `trigger_use` | `chicane_trap_trigger` | Se pueden colocar varios (uno a cada lado). Coste: `1000` pts. Requiere `power_on`. El generador pone 2, cada uno junto a una caja eléctrica roja nativa (`misc_model` `p7_electrical_box_tall_red`): **A** en la Recta junto a la puerta 5 y **B** a la salida norte de la chicane. |
| **Piloto del panel** (24-dic) | `script_struct` | `chicane_trap_light` | Lucecita FX encima de cada panel: verde = lista, roja = sin corriente, activa o enfriándose. No es una entidad `light`. |
| **Volumen de daño** | `trigger_multiple` (o `info_volume` / `trigger_radius`) | `chicane_trap_damage` | Uno solo. Cubre el pasillo en S del Paddock pegado a la barrera de plástico de la chicane, desde la puerta 5 (≈ `x -676..-60`, `y -1556..-772`). Mata a los zombis que lo tocan durante `25s`; luego `45s` de enfriamiento. Las bajas **no dan puntos ni cuentan para los Desafíos** (como las trampas de Treyarch). A los jugadores dentro les da calambrazos de `15` de vida cada segundo que **nunca los tumban**. |
| **Arcos eléctricos** (opcional) | `script_model` | `chicane_trap_arc` | Modelos FX nativos sin colisión (`p7_fxp_electric_arc_03` / `_04`). El script los esconde al empezar y los hace parpadear solo mientras la trampa está activa. Sin ellos la trampa funciona igual. |

**Barrera de Fuego (24-dic, `place_giant_f5.py`):** misma trampa con el prefijo `road_trap` en el hueco de la **puerta 6** (Recta ↔ Carretera): `road_trap_trigger` ×2 (uno a cada lado, con caja roja), `road_trap_damage`, 4 `road_trap_fx` (llamas) y 2 `road_trap_light`. Pide electricidad **y** haber comprado la puerta 6. Al mini-jefe del kart no le afecta.

**Notifies:** `montecalo_trap_on` (id de la trampa, jugador que la compró) y `montecalo_trap_off` (id). Sin trigger o sin volumen, la trampa no existe (log `[Traps]` en modo desarrollador).

---

## 5. Helicóptero estrellado *(retirado)*

El final comprable en helicóptero se quitó el 25-dic (Álvaro) y el helicóptero estrellado (`000_Global/11_Helicoptero_Estrellado`, luz `heli_wreck_fire_light`, 4 `montecalo_fx_marker`, `gen_fase3_3.py`, `fase3_3_config.json` y `_zm_montecalo_carretera.gsc`) se eliminó por completo el 29-dic-2026. Solo se conservan los nombres internos `carretera_heli_zone` y `enter_carretera_heli` para no romper triggers ni spawners.

---

## 6. Easter Egg "Gran Premio" (`_zm_montecalo_eegg.gsc`, issue #39)

Cinco pasos en orden tras `power_on`; cada uno activa su flag `eegg_step_<N>_done`. Si falta una entidad, el Easter Egg se detiene con un log `[EEGG]` en consola y el mapa sigue funcionando. Pasos, compilación y pruebas en `docs/EASTER_EGG.md`.

**Todo lo coloca `tools/fase3/gen_eegg_gran_premio.py`** (capa `000_Global/15_Easter_Egg`, posiciones en `eegg_gran_premio_config.json`). No hay que poner nada a mano.

| Paso | Elemento | Tipo de Entidad | `targetname` | Detalles |
| :--- | :--- | :--- | :--- | :--- |
| **1 y 4** | 3 semáforos: zona de disparo | `trigger_damage` | `eegg_gp_light` | `script_int` `1..3` (1 Recta, 2 puente, 3 Curva Sur), `spawnflags 0` |
| **1 y 4** | 3 semáforos: modelo | `script_model` `mc_prop_semaforo_off` | `eegg_gp_light_model` | Mismo `script_int`. El script cambia el modelo a `_red` y `_green` (los 3 van en el `.zone`). |
| **2** | Terminal de Desafíos | `trigger_use` | `montecalo_trial_terminal` | El de la sección de Desafíos. 3 Desafíos distintos. |
| **3** | Trampa de la chicane | `trigger_multiple` | `chicane_trap_damage` | Ver sección 4. 15 bajas en total. No cambiar el `targetname`: así se reconocen las bajas. |
| **5** | Luna de Sangre + El Piloto reforzado | — | — | Usa los puntos de aparición de El Piloto (sección 9). |
| **Recompensa** | Punto de power-up *(opcional, sin colocar)* | `script_struct` | `eegg_reward_drop` | Suelta un `free_perk` (o `full_ammo`). |

**Notifies:** `montecalo_eegg_light_hit`, `montecalo_eegg_trap_kill`, `montecalo_eegg_complete`. **Sonidos:** `mc_eegg_light_red`, `mc_eegg_light_green` (`tools/sonido/gen_eegg_sounds.py`).

---

## 7. Rondas, Perros Infernales y Luna de Sangre (`_zm_montecalo_rounds.gsc`)

| Elemento | Tipo de Entidad | `targetname` / `script_noteworthy` | Detalles |
| :--- | :--- | :--- | :--- |
| **Spawner de perros** | `actor_spawner_zm_dog` (prefab de perro de los Mod Tools) | `script_noteworthy` = `zombie_dog_spawner` | Uno basta para todo el mapa. Sin él, las rondas de perros no generan perros. |
| **Puntos de aparición de perros** | `script_struct` dentro del volumen de cada zona | `script_noteworthy` = `dog_location` | Colocar 2-4 por zona, enlazados al volumen igual que los spawners de zombis. |
| **Niebla de Luna de Sangre** *(opcional)* | Exploder de Radiant (FX de niebla roja/verde) | Nombre del exploder: `fx_montecalo_blood_moon` | Se enciende al empezar una ronda de perros y se apaga al terminar. Si no existe, no pasa nada. |

**Ajustes en código** (`#define` al inicio del script): puntos iniciales (`500`), activar/desactivar perros, cada cuántas rondas sale el aviso de ronda hito (`5`) y ronda del mini-jefe (`12`, ver §9).

**Notifies disponibles para otros módulos:** `montecalo_blood_moon_start`, `montecalo_blood_moon_end` y `montecalo_miniboss_round`.

**Comandos de desarrollo** (solo con `developer 1`, en la consola del juego):
- `/set montecalo_dev_points 50000`: da puntos a todos los jugadores.
- `/set montecalo_dev_power 1`: activa `power_on` para los módulos de Montecalo (las perks siguen necesitando el interruptor real).
- `/set montecalo_dev_crystals 1`: activa `crystals_destroyed` (da por rotas las Copas Pistón).

---

## 8. FX de Cliente y Atmósfera (`_zm_montecalo_fx.gsc` / `.csc`)

Los FX de cliente se disparan con **exploders de Radiant** (si no existen, no pasa nada). El fuego y el humo de la Zona 5 los enciende el servidor (§5b).

| Exploder (`script_exploder` / nombre) | Cuándo se dispara | Notas |
| :--- | :--- | :--- |
| `fx_montecalo_blood_moon` | Servidor, durante rondas de perros | Niebla/humo rojo-verde (ya existente). |
| ~~`fx_montecalo_lightning`~~ | — | **Ya no se usa (24-dic):** el relámpago cambia el cielo por script (`zm_factory_lightning_ukko`) y suena `mc_amb_thunder`. |
| ~~`fx_montecalo_crystal_break_<id>`~~, ~~`fx_montecalo_trap_active`~~ | — | **Ya no se usan (24-dic):** esos FX los lanza el script en la posición de la copa o de la trampa. |

**Cielo e iluminación base (actualizado 28-dic, issue #67, probado in-game):** `skyboxmodel` = `skybox_zm_factory`, `ssi` y `ssi1..4` = `zm_factory` en `worldspawn` (`evauto 1`, `evmin 3`, `evmax 3.5`, `evcmp 2.5`) y en los 4 `volume_sun` sin solape (`grid_density ≤ 64`, cada uno con `target -> info_null`, validados por `tools/fase2/sync_lighting_base.py --check-only`). 22 `reflection_probe` (`ao_power 1`, sin `evcomp`: 4 interiores con 6 `targetPlane0..5`, 12 exteriores del circuito sin duplicados y 6 del castillo/nacional estrictamente fuera del circuito; sonda gigante retirada, reversible con `--restore-giant-probe`). Después de cambiar luces, cielo, volúmenes o sondas, hornear con `-ledSilent +low +localprobes +forceclean +recompute` (`+medium` para la versión final) antes de linkear.

**Sin niebla de mundo (24-dic):** `volume_worldfog`, `volume_litfog` y los 2 `volume_exposure` de `place_giant_f5.py` se quitaron porque en partida la pista quedaba tapada por un gris uniforme. La Luna de Sangre se queda sin su banco de niebla. No volver a ponerlos sin probarlos antes en el juego. Salen del `.led`: tras quitarlos hay que repetir la pasada de luz (`-ledSilent`) o siguen viéndose.

**Clientfields** (todos `world`, `VERSION_SHIP`): `montecalo_blood_moon` (1 bit), `montecalo_crystal_hit` (6 bits), `montecalo_trap_active` (1 bit), `montecalo_power` (1 bit: electricidad dada). Mantener idénticos en `.gsc` y `.csc`.

## 9. Mini-jefe "El Piloto" (zombi en kart, `_zm_montecalo_kart_boss.gsc`)

**Mecánica, modelos propios y animaciones (issue #61, PR #62) probados in-game el 24-dic-2026.** En la ronda 12, el gancho `montecalo_miniboss_round` de `_zm_montecalo_rounds.gsc` llama a `level.montecalo_miniboss_spawn_func`, que ahora asigna `_zm_montecalo_kart_boss.gsc`. Después vuelve a salir cada 5-7 rondas, nunca en ronda de perros. Diseño completo en el GDD §4.

| Requisito | Detalle |
| :--- | :--- |
| **Radiant: nada obligatorio** | Sin structs propios, sale en un `dog_location` activo (los de los perros: suelo abierto y con NavMesh) y, si no hay, en un `riser_location`. Elige el más cercano a un jugador que esté a más de 400 u. |
| **Structs de spawn** (opcional) | `script_struct` con `targetname` = `montecalo_miniboss_spawn` en la carretera o el Paddock, con espacio libre y NavMesh. Si existen y están en una zona activa, tienen prioridad. |
| **Zone** (ya añadido) | `scriptparsetree,scripts/zm/_zm_montecalo_kart_boss.gsc` y `.csc` (el cliente es quien reproduce las animaciones; sin él el piloto sale congelado), `xmodel,mc_prop_kart_boss`, `xmodel,mc_char_kart_pilot`, `rawfile,animtrees/zm_montecalo_kart.atr` y 11 líneas `xanim,mc_xa_kart_*` (se crean por script; no hay que colocar nada en el `.map`). |
| **Modelos, texturas y animaciones** | Se generan en cada PC con `tools/blender/gen_kart_boss.py` (Blender, probado con la 5.2; unos 3-4 min con GPU). `build_and_deploy.ps1 -UpdateGdt` o `-Link` lo lanza solo si falta algún archivo. **No están en el repo**: el piloto sale de la malla de zombi de las Mod Tools (`model_export\t7_characters\zombies`) y las UV del kart cambian con la versión de Blender. Si se cambia el generador, volver a ejecutarlo a mano (con `--anims-only` si solo cambian los movimientos): `build_and_deploy.ps1` solo mira si faltan archivos. Los LOD los crea el Linker (50/25/10 %). |
| **Animaciones** | 4 del kart (`mc_xa_kart_drive`, `_drive_l`, `_drive_r`, `_death`) y 7 del piloto (`mc_xa_kart_pilot_drive`, `_drive_l`, `_drive_r`, `_pain`, `_attack`, `_eject`, `_slump`). Los movimientos se calculan en `tools/blender/kart_boss_anim.py` (ajustes al principio del archivo: giro de ruedas y volante, inclinación, vibración, sacudidas de cabeza de poseído con `POSSESSED`, distancia a la que cae el piloto). Una animación nueva hay que añadirla en **6 sitios**: ese archivo, `animtrees/zm_montecalo_kart.atr`, la `.zone`, el `#precache` del `.gsc`, `get_anim_by_id` del `.csc` (con el mismo número que manda el `.gsc`) y la lista del generador en `build_and_deploy.ps1`. En el GDT van con `type delta` + `useBones 1`, y los dos modelos con `type animated`. |
| **Spawner** | Ninguno nuevo: reutiliza los `zombie_spawner` normales de las zonas activas. |
| **Ajustes** | `#define` al inicio del script: rondas, vida, escalado de velocidad (`0.85` base hasta ronda 12, `+0.005`/ronda, tope `0.95`), daño del atropello, escape (`-36.9, -21, 23.6`) y animación (`KART_ANIM_*`: ritmo de las ruedas y grados/s para entrar en curva; `KART_PAIN_*`, `KART_ATTACK_*`, `KART_EJECT_*`). `KART_EJECT_DIST` debe coincidir con `EJECT_DIST` de `kart_boss_anim.py`. `KART_HIDE_BRAIN 0` deja ver el zombi "cerebro" para depurar. |
| **Sonido del motor** (rama `feature/motor-kart-boss`) | Alias `mc_kart_boss_engine_start`, `mc_kart_boss_engine_loop` y `mc_kart_boss_engine_death` en `sound/aliases/zm_montecalo_aliases.csv` (`Vol 98–100`, `DistMin 260–280`; fuente añadida en `sound/zoneconfig/zm_montecalo.szc`). `build_and_deploy.ps1 -Link` genera los WAV en `<BO3>\sound_assets\zm_montecalo\` si faltan o si ha cambiado el generador (huella en `gen_kart_engine.stamp`; ya no hay que borrarlos a mano) (`tools/sonido/gen_kart_engine.py`, normalización `0.88–0.95`) y copia el CSV a `<BO3>\share\raw\sound\aliases\`. Si se enlaza desde el Launcher, hacer antes esos dos pasos a mano o el sonido del mapa entero falla. `#define KART_SND_* ""` silencia cada sonido. |
| **Verlo sin esperar a la ronda 12** | `linker_modtools.exe` elimina los bloques `/# ... #/` y la consola del BO3 retail no acepta `/set` ni dvars propios, así que `montecalo_dev_kart` no funciona en el juego normal. Para probar: poner `montecalo_MINIBOSS_ROUND` a `2` en `scripts/zm/_zm_montecalo_rounds.gsc`, enlazar y jugar hasta la ronda 2 (sale entre 12 y 25 s después de empezar). Devolverlo a `12` antes de subir. |
| **Qué mirar en la prueba** | (1) Las ruedas giran hacia delante y más rápido cuanto más corre. (2) En curva giran las ruedas delanteras y el volante hacia el mismo lado, y el piloto se inclina hacia dentro sin soltar las manos. (3) Zarpazo al acercarse a un jugador y sacudida al dispararle. (4) Muerte en campo abierto: sale despedido por delante; pegado a una valla: se desploma en el kart. (5) A los 12 s los restos se hunden y no queda nada flotando. Si sale todo rígido, revisar que `_zm_montecalo_kart_boss.csc` esté en la `.zone` y en el `#using` de `zm_montecalo.csc`, y en el log del Linker `mc_xa_kart` y `zm_montecalo_kart.atr`. |
| **Notifies** | `montecalo_kart_boss_spawned` (ai) y `montecalo_kart_boss_killed` (origin, attacker), por si los Trials o el Easter Egg los quieren usar. |

## 10. Entidades Estándar de BO3 según el GDD (prefabs de los Mod Tools)

Estas no las controla ningún script custom: basta con colocar el prefab estándar en la zona indicada.

> **Fase 2 (hecho):** todo colocado en su zona del GDD. Posiciones exactas en `docs/ESTADO_MAPA_RADIANT.md` §5.

| Elemento | Zona (GDD) | Prefab / entidad | Estado |
| :--- | :--- | :--- | :--- |
| **Spawns de jugador** (x8) | `start_zone` | `info_player_start` + `player_respawn_point` + 8 `initial_spawn_points` | ✅ Dentro del Bar (cuadrícula 2×4 en centro libre entre barra y mesas, `z=223`, `gen_bar_interior.py`). |
| **Arma de pared inicial** (escopeta) | `start_zone` | Prefab de wallbuy | ✅ Pared sur del Bar, por fuera. |
| **Quick Revive** | `start_zone` | Prefab de perk `vending_revive` | ✅ Nicho de pared norte **dentro del Bar** (`2067.2, -818.7, 222`, `yaw 348.16`, 2026-12-18). |
| **Juggernog** | `curva_sur_zone` | Prefab de perk `vending_jugg` | ✅ Caseta contra la valla oeste (`-2028.1, -1629.7`, 2026-12-24). |
| **Wallbuys de subfusil / fusil de asalto** | `curva_sur_zone` | `spawnable_weapon_smg_standard` / `spawnable_weapon_ar_standard` | ✅ Pegados a barreras. |
| **Speed Cola** | `recta_meta_zone` | Prefab de perk `vending_sleight` | ✅ Caseta contra la valla norte, junto a la puerta 6 (`131.6, -366.2`, 2026-12-24). |
| **Stamin-Up** | `recta_meta_zone` | Prefab `vending_marathon_struct` | ✅ Caseta contra la valla norte, lado oeste (`-1173.8, -203.1`, 2026-12-24). |
| **Double Tap 2.0** | `paddock_central_zone` | Prefab `vending_doubletap2` | ✅ Dentro de la carpa este, contra la lona sur (`739.6, -1164.9`, 2026-12-24). |
| **Mule Kick** (tercera arma) | `curva_sur_zone` | `script_struct` `zm_perk_machine` | ✅ Caseta contra la valla sur (`-438.9, -2154.1`, 2026-12-31). Pendiente de prueba (§14j). |
| **Wunderfizz** | `curva_sur_zone` | `script_model` con `targetname` `mc_wunderfizz` | ✅ Caseta contra la valla sur (`-1291.1, -2343.7`, 2026-12-31). Pendiente de prueba (§14j). |
| **Máquina de chicles** | `start_zone` | Prefab `vending_bgb_struct` | ✅ Caseta contra la valla sur, frente al Bar (`1934, -1485.4`, 2026-12-31). Pendiente de prueba (§14j). |
| **ICR-1 de pared** | `paddock_central_zone` | `script_struct` `mc_wallbuy_icr` + tiza `mc_prop_wallbuy_icr` | ✅ Lona sur de la carpa este, enfrente del interruptor (`576.91, -1162.11`, `yaw 348.56`, 2026-12-25). La compra la crea `_zm_montecalo_wallbuys.gsc`: no ponerle `weapon_upgrade`. Desde el 28-dic el arma está oculta hasta la primera compra (solo se ve la tiza); no hay que tocar nada en Radiant, basta con `-Link`. Falta verla en partida. |
| **Interruptor de electricidad** | `paddock_central_zone` | Prefab `power_switch` | ✅ Dentro de la carpa este (`mc_bldg_box_east`, `644.12, -975.03, 167.5`, `yaw 348.5`), pegado a la pared interior norte. **24-dic:** la estantería de al lado (`place_giant_f2.py`) se ha movido 32 u. al oeste (`567.8 -970`) porque lo tapaba; falta verlo en partida. |
| **Caja Misteriosa (inicial)** | `paddock_central_zone` | `zbarrier_zmcore_MagicBox` (`start_chest_zbarrier`) + struct `treasure_chest_use` (`start_chest`) a `z + 15` sobre `_prefabs/zm/zm_core/buyable_magic_box_start.map` | ✅ Caja real con ladrillos (`p7_cinder_block`), tablón y `clip` permanente (también vacía con el oso y las cajas negras). |
| **Cajas extra** (Fire Sale / caja que se mueve) | `curva_sur_zone`, `recta_meta_zone`, `carretera_heli_zone` | Igual que la inicial: prefab `buyable_magic_box_start.map` debajo + `chest_curva`, `chest_recta` y `chest_carretera` a `z + 15` | ✅ (31-dic: las 4 ubicaciones comparten base de ladrillos, tablón y `clip` permanente incluso vacías) |
| **Armas de pared nuevas** (24-dic) | Bar, Recta, Paddock, Carretera | `spawnable_weapon_frag_grenade`, `_smg_fastfire`, `_ar_longburst`, `_ar_marksman` | ✅ `place_giant_f5.py`, pendiente de prueba |
| **Reaparición por zona** (24-dic) | Las 5 zonas | `player_respawn_point` con `script_noteworthy` = zona, y 4 structs `<zona>_respawns` | ✅ `place_giant_f5.py`. El de `start_zone` tenía `start_room`, que no es ninguna zona. |
| **Pack-a-Punch** | `castillo_zone` | Prefab de PaP | ✅ Patio del castillo (`-15462.6, -10227.31, 531.5`, `yaw 92.19`). Se llega con el transportador tras `power_on`. Lo mueve `tools/entorno/place_castillo.py`. |
| **Barricadas reparables** (x11) | `start_zone` (3), `curva_sur_zone` (4), `recta_meta_zone` (4) | `_prefabs/zm/zm_core/barricade_reciever_wood.map` (`script_string` único por ventana) | ✅ 25-dic: 8 nuevas y nombre propio para cada una (pruebas en §14e). Las 3 de la valla sur son de la Fase 2.5. Fase 2.7: paneles de tablones a los lados de cada ventana (`gen_window_fill.py`); desde el 13-dic los sustituye la **valla de madera** `mc_env_fence_wood_c`, que llega hasta el marco de cada ventana (`tools/entorno/gen_fence_wood.py`). **24-dic: integradas en la valla** (`tools/fase2/place_fence_windows.py`): prefab, clips y riser pasan al plano de la valla y el marco visible es el modelo `mc_env_fence_window`. |

---

## 10b. Decorado identificativo del circuito real: Bar, pianos y cartel (PR #29)

No los usa ningún script ni tienen `targetname`: son decorado. Esta tabla sirve para comprobar que están bien en Radiant y en partida tras un pull. Detalle completo en `docs/ESTADO_MAPA_RADIANT.md` §1 (Bar y pianos) y §8 (cartel).

| Elemento | Capa / modelo | Qué hace falta para que salga | Qué comprobar |
| :--- | :--- | :--- | :--- |
| **Bar rediseñado** (barra en L al fondo, mural, 2 TVs, 3 mesas con 2 sillas en la cristalera) | `000_Global/05_Interior_Bar` (`tools/bar_interior/gen_bar_interior.py`) | Material `mc_mat_bar_mural` en el GDT + textura `texture_assets/zm_montecalo/mc_img_bar_mural_c.tif` (la regenera `tools/build_and_deploy.ps1` si falta) y `gdtdb /update`. | El logo del mural no sale desplazado (si sale, seleccionar la cara y pulsar **Fit** en el Surface Inspector). Las puertas sur y noroeste y el centro (spawns) siguen libres. |
| **Pianos azul y blanco** | `000_Global/01_Pianos`, `mc_graybox_kerbs` (`tools/entorno/place_kerbs.py`, `origin 0 0 3.5`) | Nada extra: sin colisión, no afecta al NavMesh. **Re-ejecutar `place_kerbs.py` tras regenerar `01_Suelo_Jugable`.** | Se ven por encima del asfalto y el césped en todo el trazado, sin parpadeo (*z-fighting*). |
| **Cartel "Karting MonteCalo - Vimianzo, A Coruña"** | `000_Global/02_Edificios`, `mc_bldg_cartel_cordon` (lona añadida con `tools/entorno/fix_cartel_cordon.py`) | Copiar `model_export/zm_montecalo/02_edificios/mc_bldg_cartel_cordon.XMODEL_BIN` del repo a `<BO3>\model_export\zm_montecalo\02_edificios\` (material `mc_mat_cartel_cordon`). | La lona se ve por las dos caras, no solo el marco y los postes. |

## 10c. Fondo real del LiDAR (`000_Global/14_Fondo_Real`, 24-dic)

Decorado sin `targetname` ni scripts. Lo genera `tools/entorno/gen_vista.py`; no hay que colocar nada a mano.

**Para probarlo:** copiar del repo a la raíz de BO3 el `.map` y `model_export/zm_montecalo/`, ejecutar `build_and_deploy.ps1 -UpdateGdt` (materiales y modelos nuevos), generar `mc_img_vista_trees_c.tif` y las 33 losetas del monte `mc_img_vista_monte_NN_c/_n.tif` (los crea `build_and_deploy.ps1` si faltan; unos minutos y 0,7 GB en `texture_assets`), **compilar** el mapa, **iluminar** (`-ledSilent +low +localprobes +forceclean +recompute`, porque cambia la caja de cielo y las 22 `reflection_probe`) y **enlazar**. Incluye **260 arbustos nativos** en posiciones reales del matorral LiDAR (`tools/entorno/lidar/matorral.csv`) bordeando las vallas y el talud norte.

| Qué comprobar | Dónde mirar |
| :--- | :--- |
| Monte con bosque detrás de la carretera de la Zona 5 | Desde el puente y la Recta, hacia el norte del mapa |
| Carretera nacional, valle y colinas | Desde el puente y la terraza del Bar, hacia el sur del mapa |
| Sin rendijas donde acaba el suelo jugable | Zona 5 y vallas sur y oeste |
| *(27-dic)* Monte con hierba, tierra y rocas nítidas, sin juntas entre losetas ni huecos por los que se vea el cielo | Dando la vuelta a la muralla del castillo |
| *(28-dic)* El hueco entre los troncos queda algo tapado por árboles jóvenes iguales a los demás, sin exceso | Zona 5, puente y Recta, mirando al monte |
| *(27-dic)* El monte no queda ni negro ni quemado de noche (si pasa: `terreno_monte` → `brillo` en `vista_config.json` y relanzar `gen_vista.py`) | Muralla, puente y Zona 5 |
| FPS y tiempo de compilación | Comparar con `main` desde el puente |
| La luz del circuito no cambia | Curva sur y paddock |

### Castillo de Vimianzo y nacional hasta su puente (25-dic, sin probar)

Tampoco hay que colocar nada a mano: todo está en el `.map`, capa `14_Fondo_Real`. La colisión del patio está en `16_Castillo` (§14f). **El castillo remodelado son 4 modelos en el mismo punto y giro** (`mc_env_castillo`, `_torres`, `_patio`, `_foso`): los coloca `gen_vista.py`, tras `gen_decorado.py`.

1. `build_and_deploy.ps1 -SyncMap ToBO3` (copia el `.map` y los modelos del repo a la raíz de BO3).
2. `build_and_deploy.ps1 -UpdateGdt -CompileMap`. Si faltan las texturas `mc_img_castillo_*` y `mc_img_nacional_*`, las genera solo (necesita Blender, segundos).
3. **Iluminar** desde `BO3_ROOT\bin`: `.\radiant_modtools.exe -ledSilent +low +localprobes "<ruta absoluta del .map>"` y pulsar **No** al guardar. Hace falta porque hay 3 luces nuevas.
4. `build_and_deploy.ps1 -Link -Deploy`.

| Qué comprobar | Dónde mirar |
| :--- | :--- |
| El castillo se intuye al final de la nacional, con luz cálida suave | Desde la pasarela, hacia el sur |
| No parpadean las líneas de la carretera ni se ven grietas en el terreno | Pasarela y terraza del Bar |
| La muralla no pierde las almenas de lejos (los LOD son automáticos) | Pasarela, con la mira de un arma |
| FPS | Comparar en la pasarela con la versión anterior |

---

### Boxes viejos (carpas del Paddock, 24-dic-2026)

No hay que colocar nada a mano: `mc_bldg_box_west`, `mc_bldg_box_east` y `mc_env_box_crates` ya están en el `.map`. Para verlos en cada PC:

1. Copiar esos 3 `.XMODEL_BIN` de `model_export/zm_montecalo/02_edificios/` del repo a `<BO3>\model_export\zm_montecalo\02_edificios\`, y el `.map` a `<BO3>\map_source\zm\`.
2. Generar las texturas: `& $py tools\entorno\gen_paddock_tents.py --only-textures`.
3. `gdtdb /update`, compilar el mapa (BSP + NavMesh), iluminar y linkear.
4. Probar en partida: rotos y costuras se ven por las dos caras, no se ve la trasera del interruptor, los zombis cruzan las carpas de oeste a este y no se atascan en las cajas, y el teletransporte se usa sin estorbos.

## 11. Desafíos del Circuito / Trials (`_zm_montecalo_trials.gsc`)

> **Fase 3.2 (Issue #16):** `tools/fase3/gen_fase3_2.py` coloca el terminal (kiosco nativo `p7_cai_sign_inteactive_kiosk` + `trigger_use`) en la Recta (≈ `-412, -476`) y una zona de control en la curva de la Juggernog (Curva Sur oeste, radio 300 u. alrededor de `-1700, -1650`). Guía: `docs/FASE3_2_GUIA.md`.

| Elemento | Tipo de Entidad | `targetname` | Obligatorio | Detalles |
| :--- | :--- | :--- | :--- | :--- |
| **Terminal de desafíos** | `trigger_use` | `montecalo_trial_terminal` | Sí (sin él, los desafíos no existen; solo hay un log `[Trials]`) | Uno solo en todo el mapa. Coste `500` pts. El primer reto es siempre *Cuerpo a cuerpo* (también al empezar el paso 2 del Easter Egg) y el resto aleatorios sin repetir seguidos; al completarlo se recoge aquí la recompensa. Cooldown de `30` s tras recoger la recompensa o fallar. Colócalo junto a un modelo de panel/ordenador (p. ej. en boxes o en el Paddock). No necesita electricidad. |
| **Zona de control** | `trigger_multiple` | `montecalo_trial_zone` | No | Puede haber varias (p. ej. una curva técnica y el Paddock). Para el reto "Control de curva" cuenta la baja si el **jugador que la hace** está dentro de alguna. Sin ninguna, ese reto se quita del pool. `script_string` (opcional) = nombre del sitio que sale en el aviso del reto (p. ej. `la curva de la Juggernog`); se usa el de la primera zona. |

**Retos** (bajas de todo el equipo; objetivo y tiempo ajustables con `#define`):

| Reto | Objetivo | Tiempo |
| :--- | :--- | :--- |
| Tiro limpio | `10` bajas a la cabeza (sin cuerpo a cuerpo) | `60` s |
| Cuerpo a cuerpo | `6` bajas cuerpo a cuerpo | `60` s |
| Control de curva | `15` bajas dentro de `montecalo_trial_zone` | `60` s |
| Vuelta rápida | `20` bajas de cualquier tipo | `45` s |

**Recompensa** (una sola vez por reto, al usar el terminal): `1000` pts para cada jugador válido (+`250` por cada reto ya superado, tope `3000`) y un power-up aleatorio (`full_ammo`, `double_points`, `insta_kill` o `carpenter`) a los pies de quien la recoge.

**Flags:** `trial_active`, `trial_cooldown`, `trial_reward_ready`. **Notifies:** `montecalo_trial_started`, `montecalo_trial_kill`, `montecalo_trial_completed`, `montecalo_trial_failed`.

---

## 12. Taller de Boxes: Crafteo, Torreta y Nitro (**retirado del mapa el 24-dic**)

> **No está en el juego.** Álvaro lo retiró el 24-dic: no hay mesas, torreta ni piezas en el `.map`, y `zm_montecalo.gsc` ya no inicia `_zm_montecalo_craftables.gsc`, `_sentry.gsc` ni `_overdrive.gsc`. Los tres scripts siguen en el repo y en la zone. Para recuperarlo: volver a llamar a sus `init()` y colocar lo de esta sección.

Cada pieza aparece en **1 punto aleatorio por partida** entre sus `script_struct`. Coloca **2-4 structs por pieza** repartidos por el mapa. Si a una receta le falta la mesa o algún punto de spawn de una pieza, esa receta entera se desactiva (log `[Craft]`) y el resto del mapa sigue igual.

**Piezas** (todas: `script_struct`, `targetname` = `craft_part_spawn`):

| Receta | Pieza | `script_noteworthy` |
| :--- | :--- | :--- |
| Torreta de Boxes | Batería | `sentry_battery` |
| Torreta de Boxes | Cañón | `sentry_barrel` |
| Torreta de Boxes | Sensor | `sentry_sensor` |
| Estación de Nitro | Depósito de Nitro | `overdrive_tank` |
| Estación de Nitro | Inyector | `overdrive_injector` |
| Estación de Nitro | Válvula | `overdrive_valve` |

> **Modelo de la pieza:** si el struct tiene la clave `model` (p. ej. `p7_zm_..._part`), se usa ese modelo; si no, un placeholder (`p7_zm_power_up_carpenter`). Un modelo custom tiene que estar en la zone (`xmodel,<nombre>`). El trigger de recogida (radio 48, alto 64) lo crea el script: coloca el struct a la altura del suelo o de la mesa donde debe verse la pieza.

**Mesas y torreta:**

| Elemento | Tipo de Entidad | `targetname` | Detalles |
| :--- | :--- | :--- | :--- |
| **Mesa de la Torreta** | `trigger_use` (+ modelo de mesa de trabajo) | `craft_bench_sentry` | Muestra las piezas que faltan; con las 3, se construye (2,5 s) y activa `craft_sentry_built`. |
| **Torreta** | `script_model` | `montecalo_sentry_gun` | Punto de montaje en Boxes. Gira en Yaw/Pitch hacia el objetivo: el modelo debe mirar a +X (si no, ajustar `SENTRY_YAW_OFFSET`). Dispara desde 40 u sobre su origen. |
| **Activación de la Torreta** | `trigger_use` | `montecalo_sentry_trigger` | Junto a la torreta. Coste `1000`, activa `45` s, recarga `60` s. Radio de detección `1200` u con línea de visión. Las bajas cuentan para quien la activó. |
| **Mesa de Nitro** | `trigger_use` (+ modelo de mesa/bombona) | `craft_bench_overdrive` | Construida, la propia mesa vende **Nitro de Circuito**: coste `750`, `20` s de velocidad ×1.3, cooldown de `60` s por jugador. Se pierde al caer abatido. Sugerencia: Paddock. |

**Flags:** `craft_sentry_built`, `craft_overdrive_built`, `sentry_active`. **Notifies:** `montecalo_craft_part_picked`, `montecalo_craft_built`. **Fogonazo de la torreta:** `weapon/fx_muz_md_rifle_3p`.

---

## 13. Secretos: Canción Secreta y Radios de Lore (`_zm_montecalo_secrets.gsc`)

| Elemento | Tipo de Entidad | `targetname` | `script_int` | Detalles |
| :--- | :--- | :--- | :--- | :--- |
| **Objetos de la canción** (x3 recomendado) | `trigger_use` (+ modelo: osito, altavoz, trofeo...) | `montecalo_music_ee` | — | Sin texto de ayuda (es un secreto). Cada uno se activa una vez. Con todos: canción, flag `music_ee_activated` y `+1000` pts al equipo. Funciona con cualquier número de objetos. |
| **Radio de lore 1** | `trigger_use` (+ modelo de radio) | `montecalo_lore_radio` | `1` | Diario de la Dra. Valcárcel (llegada al circuito). |
| **Radio de lore 2** | `trigger_use` (+ modelo de radio) | `montecalo_lore_radio` | `2` | Informe del Capitán Ruiz (perímetro). |
| **Radio de lore 3** | `trigger_use` (+ modelo de radio) | `montecalo_lore_radio` | `3` | Diario de Valcárcel (el brote en boxes). |
| **Radio de lore 4** | `trigger_use` (+ modelo de radio) | `montecalo_lore_radio` | `4` | Canal de evacuación (convoy en la carretera norte). |

Solo suena una radio a la vez; se pueden volver a escuchar. Cada cinta nueva muestra "Cinta de Lore X/N descubierta" (N = radios válidas colocadas). Con todas: flag `lore_all_heard`. Una radio sin `script_int`, duplicada o sin texto en `build_lore_tapes()` se ignora con log.

> **Colocado (24-dic, `place_giant_f5.py`):** 3 ositos (Bar, Curva Sur y Recta) y las 4 radios (Bar, Recta, Paddock y carretera norte).

**Audio:** `mc_secret_song` es una caja de música **provisional** hecha por script, y `mc_radio_static` la estática. Para poner una canción de verdad (con derechos), basta con sustituir el WAV en `sound_assets\zm_montecalo\` y quitarlo de `gen_ambience.py`.

---

## 14. HUD del Circuito (`_zm_montecalo_hud.gsc`)

No requiere ninguna entidad extra en Radiant: lee automáticamente los `info_volume` de zonas, los contadores de las Copas Pistón (`_zm_montecalo_crystals.gsc`), la Luna de Sangre (`_zm_montecalo_rounds.gsc`), los Desafíos (`_zm_montecalo_trials.gsc`), y el Nitro (`_zm_montecalo_overdrive.gsc`).

- **Zona actual (por jugador):** esquina superior izquierda (`y=12`, con indicador `[NITRO]` activo) + banner centrado arriba (`y=22`) con fundido suave al entrar en una zona nueva (`Curva Sur`, `Curvas Técnicas`, `Recta de Meta`, `Paddock Central`, `Carretera`).
- **Electricidad / PaP:** esquina superior izquierda (`y=30`).
- **Aviso de Luna de Sangre:** indicador pulsante en rojo (`y=46`) durante las rondas de perros.
- **Estado de Desafíos / Trials:** esquina superior izquierda (`y=62`: activo, recompensa lista en el terminal, recargando o total completados) + marcador centrado (`y=14`, progreso `X/N`) y cuenta atrás nativa `SetTimer` debajo (`y=32`) mientras dura un reto.

---

## 14b. FX de Motores de Karts y Ambiente Nocturno de Carretera (`_zm_montecalo_fx.gsc`)

| Elemento | Tipo de Entidad | `targetname` | `script_string` | Detalles |
| :--- | :--- | :--- | :--- | :--- |
| **Emisor motor de kart** (x5, generado por `place_infield_surfaces.py`) | `script_struct` | `kart_engine_fx` | `"smoke"` o `"fire"` | Reproduce `smoke/fx_smk_line_25_black` en todos los structs y, si `script_string == "fire"`, añade `fire/fx_fire_barrel_30x30` + `fire/fx_fire_barrel_embers_30x30` sobre el bloque motor. |
| **Bruma baja rasante** (x16, generado por `gen_road_puddles_fx.py`, capa `04_Charcos_FX`) | `script_struct` | `montecalo_ambient_fx` | `"ground_fog_slow"`, `"ground_fog_wind"` o `"ground_fog_factory"` | Reproduce `fog/fx_fog_ground_flat_rolling_slow_sm`, `fog/fx_fog_ground_light_wind_150x150` o `dlc0/factory/fx_fog_ground_light_md_factory` en curvas, quitamiedos, Bar, carpas y carretera exterior. |
| **Motas y polillas en farolas/Bar** (x13 + x3, generado por `gen_road_puddles_fx.py`) | `script_struct` | `montecalo_ambient_fx` | `"light_motes"` o `"light_moths"` | Reproduce `dlc0/factory/fx_dust_motes_150x150_factory` bajo 7 farolas del circuito (`"motes": true` en `fase2_config.json`), las 4 de la carretera y la fachada sur del Bar, y `animals/fx_moth_light_source_white` en 3 farolas clave. |
| **Bengala roja en escapatoria Z1** (x2, generado por `gen_road_puddles_fx.py`) | `script_struct` | `montecalo_ambient_fx` | `"flare_embers"` y `"flare_smoke"` | Reproduce `fire/fx_fire_embers_rubble_10x10` y `smoke/fx_smk_line_25_black` en la punta de la bengala junto a las cajas de armas y su luz `runoff_flare_red_light`. |
| **Hoguera de neumáticos** (x6, generado por `place_ambientacion.py`, capa `14_Ambientacion`) | `script_struct` | `montecalo_ambient_fx` | `"tyre_fire"`, `"kart_engine_fire"`, `"kart_engine_embers"` y `"kart_engine_smoke"` | Reproduce `fire/fx_fire_ground_rubble_50x50`, fuego, ascuas y humo de motor sobre los neumáticos de la escapatoria suroeste (`-1805 -2388`). Sin entidad `light`. |
| **Gran hoguera del Paddock** (x21, generado por `place_tyre_pyre.py`, capa `14_Ambientacion`) | `script_struct` | `montecalo_pyre_fx` | `"pyre_flame_lg"`, `"pyre_flame_md"`, `"pyre_flame_base"`, `"pyre_embers_core"`, `"pyre_embers_air"`, `"pyre_smoke_col"`, `"pyre_smoke_puff"` y `"pyre_glow"` | Los enciende cada cliente (`_zm_montecalo_tyre_pyre.csc`). Mover o quitar en `tyre_pyre_config.json`, no a mano. |
| **Bidones ardiendo** (x3, generado por `place_ambientacion.py`) | `script_struct` | `montecalo_ambient_fx` | `"kart_engine_*"` | Fuego en la boca de los bidones de `-1862 -560`, `-568 -716` y `300 -1893`. Sin entidad `light`. No hay que colocar nada a mano en Radiant. |
| **Bidones ardiendo de la carretera** (x4, generado por `place_carretera_props.py`, capa `14_Ambientacion`) | `script_struct` | `montecalo_ambient_fx` | `"kart_engine_fire"` y `"kart_engine_embers"` | En `1024 -102`, `-427 112`, `-1723 -171` y `-2399 -601`. Sin entidad `light`. |
| **Atmósfera viva estilo *The Giant*** (x31 FX + x15 `FXAnim`, generado por `place_giant_f3.py`, capa `14_Ambientacion`) | `script_struct` / `misc_model` / `scriptbundle_scene` | `montecalo_ambient_fx` | `"water_drip_phys"`, `"water_drip_slow"`, `"dust_motes_lamp"`, `"dust_fall_sm"`, `"elec_sparks_sm"`, `"elec_sparks_wind"`, `"barrel_fire_light"`, `"embers_blowing"`, `"ash_float"`, `"rubble_smoke"` | Goteras con física en los huecos rotos del falso techo del Bar/Baño, motas de polvo bajo los plafones LED y focos de boxes, chispas en electricidad/puente, parpadeo cálido en bidones/hoguera, brasas, ceniza, humo de coches + 10 papeles al viento, 4 cadenas balanceándose y 1 cable chispeando (`p7_fxanim_gp_wire_sparking_ground_01_bundle`). Todo precacheado en `_zm_montecalo_fx.gsc` y `zm_montecalo.zone`. |

---

### Carretera de fuera del circuito (25-dic, **sin probar en partida**)

**No hay que colocar nada a mano en Radiant.** Con Radiant cerrado y la rama en la carpeta del mapa:
1. `tools\build_and_deploy.ps1 -SyncMap ToBO3 -UpdateGdt -CompileMap` (la primera vez genera los 3 coches quemados en `model_export\zm_montecalo\07_coches_quemados`; tarda menos de un minuto). Hace falta compilar con NavMesh porque hay clips nuevos.
2. `tools\build_and_deploy.ps1 -Link -Deploy`. No hay luces nuevas, así que no hace falta `-ledSilent` por este cambio.

**Qué mirar en partida:**
- [ ] El coche de al lado de los troncos se ve quemado y destrozado, sin cristales.
- [ ] El sedán, los dos compactos y la cabina de camión no flotan ni se ven de color liso o con el damero de textura que falta.
- [ ] Se puede correr toda la carretera con una horda detrás; los zombis rodean los coches y no se atascan.
- [ ] Arden 4 bidones y no baja el rendimiento al mirar la carretera entera.

---

## 14c. Mejoras inspiradas en *The Giant* (24-dic, **sin probar en partida**)

**No hay que colocar nada a mano en Radiant.** `tools/entorno/place_giant_f5.py` lo pone todo en la capa `000_Global/15_Mejoras_Giant` y `tools/fase2/gen_lighting.py` cambia las farolas. La única luz nueva de este grupo es la de la gran hoguera (`mc_light_tyre_pyre`, `place_tyre_pyre.py`).

| Elemento | Entidad / `targetname` | Qué hace |
| :--- | :--- | :--- |
| **Farolas y focos con la electricidad** (desde el 29-dic, todos menos el Bar: ver §14i) | `script_model` `mc_power_lamp` + su `light` con `lightingstate2 0` | Apagadas hasta `power_on`; entonces el script cambia el modelo y pasa al estado de luz 1. Se eligen con `"power"` en `fase2_config.json`. |
| **Perks iluminadas con la electricidad** (las 6 con máquina) | Solo script (`_zm_montecalo_perks.gsc`, `zm_usermap::perk_init()`) | Cada máquina enciende su FX de luz de *The Giant* unos 3 s después de `power_on`. No añade ninguna `light`. En solitario, Quick Revive ya empieza encendida. |
| **Megafonía** (7) | `script_struct` `mc_pa_speaker` + altavoz en el poste | Avisos de electricidad, teletransporte, trampas, kart, y Luna de Sangre (`_zm_montecalo_pa.gsc`). |
| **Sonido ambiente** (12) | `script_struct` `mc_snd_emitter` (`script_sound` = alias; `script_string` `power` u `oneshot`) | Viento, fuego, zumbido de farolas y crujidos de metal. |
| **Reverberación** (Bar y carpas) | `trigger_multiple` `ambient_package` (`script_ambientroom` = `mc_room_bar`, `mc_room_tent`) | Salas definidas en `sound/ambients/zm_montecalo_ambient.csv`. |
| **Zombis rezagados** | Solo script (`_zm_montecalo_cleanup.gsc`) | Los que quedan muy lejos o en zonas sin jugadores reaparecen cerca. |

**Para probarlo**, con la prueba del kart terminada y esta rama puesta en la carpeta del mapa:
1. Cerrar Radiant y copiar a la raíz de BO3 los 7 modelos nuevos (4 del Easter Egg y 3 Copas Pistón): `Copy-Item model_export\zm_montecalo\05_entorno\mc_prop_semaforo_*, model_export\zm_montecalo\05_entorno\mc_prop_wallbuy_thundergun* ..\..\model_export\zm_montecalo\05_entorno\` y `New-Item -ItemType Directory -Force ..\..\model_export\zm_montecalo\04_props; Copy-Item model_export\zm_montecalo\04_props\mc_prop_copa_piston_* ..\..\model_export\zm_montecalo\04_props\`.
2. `tools\build_and_deploy.ps1 -SyncMap ToBO3 -UpdateGdt -CompileMap` (copia el `.map` del repo a la raíz de BO3, registra los modelos y compila). Sirve también para el Easter Egg (§6), la gran hoguera con la barrera saltable (§3) y las Copas Pistón (§2). Las texturas de las copas las hace Blender la primera vez.
3. Hornear la luz con `-ledSilent +low +localprobes` (pulsar **No** al guardar): sin esto no cambian las farolas y, si el `.led` es anterior al arreglo, vuelve la niebla que tapaba la pista.
4. `tools\build_and_deploy.ps1 -Link -Deploy` (genera solo los sonidos nuevos).

**Qué mirar en partida:**
- [ ] Al morir y volver, se reaparece en la zona de los compañeros y no siempre en el Bar.
- [ ] Al dar la luz se encienden las farolas y suena el arranque (detalle en §14i).
- [ ] Las perks están sin luz antes de la corriente (salvo Quick Revive en solitario) y unos 3 s después de darla se iluminan las 6. Para este cambio basta con `-Link -Deploy`.
- [ ] La pista se ve igual de bien que antes de estas mejoras (la niebla nueva se quitó el 24-dic).
- [ ] Los relámpagos iluminan el cielo sin dejarlo negro (cielo por script + `skybox_zm_factory` a la vez: es lo que más dudas da).
- [ ] La Barrera de Fuego mata zombis, no tumba jugadores y no deja llamas al apagarse.
- [ ] La trampa eléctrica de la chicane (curva 5) se compra en las dos cajas rojas (1000), se ven los arcos, mata zombis durante 25 s y a los jugadores les hace daño sin tumbarlos.
- [ ] La gran hoguera ilumina el suelo y la carpa de al lado sin quemar la imagen.
- [ ] La caja de la Carretera y las 4 armas nuevas se compran. Esas 4, el subfusil y el fusil de la Curva Sur quedan pegados a la pared y mirando hacia fuera.
- [ ] Ningún mueble nuevo atasca a los zombis (caja de la Carretera, cajas rojas y altavoces).
- [ ] La megafonía se entiende y no molesta; el viento no tapa a los zombis.
- [ ] El teletransporte limpia de zombis la llegada y no se pierden rondas por zombis rezagados.
- [ ] Subida a meta: se puede correr pegado a la valla sur, bajo el arco y junto al cartel del cordón sin chocar con nada invisible. Igual en la valla norte. No hay que colocar nada en Radiant; sí compilar el `.map` con NavMesh y enlazar.
- [ ] Las vallas y las puertas de pago siguen cerrando: no se puede salir del mapa ni cambiar de zona sin pagar.

**Aplazado:** convertir el decorado en prefabs y optimizar por FPS (hace falta medir en partida).

---

## 14d. Diálogos de los personajes (24-dic, **sin probar en partida**)

**En Radiant no hay que colocar nada.** Las zonas comunes de las Mod Tools no traen las voces de Dempsey, Nikolai, Richtofen y Takeo, y `zm_usermap.gsc` no carga ninguna tabla de frases: por eso estaban mudos.

| Pieza | Archivo |
|---|---|
| Qué frase suena en cada momento, con qué probabilidad (%) y espera (s) | `gamedata/audio/zm/zm_montecalo_vox.csv` |
| Carga de la tabla | `load_player_vox()` en `zm_montecalo.gsc` |
| Alias `vox_plr_<personaje>_<frase>_<n>` | `sound/aliases/zm_montecalo_vox_aliases.csv` (lo genera `extract_player_vox.py --write-aliases`; rehacerlo si se añade una frase nueva a la tabla) |
| Audios | `sound_assets\zm_montecalo\vox\*.wav`: `-Link` los saca de `zone\snd\<idioma>\zm_castle.<idioma>.sabs` del juego. **No se suben a Git.** |

**Requisitos en cada PC:** `ffmpeg` (`winget install Gyan.FFmpeg`) o `uv`, y el banco de Der Eisendrache en el juego. Sin el banco el mapa compila, pero los personajes siguen mudos. El mapa pesa unos 220 MB más.

**Para probarlo:** `tools\build_and_deploy.ps1 -Link -Deploy` (no hace falta `-CompileMap`, `-UpdateGdt` ni luces). En partida:
- [ ] Hablan al comprar una perk, coger un potenciador, abrir la caja, quedarse sin munición o sin dinero, encender la electricidad y en las rachas de bajas.
- [ ] Se quejan al recibir daño.
- [ ] La voz se oye por encima de los disparos sin molestar (volumen: `VolMin`/`VolMax` en `extract_player_vox.py`).
- [ ] En cooperativo, cada jugador tiene su voz y se oye a los compañeros cerca.

---

## 14e. Zombis por las ventanas de la valla (25-dic, compila; sin probar en partida)

Dentro del circuito ya no hay salidas del suelo: 11 ventanas de tablones (3 en la salida, 4 en la Curva Sur, 4 en la Recta). El Paddock no tiene valla propia y recibe a los zombis de las zonas vecinas. La carretera (Zona 5) sigue igual. Posiciones: `docs/ESTADO_MAPA_RADIANT.md` §5.

**Para compilar:** cambian `.map`, cuatro modelos de valla y un script. Tras copiar `map_source/` y `model_export/` a la raíz de BO3:
1. `tools\build_and_deploy.ps1 -CompileMap` (con NavMesh).
2. Pasada de luz `-ledSilent +low +localprobes` desde `bin`, pulsando **No** al guardar.
3. `tools\build_and_deploy.ps1 -Link -Deploy`.

**En partida:**
- [ ] Ronda 1: los zombis usan las **tres** ventanas de la salida y ninguno sale del suelo.
- [ ] Al abrir la puerta 1 se usan las 4 de la Curva Sur, y al abrir la 2, las 4 de la Recta.
- [ ] En cada ventana nueva rompen los tablones, saltan y no se quedan atascados. Si en una se quedan fuera parados, falla el NavMesh en ese punto: apuntar cuál es.
- [ ] Los tablones se reparan desde dentro y el jugador no puede cruzar la ventana (importa sobre todo en la valla norte: se saltaría la puerta 6).
- [ ] En el Paddock llegan zombis suficientes desde las zonas vecinas.
- [ ] En las ventanas de la valla norte, el muro de hormigón puede asomar unos 5 u. por encima del alféizar: ver si molesta.
- [ ] La lona de Éter Cola se ve bien en su sitio nuevo (valla sur, junto a la de El Piloto).

---

## 14f. Patio del castillo con el Pack-a-Punch (25-dic, **sin probar en partida**)

No hay que colocar nada a mano: `tools/entorno/place_castillo.py` lo deja en el `.map`, capa `000_Global/16_Castillo`. Hay que **compilar, iluminar y enlazar** (pasos en `docs/PRUEBA_25_DIC.md`). Reglas y ajustes en `docs/CASTILLO_PAP.md`.

| Entidad | Datos |
| :--- | :--- |
| Colisión | Brushes `clip` del patio, la escalera, la muralla y la puerta cerrada |
| Pack-a-Punch | El prefab de siempre, contra el muro este |
| Reloj | `mc_prop_pap_clock_face` y aguja `script_model` `mc_tp_clock_hand` |
| Llegada | 4 `script_struct` `mc_tp_castle_dest` y 1 `mc_tp_castle_fx` sobre el pad |
| Panel de vuelta | `trigger_use` `mc_tp_exit_trigger` |
| Thundergun | `misc_model` `mc_prop_wallbuy_thundergun` + `script_struct` `castillo_thundergun`. El arma (oculta hasta la primera compra) y la venta por 10.000 se activan solo tras completar el Easter Egg (`eegg_complete`) en `_zm_montecalo_castillo.gsc` y `_zm_montecalo_wallbuys.gsc` |
| Luz | `mc_light_castillo_pap`, un foco de pared con sombra sobre el Pack-a-Punch |

**Ventanas:** las 11 usan el prefab propio `_prefabs/zm_montecalo/barricade_reciever_wood_sin_temblor.map` (barrera `mc_basicwoodbarrier`, sin temblor de cámara al reparar). `-SyncMap ToBO3` lo copia a BO3. No volver a poner el prefab de fábrica.

---

## 14g. Farolas del blend original y luna (29-dic, **sin probar en partida**)

**No hay que colocar nada a mano en Radiant.** Las 26 farolas del circuito salen de `fase2_config.json` → `poles` con `tools/fase2/gen_lighting.py`. Son las 26 del `MONTECALO.blend`: no añadir más.

**Para probarlo**, con Radiant cerrado y desde la carpeta del mapa:
1. Copiar el modelo nuevo: `Copy-Item model_export\zm_montecalo\05_entorno\mc_env_farola_calle_on.XMODEL_BIN ..\..\model_export\zm_montecalo\05_entorno\`
2. *(Solo si se quiere la luna más fuerte. Mejor ver antes las farolas solas.)* `python tools\fase2\gen_luna.py`
3. `tools\build_and_deploy.ps1 -SyncMap ToBO3 -UpdateGdt -CompileMap`
4. Pasada de luz desde `BO3_ROOT\bin`: `.\radiant_modtools.exe -ledSilent +low +localprobes +forceclean +recompute "<BO3_ROOT>\map_source\zm\zm_montecalo.map"` (pulsar **No** al guardar). Sin esto no cambia ninguna luz.
5. `tools\build_and_deploy.ps1 -Link -Deploy`

**Qué mirar en partida** (con la electricidad dada: desde el mismo 29-dic las farolas esperan a la corriente, §14i):
- [ ] La recta larga del este, la curva 10 y el borde sur hasta la 9 ya no están a oscuras.
- [ ] Zona 5 (`carretera_heli_zone`): las 6 farolas nuevas (`carretera_heli`, `carretera_norte_e`, `carretera_puerta6`, `carretera_norte_o`, `carretera_caja`, `carretera_curva_o`) cubren el tramo exterior del helicóptero a la curva oeste sin pisar coches, karts ni ventanas.
- [ ] La luz es cálida y no quema el asfalto bajo los postes. Si quema o falta, cambiar `pole_types.calle.stops` (8.9) de 0,3 en 0,3, repetir `gen_lighting.py --map map_source\zm\zm_montecalo.map` y los pasos 3 a 5.
- [ ] Ningún poste estorba al pasar ni tapa una ventana de zombis (las más justas: `blend_10`, `blend_21`, `blend_24` y `blend_26`).
- [ ] Los semáforos 1 y 3 del Easter Egg se ven y se les puede disparar en sus farolas nuevas (`docs/EASTER_EGG.md`).
- [ ] Los FPS no bajan: hay 26 farolas con sombra donde antes había 9 encendidas, 4 de ellas dinámicas como antes.
- [ ] Con la luna subida se distinguen las zonas entre farolas, sigue pareciendo de noche y el interior del Bar no cambia.

---

## 14h. Cartel de meta con pantalla funcional (29-dic, **sin probar en partida**)

**No hay que colocar nada a mano en Radiant.** `tools/entorno/place_cartel_meta.py` pone el cartel en la capa `000_Global/13_Kartodromo` y `scripts/zm/_zm_montecalo_marcador.gsc` lo enciende con `power_on`.

| `targetname` | Entidad | Claves |
| :--- | :--- | :--- |
| `mc_meta_leds` | `script_model` (pantalla encendida) | |
| `mc_meta_foco` | `script_model` (letrero alumbrado) | |
| `mc_meta_cifra` | 39 `script_model`, uno por cifra | `script_noteworthy` = `ronda`, `bajas`, `headshots` o `caidas`; `script_int` = `fila * 10 + orden` (fila 0–3: Tank, Niko, Richt, Takeo; orden 0 unidades, 1 decenas…) |

**Para probarlo**, con Radiant cerrado y desde la carpeta del mapa:
1. Copiar los modelos: `Copy-Item model_export\zm_montecalo\05_entorno\mc_env_cartel_*.XMODEL_BIN ..\..\model_export\zm_montecalo\05_entorno\` y `Copy-Item model_export\zm_montecalo\03_barreras\mc_barr_props_guardrails.XMODEL_BIN ..\..\model_export\zm_montecalo\03_barreras\`
2. `tools\build_and_deploy.ps1 -SyncMap ToBO3 -UpdateGdt -CompileMap` (genera antes las 9 texturas `mc_img_meta_*`).
3. El cartel no necesita pasada de luz propia, pero la de las farolas (§14g) sigue pendiente: hacerla aquí.
4. `tools\build_and_deploy.ps1 -Link -Deploy` (genera también `mc_cartel_chispa.wav`).

**Qué mirar en partida:**
- [ ] Ya no se ve el pórtico viejo y se pasa por debajo del nuevo sin agacharse.
- [ ] Sin electricidad, el letrero y la pantalla están apagados, sin ninguna cifra suelta.
- [ ] Con electricidad, la ronda y las bajas, headshots y caídas coinciden con el marcador de la partida y cambian al momento.
- [ ] En cooperativo, cada jugador sale en la fila de su personaje y las filas sin jugador se quedan en blanco.
- [ ] La pantalla se lee desde la parrilla y no quema. Si no, cambiar `scaleRGB` de `mc_mat_meta_screen` (2.5) en el GDT y repetir `-UpdateGdt` y `-Link`.
- [ ] El letrero parece alumbrado por el foco, ni pegado ni brillante como un neón. Se ajusta igual en `mc_mat_meta_panel_on` (0.9).
- [ ] El foco falla cada 8–20 s sin molestar y el chasquido solo se oye cerca. Tiempos: los `#define` de `_zm_montecalo_marcador.gsc`.
- [ ] Las cifras y el letrero no parpadean a lo lejos (*z-fighting*) ni desaparecen.

---

## 14i. Todo apagado hasta dar la corriente, salvo el Bar (29-dic, **sin probar en partida**)

**No hay que colocar nada a mano en Radiant.** `tools/fase2/gen_lighting.py` lo deja en el `.map` y `_zm_montecalo_power.gsc` lo enciende con `power_on`. No usa exploders, sino los estados de luz del mapa.

| Antes de la corriente | Qué es |
| :--- | :--- |
| **Encendido** | Interior y fachada del Bar, hogueras, bidones, karts ardiendo, bengala, castillo y nacional (decorado lejano) y la luna |
| **Apagado** (41 luces) | 26 farolas del circuito, 10 de la carretera, 3 focos de las carpas y 2 del puente (`script_model` `mc_power_lamp` + `light` con `lightingstate2 0`), y sus motas y polillas (`script_struct` con `script_noteworthy` `power`) |

Para dejar una luz siempre encendida (por ejemplo, la del interruptor, `carpa_este_norte`): `"power": false` en su línea de `fase2_config.json` y `python tools\fase2\gen_lighting.py --map map_source\zm\zm_montecalo.map`. Para volver a todo encendido: `"power": false` en `lighting`.

**Para probarlo**, con Radiant cerrado y desde la carpeta del mapa:
1. Copiar los modelos: `Copy-Item model_export\zm_montecalo\05_entorno\mc_env_farola_*.XMODEL_BIN, model_export\zm_montecalo\05_entorno\mc_env_foco_*.XMODEL_BIN ..\..\model_export\zm_montecalo\05_entorno\`
2. `tools\build_and_deploy.ps1 -SyncMap ToBO3 -UpdateGdt -CompileMap`
3. Pasada de luz desde `BO3_ROOT\bin`: `.\radiant_modtools.exe -ledSilent +low +localprobes +forceclean +recompute "<BO3_ROOT>\map_source\zm\zm_montecalo.map"` (pulsar **No** al guardar). **Obligatoria:** sin ella las luces siguen encendidas aunque las farolas se vean apagadas. Vale también para §14g.
4. `tools\build_and_deploy.ps1 -Link -Deploy`

**Qué mirar en partida:**
- [ ] Al empezar solo hay luz en el Bar y en los fuegos. Ninguna farola ni foco tiene el cristal encendido ni deja luz en el suelo.
- [ ] Se puede llegar del Bar al interruptor (carpa este del Paddock) y se encuentra, aunque la carpa esté a oscuras.
- [ ] Al dar la corriente se enciende todo de golpe, con cristal y luz a la vez, y suena el arranque.
- [ ] Las farolas dan sombra después de encenderse y los charcos no reflejan farolas encendidas antes de la corriente.
- [ ] El Bar se ve igual antes y después.
- [ ] Las motas de polvo de las farolas no aparecen hasta que se encienden.

---

## 14j. Mule Kick, Wunderfizz, chicles y sin límite de perks (31-dic, **sin compilar ni probar en partida**)

- **Mule Kick** (4000 puntos): permite llevar tres armas. Máquina de serie.
- **Wunderfizz** (1500 puntos, `_zm_montecalo_wunderfizz.gsc`): necesita la electricidad. Da una bebida al azar de las que el jugador no tiene, y solo la puede coger quien paga, durante 10 segundos. Si no la coge, pierde los puntos. Salen las seis perks con máquina más **Deadshot, Widow's Wine y Electric Cherry**, que solo se consiguen aquí.
- **Chicles (GobbleGum):** máquina de serie. Usa el paquete de chicles que cada jugador tenga elegido en el menú del juego.
- **Límite de perks:** ya no hay (antes 4). Se pueden llevar las nueve.

**Para probarlo:**
1. Cerrar Radiant y copiar a la raíz de BO3 los dos modelos: `New-Item -ItemType Directory -Force ..\..\model_export\zm_montecalo\04_props; Copy-Item model_export\zm_montecalo\04_props\mc_prop_wunderfizz_* ..\..\model_export\zm_montecalo\04_props\`
2. Generar las texturas: `python tools\entorno\gen_wunderfizz.py --only-textures` (necesita `numpy`; si faltan, también las hace el paso 4).
3. `tools\build_and_deploy.ps1 -SyncMap ToBO3 -UpdateGdt -CompileMap`
4. `tools\build_and_deploy.ps1 -Link -Deploy`. No hay luces nuevas, así que no hace falta repetir la pasada de luz.

**Qué mirar en Radiant y al enlazar:**
- [ ] Las máquinas de Mule Kick y de chicles miran a la pista y no a la valla. Si alguna sale girada, cambiar `yaw` en su entrada de `fase2_config.json` y repetir `place_perk_nooks.py`.
- [ ] El prefab de chicles aparece (`map_source\_prefabs\zm\zm_core\vending_bgb_struct.map`). Si falta, hay que instalar los assets adicionales de las Mod Tools.
- [ ] El Linker no se queja de `_zm_perk_electric_cherry` ni de `_zm_perk_widows_wine`.

**Qué mirar en partida:**
- [ ] No se les ve la trasera a las tres máquinas, y los zombis no se atascan en las casetas.
- [ ] Mule Kick: se compra una tercera arma y se pierde al caer.
- [ ] Wunderfizz: apagada pide electricidad; al darla se encienden la bola y el rótulo, y saltan chispas.
- [ ] Por 1500 puntos giran las botellas unos 4 segundos en el hueco y se para en una. La botella se ve centrada, sin meterse en el mueble (altura y distancia: `WFIZZ_BOTTLE_Z` y `WFIZZ_BOTTLE_FWD` en el script).
- [ ] Otro jugador no puede coger la bebida. A los 10 segundos desaparece.
- [ ] Salen Deadshot, Widow's Wine y Electric Cherry, hacen su efecto y su icono se ve en pantalla.
- [ ] Con las nueve, la máquina avisa de que ya se tienen todas y no cobra.
- [ ] Se pueden comprar más de 4 perks en las máquinas normales.
- [ ] La máquina de chicles da un chicle, se puede usar y el precio sube con cada compra.
- [ ] Sonidos de la Wunderfizz (`zmb_rand_perk_*`): puede que no vengan en las Mod Tools. En ese caso la máquina funciona en silencio.

---
## 15. Resumen de Flags Globales del Nivel

- `always_on`: Activo desde el inicio (`start_zone`).
- `enter_curva_sur`, `enter_recta_meta`, `enter_curva_recta_link`, `enter_paddock_from_curva`, `enter_paddock_from_recta`, `enter_carretera_heli`, `enter_paddock_from_bridge`, `enter_carretera_bar`: Desbloquean la adyacencia entre zonas.
- `power_on`: Flag estándar de BO3 al activar la electricidad.
- `pap_unlocked`: Se activa automáticamente al destruir todos los `aether_crystal` (o directamente si el mapa no tiene ningún cristal colocado).
- `eegg_step_1_done` … `eegg_step_5_done` / `eegg_complete`: progreso del Easter Egg (`_zm_montecalo_eegg.gsc`).
- `trial_active` / `trial_cooldown` / `trial_reward_ready`: estado de los Desafíos del Circuito (`_zm_montecalo_trials.gsc`).
- `craft_sentry_built` / `craft_overdrive_built` / `sentry_active`: Taller de Boxes, retirado del mapa el 24-dic (`_zm_montecalo_craftables.gsc`, `_sentry.gsc`, `_overdrive.gsc`).
- `music_ee_activated` / `lore_all_heard`: secretos de exploración (`_zm_montecalo_secrets.gsc`).
- `dog_round`: Flag de `_zm_ai_dogs`, activo durante las rondas de perros (lo usa la Luna de Sangre).
