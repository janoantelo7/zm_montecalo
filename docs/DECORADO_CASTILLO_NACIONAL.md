# Castillo de Vimianzo y nacional AC-432 como decorado

> **Estado: experimento en bruto (25-dic-2026).** Nada de esto está en el `.map`, en el GDT ni exportado a BO3. Falta que Álvaro elija dónde va el castillo.

| Pieza | Script (se ejecuta dentro de Blender) | Tamaño |
| :--- | :--- | :--- |
| Castillo, foso, puente y patio | `tools/entorno/gen_castillo.py -- --out castillo.blend [--png vista.png --solo patio]` | Unos 14 000 triángulos sin el terreno |
| Nacional AC-432 | `tools/entorno/gen_nacional.py -- --out nacional.blend` | Unos 11 000 triángulos |

## Qué es real y qué es supuesto

- **Medido en el LiDAR PNOA 2024 (hoja 497-4774):** planta, alturas de torres y murallas, patio, foso, trazado del puente y terreno (`tools/entorno/lidar/castillo_relieve_2m.csv`). El `.LAZ` no va a Git.
- **Sacado de fotos:** ventanas, puertas, almenas, escaleras, barandillas, portada con escudo y pila del patio. Las fotos son solo referencia; las texturas las genera el script.
- **Supuesto:** el arco de debajo del puente, y el texto y sitio de las señales de la nacional.
- **La nacional** usa el mismo eje y cotas que `mc_env_vista_road`. La mediana cebreada y la flecha salen de la ortofoto. Si se aprueba, **sustituye** a ese modelo, no se suma.

## Dónde poner el castillo

Desde la pista no se ve en ningún sitio probado: lo tapan las vallas altas. Se ve desde la pasarela.

| Sitio | Metros del mapa (x, y) | Resultado |
| :--- | :--- | :--- |
| Posición real, a escala del horizonte | -350, -259 | No se ve: lo tapan los árboles |
| Al final de la nacional, 1,5 veces su tamaño | -265, -203 | Se ve con la carretera yendo hacia él |
| En el monte de enfrente, 1,5 veces su tamaño | -54, -355 | Se ve en alto, medio tapado por la pasarela y el cartel |

En los dos últimos hay que quitar los árboles que quedan delante y girar el castillo para que enseñe su lado reconocible. De noche necesitará luz propia.

## Si se aprueba

1. Exportar con `xbin_write.py`, dar de alta en el GDT y quitar las caras que no se ven desde el circuito.
2. Añadirlo a `gen_vista.py` (capa `14_Fondo_Real`), sin colisión.
3. Compilar mapa, luz y linker, y mirarlo en partida desde la pasarela.
