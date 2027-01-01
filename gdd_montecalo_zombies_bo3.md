# Game Design Document (GDD): Montecalo Zombies
**Proyecto:** Mapa Custom de Zombies para *Call of Duty: Black Ops 3* (Mod Tools)  
**Ubicación Real:** Karting Montecalo, Vimianzo, Galicia, España (`43.1121° N, 8.9514° W`)  
**Temática:** Instalación Experimental del Grupo 935 / Zona de Brote de Requiem  
**Objetivo del Documento:** Especificación técnica y de diseño para iniciar la producción y el desarrollo del mod.

---

## 1. Concepto General y Atmósfera
**Montecalo** transforma el circuito de karts al aire libre de Vimianzo en un mapa de supervivencia frenético de tamaño **pequeño-mediano**, ideal para rondas altas y *training* (dar vueltas en tren a los zombis) aprovechando el trazado real de las curvas.

* **Estética:** Noche cerrada con **Luna de Sangre**, cielo tormentoso con destellos verdes y púrpuras, niebla densa y humo negro elevándose desde los bosques gallegos circundantes.
* **Narrativa Ambiental:** El circuito fue requisado como puesto de avanzada militar/científico para estudiar cristales de Éter Oscuro. El brote ocurrió durante una evacuación fallida (evidenciado por el helicóptero estrellado en la carretera adyacente y las barricadas improvisadas).

---

## 2. Integración del Modelo 3D de Blender (Assetto Corsa $\rightarrow$ BO3)
> **Respuesta rápida:** Sí, tu modelo 3D de *Assetto Corsa* es una **ventaja enorme** y ahorrará semanas de trabajo, ya que nos da la topografía, las elevaciones y las proporciones exactas del circuito real. Sin embargo, no se puede importar "tal cual" en un solo bloque; requiere preparación previa.

### Flujo de Trabajo Técnico (Pipeline)
1. **Conversión de Escala:**
   * *Assetto Corsa* (Blender) trabaja en **metros** ($1\text{ unidad} = 1\text{ m}$).
   * *Radiant Black* (BO3) trabaja en **pulgadas** ($1\text{ metro} \approx 39.37\text{ unidades}$).
   * *Acción:* Escalar el modelo correctamente antes de exportar o configurar la escala en el plugin de exportación (*Blender-CoD*).
2. **Segmentación de Mallas (Modularidad):**
   * En BO3, importar todo el circuito como un único `xmodel` gigante romperá la iluminación, el *culling* (optimización de FPS) y las colisiones.
   * *Acción:* Dividir el modelo en Blender en piezas lógicas:
     * **Base/Terreno y Asfalto:** Usar como *Graybox* (referencia) en Radiant para recrear el suelo con *Terrain Patches* y *Brushes* nativos de BO3 (esto garantiza que el **NavMesh** de los zombis y las texturas con *blend* de sangre/barro funcionen al 100%).
     * **Props y Barreras:** Exportar las barreras de neumáticos, pianos (bordillos), edificios y karts como `xmodels` individuales en formato `.xmodel_export` o `.fbx` para importarlos vía **APE (Asset Property Editor)**.
3. **Optimización y Colisiones:**
   * Reducir polígonos innecesarios heredados del simulador de conducción.
   * Desactivar la colisión por polígonos complejos en las pilas de neumáticos y usar `clip brushes` simples en Radiant para evitar que los zombis o el jugador se atasquen.
   * *Implementado (Fase 1):* `tools/fase1/gen_fase1_clips.py` genera los clips de barreras, carpas y puente a partir de la geometría real. El **puente es transitable**: se sube por las rampas y también se puede pasar por debajo. El interior de las carpas de boxes es recorrible. Detalles en `docs/ESTADO_MAPA_RADIANT.md`.
4. **Adaptación Visual (Degradación):**
   * En Blender o mediante *Vertex Paint* en Radiant, añadir grietas en el asfalto, agujeros, neumáticos desplazados y texturas desgastadas/sucias para romper el aspecto "limpio" del mod de *Assetto Corsa*.

