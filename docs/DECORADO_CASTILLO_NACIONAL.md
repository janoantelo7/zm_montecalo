# Castillo de Vimianzo y nacional AC-432

> **25-dic, después:** el castillo ya tiene colisión y se visita en autobús. Todo eso está en [`AUTOBUS_CASTILLO.md`](AUTOBUS_CASTILLO.md); este documento explica los modelos.

> **Estado (25-dic-2026): aspecto y sitio aprobados por Álvaro, y puesto en el `.map`. Los modelos no llevan colisión propia: la pone `place_autobus.py`. Compila; sin iluminar ni probar en partida.**

| Pieza | Script (se ejecuta dentro de Blender) | Tamaño |
| :--- | :--- | :--- |
| Castillo, foso, puente y patio | `tools/entorno/gen_castillo.py -- --out castillo.blend [--png vista.png --solo patio] [--simple]` | Unos 175 000 triángulos de cerca y 14 000 de lejos, sin el terreno |
| Nacional AC-432 | `tools/entorno/gen_nacional.py -- --out nacional.blend` | Unos 11 000 triángulos |

## Remodelado piedra a piedra (25-dic, rama `feature/castillo-detalle`)

> **Aún no está en el `.map`.** Falta el visto bueno de Álvaro y ejecutar los pasos de abajo. Sin probar en Radiant ni en partida.

- **Qué cambia:** cada sillar es una pieza con bisel y junta; las puertas y ventanas tienen fondo, jambas y dovelas; tejas curvas, ménsulas, losas sueltas, escudo, hierbajos y palmera nuevos.
- **Qué no cambia:** sitio, medidas y colisión. `castillo_colision.py` ya no lee el modelo, sino `castillo_colision_malla.npz` (el volumen liso aprobado): da las mismas 1461 cajas.
- **Pared de la Thundergun:** la cara de la torre del homenaje que da al patio queda enrasada (sin relieve) 1,25 m a cada lado del arma y hasta 2,5 m de alto (`K.LISO` en `gen_castillo.py`).

| Material | Dónde |
| :--- | :--- |
| `t7_rock_wall_loose` (Mod Tools) | Contramuralla, foso y puente |
| `t7_rock_cobblestone_round` (Mod Tools) | Patio y acceso |
| `t7_ceramic_roof_tiles` (Mod Tools) | Tejados |
| `t7_stone_sandstone_block_med_01_grey` (Mod Tools) | Suelo del adarve y azoteas |
| `t7_wood_planks_weathered_teak`, `t7_grass_lawn_medium_wild_green` (Mod Tools) | Pasarela y bancos; hierba |
| `mc_mat_castillo_sillar`, `_liquen`, `_negro`, `_musgo` (propios) | Sillería de granito: las Mod Tools no traen una con liquen y chorretones |
| `mc_mat_castillo_mortero`, `_hierro`, `_carpinteria`, `_tronco`, `_palma`, `_hueco` (propios) | Juntas y detalles |

Las texturas propias salen de `castillo_texturas.py` con normal y brillo, y no van a Git. Son `mc_img_castillo_*`; `build_and_deploy.ps1` las crea si faltan.

**Para meterlo en el mapa** (con Radiant cerrado y nadie más tocando el `.map`):

1. `python tools/entorno/gen_decorado.py`: modelos, texturas y GDT.
2. `uv run --offline --with numpy python tools/entorno/gen_vista.py`: coloca las 4 piezas. Hasta hacerlo, el `.map` solo pone las murallas (`mc_env_castillo`) y faltan torres, patio y foso.
3. `build_and_deploy.ps1 -UpdateGdt -CompileMap`, iluminar con `-ledSilent` y `-Link -Deploy`.

## Cómo está en el mapa

| Dato | Valor |
| :--- | :--- |
| Centro del castillo | -389,4, -275,0 m del mapa, patio a 13,5 m, a 490 m de la pasarela, escala 1 |
| Giro | 76°: el adarve de la escalera jugable (muralla sureste) mira al circuito y el puente a la carretera |
| Tramo nuevo de la nacional | 151 m, 12 m de ancho, pendiente máxima 8,2 %, radio mínimo 66 m |
| Explanada | Círculo de 14,5 m de radio con frente recto de 17 m ante la verja: un autobús de 12 m da la vuelta con radio de giro de 12,5 m |
| Parada | Acera de 4 m entre la verja y el bordillo, cajón amarillo de 13 x 3 m y poste. La puerta derecha del autobús queda frente al puente |
| Reja | Cierra la pasarela de la torre este hacia la muralla noreste, que mira al borde del mapa |
| Luces | 3 `PRIMARY_OMNI` sin sombra, `stops 9.4`, radio 1500 u., al pie de la muralla que se ve desde la pasarela |

- **Ajustes:** `tools/entorno/vista_config.json` → `castillo`. La forma la calcula `castillo_sitio.py`, compartido por la carretera y el terreno.
- **Para rehacerlo:** `gen_decorado.py` (modelos, texturas y GDT; abre Blender) y después `gen_vista.py` (terreno, árboles, entidades y luces).
- **Modelos:** `mc_env_castillo` (murallas y torre del homenaje), `mc_env_castillo_torres`, `_patio` y `_foso`, cada uno con su versión lejana `*_lod1`; `mc_env_nacional`, `mc_env_nacional_detalles` y `mc_env_vista_castillo`. Sustituyen a `mc_env_vista_road`.
- **Para hacerlo jugable (issue 65):** colisión, zona, `umbra_volume`, `volume_sun` y autobús ya están (`place_autobus.py`). Falta navmesh, porque aún no hay zombis allí.

## Qué es real y qué es supuesto

- **Medido en el LiDAR PNOA 2024 (hoja 497-4774):** planta, alturas de torres y murallas, patio, foso, trazado del puente y terreno (`tools/entorno/lidar/castillo_relieve_2m.csv`). El `.LAZ` no va a Git.
- **Sacado de fotos:** ventanas, puertas, almenas, escaleras, barandillas, portada con escudo y pila del patio. Las fotos son solo referencia; las texturas son de las Mod Tools o las genera el script.
- **Supuesto:** el arco de debajo del puente, y el texto y sitio de las señales de la nacional.
- **La nacional** usa el mismo eje y cotas que `mc_env_vista_road`. La mediana cebreada y la flecha salen de la ortofoto. **Sustituye** a ese modelo.

## Sitios que se probaron antes de elegir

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

El límite no es la caja de cielo (a unos 700 m en esa dirección), sino el relieve de `gen_vista.py`, que acaba a unos 540 m. A 490 m el foso entero todavía apoya en suelo. **Álvaro eligió la última fila**, 490 m a escala real.

## Escalera de la muralla sureste

Pedida por Álvaro para poder subir jugando. Va en `patio_escaleras`:

- 25 alturas de 0,256 m (10 unidades; el escalón máximo del juego es 18), huella de 0,31 m y 1,5 m de ancho (59 unidades).
- Rellano de 1,8 x 1,5 m a 6,4 m, a ras del adarve, con la barandilla abierta en esos 1,8 m.
- Comprobado con rayos en Blender: suelo continuo desde el patio hasta el adarve y nada por encima a menos de 1,9 m. **Sin probar en el juego.**
- El adarve queda abierto entre la torre este y la del homenaje, pero ninguna de las dos tiene puerta a esa altura.
- Estas medidas valen a escala 1. A escala 1,5 los peldaños miden 15 unidades. La colisión la pone `place_autobus.py` peldaño a peldaño.
