# Numeración de las curvas

Referencia para hablar de cada punto de la pista por su número. Plano de Álvaro (24-dic-2026), sobre el eje del KML del circuito real, con el norte arriba. Las flechas marcan el sentido de la marcha.

![Plano con las 10 curvas numeradas](img/curvas_numeracion.png)

## Dónde cae cada curva en Radiant

El mapa está girado respecto al plano: **el norte del plano es `+X` en Radiant y el oeste es `+Y`**. Coordenadas `x, y` en unidades de Radiant.

| Curva | Entrada | Centro | Salida | Zona del mapa |
| :---: | :--- | :--- | :--- | :--- |
| **1** | 1399, -1561 | 1608, -1123 | 1288, -771 | `start_zone` (Bar) |
| **2** | -609, -305 | -1235, -357 | -1489, -677 | `recta_meta_zone` |
| **3** | -1357, -810 | -1148, -921 | -988, -1064 | `recta_meta_zone` |
| **4** | -981, -1213 | -890, -1429 | -696, -1454 | `recta_meta_zone`, hasta la puerta 5 |
| **5** | -622, -1433 | -570, -1036 | -344, -778 | `paddock_central_zone` |
| **6** | 957, -879 | 1149, -1025 | 1156, -1318 | `paddock_central_zone` |
| **7** | 815, -1405 | 526, -1332 | 237, -1349 | `paddock_central_zone` |
| **8** | -69, -1541 | -410, -1721 | -793, -1795 | `curva_sur_zone`, desde la puerta 4 |
| **9** | -1336, -1708 | -1482, -1495 | -1698, -1373 | `curva_sur_zone` |
| **10** | -1928, -1697 | -1910, -1993 | -1715, -2205 | `curva_sur_zone` |

La meta queda entre la 10 y la 1, al final de la recta larga del sur del mapa (≈ `1400, -1560`).

**Precisión:** el plano se ha ajustado sobre la pista del `.map` (el 99,5 % del eje cae en asfalto). Los límites de cada curva son aproximados, como avisa el propio plano; contar con unos 3 m (120 u.) de margen.

## Qué hay en cada una

| Sitio | Elemento |
| :--- | :--- |
| Curva 2, entrada | Copa Pistón de oro |
| Entre la 2 y la 3 | Dos islas para estrechar las vueltas con la horda: karts quemados con chatarra y montón de neumáticos (27-dic) |
| Curva 5 | Trampa eléctrica (el 24-dic se cambió por una torreta y se volvió a la trampa). En el resto de documentos y en los scripts se llama «la **chicane**» |
| Entre la 9 y la 10 | Copa Pistón de plata |
| Curva 10, entrada | Juggernog |
| Curva 10, salida | Wunderfizz, contra la valla sur (31-dic) |
| Recta de meta, a la altura de la curva 8 | Mule Kick, contra la valla sur (31-dic) |

## Ojo con los nombres

- «**Curva Sur**» (`curva_sur_zone`) es el nombre de una **zona** del juego, no de una curva: abarca la 8, la 9 y la 10.
- «**Recta de Meta**» (`recta_meta_zone`) también es una zona: es la recta del lado `+Y` y las curvas 2, 3 y 4. **No** es la recta donde está la línea de meta.
- Los nombres de zonas, `targetname` y `script_flag` no cambian: la numeración es solo para documentar y dar indicaciones.
