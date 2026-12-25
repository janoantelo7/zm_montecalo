# Autobús al Castillo de Vimianzo

> **Estado (25-dic-2026): primera versión, sin probar en partida.** El modelo del autobús y el sonido son provisionales. Cómo probarlo: [`PRUEBA_25_DIC.md`](PRUEBA_25_DIC.md).

## Cómo funciona

1. **Portón** en la valla sur, entre dos ventanas de zombis que siguen en su sitio. 1500 puntos, un pago para todos.
2. **Parada** al otro lado: caminito, poste, farola vieja y zona vallada. Los zombis pueden seguir por el portón.
3. **Subir:** usar junto a la puerta. El autobús sale 15 s después del primero, o a los 3 s si están todos. Hasta que sale, mantener usar medio segundo sirve para bajar.
4. **Viaje:** 49 s de ida y 77 s de vuelta, a 14 m/s como máximo, siempre por la nacional. Se puede mirar alrededor y disparar.
5. **Castillo:** para a la entrada del puente y todos bajan. Hay 2 minutos, con avisos a los 60, 30 y 10 s. Si todos vuelven a subir, sale antes.
6. **Zombis:** la ronda sigue en el castillo. Salen del suelo en 12 puntos (patio, adarve, entrada, paso bajo la torre y explanada) y los perros en 8.
7. **Thundergun:** en el patio, colgada en la pared de la torre. 5000 puntos; munición 2500, o 4500 si está mejorada. No sale en ningún otro sitio.
8. **Vuelta:** quien no haya subido vuelve también, esté donde esté y aunque esté abatido.

| Situación | Qué pasa |
| :--- | :--- |
| Unos en el circuito y otros en el castillo | Los zombis de la ronda se reparten según cuántos jugadores haya en cada sitio |
| Todos se van al castillo | Los zombis que quedaban en el circuito vuelven a la cola y salen en el castillo. Al volver, al revés. No se pierden bajas |
| Todos los vivos van en el autobús | No salen zombis nuevos hasta que baje alguno. A los sentados no los atacan |
| Ronda de perros | Salen donde esté su objetivo. Si se quedan solos en un sitio, pasan al otro |
| Un viajero muere o se desconecta | Se libera su sitio y el autobús sigue. Reaparece en el circuito |
| Nadie queda en el castillo | El autobús vuelve vacío y queda listo |

**Regla de los zombis (Álvaro, 25-dic):** en el castillo solo salen zombis y perros si hay alguien allí. Quien va en el autobús no cuenta en ningún sitio hasta que baja. Si un sitio se queda sin jugadores, sus zombis vuelven a la cola y salen cerca de donde haya alguien, en los dos sentidos y sin perder bajas; los perros se trasladan. En el circuito siguen entrando por las ventanas. **El Piloto sigue la misma regla:** sale en el circuito o en el castillo, donde haya jugadores, y si su lado se vacía pasa al otro con la vida que le quede. En el castillo sale solo donde hay sitio para el kart (patio y zonas abiertas); en el paso más estrecho entre la entrada y el patio, de unos 40 u, el kart no se atasca pero puede rozar los muros.

## Archivos

| Archivo | Para qué |
| :--- | :--- |
| `scripts/zm/_zm_montecalo_bus.gsc` | Reglas del viaje. Tiempos en los `#define` del principio |
| `scripts/zm/_zm_montecalo_cleanup.gsc` | Reparto de zombis y perros entre circuito y castillo |
| `scripts/zm/_zm_montecalo_castillo.gsc` | Compra de la Thundergun. Precios en los `#define` del principio |
| `scripts/zm/_zm_montecalo_bus_path.gsc` | Recorrido. **Generado, no se edita** |
| `tools/entorno/autobus_config.json` | Portón, camino, parada, farola y velocidades |
| `tools/entorno/ruta_autobus.py` | Calcula el recorrido |
| `tools/entorno/castillo_colision.py` | Saca suelos y muros del modelo del castillo |
| `tools/entorno/place_autobus.py` | Lo escribe todo en el `.map` (capa `16_Autobus`) y genera el recorrido |
| `tools/entorno/place_castillo_zombis.py` | Zombis, perros y Thundergun del castillo en el `.map`, y quita la del Bar. Posiciones en `castillo_zombis_config.json` |
| `tools/entorno/check_navmesh.py` | Dice si el NavMesh compilado llega al castillo |
| `tools/entorno/gen_bus.py` | Modelos `mc_env_autobus`, `mc_env_parada_bus` y `mc_env_porton_hoja` (dentro de Blender) |

Para rehacerlo tras cambiar la configuración: `gen_decorado.py`, `gen_vista.py` y `place_autobus.py`, en ese orden y con `--no-bo3`, y al final `place_castillo_zombis.py`. Después, compilar, iluminar y enlazar.

