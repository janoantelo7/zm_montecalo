# Guía de Radiant para principiantes — `zm_moontecalo`

Objetivo de esta guía: pasar de "nunca he abierto Radiant" a **probar en partida** las perks del GDD, la Zona 5 (carretera + helicóptero) y la extracción. Está pensada para seguirla en orden, con el PC delante.

> **Cómo leer las marcas**
> - ⚠️ **Suposición**: no lo he podido comprobar en tu PC; si no coincide, dímelo y lo ajustamos.
> - 💡 Consejo práctico.
>
> Los atajos de teclado son los de Radiant Black (BO3) por defecto. Si alguno no responde, mira en el menú del propio Radiant: casi todas las acciones tienen su entrada de menú con el atajo escrito al lado.

---

## 0. Antes de empezar (una sola vez)

1. **Bajar la rama con los scripts nuevos.** En la carpeta del repo:
   ```
   git fetch origin
   git checkout claude/project-thread-xscgth
   ```
   ⚠️ **Suposición**: el repo está clonado directamente en `<BO3>\usermaps\zm_moontecalo\` (donde `<BO3>` es la carpeta de *Call of Duty Black Ops III* en Steam). Si lo tienes en otro sitio, copia `scripts\`, `zone_source\` y `sound\` a esa carpeta antes de compilar.

2. **Hacer copia del mapa.** El archivo del mapa **no está en git**. Está en:
   `<BO3>\map_source\zm\zm_moontecalo.map`
   Cópialo a algo como `zm_moontecalo_backup_2026-12-12.map`. Si rompes algo en Radiant, vuelves a esta copia.
   ⚠️ **Suposición**: creaste el mapa con el botón **Create New Map** del Launcher, plantilla de Zombies, con el nombre `zm_moontecalo`. Si es así, el mapa ya trae una sala de prueba con **todas las perks, Caja, Pack-a-Punch, interruptor de luz y una puerta**. Esta guía se aprovecha de eso: en vez de crear cosas desde cero, **movemos y duplicamos** lo que trae el template.

3. **Separador decimal de Windows en punto.** Si el *Link* falla con errores de sonido, revisa `.agents/skills/bo3-linker-troubleshooting/SKILL.md` (coma decimal de Windows en español).

---

## 1. Abrir el mapa en Radiant

1. Abre el **Black Ops III Mod Tools Launcher** (en Steam: Herramientas → *Call of Duty: Black Ops III - Mod Tools* → Jugar).
2. En la lista de la izquierda, selecciona **zm_moontecalo**.
3. Pulsa el botón de **Radiant** (icono arriba, o "Open in Radiant"). La primera vez tarda en cargar.

### Lo que vas a ver

- **Vista 3D (cámara)**: ves el mapa como en el juego.
- **Vista 2D (rejilla / grid)**: el mapa visto desde arriba, en cuadrícula. Aquí es donde se colocan y mueven las cosas con precisión. Con **Ctrl + Tab** cambias entre vista desde arriba, de frente y de lado.
- **Ventana de entidad (Entity / KVP)**: se abre con la tecla **N** teniendo algo seleccionado. Muestra los pares **clave → valor** (KVP), por ejemplo `targetname → heli_exfil_trigger`. Casi todo lo que piden los scripts se escribe aquí.

### Moverte

- **Vista 3D**: mantén el **botón derecho** y mueve el ratón para mirar; con el botón derecho pulsado, **W A S D** para avanzar/retroceder/lados. ⚠️ Si no te mueve así, prueba las **flechas** del teclado.
- **Vista 2D**: **rueda** para zoom; **botón derecho arrastrando** para desplazarte.

### Seleccionar, mover, duplicar, borrar

| Acción | Cómo |
| :--- | :--- |
| Seleccionar | **Clic izquierdo** sobre el objeto en la vista 3D. ⚠️ Si no selecciona, **Shift + clic izquierdo**. |
| Quitar selección | **Esc** |
| Mover | Arrastra con **clic izquierdo** *dentro* de lo seleccionado en la **vista 2D**. |
| Duplicar | **Espacio** (crea una copia encima; luego arrástrala). |
| Borrar | **Supr** (o Retroceso). |
| Deshacer | **Ctrl + Z** |
| Guardar | **Ctrl + S** — hazlo a menudo. |

💡 **Prefabs**: las máquinas de perks, la Caja, etc. suelen ser *prefabs* (un bloque de varias piezas que se mueve entero). Para moverlos no hace falta nada especial. Si alguna vez necesitas cambiar una KVP *dentro* de un prefab y no te deja, clic derecho → **Prefab → Stamp** lo convierte en piezas sueltas editables.

---

## 2. Colocar las perks del GDD

Los scripts de esta rama cargan solo las 5 perks del GDD. Reparto:

| Perk | Zona (`info_volume`) | Dónde, según el GDD |
| :--- | :--- | :--- |
| Quick Revive | `start_zone` | Zona de spawn |
| Juggernog | `curva_sur_zone` | Junto al muro de neumáticos izquierdo |
| Speed Cola | `recta_meta_zone` | Junto al contenedor central |
| Stamin-Up | `recta_meta_zone` | ⚠️ **Suposición mía**: el GDD no dice zona |
| Double Tap 2 | `paddock_central_zone` | ⚠️ **Suposición mía**: el GDD no dice zona |

Si prefieres otro reparto para Stamin-Up o Double Tap, dímelo: se cambia en una línea de `scripts/zm/_zm_moontecalo_perks.gsc`.

### Pasos

1. Busca en el mapa la **sala de prueba del template** (suele estar junto al punto de spawn inicial). Verás una fila de máquinas de perks.
2. **Borra Deadshot y Mule Kick** (selecciona cada máquina → **Supr**). ¡Importante! Sus scripts ya no se cargan; si dejas las máquinas, la partida puede dar error.
3. Para cada una de las 5 restantes:
   1. Selecciónala en la vista 3D.
   2. En la vista 2D (desde arriba), arrástrala hasta su zona.
   3. Cambia a vista de frente/lado (**Ctrl + Tab**) y ajusta la altura para que **apoye en el suelo**, sin hundirse.
   4. Gírala si hace falta para que mire hacia donde andará el jugador (menú *Modify / Rotate*, o el campo `angles` en la ventana **N**, p. ej. `0 90 0`).
4. **Ctrl + S**.

💡 La máquina tiene que quedar **dentro** del volumen de su zona (ver sección 3). Si no, la comprobación automática te avisará al entrar en partida.

⚠️ Por defecto en BO3 las perks **necesitan la electricidad** (salvo Quick Revive en solitario). El interruptor (`power_switch`) va en `paddock_central_zone`.

---

## 3. Zonas: los volúmenes `info_volume`

Una **zona** es una caja invisible (`info_volume`) que dice al juego "esta parte del mapa es `recta_meta_zone`". Sirve para saber dónde están los jugadores y desde dónde salen los zombis.

💡 La forma más fácil: **duplicar el volumen `start_zone` que ya trae el template**, porque viene con sus puntos de aparición enlazados.

### Crear (o duplicar) una zona

1. Selecciona el volumen `start_zone` del template (se ve como una caja de color translúcido; si no lo ves, revisa el menú *View → Filter* y activa los volúmenes).
2. **Espacio** para duplicarlo y arrástralo a la nueva zona.
3. Estira la caja para cubrir toda la zona: en la vista 2D, arrastra desde **fuera** de la caja cerca de un borde para mover solo ese borde.
4. Pulsa **N** y cambia:
   - `targetname` → nombre de la zona (`curva_sur_zone`, `recta_meta_zone`, `paddock_central_zone` o `carretera_heli_zone`)
   - `script_noteworthy` → `player_volume` (déjalo como esté si ya lo pone)
   - `target` → `<nombre_zona>_spawners` (ej. `recta_meta_zone_spawners`)
5. Puntos de aparición de zombis: duplica 3-4 de los `script_struct` de spawn que trae `start_zone`, ponlos en la nueva zona y en **N** cambia su `targetname` a `<nombre_zona>_spawners`. No toques su `script_noteworthy` (en el template suele ser `spawn_location` o `riser_location`).
   ⚠️ **Suposición**: nombres de KVP del template de BO3; si al pulsar **N** ves otros, haz una captura y lo miramos.

### Zona 5 — `carretera_heli_zone`

Igual que lo anterior, en la carretera junto al helicóptero estrellado, **fuera de la valla**. Esta zona solo se abre desde `recta_meta_zone` con una puerta/escombro:

1. Selecciona la **puerta o escombro de ejemplo del template** → **Espacio** → colócala en el hueco de la valla rota entre la Recta y la carretera.
2. Selecciona su **trigger** (la caja que hay pegada a la puerta) → **N** y pon:
   - `script_flag` → `enter_carretera_heli`
   - `zombie_cost` → el precio (p. ej. `1500`)
   (Si no deja editar, es prefab: clic derecho → **Prefab → Stamp**.)

La lista completa de `script_flag` de todas las puertas está en `RADIANT_CHECKLIST.md`, sección 1.

---

## 4. El trigger de extracción `heli_exfil_trigger`

Es la zona del helicóptero donde el jugador pulsa F para pagar 25 000 puntos y terminar la partida.

1. En la vista 2D, en un hueco vacío junto al helicóptero, **arrastra con clic izquierdo** para dibujar una caja (un *brush*). Ajusta la altura en vista de lado: que cubra desde el suelo hasta la altura de una persona.
2. Con la caja seleccionada, **clic derecho en la vista 2D → trigger → trigger_use**.
3. **N** y añade: `targetname` → `heli_exfil_trigger` (escribe la clave en *Key*, el valor en *Value* y pulsa Intro).
4. Comprueba que la caja está **dentro** del volumen `carretera_heli_zone`.
5. **Ctrl + S**.

El texto ("Pulsa F para Extracción...") y el precio los pone el script; no hay que escribir nada más.

---

## 5. Compilar y probar

1. Guarda en Radiant (**Ctrl + S**). Puedes dejarlo abierto.
2. En el **Launcher**, con `zm_moontecalo` seleccionado, marca:
   - ✅ **Compile** (geometría del mapa — solo hace falta si has tocado algo en Radiant)
   - ✅ **Light** (luces — también solo si has tocado Radiant; para pruebas rápidas usa la calidad más baja que ofrezca)
   - ✅ **Link** (empaqueta scripts y zone — **siempre** que cambien scripts)
   - ✅ **Run** (abre el juego con el mapa)
3. Pulsa **Build**. La primera vez puede tardar bastante; mira la consola del Launcher: si sale una línea en rojo con `ERROR`, cópiala y pásamela.

💡 Si **solo** cambian scripts (como en esta rama, si las máquinas ya estuvieran colocadas), basta con **Link + Run**.

### Qué comprobar en partida

1. Arriba a la izquierda, al empezar, debe salir en verde: **`[Perks] Las 5 perks del GDD estan en su zona.`** Si sale algo en amarillo, te dice qué perk falta, cuál sobra o cuál está en otra zona.
2. Abre la consola del juego con la tecla **º** (a la izquierda del 1) y escribe:
   - `/developer 1`
   - `/set moontecalo_dev_points 50000` → te da puntos para comprar puertas y perks.
3. Activa la luz en el interruptor del Paddock, compra cada perk.
4. Abre la puerta `enter_carretera_heli`, ve al helicóptero y usa el trigger: debe salir el mensaje de extracción y terminar la partida.

---

## 6. Si algo falla

| Síntoma | Causa probable |
| :--- | :--- |
| El Link falla con `.alias.sz` | Coma decimal de Windows → ver skill de troubleshooting. |
| `syntax error` en un `.gsc` al hacer Link | Error de script → pásame la línea completa. |
| Error al cargar la partida que menciona `deadshot` o `additionalprimaryweapon` | Te quedó una máquina de Deadshot o Mule Kick en el mapa → bórrala. |
| Los zombis no salen en una zona | Volumen sin `target` o structs sin el mismo `targetname` (sección 3). |
| Los zombis aparecen pero no se mueven | Navmesh/paths; lo vemos aparte. |
| El aviso dice que una perk "está fuera de cualquier zona" | La máquina está fuera del `info_volume`: agranda la caja o mueve la máquina. |

Cuando lo pruebes, mándame capturas o el texto de los errores y seguimos.
