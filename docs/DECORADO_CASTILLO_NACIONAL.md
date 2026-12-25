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

### Más lejos, al final de la nacional

A Álvaro el castillo le pareció demasiado cerca. Mismo punto de la pasarela y misma dirección, campo de visión de 80° y 1920 px de ancho:

| Distancia a la pasarela | Escala | Metros del mapa (x, y) | Ancho aproximado del castillo |
| :--- | :--- | :--- | :--- |
| 346 m (primera propuesta) | 1,5 | -265, -203 | 238 px |
| 440 m | 1,5 | -346, -250 | 187 px |
| 490 m | 1,5 | -389, -275 | 168 px |
| 490 m | 1 (real) | -389, -275 | 112 px |

El límite no es la caja de cielo (a unos 700 m en esa dirección), sino el relieve de `gen_vista.py`, que acaba a unos 540 m. A 490 m el foso entero todavía apoya en suelo. La cota de las pruebas es aproximada: hay que ajustarla al terreno al colocarlo. Falta que Álvaro elija.

## Escalera de la muralla sureste

Pedida por Álvaro para poder subir jugando. Va en `patio_escaleras`:

- 25 alturas de 0,256 m (10 unidades; el escalón máximo del juego es 18), huella de 0,31 m y 1,5 m de ancho (59 unidades).
- Rellano de 1,8 x 1,5 m a 6,4 m, a ras del adarve, con la barandilla abierta en esos 1,8 m.
- Comprobado con rayos en Blender: suelo continuo desde el patio hasta el adarve y nada por encima a menos de 1,9 m. **Sin probar en el juego.**
- El adarve queda abierto entre la torre este y la del homenaje, pero ninguna de las dos tiene puerta a esa altura.
- Estas medidas valen a escala 1. A escala 1,5 los peldaños miden 15 unidades. Para jugarlo hará falta colisión (`clip` en rampa) y navmesh; como decorado no lleva nada de eso.

## Si se aprueba

1. Exportar con `xbin_write.py`, dar de alta en el GDT y quitar las caras que no se ven desde el circuito.
2. Añadirlo a `gen_vista.py` (capa `14_Fondo_Real`), sin colisión.
3. Compilar mapa, luz y linker, y mirarlo en partida desde la pasarela.
