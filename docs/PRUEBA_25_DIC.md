# Prueba del 25-dic: todo lo nuevo, de una sola vez

Guía para Jano. La rama `feature/castillo-completo` lleva **todo lo de hoy**: muros de neumáticos, 11 ventanas de zombis, carretera decorada, castillo, nacional y el **autobús al castillo**. El PR 64 (neumáticos, ventanas y carretera decorada) ya está fusionado en `main`; el castillo, la nacional y el autobús solo están en esta rama, **sin PR**. **No hace falta probar aparte** ninguna otra rama: ya va todo dentro.

**Estado:** compilado, iluminado, enlazado e instalado en el PC de Jano (25-dic, 16:34). Allí se puede ir directo a «Qué mirar en partida». Falta probarlo en partida.

## Antes de empezar

- [ ] **Radiant cerrado.**
- [ ] **Blender instalado** (Steam o Archivos de programa). Si está en otra carpeta, poner su ruta en la variable `BLENDER_EXE`.
- [ ] **El juego y las Mod Tools instalados.** `ffmpeg` hace falta solo si aún no están extraídas las voces (`RADIANT_CHECKLIST.md` §14d).
- [ ] **Sin cambios a medias.** El paso 2 sustituye el `.map` de la carpeta de BO3 por el del repo. Si has tocado algo en Radiant y no está en Git, guarda antes una copia de `<BO3>\map_source\zm\zm_montecalo.map`.

No hay que colocar nada en Radiant.

## Los cuatro pasos

Los pasos 1, 2 y 4 se lanzan desde la carpeta del repo (`usermaps\zm_montecalo`).

**1. Bajar la rama**

```powershell
git fetch; git switch feature/castillo-completo; git pull
```

**2. Copiar el mapa y los modelos, y compilar**

```powershell
.\tools\build_and_deploy.ps1 -SyncMap ToBO3 -UpdateGdt -CompileMap
```

La primera vez también crea lo que no está en Git: las texturas del castillo y de la nacional (`mc_img_castillo_*` y `mc_img_nacional_*`) y los 3 coches quemados.

**3. Iluminar**, desde la carpeta `bin` de BO3, cambiando `<BO3>` por la ruta completa de tu carpeta. Si pregunta si guardar, pulsar **No**.

```powershell
.\radiant_modtools.exe -ledSilent +low +localprobes "<BO3>\map_source\zm\zm_montecalo.map"
```

Comprobar que ha cambiado la fecha de `<BO3>\share\raw\maps\zm\zm_montecalo.led`. Si no ha cambiado, no seguir: el mapa saldría con la luz antigua.

**4. Enlazar y llevarlo al juego**, otra vez desde la carpeta del repo

```powershell
.\tools\build_and_deploy.ps1 -Link -Deploy
```

## Aviso: hay 4 luces nuevas

Pediste no añadir más focos. Una es la **farola vieja de la parada del autobús**: cálida, floja y de solo 260 unidades de radio (6,6 m). Para quitarla, borrar en Radiant la luz `mc_light_parada_bus`.

Las otras son 3 luces cálidas suaves, sin sombra, al pie del castillo (a unos 490 m de la pasarela) para que se intuya de noche. No iluminan el circuito. Si no las quieres:

1. En `tools/entorno/vista_config.json`, dejar `castillo` → `luz` → `puntos_locales_m` como `[]`.
2. Ejecutar `uv run --offline --with numpy python tools/entorno/gen_vista.py --no-bo3`.
3. Repetir los pasos 2, 3 y 4.

## Qué mirar en partida

### Autobús al castillo (primera versión)

El portón está en la valla sur, cerca de la salida, y cuesta 1500. Lo primero es saber **si el viaje va fino**; lo demás se puede retocar después.

- [ ] El portón se abre hacia fuera, se llega andando a la parada y no hay huecos por los que salir de ella.
- [ ] Junto a la puerta del autobús sale el aviso para subir. A los 15 s arranca (3 s si han subido todos). Antes de salir se puede bajar manteniendo el botón de usar.
- [ ] **El viaje es suave**: sin tirones, sin que la cámara tiemble y sin que el jugador se salga del autobús. Es lo que más dudas da.
- [ ] En el castillo se cruza el puente y se pisa el patio, la escalera y el adarve sin caerse por ningún sitio.
- [ ] Avisa a los 60, 30 y 10 s, y a los 2 minutos vuelve con todos, también con quien se haya quedado en el adarve.
- [ ] Al volver, todos bajan en la parada y se puede hacer otro viaje.
- [ ] En solitario no aparecen zombis mientras se está fuera, y la ronda sigue al volver. (Solo durante el viaje: en el castillo sí salen.)
- [ ] Con dos jugadores, si uno se queda en el circuito, los zombis van solo a por él.
- [ ] Un jugador abatido en el autobús o en el castillo vuelve igual y se le puede revivir.
- [ ] El castillo y la carretera no desaparecen ni parpadean durante el viaje, y el castillo no se ve negro ni quemado.
- [ ] **La pista del circuito NO se ve gris ni con niebla.** Solo hay niebla en la nacional, durante el viaje.
- [ ] Si algún zombi sale por el portón, llega a la parada y no se atasca.