---

## 3. Diseño de Nivel y Zonas (Layout)
El mapa se divide en **5 zonas interconectadas** con puertas/escombros comprables (*debris*) para controlar el flujo inicial:

* **Numeración de curvas:** las 10 curvas del circuito se nombran por su número según el plano de Álvaro. Plano y posición de cada una en Radiant: [`docs/CURVAS.md`](docs/CURVAS.md).

* **Valla perimetral (13-dic-2026, más alta desde el 24-dic):** todo el perímetro del circuito (norte, oeste y sur) es una **valla improvisada de tablones de madera envejecida** (tablones horizontales, postes de madera torcidos que sobresalen, refuerzos en Z y 2 hilos de espino). **Todo el perímetro llega a la misma altura: 112 u. (2,84 m) de tablones sobre el suelo y postes de 126-138 u.**, también en el sur y el oeste, donde antes asomaba mucho menos que en el norte. Las 3 entradas de zombis de la valla sur son **huecos abiertos en la propia valla** (postes gruesos, alféizar y dintel de tablones, tablas rotas), con los tablones que los zombis rompen y el jugador repara. Sustituye a la malla metálica del modelo de *Assetto Corsa*; el muro bajo de hormigón con publicidad se mantiene. Generador: `tools/entorno/gen_fence_wood.py`.
* **Valla a media altura entre carriles (24-dic-2026):** las mini barreras azules del lado norte (la larga entre la recta norte y el césped, que sigue por detrás de los boxes, y la corta que cierra ese césped) son ahora una **valla de tablones de madera de 1,17 m** con postes de 1,45-1,57 m, un hilo de espino y una **barrera azul corrugada paralela de ~30 cm** (`mc_mat_plastic_blue`) adosada por el lado de la pista en ambos tramos. Se ve por encima, pero no se salta. Se quitaron también las barreras azules pegadas a la valla del perímetro. Generador: `tools/entorno/gen_fence_low.py`.
* **Muros de neumáticos apilados (25-dic-2026):** los neumáticos a medio enterrar entre la recta sur y la curva sur, y la barrera azul baja que rodea por el norte la escapatoria con los karts accidentados, son ahora **hileras de pilas de 6 a 8 neumáticos (alrededor de 1,15 m)**. Antes medían 30-40 cm y parecía que se podían saltar. Se ve y se dispara por encima, pero no se saltan. No cambian las zonas ni las puertas. Generador: `tools/entorno/gen_tyre_stacks.py`.
* **Neumáticos de BO3 en todos los muros (27-dic-2026, pedido por Álvaro):** los muros de neumáticos del circuito de Assetto, que por dentro no tenían textura, usan ahora el neumático gastado de BO3, en el mismo sitio. El plástico blanco arrugado de la isleta de la curva sur pasa a ser otra hilera de pilas.
* **Dos islas entre los kerbs 2, 3 y 5 (27-dic-2026, elegidas por Álvaro):** en esa explanada de la Recta era muy fácil amontonar la horda y dar vueltas anchas. Ahora hay en medio **cuatro karts chocados y apilados**, uno boca abajo, medio quemados y oxidados, entre bidones, palés, tablones, chapas y asientos arrancados, y un **montón de neumáticos**. Obligan a hacer el 8 entre los dos o a girar más cerrado. No se pueden saltar.

