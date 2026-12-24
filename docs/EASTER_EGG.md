# Easter Egg: "El Gran Premio de Montecalo" (issue #39)

Propuesta de Jano del 22-dic, aprobada por Álvaro el 24-dic. Estilo *Kino der Toten*: sin cronómetros ni mantener pulsado, todo se hace jugando. La partida **no** acaba al completarlo y la extracción en helicóptero (25 000) sigue aparte.

## Pasos

| Paso | Qué hay que hacer | Qué se ve y se oye |
| :--- | :--- | :--- |
| 0 | Encender la electricidad. Antes, los semáforos no responden. | Nada (a propósito). |
| 1 | Disparar a los 3 semáforos ocultos con cualquier arma y en cualquier orden. | Se encienden en rojo, pitido y chispas. |
| 2 | Completar 3 Desafíos **distintos** en el terminal de la Recta. El terminal deja de repetir los ya hechos. | El HUD normal de los Desafíos. |
| 3 | Eliminar 15 zombis con la torreta de la chicane (la de Boxes no cuenta). Las bajas se suman entre activaciones. | Aviso a las 5 y a las 10. |
| 4 | Disparar a los mismos 3 semáforos con un arma del **Pack-a-Punch**, en cualquier orden. | Se ponen en verde. Con un arma normal suena "denegado". |
| 5 | Cae la Luna de Sangre y sale **El Piloto reforzado**. Hay que eliminarlo, sin límite de tiempo. | Kart un 15 % más grande y con el doble de vida que el normal de esa ronda. |

## Recompensa

- Todas las perks gratis a cada jugador vivo y munición al máximo. Ya no da +5000 puntos.
- El fluorescente de los aseos del Bar chispea y la **Thundergun** queda a la venta en la pared: **5000** puntos (munición 2500, mejorada 4500). La silueta de tiza se ve desde la ronda 1.

## Dónde está cada cosa

| Elemento | Sitio |
| :--- | :--- |
| Semáforo 1 | Recta, en el mástil de una farola apagada (-960, -165) |
| Semáforo 2 | Puente oxidado, colgado bajo el tablero (1495, -1171) |
| Semáforo 3 | Curva Sur, en el mástil de una farola apagada (-2020, -2120) |
| Silueta y Thundergun | Aseos del Bar, pared este (≈ 2396, -1009) |

Todo sale de `tools/fase3/eegg_gran_premio_config.json`. Para mover algo, cambia ahí el valor y ejecuta `tools/fase3/gen_eegg_gran_premio.py` (con el `.map` cerrado en Radiant).

## Decisiones tomadas al programarlo (se pueden cambiar)

- **La Thundergun sale de la caja misteriosa**, para que solo se consiga con el Easter Egg. Venía en la tabla de armas de zombis. Para devolverla a la caja, quita la llamada a `remove_gun_from_box()` en `zm_montecalo.gsc`.
- La Luna de Sangre del paso 5 es solo ambientación: no fuerza una ronda de perros, porque eso rompería el orden de las rondas.
- El Piloto reforzado solo recibe daño de los jugadores. La Thundergun le quita un 25 % de la vida de cerca y un 5 % de lejos (también a los Pilotos normales, que si no morirían de un disparo).
- Los números (3 Desafíos, 15 bajas, vida, tamaño y precios) son `#define` al principio de `_zm_montecalo_eegg.gsc`, `_zm_montecalo_eegg_reward.gsc` y `_zm_montecalo_kart_boss.gsc`.

## Cómo compilarlo

No hay que colocar nada a mano en Radiant. Con Radiant cerrado y la rama descargada:

1. Copia `map_source\zm\zm_montecalo.map` y los 4 modelos nuevos de `model_export\zm_montecalo\05_entorno\` del repo a la raíz de BO3 (como tras cualquier `git pull`). Haz antes una copia de seguridad del `.map`.
2. `.\tools\build_and_deploy.ps1 -UpdateGdt -CompileMap`
3. `.\tools\build_and_deploy.ps1 -Link -Deploy`. Genera solo las texturas y los sonidos nuevos.

No se han añadido luces, así que no hace falta `-ledSilent` por este cambio. Si el mapa compilado pierde la luz, repite el paso de iluminación de `AGENTS.md`.

## Qué probar en partida

- [ ] Sin electricidad, disparar a un semáforo no hace nada.
- [ ] Con electricidad, los 3 se ponen en rojo y suena el pitido.
- [ ] Los 3 Desafíos salen distintos y el tercero da paso a la chicane.
- [ ] La torreta de la chicane cuenta las bajas (avisos 5/15 y 10/15).
- [ ] Un arma normal no cambia los semáforos; una mejorada sí. **Es lo más importante de probar**: Treyarch no tiene ningún ejemplo igual.
- [ ] Sale El Piloto grande con la Luna de Sangre, y al morir se apaga la Luna y siguen las rondas.
- [ ] Llegan las perks, y en los aseos aparece el arma derecha, pegada a la pared y encima de la silueta. Si queda girada o descentrada, ajusta `gun` en el config.
- [ ] La compra cobra 5000, la recarga cobra 2500 / 4500 y no cobra si la munición está llena.
- [ ] La Thundergun no sale en la caja.

Para probar rápido, baja un momento `EEGG_TRIALS_NEEDED` y `EEGG_TRAP_KILLS` a 1 y vuelve a enlazar (no lo subas así).

## Si choca con otra rama en el `.map`

No resuelvas el `.map` a mano: quédate con el de la otra rama y vuelve a ejecutar `gen_eegg_gran_premio.py`. Solo reescribe su propio bloque y su capa.
