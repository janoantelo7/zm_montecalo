# Easter Egg de Montecalo: propuestas para elegir

> **Estado:** borrador para que Álvaro y Jano elijan (16-dic-2026). **Posible candidata: B (Gran Premio), sin elegir todavía.** **No hay código nuevo.** El `_zm_montecalo_eegg.gsc` que ya está en `main` no se toca hasta que haya decisión.
> Las tres propuestas reutilizan lo que ya existe (cristales, `power_on`, trampa de la chicane, Trials, Taller de Boxes, radios de lore, extracción y Luna de Sangre), así que ninguna necesita modelos nuevos de Blender para funcionar.

## Punto de partida: lo que ya hay en `main`

El Easter Egg actual tiene 4 pasos: romper los cristales, dar la luz, activar 3 balizas en orden y aguantar una ronda junto al helicóptero. Recompensa: +5000 pts, munición máxima y todas las perks.

Dos cosas a tener en cuenta al elegir:
- Los pasos 1 y 2 son los mismos que abren el PaP, así que en la práctica se cumplen solos. Las propuestas los cuentan como "paso 0".
- El paso 4 usa la misma zona que la extracción. Conviene que el Easter Egg y la extracción se cuenten como finales distintos (o que uno dé ventaja al otro).

Las tres propuestas pueden montarse sobre el sistema de pasos que ya existe (`add_step`, flags `eegg_step_<N>_done`), cambiando solo qué hace cada paso.

---

## Propuesta A: "Halcón Dos" (reparar el helicóptero)

**Idea:** sigue la cinta 4 ("si alguien recupera la radio, el helicóptero aún puede volar"). El grupo repara el helicóptero estrellado y escapa en él. Es la más fiel al GDD (Zona 5 como escenario del paso final).

| Paso | Qué hacen los jugadores | Qué reutiliza |
| :--- | :--- | :--- |
| 0 | Luz encendida y PaP abierto (3 cristales rotos). | `power_on`, `crystals_destroyed` |
| 1 | Escuchar las 4 radios de lore. La cinta 4 se amplía con la frecuencia de rescate. | `lore_all_heard` |
| 2 | Encender las 3 balizas de señalización en el orden que marca el foco de la torre (parpadea 1, 2 o 3 veces). | Balizas `eegg_beacon` ya existentes |
| 3 | Buscar 3 piezas del helicóptero (batería, rotor de cola, bidón de combustible) con sitios aleatorios por partida y montarlas en el estrellado. | Motor del Taller de Boxes (receta nueva "halcon") |
| 4 | Defender el helicóptero 2 min mientras arranca, en la carretera. Si todos salen de la zona, el contador se para. | Zona y lógica de aguante de la extracción |
| 5 | Final: la siguiente ronda es una Luna de Sangre forzada (perros + zombis). Al acabarla, el helicóptero queda listo. | Ronda de perros + exploder de Luna de Sangre |

**Recompensa:** extracción gratis con final propio ("Halcón Dos despega"), más la recompensa actual (puntos, munición y todas las perks) para quien prefiera seguir jugando en vez de irse.

**Pros:** cuenta una historia clara y le da sentido a la Zona 5. **Contras:** se pisa con la extracción comprable, así que hay que decidir si conviven (p. ej. la comprable cuesta 25 000 y la del Easter Egg es gratis). **Esfuerzo de código:** medio, porque casi todo se reutiliza.

---

## Propuesta B: "Gran Premio de Montecalo" (temática de carreras) · posible candidata

> **Posible candidata (16-dic, Álvaro):** es la que más gusta por ahora, pero **no está elegida**; falta que Jano opine.

**Idea:** el Easter Egg aprovecha que el mapa es un circuito de karts: cronometraje, vuelta rápida y podio. Es la más original y la que más identidad le da al mapa.

| Paso | Qué hacen los jugadores | Qué reutiliza |
| :--- | :--- | :--- |
| 0 | Luz encendida y PaP abierto. | `power_on`, `crystals_destroyed` |
| 1 | Encontrar y disparar 3 semáforos de salida escondidos (en la Recta, el puente y la Curva Sur). Al terminar, el kiosco de Trials muestra "GRAN PREMIO". | Triggers de daño nuevos, kiosco de Trials |
| 2 | Superar 3 Trials distintos en la misma partida (Tiro limpio, Cuerpo a cuerpo y Control de curva). | Módulo de Trials (ya cuenta los retos superados) |
| 3 | Vuelta lanzada: un jugador recorre el circuito pasando por 5 checkpoints (meta, Curva Sur, chicane, puente y vuelta a meta) en menos de 75 s. La trampa de la chicane tiene que estar activa mientras pasa, y el Nitro ayuda. | Trampa de la chicane, Nitro del Taller |
| 4 | Carrera de resistencia: 2 rondas con zombis corredores mientras al menos un jugador sigue en la Recta. | Rondas y zonas existentes |
| 5 | Podio: los jugadores se colocan en los 3 cajones del podio (junto al Bar) y suena la canción secreta. | Canción secreta (`music_ee_activated`) |

