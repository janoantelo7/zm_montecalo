# Radiant Checklist — `zm_moontecalo`

Guía de referencia exacta de entidades, `targetname` y `script_flag` que deben colocarse en **Radiant Black** para que los scripts GSC de `zm_moontecalo` funcionen sin errores.

---

## 1. Zonas del Circuito (`_zm_moontecalo_zones.gsc`)

Cada zona debe estar cubierta por uno o varios volúmenes `info_volume` conectados a sus spawners (`actor_spawner_zm_factory` / `struct` de spawn).

| Zona | Tipo de Entidad | `targetname` | `script_noteworthy` | Observaciones |
| :--- | :--- | :--- | :--- | :--- |
| **Spawn Inicial** | `info_volume` | `start_zone` | `player_volume` | Zona inicial activa desde el comienzo (`always_on`). |
| **Curva Sur / Curvas Técnicas** | `info_volume` | `curva_sur_zone` | `player_volume` | Ruta oeste del circuito (muros de neumáticos / Juggernog). |
| **Recta de Meta / Boxes** | `info_volume` | `recta_meta_zone` | `player_volume` | Ruta este paralela a la carretera (Speed Cola). |
| **Paddock Central** | `info_volume` | `paddock_central_zone` | `player_volume` | Centro del circuito (Electricidad, Caja Misteriosa, Pack-a-Punch). |
| **Carretera / Helicóptero (Zona 5)** | `info_volume` | `carretera_heli_zone` | `player_volume` | Fuera de la valla, junto al helicóptero estrellado. Contiene `heli_exfil_trigger`. |

### Puertas / Escombros Comprables (Debris / Doors)

Los triggers de compra de puertas (`trigger_use`) deben tener el `script_flag` exacto correspondiente a la conexión que desbloquean:

| Conexión entre Zonas | Tipo de Entidad | `script_flag` |
| :--- | :--- | :--- |
| `start_zone` ↔ `curva_sur_zone` | `trigger_use` (prefab puerta/debris) | `enter_curva_sur` |
| `start_zone` ↔ `recta_meta_zone` | `trigger_use` (prefab puerta/debris) | `enter_recta_meta` |
| `curva_sur_zone` ↔ `recta_meta_zone` | `trigger_use` (prefab puerta/debris) | `enter_curva_recta_link` |
| `curva_sur_zone` ↔ `paddock_central_zone` | `trigger_use` (prefab puerta/debris) | `enter_paddock_from_curva` |
| `recta_meta_zone` ↔ `paddock_central_zone` | `trigger_use` (prefab puerta/debris) | `enter_paddock_from_recta` |
| `recta_meta_zone` ↔ `carretera_heli_zone` | `trigger_use` (prefab debris en la valla rota) | `enter_carretera_heli` |

> **Nota:** Para cada zona nueva (`curva_sur_zone`, `recta_meta_zone`, `paddock_central_zone`, `carretera_heli_zone`), añade sus `script_struct` de spawn con `targetname` = `<nombre_zona>_spawners` y `script_noteworthy` = `zombie_spawner` (o `dog_location` si usas perros).

---

## 2. Cristales de Éter Oscuro (`_zm_moontecalo_crystals.gsc`)

| Elemento | Tipo de Entidad | `targetname` | Propiedades opcionales | Comportamiento |
| :--- | :--- | :--- | :--- | :--- |
| **Cristales destructibles** | `script_model` | `aether_crystal` | `script_int`: vida (def. `100`). `script_count`: id `1..63` del FX de rotura (si falta, se usa el orden de aparición) | Al romperse: 40% puntos propios (`500` + `100` por cristal ya roto), 35% Power-Up (full_ammo/double_points/insta_kill/carpenter, nuke raro), 25% oleada de `+250` pts para todo el equipo. El último cristal siempre suelta Max Ammo. Al destruir todos, se activa `pap_unlocked`. |

---

## 3. Electricidad, Focos y Pack-a-Punch (`_zm_moontecalo_power.gsc`)

| Elemento | Tipo de Entidad | `targetname` | Propiedades opcionales | Comportamiento |
| :--- | :--- | :--- | :--- | :--- |
| **Interruptor de Electricidad** | Prefab estándar `power_switch` | *(del prefab)* | Activa el flag global `power_on` | Requerido para focos, trampa, compuerta PaP y extracción. |
| **Focos de Torres de Vigilancia** | `script_model` | `watchtower_spotlight` | — | Empiezan a rotar (`±90°` en Yaw) en bucle al activarse `power_on`. |
| **Compuerta del Pack-a-Punch** | `script_brushmodel` o `script_model` | `pap_gate` | `script_vector`: desplazamiento en unidades (por defecto `0 0 128`) | Se abre automáticamente cuando están activos **ambos** flags: `power_on` y `pap_unlocked`. |