Ya se sabe que las ruedas no giran y que el sonido es el del kart de El Piloto.

### Zombis y Thundergun del castillo

Ya van en esta rama. Tras compilar, pasar `check_navmesh.py`: si dice «FALTA», en el castillo no saldrán zombis.

- [ ] Al llegar al castillo, en unos segundos salen zombis del suelo y van a por los jugadores.
- [ ] Llegan a todas partes: patio, escalera, adarve, paso bajo la torre y puente.
- [ ] En solitario, los que quedaban en el circuito desaparecen de allí y salen en el castillo. Al volver, al revés, y la ronda se puede terminar en los dos sitios.
- [ ] **Con el castillo vacío no sale nada allí** (tampoco perros), ni durante el viaje ni al volver: al llegar no debe haber zombis esperando.
- [ ] Al irse el autobús, los zombis del sitio que queda vacío salen cerca de los jugadores y la ronda se puede terminar.
- [ ] El Piloto (ronda 12) sale donde haya jugadores, también en el castillo. Si os vais, aparece en el otro sitio con la misma vida. Ver si atraviesa muros en el paso de la entrada al patio.
- [ ] Con dos jugadores separados, a los dos les salen zombis y ninguno se queda parado.
- [ ] En una ronda de perros, los perros aparecen en el castillo.
- [ ] La Thundergun está en la pared de la torre, en el patio, recta y visible. Cobra 5000, y 2500 o 4500 por la munición. Con la munición llena no cobra.
- [ ] En los aseos del Bar ya no hay ni silueta ni Thundergun, tampoco al acabar el Easter Egg.

### Armas de pared

- [ ] MP40 en la Curva Sur (1300; munición 650), ICR-1 en la carpa este de Boxes y RK5 en el Bar: se ve la tiza y se pueden comprar.

### Ventanas de zombis (lo más importante)

- [ ] Ronda 1: los zombis entran por las **3** ventanas de la salida y ninguno sale del suelo.
- [ ] Con la puerta 1 abierta se usan las 4 de la Curva Sur; con la 2, las 4 de la Recta.
- [ ] En cada ventana rompen los tablones, saltan y no se atascan. Si en una se quedan fuera parados, apuntar cuál.
- [ ] Los tablones se reparan desde dentro y el jugador no puede cruzar la ventana, sobre todo en la valla norte.
- [ ] Al Paddock llegan zombis suficientes desde las zonas vecinas.
- [ ] En la valla norte, ver si molesta el muro de hormigón, que puede asomar un poco sobre el alféizar.
- [ ] La lona de Éter Cola se ve bien en la valla sur.

### Muros de neumáticos

- [ ] Hay pilas entre la recta sur y la curva sur, y en el borde norte de la escapatoria de los karts accidentados.
- [ ] No se pueden saltar ni hay huecos por los que colarse, sobre todo junto a la puerta 4.
- [ ] Los zombis las rodean sin atascarse.
- [ ] Las cajas de la escapatoria siguen ahí, sin los sacos de detrás.

### Carretera de fuera

- [ ] El coche de al lado de los troncos se ve quemado y sin cristales.
- [ ] Los otros coches y la cabina de camión no flotan ni salen de color liso o con damero.
- [ ] Se puede correr toda la carretera con una horda detrás sin que se atasque.
- [ ] Arden 4 bidones.

### Castillo y nacional vistos desde el circuito

- [ ] Desde la pasarela, hacia el sur, el castillo se intuye al final de la carretera.
- [ ] No parpadean las líneas de la carretera ni hay grietas en el terreno.
- [ ] Con la mira de un arma, la muralla conserva las almenas.

### Rendimiento

- [ ] FPS en la pasarela mirando al castillo, y en la carretera de fuera mirándola entera, comparados con la versión anterior.

## Qué queda por decidir

Esta versión es para probar, no la definitiva. Lo que ya hace y las preguntas abiertas (precio y descanso entre viajes, niebla, pieza para arrancarlo) están en [`AUTOBUS_CASTILLO.md`](AUTOBUS_CASTILLO.md) y se contestan en el [issue 65](https://github.com/janoantelo7/zm_montecalo/issues/65).

## Si algo falla

Apuntar el paso y copiar las últimas líneas de la consola en un comentario de GitHub. Más detalle: autobús en [`AUTOBUS_CASTILLO.md`](AUTOBUS_CASTILLO.md), castillo en [`DECORADO_CASTILLO_NACIONAL.md`](DECORADO_CASTILLO_NACIONAL.md), ventanas en [`RADIANT_CHECKLIST.md`](../RADIANT_CHECKLIST.md) §14e y estado del `.map` en [`ESTADO_MAPA_RADIANT.md`](ESTADO_MAPA_RADIANT.md).
