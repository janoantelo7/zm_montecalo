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

### Puertas / Escombros Comprables (Debris / Doors)

Los triggers de compra de puertas (`trigger_use`) deben tener el `script_flag` exacto correspondiente a la conexión que desbloquean:

| Conexión entre Zonas | Tipo de Entidad | `script_flag` |
| :--- | :--- | :--- |
| `start_zone` ↔ `curva_sur_zone` | `trigger_use` (prefab puerta/debris) | `enter_curva_sur` |
| `start_zone` ↔ `recta_meta_zone` | `trigger_use` (prefab puerta/debris) | `enter_recta_meta` |
| `curva_sur_zone` ↔ `recta_meta_zone` | `trigger_use` (prefab puerta/debris) | `enter_curva_recta_link` |
| `curva_sur_zone` ↔ `paddock_central_zone` | `trigger_use` (prefab puerta/debris) | `enter_paddock_from_curva` |
| `recta_meta_zone` ↔ `paddock_central_zone` | `trigger_use` (prefab puerta/debris) | `enter_paddock_from_recta` |

> **Nota:** Para cada zona nueva (`curva_sur_zone`, `recta_meta_zone`, `paddock_central_zone`), añade sus `script_struct` de spawn con `targetname` = `<nombre_zona>_spawners` y `script_noteworthy` = `zombie_spawner` (o `dog_location` si usas perros).

---

## 2. Cristales de Éter Oscuro (`_zm_moontecalo_crystals.gsc`)

| Elemento | Tipo de Entidad | `targetname` | Propiedades opcionales | Comportamiento |
| :--- | :--- | :--- | :--- | :--- |
| **Cristales destructibles** | `script_model` | `aether_crystal` | `script_int`: vida del cristal (por defecto `100`) | Al recibir daño de un jugador se destruyen, sueltan un Power-Up aleatorio o `+500` puntos. Al destruir todos, se activa el flag `pap_unlocked`. |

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

## 6. Resumen de Flags Globales del Nivel

- `always_on`: Activo desde el inicio (`start_zone`).
- `enter_curva_sur`, `enter_recta_meta`, `enter_curva_recta_link`, `enter_paddock_from_curva`, `enter_paddock_from_recta`: Desbloquean la adyacencia entre zonas.
- `power_on`: Flag estándar de BO3 al activar la electricidad.
- `pap_unlocked`: Se activa automáticamente al destruir todos los `aether_crystal`.