---

## 4. Trampa Eléctrica de la Chicane (`_zm_moontecalo_traps.gsc`)

| Elemento | Tipo de Entidad | `targetname` | Detalles |
| :--- | :--- | :--- | :--- |
| **Botón / Panel de compra** | `trigger_use` | `chicane_trap_trigger` | Se pueden colocar varios (uno a cada lado). Coste: `1000` pts. Requiere `power_on`. |
| **Volumen de daño** | `trigger_multiple` (o `info_volume` / `trigger_radius`) | `chicane_trap_damage` | Debe cubrir el tramo de la chicane. Electrocuta a los zombis durante `25s` y tiene `45s` de enfriamiento. |

---

## 5. Final / Extracción en Helicóptero (`_zm_moontecalo_ending.gsc`)

| Elemento | Tipo de Entidad | `targetname` | Detalles |
| :--- | :--- | :--- | :--- |
| **Trigger de Extracción** | `trigger_use` | `heli_exfil_trigger` | Junto al helicóptero. Requiere `power_on`. Coste `25000`. Inicia aguante de 90 s + embarque de 15 s (ver flujo abajo). |

---

## 6. Rondas, Perros Infernales y Luna de Sangre (`_zm_moontecalo_rounds.gsc`)

| Elemento | Tipo de Entidad | `targetname` / `script_noteworthy` | Detalles |
| :--- | :--- | :--- | :--- |
| **Spawner de perros** | `actor_spawner_zm_dog` (prefab de perro de los Mod Tools) | `script_noteworthy` = `zombie_dog_spawner` | Uno basta para todo el mapa. Sin él, las rondas de perros no generan perros. |
| **Puntos de aparición de perros** | `script_struct` dentro del volumen de cada zona | `script_noteworthy` = `dog_location` | Colocar 2-4 por zona, enlazados al volumen igual que los spawners de zombis. |
| **Niebla de Luna de Sangre** *(opcional)* | Exploder de Radiant (FX de niebla roja/verde) | Nombre del exploder: `fx_moontecalo_blood_moon` | Se enciende al empezar una ronda de perros y se apaga al terminar. Si no existe, no pasa nada. |

**Ajustes en código** (`#define` al inicio del script): puntos iniciales (`500`), activar/desactivar perros, cada cuántas rondas sale el aviso de ronda hito (`5`) y ronda del futuro mini-jefe (`12`).

**Notifies disponibles para otros módulos:** `moontecalo_blood_moon_start`, `moontecalo_blood_moon_end` y `moontecalo_miniboss_round`.

**Comandos de desarrollo** (solo con `developer 1`, en la consola del juego):
- `/set moontecalo_dev_points 50000`: da puntos a todos los jugadores.
- `/set moontecalo_dev_power 1`: activa `power_on` para los módulos de Montecalo (las perks siguen necesitando el interruptor real).
- `/set moontecalo_dev_crystals 1`: activa `pap_unlocked`.

---

**Flujo de la extracción (Zona 5, ver sección 5):** aguante 90 s (contador en pantalla, los zombis siguen spawneando) → helicóptero aterriza 15 s (se puede revivir a caídos) → éxito si hay ≥1 jugador vivo (no caído) dentro del área; los caídos o ausentes se quedan atrás. Si nadie es extraíble, falla y el trigger se reabre a los 20 s (sin reembolso). Flags nuevos: `exfil_started`, `exfil_success`. Notify: `moontecalo_exfil_holdout_done`.

| Elemento | Tipo | targetname | Notas |
| :--- | :--- | :--- | :--- |
| **Área de extracción** (opcional) | `trigger_multiple` / volumen | `heli_exfil_zone` | Define quién cuenta como "a bordo". Si no existe, se usa un radio de 700 u alrededor de `heli_exfil_trigger`. |

## 7. FX de Cliente y Atmósfera (`_zm_moontecalo_fx.gsc` / `.csc`)

No hay assets FX nuevos en la zone: todo se dispara con **exploders de Radiant** (si no existen, no pasa nada).

| Exploder (`script_exploder` / nombre) | Cuándo se dispara | Notas |
| :--- | :--- | :--- |
| `fx_moontecalo_blood_moon` | Servidor, durante rondas de perros | Niebla/humo rojo-verde (ya existente). |
| `fx_moontecalo_lightning` | Cliente: relámpagos aleatorios (3-8 s en Luna de Sangre, 18-40 s normal) | Flash de luz + destello verde/púrpura en el horizonte. |
| `fx_moontecalo_crystal_break_<id>` | Al romper el cristal con `script_count` = `<id>` | Un exploder por cristal (p. ej. `_1`, `_2`, `_3`), en su posición. |
| `fx_moontecalo_trap_active` | Mientras la trampa eléctrica está activa (25 s) | Chispas/arcos en la chicane. Se detiene al terminar. |
| `fx_moontecalo_exfil_flares` | Durante el aguante de la extracción | Bengalas/humo junto al helicóptero. Se detiene al acabar o fallar. |