* **Suelo de los montes (27-dic-2026, sin probar):** prado, monte bajo, tierra de bosque y roca de granito con detalle de cerca, pensado para verse desde la muralla del castillo.
* **Bosque (28-dic-2026, sin probar):** los árboles reales del LiDAR más una franja corta de árboles jóvenes iguales, que tapa un poco la vista entre los troncos. Sin relleno masivo ni especies que no peguen.
* **Entorno real (24-dic-2026):** el paisaje que rodea el circuito sale del LiDAR del IGN: el monte arbolado que sube unos 100 m detrás de la carretera de la Zona 5 y, al otro lado, la carretera nacional AC-432, el valle y las colinas. Es solo fondo: no se puede llegar a él, salvo al patio del castillo, con el transportador (más abajo).
* **Castillo de Vimianzo al fondo (25-dic-2026, aprobado por Álvaro):** al final de la nacional, a 490 m de la pasarela, tamaño real. Desde el circuito solo se intuye, con una luz cálida suave. La carretera llega hasta la entrada del puente. A su patio se llega con el transportador (punto siguiente).
* **Pack-a-Punch en el castillo (25-dic-2026, decisión de Álvaro, sin probar en partida):** el transportador lleva 35 segundos al **patio del castillo**, donde están el Pack-a-Punch y, en la pared de la torre, la **Thundergun por 10.000** (28-dic, antes 5000; munición 5000, o 9000 mejorada; antes 2500 y 4500), que no se consigue en ningún otro sitio. Es un sitio tranquilo: no salen zombis. Se puede subir por la escalera a lo alto de la muralla; la entrada del castillo está cerrada. Sustituye al autobús, al portón de 1500 y a la caseta de encima del Bar. Reglas: `docs/CASTILLO_PAP.md`.
* **Armas de pared como en BO3 (28-dic-2026, decisión de Álvaro, sin probar en partida):** en la pared solo se ve la silueta hasta que alguien compra el arma; entonces aparece colgada para todos. Quien no la lleva ve solo el precio del arma, y quien ya la lleva, solo el de la munición.

