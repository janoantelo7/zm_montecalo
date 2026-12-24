# Relieve y árboles reales de Montecalo (versión ligera del LiDAR)

Fuente: PNOA-LiDAR 2024 y MDT05, © Instituto Geográfico Nacional (CC BY 4.0, scne.es).
Coordenadas reales en ETRS89 / UTM 29N (EPSG:25829).

| Archivo | Qué es |
| :--- | :--- |
| `relieve_496-4775_1m.png` | Suelo a 1 m de la hoja del kartódromo (E 496000-497000, N 4774000-4775000) |
| `relieve_495-4776_1m.png` | Suelo a 1 m de la hoja del monte al noroeste (E 495000-496000, N 4775000-4776000) |
| `relieve_entorno_5m.png` | Suelo a 5 m de todo el horizonte (esquina SO E 493500, N 4771800) |
| `bosque_5m.png` | Dónde hay bosque (blanco), deducido de la ortofoto PNOA, misma malla que `relieve_entorno_5m.png` |
| `rgb_496-4775_1m.png` | Color RGB real a 1 m de la hoja del kartódromo (sin edificios ni ruido, 8 bits RGB, norte arriba) |
| `arboles.csv` | 22272 árboles: posición real, altura y posición en unidades de Radiant (`mapa_x`, `mapa_y`) |
| `matorral.csv` | Grupos reales de vegetación baja/media (clases 3 y 4) alrededor del perímetro (`tools/entorno/extract_lidar_extras.py`) |

Los PNG de relieve son de 16 bits: valor / 100 = cota en metros. Norte arriba. **No reguardarlos** con otro programa: `gen_vista.py` los lee con un lector propio.

Los `.LAZ` originales (`PNOA_2024_GAL_496-4775_H29_NPC01.LAZ` y `PNOA_2024_GAL_495-4776_H29_NPC01.LAZ`) no se suben a Git por su peso; los tienen Álvaro y Jano.

Los usa `tools/entorno/gen_vista.py` para generar el fondo del mapa.

## Paso de coordenadas reales a Radiant

- Escala del mapa: 1:1 (39,37 u. por metro; ajuste medido 1.014).
- El mapa está girado 90.2°: su +X es el norte real y su +Y es el oeste real.
- E = 496386.02 + 0.9859 * (cos*x - sin*y), N = 4774724.01 + 0.9859 * (sin*x + cos*y), con x, y en metros del mapa y ángulo 90.195°.
- Cota del mapa (m) = cota real - 128,1.