**Banco de niebla:** definir un **segundo banco de niebla (banco 2)** en la configuración de niebla del mapa (rojiza, densa). El CSC lo activa con `SetWorldFogActiveBank` (bitmask: 1 = normal, 2 = Luna de Sangre) mientras dure la Luna de Sangre.

**Clientfields** (todos `world`, `VERSION_SHIP`): `moontecalo_blood_moon` (1 bit), `moontecalo_crystal_hit` (6 bits), `moontecalo_trap_active` (1 bit), `moontecalo_exfil_state` (2 bits). Mantener idénticos en `.gsc` y `.csc`.

## 8. Mini-jefe de la Ronda 12 (`moontecalo_miniboss_round`)

El gancho está listo pero **no hay jefe todavía**. En la ronda 12 (una sola vez) se emite `level notify("moontecalo_miniboss_round", a_spawns)` y, si existe, se llama a `level.moontecalo_miniboss_spawn_func( a_spawns )`.

| Requisito | Detalle |
| :--- | :--- |
| **Structs de spawn** (Radiant) | `script_struct` con `targetname` = `moontecalo_miniboss_spawn`; 1-3 en la carretera / paddock con espacio libre y nav mesh. Opcionales de momento (el array puede llegar vacío). |
| **Spawner / prefab** | Sí requerirá un actor spawner o módulo propio (Panzer Soldat/Mangler no están en el template base); se decidirá al implementar el módulo. |
| **Cómo enganchar** | `level.moontecalo_miniboss_spawn_func = &mi_modulo::spawn_miniboss;` antes de la ronda 12. |

## 9. Entidades Estándar de BO3 según el GDD (prefabs de los Mod Tools)

Estas no las controla ningún script custom: basta con colocar el prefab estándar en la zona indicada.

| Elemento | Zona (GDD) | Prefab / entidad | Notas |
| :--- | :--- | :--- | :--- |
| **Spawns de jugador** (x4) | `start_zone` | `info_player_start` + structs `initial_spawn_points` del template | Mínimo 4 para cooperativo. |
| **Arma de pared inicial** (500 pts) | `start_zone` | Prefab de wallbuy (pistola/escopeta básica) | — |
| **Quick Revive** | `start_zone` | Prefab de perk `vending_revive` | — |
| **Juggernog** | `curva_sur_zone` | Prefab de perk `vending_jugg` | Junto al muro de neumáticos izquierdo. |
| **Wallbuys de subfusil / fusil de asalto** | `curva_sur_zone` | Prefab de wallbuy | — |
| **Speed Cola** | `recta_meta_zone` | Prefab de perk `vending_sleight` | Junto al contenedor central. |
| **Double Tap 2.0 / Stamin-Up** | A repartir | Prefabs `vending_doubletap2` / `vending_staminup` | Stamin-Up es clave para el training en las curvas. |
| **Interruptor de electricidad** | `paddock_central_zone` | Prefab `power_switch` | Dentro de la caseta militar central. |
| **Caja Misteriosa (inicial)** | `paddock_central_zone` | Prefab de la caja, `script_noteworthy` = `start_chest` | Ubicación inicial garantizada. Añadir más cajas en otras zonas para el Fire Sale. |
| **Pack-a-Punch** | `paddock_central_zone` | Prefab de PaP en la plataforma elevada | Detrás de `pap_gate` (ver sección 3). |

---

## 10. Resumen de Flags Globales del Nivel

- `always_on`: Activo desde el inicio (`start_zone`).
- `enter_curva_sur`, `enter_recta_meta`, `enter_curva_recta_link`, `enter_paddock_from_curva`, `enter_paddock_from_recta`, `enter_carretera_heli`: Desbloquean la adyacencia entre zonas.
- `power_on`: Flag estándar de BO3 al activar la electricidad.
- `exfil_started` / `exfil_success`: estado de la extracción (`_zm_moontecalo_ending.gsc`).
- `pap_unlocked`: Se activa automáticamente al destruir todos los `aether_crystal` (o directamente si el mapa no tiene ningún cristal colocado).
- `dog_round`: Flag de `_zm_ai_dogs`, activo durante las rondas de perros (lo usa la Luna de Sangre).