* **Elementos identificativos del circuito real (PR #29, 15-dic-2026):** lo que hace reconocible Karting Montecalo dentro del mapa.
  * **Bar (zona de spawn):** reproduce el bar real. **Barra en L al fondo** (pared este, con brazo hacia el oeste) de chapa antideslizante y encimera roja, taburetes, mueble de botellas, nevera y estantería en la pared norte; en la pared del fondo un **mural** (damero blanco/negro + logo oficial de Karting Montecalo y lema "PURE RACE EXPERIENCE", material `mc_mat_bar_mural`, provisional hasta usar las texturas del Blender original) con 2 TVs; **3 mesas blancas con 2 sillas cada una junto a la cristalera** oeste, mirando al circuito; vigas rojas y suelo de cemento oscuro. Los jugadores aparecen en el centro libre del Bar, entre la barra y las mesas.
  * **Pianos azul y blanco:** los bordillos (*kerbs*) del trazado real, con las texturas del Blender original, ya se ven en partida. Son decorado sin colisión (se pisa el asfalto), así que no cambian el recorrido de los zombis.
  * **Cartel "Karting MonteCalo - Vimianzo, A Coruña":** el cartel enmarcado junto a la valla sureste vuelve a mostrar su lona por las dos caras (antes solo se veían el marco y los postes).
  * Detalle técnico (capas, coordenadas, scripts): `docs/ESTADO_MAPA_RADIANT.md` §1 (Bar y pianos) y §8 (cartel); qué comprobar en Radiant: `RADIANT_CHECKLIST.md` §10b.

* **Lonas del kartódromo (22-dic-2026, modelos de Álvaro; retocado el 23-dic tras la prueba de Jano):** modelos propios de aspecto oxidado y abandonado.
  * **Entradas de zombis:** dentro del circuito los zombis no salen del suelo; rompen los tablones de las 11 ventanas de la valla (3 en la salida, 4 en la Curva Sur, 4 en la Recta) y saltan. Al Paddock llegan desde las zonas vecinas. En la carretera sí salen del suelo.
  * **Lonas de publicidad** en las vallas: Bar Montecalo, Neumáticos Costa da Morte, Grupo 935, Karting Montecalo, Taller El Piloto y Éter Cola.
  * Las torres de focos, los carteles de zona, las flechas de curva y la torre de vigilancia se quitaron el 23-dic tras las pruebas de Jano (PR 52); sus modelos siguen en el repo, sin colocar.
  * La línea de meta ya estaba en el mapa (va con los pianos).
  * **Cartel de meta (29-dic, sin probar en partida):** pórtico oxidado y abandonado con el letrero FINISH y un videomarcador. Al dar la electricidad, la pantalla enseña la ronda y, para cada personaje (Tank, Niko, Richt y Takeo), sus bajas, headshots y caídas; la fila de un personaje sin jugador se queda en blanco. El foco central del letrero falla de vez en cuando, con un chasquido flojo.

* **Ambientación zombies (24-dic-2026, pedida por Álvaro):** neumáticos enteros tirados por el suelo (se quitan los medios neumáticos de pie), botellas rotas, bidones y garrafas de gasolina vacíos, ropa y periódicos, manchas de aceite, sangre y quemado, 3 bidones ardiendo y una **hoguera de neumáticos** en la escapatoria de la esquina suroeste. Es solo decorado: no cambia zonas, puertas ni recorridos, y no añade luces. Detalle técnico: `docs/ESTADO_MAPA_RADIANT.md` §1 (capa 14).
* **Gran hoguera de neumáticos del Paddock (24-dic-2026, pedida por Álvaro):** una montaña de casi 300 neumáticos ardiendo, de unos 2,5 m de alto, con llamas y columna de humo negro, en el hueco sin salida entre la chicane y las dos barreras azules, junto a los boxes. Es decorado: no hace daño y no se puede entrar ni subir. Da luz cálida a su alrededor. La hoguera pequeña de la escapatoria suroeste se mantiene.
* **Barrera azul saltable (24-dic-2026, pedida por Álvaro):** la mini barrera azul al oeste de los boxes bloquea al andar, pero el jugador puede saltarla. Los zombis la rodean. Las dos orillas son del Paddock, así que no se salta ninguna puerta de pago.

* **Farolas del circuito (29-dic-2026, pedidas por Álvaro):** las 26 del modelo original del circuito (`MONTECALO.blend`), en su sitio, con luz cálida, apagadas hasta dar la corriente. Sustituyen a todas las anteriores del circuito y no se añaden más. Entre farola y farola, la luz la pone la luna.

### Zona 1: Curva Sur (Zona de Spawn)
* **Ubicación:** Parte inferior de la pista (curva amplia de entrada).
* **Elementos:** Karts destruidos en llamas como cobertura ligera, una Copa Pistón de bronce en la esquina inferior derecha, barricadas de alambre de espino en los bordes.
* **Equipamiento:** Arma de pared inicial (Pistola/Escopeta básica - 500 pts) y máquinas de *Quick Revive* y de chicles (*GobbleGum*).
* **Salidas:** Dos rutas (hacia la Recta Principal o hacia la Zona de Curvas Técnicas).
* **Estado actual (Fase 2, 2026-12-12; spawns movidos dentro del Bar el 14-dic):** el spawn de jugadores está **en el Bar** (decisión de Álvaro), así que en el `.map` la zona de spawn (`start_zone`) es el Bar (abierto por una puerta en su pared sur), los spawns, el tablero del puente y la franja sur detrás de la valla. La Curva Sur del GDD se reparte entre `start_zone` y `curva_sur_zone`. Posiciones exactas en `docs/ESTADO_MAPA_RADIANT.md` §5.

### Zona 2: Curvas Técnicas y Muro de Neumáticos (Oeste)
* **Ubicación:** Parte izquierda del circuito.
* **Elementos:** Muros azules y blancos reforzados con sacos de arena, torre de vigilancia con foco dinámico iluminando la pista (retirada del mapa el 23-dic, PR 52), una Copa Pistón de plata junto a las barreras.
* **Equipamiento:** **Juggernog** (en una caseta de madera contra la valla oeste), armas de pared (Subfusil / Rifle de asalto).

### Zona 3: Recta Principal y Boxes (Este)
* **Ubicación:** Lado derecho paralelo a la carretera nacional.
* **Elementos:** Contenedores militares, karts volcados, manchas de sangre, valla perimetral rota hacia la carretera.
* **Equipamiento:** **Speed Cola** (brillando en verde junto al contenedor central), acceso hacia la parte norte.

### Zona 4: Paddock Central / Búnker del Grupo 935 (Centro)
* **Boxes (24-dic-2026):** las 4 carpas son de lona vieja, sucia y remendada, con parches cosidos, costuras abiertas, postes oxidados y cajas abandonadas en el extremo oeste.
* **Ubicación:** La antigua zona de la carpa blanca, ahora fortificada con muros amarillos de peligro biológico, antenas parabólicas, generadores y una estructura metálica elevada.
* **Elementos Clave:**
  * **Interruptor de Electricidad:** Dentro de la caseta militar central.
  * **Caja Misteriosa (Mystery Box):** Ubicación inicial garantizada en el centro del paddock (rayo azul visible desde todo el mapa).
  * **Pack-a-Punch:** en el patio del castillo; se llega con el transportador de la carpa oeste, con la electricidad dada.

### Zona 5: Carretera Nacional y Helicóptero Estrellado (Norte/Este - Opcional/Endgame)
* **Ubicación:** Fuera de la valla del circuito, en la carretera adyacente.
* **Uso:** carretera para correr con la horda, con un helicóptero estrellado en llamas y humo denso.
* **Sin final comprable (25-dic-2026, decisión de Álvaro):** se quita la extracción en helicóptero (radio, 25 000 puntos, aguante y helicóptero de rescate). El helicóptero estrellado se queda como decorado. Por ahora la partida solo termina al morir.
* **Estado actual (16-dic-2026):** la zona ya está en el `.map`: volumen `carretera_heli_zone` a lo largo de toda la carretera perimetral norte-oeste (del Bar al extremo oeste), 8 risers y 3 puntos de perros, acceso por la puerta 6 (1500 pts, hueco en la valla de la Recta), extremos cerrados por la pila de coches (NE) y la de troncos (O/SO), y el helicóptero estrellado. El script `_zm_montecalo_carretera.gsc` le da vida sin tocar Radiant: el helicóptero arde y echa una columna de humo negro desde que empieza la partida y el fuego de suelo quema a quien lo pise. Hoy no tiene perks ni armas de pared.
* **Ambiente (25-dic-2026, pedido por Álvaro):** carretera de una evacuación fallida. Entre la pila de coches del norte y la de troncos del sur hay coches quemados y destrozados de varios modelos (sedán, compactos y una cabina de camión), karts abandonados, bidones, algunos ardiendo, ruedas y tablones tirados. El coche nuevo que había junto a los troncos pasa a ser uno viejo y calcinado. Siempre queda un paso libre para correr con la horda detrás.

### Puertas entre zonas (Fase 2, aprobado por Álvaro)
Plano: `docs/img/fase2_zonas_final.png`.

| # | Une | Precio |
| :--- | :--- | :--- |
| 1 | Spawn ↔ Curva Sur | 750 |
| 2 | Spawn ↔ Recta Principal | 750 |
| 3 | Curva Sur ↔ Recta Principal (hueco en el muro de neumáticos) | 1000 |
| 4 | Curva Sur ↔ Paddock | 1250 |
| 5 | Recta Principal ↔ Paddock | 1250 |
| 6 | Recta Principal ↔ Carretera / Helicóptero (hueco en la valla) | 1500 |
| 7 | Spawn ↔ Paddock por el puente (atajo, añadido en la Fase 2) | 1500 |

**Reparto actual:** Quick Revive (nicho de la pared norte dentro del Bar), máquina de chicles y escopeta en el spawn; Juggernog, Mule Kick, Wunderfizz, subfusil y fusil en la Curva Sur; Speed Cola y **Stamin-Up** (casetas contra la valla norte) en la Recta Principal; Double Tap 2.0 (dentro de la carpa este), interruptor y caja inicial en el Paddock; cajas extra en la Curva Sur y la Recta. Todas las perks van integradas en un muro, valla o lona, sin que se les vea la trasera.

---

## 4. Mecánicas de Juego
* **Perks Base:** Juggernog, Speed Cola, Quick Revive, Double Tap 2.0, Stamin-Up (fundamental para correr por el circuito) y Mule Kick (tercera arma).
  * **Mule Kick, Wunderfizz, chicles y sin límite (31-dic-2026, decisión de Álvaro; pendiente de prueba):** se añaden la máquina de Mule Kick (Curva Sur, 4000 puntos), la **Wunderfizz** (Curva Sur, 1500 puntos: una bebida al azar de las que faltan) y la **máquina de chicles** GobbleGum (spawn, frente a la terraza del Bar). Deadshot, Widow's Wine y Electric Cherry solo salen en la Wunderfizz. Se quita el límite de 4 perks: se pueden llevar las nueve a la vez. Las posiciones son propuesta de Claude y se cambian en `fase2_config.json`.
  * **Reparto por zona (cerrado 2026-12-16, decisión de Álvaro):** Quick Revive → spawn (`start_zone`), Juggernog → Curvas Técnicas (`curva_sur_zone`), Speed Cola y Stamin-Up → Recta Principal (`recta_meta_zone`), Double Tap 2.0 → Paddock (`paddock_central_zone`), Mule Kick → Curvas Técnicas (`curva_sur_zone`, 31-dic). La Zona 5 (Carretera) no lleva perk. El reparto se comprueba en partida con `scripts/zm/_zm_montecalo_perks.gsc`.
  * **Luz de las máquinas (24-dic-2026, pedida por Álvaro; pendiente de prueba):** las perks se iluminan al activar la electricidad. En solitario, Quick Revive está encendida desde el principio.
* **Copas Pistón (Mecánica Única):**
  * Tres trofeos con forma de pistón sobre una biela, de 46 u. de alto: bronce y plata en la Curva Sur, oro en la Recta de Meta.
  * Al dispararles se rompen y dan puntos extra, un power-up o un premio para todo el equipo. La última suelta Max Ammo. Son una recompensa opcional: no abren el Pack-a-Punch (solo pide electricidad) ni forman parte del Easter Egg "Gran Premio".
  * **Decisión (2026-12-24, Álvaro):** sustituyen a los 3 cristales de Éter Oscuro porque encajan mejor con el karting. La historia de las cintas de radio, que habla de cristales, no cambia.
* **Trampas del Mapa:**
  * *Barrera Eléctrica (Fase 3.2, pendiente de prueba):* está en la **chicane** (curva 5: el pasillo en S del Paddock, nada más cruzar la puerta 5 desde la Recta). Requiere electricidad y cuesta 1000 en cualquiera de las dos cajas eléctricas rojas, una en la Recta y otra a la salida norte. Dura 25 s y luego tarda 45 s en volver a estar lista. No da puntos y a los jugadores les hace daño sin tumbarlos. Sus bajas son las del paso 3 del Easter Egg.
  * *Decisión (24-dic-2026, Álvaro):* se cambió por una torreta automática y se volvió el mismo día a la barrera eléctrica.
  * *Barrera de Fuego (24-dic-2026, pendiente de prueba):* segunda trampa en el hueco de la puerta 6, entre la Recta y la Carretera. Mismo precio y tiempos. No afecta al mini-jefe.
* **Mejoras tomadas de The Giant (24-dic-2026, aprobadas por Álvaro, pendientes de prueba):** se reaparece en la zona del equipo; los zombis rezagados vuelven cerca de los jugadores; el teletransporte limpia de zombis la salida y la llegada; la canción secreta y las radios ya están colocadas; el Taller de Boxes (torreta y Nitro) se retiró el mismo día, por decisión de Álvaro; caja misteriosa y arma de pared también en la Carretera, y armas nuevas en el Bar, la Recta y el Paddock.
* **Desafíos del Circuito (Trials):** terminal de cronometraje (kiosco) en la Recta Principal. 500 pts por reto aleatorio (Tiro limpio, Cuerpo a cuerpo, Control de curva en la curva de la Juggernog, Vuelta rápida). Recompensa en puntos para todo el equipo y un power-up. Sin electricidad. *(Fase 3.2, pendiente de prueba.)*
* **Easter Egg "El Gran Premio de Montecalo"** *(decisión 2026-12-24, propuesta de Jano en el issue #39; pendiente de prueba)*: tras la electricidad, disparar a 3 semáforos ocultos (rojo), completar 3 Desafíos distintos, sobrecargar la chicane con 15 bajas de su trampa eléctrica, volver a disparar a los semáforos con un arma del Pack-a-Punch (verde) y eliminar a El Piloto reforzado bajo la Luna de Sangre. Recompensa: todas las perks gratis y munición al máximo. La Thundergun ya no es parte del premio (25-dic): se compra en el castillo. La partida no termina. Detalle en `docs/EASTER_EGG.md`.
* **Enemigos:** Zombis estándar, Perros Infernales (*Hellhounds*) en rondas especiales (con niebla roja/verde intensificada) y un mini-jefe a partir de la ronda 12.
* **Mini-jefe "El Piloto" (zombi en kart):** *decisión (2026-12-20, Álvaro y Jano), sustituye al Panzer/Mangler.* Un piloto zombi con casco y mono de carreras que te persigue montado en un kart oxidado que echa humo y fuego por el escape. Sale solo en el circuito: si todos están en el castillo, espera a que vuelva alguien (Álvaro, 25-dic).
  * *Cómo funciona (`_zm_montecalo_kart_boss.gsc`; el prototipo se probó in-game):* no es un vehículo real. Es un zombi normal oculto que hace de "cerebro" (persigue por el NavMesh como cualquier zombi, en sprint a `0.85×` hasta ronda 12 y escalando `+0.005`/ronda hasta un tope de `0.95×` en ronda 32+) con el kart y el piloto enganchados con `LinkTo`.
  * *Aspecto (decisión 2026-12-22, Álvaro; PR #62, probado in-game el 2026-12-24):* modelos propios. Kart oxidado con las 4 ruedas, motor lateral y escape (`mc_prop_kart_boss`); piloto zombi **sentado** con mono verde oliva roto, codos flexionados y muñecas rectas sobre el volante, con **casco abierto** claro y gastado y ojos naranjas encendidos (`mc_char_kart_pilot`). Se probaron dos cascos cerrados y se descartaron.
  * *Animación (issue #61, probada in-game el 2026-12-24):* propia, porque BO3 no trae ninguna de ir sentado. En marcha, las ruedas giran según la velocidad y el piloto sacude la cabeza y los hombros con latigazos violentos, como poseído (de lado a lado, de oreja a oreja, cuello partido hacia un hombro y hacia atrás de golpe); en curva giran las ruedas delanteras y el volante, el kart se tumba hacia fuera y el piloto se inclina y mira hacia dentro. Da un latigazo hacia atrás cuando le disparan y lanza un zarpazo con la derecha si tiene a alguien delante. Al morir, el kart salta y pierde la rueda delantera izquierda, y el piloto sale despedido por encima del morro; si no hay sitio (valla, muro o desnivel), se desploma sobre el volante.
  * *Cuándo sale:* la primera vez en la ronda 12 y luego cada 5-7 rondas, a mitad de ronda y junto a los zombis normales (como el Panzer de Origins). La ronda no acaba hasta matarlo. Si toca ronda de perros, se aplaza a la siguiente. Desde la ronda 25, con 3 o más jugadores, salen 2.
  * *Combate:* vida propia (`zombie_health × 12 + 2500`, +75 % por cada jugador extra). El Insta-Kill y la Nuke solo le quitan un poco. Si estás delante del kart mientras corre, te atropella (55 de daño y empujón, 1,5 s de margen entre golpes) y además pega como un zombi normal.
  * *Recompensa:* 500 pts a cada jugador vivo y un Max Ammo donde muere. El kart se queda ardiendo 12 s y luego los restos se hunden en el suelo.
  * *Sonido (rama `feature/motor-kart-boss`):* arranque con acelerón al aparecer, motor de dos tiempos ronco y con fallos en bucle pegado al kart (se oye acercarse, con efecto Doppler) y petardazo cuando muere. BO3 no trae ningún motor de coche cargado en Zombies, así que los tres WAV se generan por script (`tools/sonido/gen_kart_engine.py`) y van en alias propios (`sound/aliases/zm_montecalo_aliases.csv`).

---

## 5. Dirección de Arte, Iluminación y Audio
* **Skybox:** Noche tormentosa con Luna de Sangre y relámpagos ocasionales en el horizonte.
  * *Implementado (Fase 1):* cielo nativo `skybox_zm_factory` + SSI `zm_factory` (noche de Der Riese). Se eligió el del bosque de Infection, pero su modelo no viene en los Mod Tools. La Luna de Sangre irá con el banco de niebla 2 y los exploders (`RADIANT_CHECKLIST.md` §7–8).
* **Iluminación (Radiant):**
  * Contraste fuerte entre luces cálidas (fuego de karts, helicóptero, farolas naranjas) y luces frías/sobrenaturales (rayo azul de la caja, focos blancos de las torres de vigilancia).
* **Audio:** Sonido ambiente de viento en los pinos, truenos lejanos, estática de radio militar en el paddock y el golpe metálico de las Copas Pistón al romperse.
  * *Implementado (24-dic-2026, pendiente de prueba):* viento, fuego, farolas, crujidos y truenos propios, eco en el Bar y las carpas, y **megafonía del kartódromo** con voces provisionales de Windows, a la espera de voces grabadas.
  * *Diálogos (24-dic-2026, pendiente de prueba):* Dempsey, Nikolai, Richtofen y Takeo hablan con sus frases de Der Eisendrache en castellano (bajas, perks, caja, munición, potenciadores...).
* **La electricidad se nota (29-dic-2026, decisión de Álvaro; pendiente de prueba):** hasta dar la corriente solo hay luz en el Bar (dentro y en su fachada) y la del fuego: hogueras, bidones, karts y helicóptero. Al darla se encienden de golpe todas las farolas del circuito y de la carretera, los focos de las carpas y los del puente, y también las perks.

---

## 6. Hoja de Ruta (Roadmap para Desarrollo en BO3 Mod Tools)
1. **Fase 1 - Preparación de Assets (Blender):** Escalar el circuito de *Assetto Corsa*, separar props (neumáticos, karts, vallas) y exportar la geometría base.
2. **Fase 2 - Blockout y Terreno (Radiant):** Importar referencia, construir el suelo jugable con *brushes/patches*, configurar el `NavMesh` y probar que los zombis naveguen bien por las curvas.
3. **Fase 3 - Lógica Base (GSC/CSC):** Configurar zonas (`zone_manager`), spawners de zombis, puertas comprables, electricidad, Perks, Wallbuys y Caja Misteriosa.
4. **Fase 4 - Detallado y Estética:** Colocar torres de vigilancia, contenedores, Copas Pistón, fuego/humo (FX) y ajustar la iluminación nocturna y el *Skybox*.
5. **Fase 5 - Mecánicas Especiales y Testing:** Implementar las Copas Pistón rompibles, desbloqueo del Pack-a-Punch, pruebas de rendimiento (FPS) y balanceo de dificultad.