**Para probar más deprisa** sin esperar los 2 minutos: bajar `BUS_CASTLE_TIME` a 20 en `_zm_montecalo_bus.gsc` y volver a enlazar. No subir ese cambio.

**Para quitarlo del juego** sin tocar el mapa: comentar `zm_montecalo_bus::init();` en `scripts/zm/zm_montecalo.gsc`. El portón seguiría abriéndose.

## Juntar los zombis con otra versión del `.map`

**Ya está todo junto en `feature/castillo-completo`** (base: el `.map` de Antigravity). Si el `.map` ha cambiado en otra parte (por ejemplo, las luces del autobús), **no se fusiona a mano**: quedarse con el otro y relanzar el script, que solo toca lo suyo.

```powershell
git merge feature/zombis-castillo          # si el .map choca:
git checkout --ours map_source/zm/zm_montecalo.map
uv run --offline --with numpy python tools/entorno/place_castillo_zombis.py
git add map_source/zm/zm_montecalo.map; git commit
```

Después hay que copiar el `.map` a BO3, **compilar con NavMesh** y enlazar. Este cambio no añade luces.

## NavMesh del castillo

**Mirarlo siempre después de compilar.** El `.map` compilado el 25-dic a las 13:24 no tenía NavMesh en el castillo: `cod2map64` borra el de las zonas aisladas que no contienen ninguna «semilla». `place_castillo_zombis.py` pone tres parejas de semillas (un spawner que no se usa y un nodo), y **funcionan**: compilado el 25-dic a las 16:25, el patio, la entrada y el adarve tienen NavMesh. Desde la carpeta del repo:

```powershell
uv run --offline --with numpy python tools/entorno/check_navmesh.py ..\..\share\raw\maps\zm\zm_montecalo_navmesh.hkt
```

- **«bien» en las tres partes:** listo.
- **«FALTA»:** abrir `<BO3>\radiant\configs\navmesh.json`, mirar qué clases de entidad aparecen en `seeds` y poner una de esas en `entities()` de `place_castillo_zombis.py`. Mientras tanto el juego no se rompe: las salidas sin NavMesh se apagan solas y, si no queda ninguna, el castillo vuelve a ser un descanso sin zombis.

## Comprobado sin el juego

- Recorrido: las ruedas no se salen del asfalto en el circuito y pisan como mucho 0,8 m de arcén en el castillo. Giro máximo de 28 grados por segundo.
- Castillo: desde el puente se llega al patio, la escalera y el adarve, y no hay ningún punto por el que caer fuera de la colisión.
- El `.map` completo compila y enlaza en el PC de Jano (25-dic). Antes compiló en una copia sin los modelos nativos que faltan en el PC de Álvaro.

## Dudas que solo resuelve la partida

- **Suavidad:** el autobús se mueve a tramos de 0,25 s. Si da tirones, lo siguiente es probar tramos más largos o un vehículo con spline.
- **Visibilidad:** `umbra_volume` ahora llega hasta el castillo. Si la compilación tarda demasiado o bajan los FPS, `place_autobus.py --sin-umbra` lo deja como estaba.
- **Zombis:** si suben por la escalera al adarve y si 12 salidas son demasiadas o pocas para 2 minutos.
- **Thundergun:** si se ve de noche en la pared y queda recta sobre la silueta. No se ha puesto ninguna luz.
- **Niebla de la nacional:** `place_autobus.py` pone 2 `volume_worldfog` en la carretera (`mc_fog_nacional`) y uno base (`fsi` `default`) para que no haya en el circuito. El Linker avisa de que no encuentra el `fsi` `default`. Si la pista se ve gris, es esto: quitar los 3 volúmenes y repetir la luz.
- **Luz:** la nacional lleva 3 `volume_sun` y 5 `reflection_probe` propios; el castillo tiene `volume_sun` y `reflection_probe` propios, sin ver todavía.

## En qué se diferencia de la propuesta del issue 65

| Propuesta | Esta versión |
| :--- | :--- |
| Construir una pieza para arrancar el autobús | Se paga el portón (1500) una vez y los viajes son gratis, sin límite ni descanso entre ellos |
| Carretera en anillo alrededor del mapa | Va y vuelve por la nacional (decisión de Álvaro) |
| Niebla y bosque tenebroso al salir del circuito | Sin niebla |
| Thundergun en el castillo por 5000 | Hecho (decisión de Álvaro, 25-dic): solo en el castillo. Se quita de los aseos del Bar y deja de ser premio del Easter Egg |
| Defender el castillo (sugerencia) | La ronda normal sigue allí. No hay ningún reto aparte |

## Pendiente de decidir (issue 65)

- **Jano y Álvaro:** si cada viaje cuesta o tiene descanso, y si se añaden la pieza y la niebla.
- **Después de probarlo:** modelo definitivo del autobús, sonido propio y ruedas que giren.