**Recompensa:** "Trofeo de Montecalo". Cada jugador recibe todas las perks y un arma de pared mejorada gratis, y además un **Nitro permanente suave** (+10 % de velocidad que no caduca, pero se pierde al caer abatido). También hay confeti y bengalas en el podio.

**Pros:** es muy propio del mapa, se puede hacer en solitario y no choca con la extracción. **Contras:** la vuelta lanzada hay que equilibrarla jugando (el tiempo depende del trazado real), y el podio es una pieza nueva para colocar en Radiant (sirve con brushes). **Esfuerzo de código:** medio-alto, porque la vuelta cronometrada y el podio son nuevos.

---

## Propuesta C: "Corazón de Éter" (cerrar el brote)

**Idea:** sigue las cintas de la Dra. Valcárcel ("si destruimos los fragmentos pequeños quizá la energía se disperse") y del Dr. Kessler. Es la más oscura y la que más juega con la Luna de Sangre.

| Paso | Qué hacen los jugadores | Qué reutiliza |
| :--- | :--- | :--- |
| 0 | Luz encendida y PaP abierto. | `power_on`, `crystals_destroyed` |
| 1 | Cargar 3 receptáculos de Éter (los huecos de los cristales rotos) matando 15 zombis cerca de cada uno. Se nota cuándo están llenos porque cambia el FX. | Posiciones de los cristales |
| 2 | Escuchar una 5.ª cinta secreta (Kessler), que solo aparece con los 3 receptáculos llenos y que da la pista del paso siguiente. | Radios de lore (una cinta más) |
| 3 | En la siguiente Luna de Sangre aparecen 3 "ecos" de Éter flotando por el mapa. Hay que dispararles antes de que acabe la ronda; si no, se repite en la siguiente. | Ronda de perros y Luna de Sangre |
| 4 | Llevar el núcleo (un objeto que lleva un jugador y que se cae si lo abaten) desde el PaP hasta la torre de la Curva Sur. | Nuevo (paso de "escolta") |
| 5 | Final: defender la torre 2 min mientras el núcleo se desestabiliza. Hay oleadas mixtas de zombis y perros, y la trampa de la chicane se activa sola. | Trampa, perros |

**Recompensa:** se acaba la Luna de Sangre: desde ese momento las rondas de perros ya no traen la niebla roja, y además hay todas las perks y un arma mejorada de la caja gratis (Ray Gun si las Mod Tools la incluyen). Opcional: cambiar el ambiente nocturno a uno más claro, aunque requiere un segundo estado de luz y es la parte más arriesgada técnicamente.

**Pros:** es la que más se parece a un Easter Egg "de Treyarch", con historia y combate. **Contras:** tiene más piezas nuevas (receptáculos, ecos y escolta) y el cambio de luz final es delicado en BO3. **Esfuerzo de código:** alto.

---

## Comparativa rápida

| | A: Halcón Dos | B: Gran Premio | C: Corazón de Éter |
| :--- | :--- | :--- | :--- |
| Duración estimada | 35-45 min | 30-40 min | 45-60 min |
| Se puede en solitario | Sí | Sí | Sí (escolta más dura) |
| Piezas nuevas en Radiant | 3 puntos de pieza | 3 semáforos, 5 checkpoints, podio | 3 receptáculos, 3 ecos, ruta de escolta |
| Código reutilizado | Mucho | Bastante | Poco |
| Encaje con la extracción | Hay que decidirlo | No choca | No choca |

**Recomendación:** **B** si queréis que el mapa tenga personalidad propia, o **A** si preferís terminar antes y cerrar la historia del helicóptero. También se pueden mezclar, por ejemplo usando los pasos 1 a 3 de B con el final de A (escapar en el helicóptero).

## Lo que tenéis que decidir

1. Qué propuesta (o qué mezcla).
2. Si el Easter Egg termina la partida (escape) o deja seguir jugando con la recompensa.
3. Si la extracción comprable sigue existiendo aparte.

Cuando lo decidáis, se reescriben los pasos de `_zm_montecalo_eegg.gsc` y se actualizan el GDD y `RADIANT_CHECKLIST.md` §6 con las entidades que haya que colocar.
