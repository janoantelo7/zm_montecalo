# Prueba del 25-dic: todo lo nuevo, de una sola vez

Guía para Álvaro y Jano. Se prueba desde **`main`**, que lleva **todo lo del 25-dic** (PR #66, ya fusionado): Pack-a-Punch en el castillo, muros de neumáticos, 11 ventanas de zombis y carretera decorada. También lleva lo del PR #69 (27-dic): islas entre los kerbs 2, 3 y 5, neumáticos de BO3 y textura de los montes, y lo del 28-dic: bosque corregido y armas de pared. **Lo del 27 y 28 está sin compilar.** No hace falta probar aparte ninguna otra rama. La versión con autobús se conserva en `feature/castillo-completo`.

**Estado:** compilado, iluminado, enlazado e instalado en el PC de Jano (25-dic, 17:41). Lo instalado allí no incluye lo del 27 y 28-dic: para verlo hay que hacer los cuatro pasos. Para mirar solo lo del 25-dic se puede ir directo a «Qué mirar en partida».

## Antes de empezar

- [ ] **Radiant cerrado.**
- [ ] **Blender instalado** (Steam o Archivos de programa). Si está en otra carpeta, poner su ruta en la variable `BLENDER_EXE`.
- [ ] **El juego y las Mod Tools instalados.** `ffmpeg` hace falta solo si aún no están extraídas las voces (`RADIANT_CHECKLIST.md` §14d).
- [ ] **Sin cambios a medias.** El paso 2 sustituye el `.map` de la carpeta de BO3 por el del repo. Si has tocado algo en Radiant y no está en Git, guarda antes una copia de `<BO3>\map_source\zm\zm_montecalo.map`.

No hay que colocar nada en Radiant.

## Los cuatro pasos

Los pasos 1, 2 y 4 se lanzan desde la carpeta del repo (`usermaps\zm_montecalo`).

**1. Bajar `main`**

```powershell
git fetch; git switch main; git pull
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

Una es el **foco de pared sobre el Pack-a-Punch**, en el patio del castillo. No se ve desde el circuito.

Las otras son 3 luces cálidas suaves, sin sombra, al pie del castillo (a unos 490 m de la pasarela) para que se intuya de noche. No iluminan el circuito. Si no las quieres:

1. En `tools/entorno/vista_config.json`, dejar `castillo` → `luz` → `puntos_locales_m` como `[]`.
2. Ejecutar `uv run --offline --with numpy python tools/entorno/gen_vista.py --no-bo3`.
3. Repetir los pasos 2, 3 y 4.

## Qué mirar en partida

### Pack-a-Punch en el castillo

- [ ] El transportador funciona como siempre y deja al grupo en el patio, mirando al Pack-a-Punch. Nadie aparece dentro de un muro.
- [ ] El Pack-a-Punch se puede usar y mejora el arma. El reloj está encima y la aguja da la vuelta en 35 s.
- [ ] A los 35 s vuelven todos al Bar, también quien esté en la muralla o abatido. El panel del patio sirve para volver antes.
- [ ] Se sube por la escalera a la muralla y no hay ningún sitio por donde caerse o saltar fuera.
- [ ] El portón de la entrada se ve cerrado y no se puede cruzar.
- [ ] No salen zombis, perros ni El Piloto en el castillo.
- [ ] En solitario, la ronda sigue al volver al circuito y se puede terminar.
- [ ] Con dos jugadores, si uno se queda en el circuito, los zombis van solo a por él.
- [ ] El patio no se ve negro ni quemado.
- [ ] En la pared de la torre se ve solo la silueta de la Thundergun; al comprarla aparece el arma, recta. Cobra 10.000, y 5000 o 9000 por la munición. Con la munición llena no cobra.

### Lo que se ha quitado

- [ ] No queda nada encima del Bar ni en la valla sur (portón, camino o parada), y la valla está entera.
- [ ] El helicóptero estrellado sigue ardiendo, sin aviso para comprar nada y sin helicóptero en el cielo.
- [ ] Ya no está el árbol pequeño de la curva 1.

### Armas de pared

- [ ] **La ICR-1 se puede comprar.** Sigue en la carpa este de Boxes, pero ahora en la pared de enfrente del interruptor de la luz, y con una compra propia (1500; munición 750; mejorada 4500). No se sabe por qué fallaba la anterior. Si tampoco sale el aviso, apuntarlo.
- [ ] MP40 en la Curva Sur (1300; munición 650) y RK5 en el Bar: se ve la tiza y se pueden comprar. Siguen con el sistema de fábrica: si alguna falla, decirlo.

- [ ] **Todas (28-dic):** antes de comprar solo se ve la silueta y el aviso da solo el precio del arma. Al comprarla, el arma sale de la pared y se queda. A quien la lleva le sale solo el precio de la munición, y con Pack-a-Punch el de la mejorada. Con dos jugadores, el que no la tiene sigue viendo el precio del arma. Si en alguna no es así, apuntar cuál.

### Ventanas de zombis (lo más importante)

- [ ] **Al reparar tablones la cámara no se mueve.** También es un arreglo deducido: si sigue girando, apuntar en qué ventana.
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

El mapa se ha quedado sin final: la partida solo termina al morir.

## Si algo falla

Apuntar el paso y copiar las últimas líneas de la consola en un comentario de GitHub. Más detalle: Pack-a-Punch y castillo en [`CASTILLO_PAP.md`](CASTILLO_PAP.md), modelos del castillo en [`DECORADO_CASTILLO_NACIONAL.md`](DECORADO_CASTILLO_NACIONAL.md), ventanas en [`RADIANT_CHECKLIST.md`](../RADIANT_CHECKLIST.md) §14e y estado del `.map` en [`ESTADO_MAPA_RADIANT.md`](ESTADO_MAPA_RADIANT.md).
