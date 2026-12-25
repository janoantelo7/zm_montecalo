# Prueba del 25-dic: todo lo nuevo, de una sola vez

Guía para Jano. La rama `feature/decorado-castillo-nacional` lleva **todo lo de hoy**: muros de neumáticos, 11 ventanas de zombis, carretera decorada, castillo y nacional. **No hace falta probar aparte la del PR 64**, ya va dentro.

**Estado:** el mapa compila (BSP y NavMesh) en el PC de Álvaro, quitando en una copia los modelos nativos que allí faltan. Falta iluminarlo, enlazar el mapa entero y probarlo en partida.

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
git fetch; git switch feature/decorado-castillo-nacional; git pull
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

## Aviso: hay 3 luces nuevas

Pediste no añadir más focos. Estas son 3 luces cálidas suaves, sin sombra, al pie del castillo (a unos 490 m de la pasarela) para que se intuya de noche. No iluminan el circuito. Si no las quieres:

1. En `tools/entorno/vista_config.json`, dejar `castillo` → `luz` → `puntos_locales_m` como `[]`.
2. Ejecutar `uv run --offline --with numpy python tools/entorno/gen_vista.py --no-bo3`.
3. Repetir los pasos 2, 3 y 4.

## Qué mirar en partida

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

### Castillo y nacional (solo decorado, no se llega a pie)

- [ ] Desde la pasarela, hacia el sur, el castillo se intuye al final de la carretera.
- [ ] No parpadean las líneas de la carretera ni hay grietas en el terreno.
- [ ] Con la mira de un arma, la muralla conserva las almenas.

### Rendimiento

- [ ] FPS en la pasarela mirando al castillo, y en la carretera de fuera mirándola entera, comparados con la versión anterior.

## Si algo falla

Apuntar el paso y copiar las últimas líneas de la consola en un comentario de GitHub. Más detalle: castillo en [`DECORADO_CASTILLO_NACIONAL.md`](DECORADO_CASTILLO_NACIONAL.md), ventanas en [`RADIANT_CHECKLIST.md`](../RADIANT_CHECKLIST.md) §14e y estado del `.map` en [`ESTADO_MAPA_RADIANT.md`](ESTADO_MAPA_RADIANT.md).
