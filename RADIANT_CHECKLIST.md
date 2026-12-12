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

> **Nota:** Para cada zona nueva (`curva_sur_zone`, `recta_meta_zone`, `paddock_central_zone`, `carretera_heli_zone`), añade sus `script_struct` de spawn con `targetname` = `<nombre_zona>_spawners` y enlázalos desde el volumen (KVP `target` del `info_volume` = `<nombre_zona>_spawners`). En el template de BO3 esos structs llevan `script_noteworthy` = `spawn_location` (zombi que entra andando) o `riser_location` (sale del suelo), y `dog_location` para perros; lo más seguro es duplicar los de `start_zone` del template y renombrarlos. `zombie_spawner` es el `script_noteworthy` del *actor* spawner, no de los structs (corregido: antes ponía lo contrario).

---

## 2. Cristales de Éter Oscuro (`_zm_moontecalo_crystals.gsc`)

| Elemento | Tipo de Entidad | `targetname` | Propiedades opcionales | Comportamiento |
| :--- | :--- | :--- | :--- | :--- |
| **Cristales destructibles** | `script_model` | `aether_crystal` | `script_int`: vida del cristal (por defecto `100`) | Al recibir daño de un jugador se destruyen, sueltan un Power-Up aleatorio o `+500` puntos. Al destruir los necesarios (por defecto todos), se activa el flag `pap_unlocked`. |

**Pulido (solo script, no hay que colocar nada nuevo):** sacudida al recibir disparos, aviso al jugador cuando se agrieta (66 % y 33 % de vida), efecto y temblor al romperse, mensaje "+500 Eter", aviso inicial de cuántos cristales hay y mensaje final distinto según haya o no electricidad. Ajustes en los `#define` del script: cristales necesarios (`CRYSTALS_REQUIRED`, 0 = todos; el GDD pone 3 como ejemplo), probabilidad de Power-Up, sonidos y FX. El zumbido en bucle y el brillo morado quedan apagados hasta tener un alias de sonido y un FX propios.

Notify para otros módulos: `moontecalo_crystal_destroyed` (con el origen del cristal).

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
| **Trigger de Extracción** | `trigger_use` | `heli_exfil_trigger` | Colocar junto al helicóptero estrellado. Requiere `power_on`. Coste: `25000` pts. Lanza `level notify("end_game")`. |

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

## 7. Entidades Estándar de BO3 según el GDD (prefabs de los Mod Tools)

Estas no las controla ningún script custom: basta con colocar el prefab estándar en la zona indicada.

| Elemento | Zona (GDD) | Prefab / entidad | Notas |
| :--- | :--- | :--- | :--- |
| **Spawns de jugador** (x4) | `start_zone` | `info_player_start` + structs `initial_spawn_points` del template | Mínimo 4 para cooperativo. |
| **Arma de pared inicial** (500 pts) | `start_zone` | Prefab de wallbuy (pistola/escopeta básica) | — |
| **Quick Revive** | `start_zone` | Prefab de perk `vending_revive` | — |
| **Juggernog** | `curva_sur_zone` | Prefab de perk `vending_jugg` | Junto al muro de neumáticos izquierdo. |
| **Wallbuys de subfusil / fusil de asalto** | `curva_sur_zone` | Prefab de wallbuy | — |
| **Speed Cola** | `recta_meta_zone` | Prefab de perk `vending_sleight` | Junto al contenedor central. |
| **Stamin-Up** | `recta_meta_zone` | Prefab de perk `vending_staminup` | *Suposición*: el GDD no le da zona; la recta larga encaja con correr. |
| **Double Tap 2.0** | `paddock_central_zone` | Prefab de perk `vending_doubletap2` | *Suposición*: el GDD no le da zona; premio por llegar al centro. |
| **Deadshot / Mule Kick** | — | **Borrar** sus máquinas del template | No están en el GDD y sus scripts ya no se cargan. |
| **Interruptor de electricidad** | `paddock_central_zone` | Prefab `power_switch` | Dentro de la caseta militar central. |
| **Caja Misteriosa (inicial)** | `paddock_central_zone` | Prefab de la caja, `script_noteworthy` = `start_chest` | Ubicación inicial garantizada. Añadir más cajas en otras zonas para el Fire Sale. |
| **Pack-a-Punch** | `paddock_central_zone` | Prefab de PaP en la plataforma elevada | Detrás de `pap_gate` (ver sección 3). |

**Comprobación automática de perks** (`_zm_moontecalo_perks.gsc`): al empezar la partida, cada máquina (trigger `zombie_vending`, `script_noteworthy` = `specialty_*`) se compara con la tabla del GDD y se avisa arriba a la izquierda si falta alguna, sobra alguna o está en otra zona. El origen del trigger debe quedar **dentro** del `info_volume` de su zona. Desactivar con `#define MOONTECALO_PERK_CHECK 0` antes de publicar.

---

## 8. Resumen de Flags Globales del Nivel

- `always_on`: Activo desde el inicio (`start_zone`).
- `enter_curva_sur`, `enter_recta_meta`, `enter_curva_recta_link`, `enter_paddock_from_curva`, `enter_paddock_from_recta`, `enter_carretera_heli`: Desbloquean la adyacencia entre zonas.
- `power_on`: Flag estándar de BO3 al activar la electricidad.
- `pap_unlocked`: Se activa automáticamente al destruir todos los `aether_crystal` (o directamente si el mapa no tiene ningún cristal colocado).
- `dog_round`: Flag de `_zm_ai_dogs`, activo durante las rondas de perros (lo usa la Luna de Sangre).
