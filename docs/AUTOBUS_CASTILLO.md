# Autobús al Castillo de Vimianzo

> **Estado (25-dic-2026): primera versión, sin probar en partida.** El modelo del autobús y el sonido son provisionales. Cómo probarlo: [`PRUEBA_25_DIC.md`](PRUEBA_25_DIC.md).

## Cómo funciona

1. **Portón** en la valla sur, entre dos ventanas de zombis que siguen en su sitio. 1500 puntos, un pago para todos.
2. **Parada** al otro lado: caminito, poste, farola vieja y zona vallada. Los zombis pueden seguir por el portón.
3. **Subir:** usar junto a la puerta. El autobús sale 15 s después del primero, o a los 3 s si están todos. Hasta que sale, mantener usar medio segundo sirve para bajar.
4. **Viaje:** 49 s de ida y 77 s de vuelta, a 14 m/s como máximo, siempre por la nacional. Se puede mirar alrededor y disparar.
5. **Castillo:** para a la entrada del puente y todos bajan. Hay 2 minutos, con avisos a los 60, 30 y 10 s. Si todos vuelven a subir, sale antes.
6. **Vuelta:** quien no haya subido vuelve también, esté donde esté y aunque esté abatido.

| Situación | Qué pasa |
| :--- | :--- |
| Alguien se queda en el circuito | Los zombis van a por él. No atacan ni siguen a los que viajan |
| Todos los vivos están fuera | No salen zombis nuevos hasta que vuelva alguno |
| Un viajero muere o se desconecta | Se libera su sitio y el autobús sigue. Reaparece en el circuito |
| Nadie queda en el castillo | El autobús vuelve vacío y queda listo |

## Archivos

| Archivo | Para qué |
| :--- | :--- |
| `scripts/zm/_zm_montecalo_bus.gsc` | Reglas del viaje. Tiempos en los `#define` del principio |
| `scripts/zm/_zm_montecalo_bus_path.gsc` | Recorrido. **Generado, no se edita** |
| `tools/entorno/autobus_config.json` | Portón, camino, parada, farola y velocidades |
| `tools/entorno/ruta_autobus.py` | Calcula el recorrido |
| `tools/entorno/castillo_colision.py` | Saca suelos y muros del modelo del castillo |
| `tools/entorno/place_autobus.py` | Lo escribe todo en el `.map` (capa `16_Autobus`) y genera el recorrido |
| `tools/entorno/gen_bus.py` | Modelos `mc_env_autobus`, `mc_env_parada_bus` y `mc_env_porton_hoja` (dentro de Blender) |

Para rehacerlo tras cambiar la configuración: `gen_decorado.py`, `gen_vista.py` y `place_autobus.py`, en ese orden y con `--no-bo3`. Después, compilar, iluminar y enlazar.

**Para probar más deprisa** sin esperar los 2 minutos: bajar `BUS_CASTLE_TIME` a 20 en `_zm_montecalo_bus.gsc` y volver a enlazar. No subir ese cambio.

**Para quitarlo del juego** sin tocar el mapa: comentar `zm_montecalo_bus::init();` en `scripts/zm/zm_montecalo.gsc`. El portón seguiría abriéndose.

## Comprobado sin el juego

- Recorrido: las ruedas no se salen del asfalto en el circuito y pisan como mucho 0,8 m de arcén en el castillo. Giro máximo de 28 grados por segundo.
- Castillo: desde el puente se llega al patio, la escalera y el adarve, y no hay ningún punto por el que caer fuera de la colisión.
- El `.map` compila (BSP y NavMesh) en una copia sin los modelos nativos que faltan en el PC de Álvaro.

## Dudas que solo resuelve la partida

- **Suavidad:** el autobús se mueve a tramos de 0,25 s. Si da tirones, lo siguiente es probar tramos más largos o un vehículo con spline.
- **Visibilidad:** `umbra_volume` ahora llega hasta el castillo. Si la compilación tarda demasiado o bajan los FPS, `place_autobus.py --sin-umbra` lo deja como estaba.
- **Luz:** el castillo tiene `volume_sun` y `reflection_probe` propios, sin ver todavía.

## En qué se diferencia de la propuesta del issue 65

| Propuesta | Esta versión |
| :--- | :--- |
| Construir una pieza para arrancar el autobús | Se paga el portón (1500) una vez y los viajes son gratis, sin límite ni descanso entre ellos |
| Carretera en anillo alrededor del mapa | Va y vuelve por la nacional (decisión de Álvaro) |
| Niebla y bosque tenebroso al salir del circuito | Sin niebla |
| Thundergun en el castillo por 5000 | Sin nada que comprar. La Thundergun sigue siendo el premio del Easter Egg, en los aseos del Bar |
| Defender el castillo (sugerencia) | Sin zombis: con todos fuera, la visita es un descanso gratis |

## Pendiente de decidir (issue 65)

- **Jano y Álvaro:** zombis en el castillo, dónde va la Thundergun u otro premio, si cada viaje cuesta o tiene descanso, y si se añaden la pieza y la niebla.
- **Después de probarlo:** modelo definitivo del autobús, sonido propio y ruedas que giren.
