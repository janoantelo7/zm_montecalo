# Castillo de Vimianzo: Pack-a-Punch y Thundergun

> **Decisión de Álvaro (25-dic-2026).** Sustituye al autobús, al portón de 1500 y a la caseta de encima del Bar. **Sin probar en partida**: qué mirar, en [`PRUEBA_25_DIC.md`](PRUEBA_25_DIC.md). La versión con autobús sigue entera en la rama `feature/castillo-completo`.

## Cómo funciona

1. **Se llega solo con el transportador**, igual que antes: con la electricidad dada, activar el pad de la carpa oeste, enlazarlo en el Bar y volver a la carpa. Mismas condiciones y mismo descanso (45 s).
2. **35 segundos en el castillo.** El reloj con la aguja roja está encima del Pack-a-Punch. Al acabar, todos vuelven al Bar. Con el panel junto al pad se puede volver antes.
3. **Se pisa el patio, la escalera y lo alto de la muralla.** La puerta de entrada está cerrada con un portón de madera y hierro. No se puede saltar fuera.
4. **No hay zombis, perros ni El Piloto.** A quien está allí no lo persigue nadie.
5. **Pack-a-Punch** contra el muro este del patio y **Thundergun** en la pared de la torre: se desbloquea solo al completar el Easter Egg (`eegg_complete`; antes solo se ve la silueta sin opción de compra). Cuesta 10.000 puntos; munición 5000, o 9000 si está mejorada. Hasta la primera compra solo se ve la silueta. No sale en ningún otro sitio.

| Situación | Qué pasa |
| :--- | :--- |
| Todos están en el castillo | La ronda espera: los zombis siguen en el circuito y no se pierden bajas |
| Unos en el circuito y otros en el castillo | Los zombis van solo a por los del circuito |
| El Piloto tiene que salir y no hay nadie en el circuito | Espera a que vuelva alguien |

## Archivos

| Archivo | Para qué |
| :--- | :--- |
| `scripts/zm/_zm_montecalo_teleporter.gsc` | Transportador, reloj y vuelta. Tiempos en los `#define` del principio |
| `scripts/zm/_zm_montecalo_castillo.gsc` | Quién está en el castillo y compra de la Thundergun |
| `scripts/zm/_zm_montecalo_cleanup.gsc` | Zombis y perros solo en el circuito |
| `tools/entorno/place_castillo.py` + `castillo_config.json` | Lo escribe todo en el `.map` (capa `16_Castillo`): colisión, zona, Pack-a-Punch, reloj, pad, panel, foco, Thundergun, sol y sondas |
| `tools/entorno/castillo_colision.py` | Calcula los suelos y muros que se pisan |
| `tools/entorno/gen_castillo.py` | El modelo, con el portón cerrado |
| `tools/teletransportador/gen_teletransportador.py` | Los dos pads del circuito (capa `12_Teletransportador`) |

Para mover algo del patio: cambiar `castillo_config.json` y ejecutar `uv run --with numpy python tools/entorno/place_castillo.py`. Se para sin escribir nada si el sitio no tiene suelo o queda pegado a un muro. Si cambia la posición del Pack-a-Punch, copiar la que imprime en `tools/fase2/fase2_config.json`. Después: copiar y compilar, iluminar y enlazar.
