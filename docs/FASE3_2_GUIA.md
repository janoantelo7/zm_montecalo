# Fase 3.2 (Issue #16): trampa eléctrica de la chicane y terminal de Desafíos

Guía paso a paso para Álvaro (aplicar en Radiant y compilar) y Jano (probar en partida). Los scripts (`_zm_montecalo_traps.gsc` y `_zm_montecalo_trials.gsc`) ya estaban en `main`. En esta fase se han retocado (ver más abajo) y se ha añadido el generador `tools/fase3/gen_fase3_2.py`, que coloca las entidades en el `.map`.

![Vista previa](../tools/fase3/fase3_2_preview.png)

En el dibujo: amarillo = volumen de la trampa, naranja = barrera de plástico de la chicane, rojo = paneles de compra, azul claro = arcos eléctricos, blanco = terminal de Desafíos y verde claro = zona del reto "Control de curva".

## Qué coloca el generador

Todo va en la capa nueva `000_Global/10_Fase3_Trampa_Trials`, así se puede ocultar o borrar de una vez.

### Trampa eléctrica de la chicane

La chicane es el pasillo en S del Paddock que va pegado a la barrera de plástico curva (`mc_barr_plastic_chicane`), nada más cruzar la **puerta 5** desde la Recta. Es estrecho y los zombis que vienen de la Recta hacia el Paddock pasan por ahí: es el sitio ideal para una trampa.

| Qué | Dónde | Entidad |
| :--- | :--- | :--- |
| Volumen de daño | Pasillo de la chicane, desde la puerta 5 (≈ `x -676..-60`, `y -1556..-772`, unos 130 m²) | `trigger_multiple` `chicane_trap_damage`, 32 cajas de 32 u. que siguen el pasillo, de suelo−16 a suelo+128 |
| Panel A | Recta, junto a la puerta 5 (≈ `-764, -1276`) | caja eléctrica roja `p7_electrical_box_tall_red` (`misc_model`) + `trigger_use` `chicane_trap_trigger` |
| Panel B | Salida norte de la chicane, en la horquilla del Paddock (≈ `-460, -668`) | ídem |
| 6 arcos eléctricos | Repartidos por el pasillo, a 40 u. del suelo | `script_model` `chicane_trap_arc` (`p7_fxp_electric_arc_03` / `_04`, sin colisión) |

Cómo funciona en partida:
1. Sin electricidad, los paneles dicen que falta la corriente.
2. Con `power_on`, cualquier jugador con 1000 puntos la activa desde cualquiera de los dos paneles.
3. Durante 25 s los arcos parpadean, tiembla un poco la pantalla, salen chispas (si está el exploder opcional) y **muere todo zombi o perro que pise el pasillo**.
4. Las bajas de la trampa **no dan puntos** ni cuentan para los Desafíos, igual que las trampas de Treyarch. Así no se puede usar para farmear puntos.
5. Los jugadores que crucen reciben un calambrazo de 15 de vida por segundo, pero **nunca los tumba**: es un aviso, no un castigo.
6. Después hay 45 s de enfriamiento y vuelve a estar disponible.

### Desafíos del Circuito (Trials)

| Qué | Dónde | Entidad |
| :--- | :--- | :--- |
| Terminal de cronometraje | Recta Principal, pegado a la barrera central (≈ `-412, -476`) | kiosco `p7_cai_sign_inteactive_kiosk` (`misc_model`) + `trigger_use` `montecalo_trial_terminal` |
| Zona del reto "Control de curva" | La curva de la Juggernog (Curva Sur oeste), radio 300 u. alrededor de `-1700, -1650` | `trigger_multiple` `montecalo_trial_zone` con `script_string` = `la curva de la Juggernog` |

He puesto el terminal en la Recta porque en el GDD la Recta es la zona de boxes, y se abre pronto (puerta 2, 750 pts). Así los Desafíos sirven para ganar puntos desde las primeras rondas. El Paddock ya tiene PaP, interruptor, caja y Double Tap.

Cómo funciona en partida: 500 pts por un reto aleatorio (nunca el mismo dos veces seguidas), contando las bajas de todo el equipo. Al superarlo, la recompensa se recoge en el terminal: 1000 pts para cada jugador (+250 por cada reto ya superado, hasta 3000) y un power-up. Después, 30 s de recarga. Detalles en `RADIANT_CHECKLIST.md` §11.

Todas las posiciones son una propuesta. Para moverlas, cambia `target` (o `terminal_target`, `control_center`...) en `tools/fase3/fase3_2_config.json` y vuelve a ejecutar el script: busca solo el sitio libre más cercano dentro de la zona.

## Cambios en los scripts

- **`_zm_montecalo_traps.gsc`**
  - Arcos eléctricos `chicane_trap_arc`: se esconden al cargar y parpadean solo mientras la trampa está activa.
  - Las bajas ya no se atribuyen al jugador que compró la trampa (antes le daban puntos de baja y contaban para los Desafíos, lo que permitía farmear).
  - Calambrazo a los jugadores dentro (15 de vida por segundo, nunca los tumba). Se desactiva poniendo `TRAP_PLAYER_DAMAGE` a `0`.
  - Avisa en el log de desarrollador si falta alguna entidad, y lanza los notifies `montecalo_trap_on` (id, jugador) / `montecalo_trap_off` (id).
- **`_zm_montecalo_trials.gsc`**: el reto "Control de curva" dice dónde hay que hacer las bajas, usando el `script_string` de la zona ("15 bajas desde la curva de la Juggernog en 60s"). Antes decía "la zona marcada", pero no había nada que la marcara.

Sin ternarios y con los `PrintLn` dentro de `/# #/`, como pide `AGENTS.md`.

## Antes de empezar

1. El PR #19 (luces y sacos terreros) ya está fusionado en `main` y esta rama lo incluye. Aun así, nadie más debe tocar el `.map` mientras uno lo edita. He comprobado el generador con el `.map` actual de `main`.
2. Trae los cambios: `git pull` y copia el `.map` del repo a la carpeta de BO3, como siempre (ver `AGENTS.md`).
3. Cierra Radiant y haz copia del `.map` en `Documentos\zm_montecalo_backups`.

Se puede aplicar antes o después de la Fase 3.1 (Issue #15, `gen_fase3_1.py`): cada uno escribe su propio bloque y su propia capa. La capa es la `10_` porque `main` ya usa `07_Iluminacion` y `08_Volumenes_Tecnicos`. Lo he probado en los dos órdenes y repitiéndolos.

## Aplicar al `.map`

En PowerShell, desde la carpeta del repo dentro de BO3:

```powershell
$py = "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
& $py tools\fase3\gen_fase3_2.py --dry-run
```

Mira lo que imprime: cada línea `[FASE3.2]` dice dónde va cada cosa. Abre `tools/fase3/fase3_2_preview.png` para ver el dibujo. Si todo está bien, ejecútalo de verdad:

```powershell
& $py tools\fase3\gen_fase3_2.py
```

Se puede repetir las veces que haga falta: borra lo que puso la vez anterior y lo vuelve a crear.

## Revisar en Radiant

1. Abre el `.map`. En la ventana de capas aparece `000_Global/10_Fase3_Trampa_Trials`.
2. Mira que las dos cajas rojas y el kiosco quedan de pie, pegados a la barrera y con la cara hacia la pista. Si alguno mira a la pared, gíralo en Radiant (tecla de rotación, 180°) o cambia su `angles`.
3. Mira que los arcos eléctricos no quedan enterrados. Si se ven demasiado grandes o pequeños, cambia su `modelscale`, o `arc_z` en el config.
4. *(Opcional)* Chispas reales: coloca un exploder con nombre `fx_montecalo_trap_active` en mitad de la chicane, con un FX de chispas eléctricas del Model/FX Browser. Si no lo pones, la trampa va igual (los arcos ya dan la señal visual).

## Compilar (PC de Álvaro)

Lo de siempre (ver `docs/ESTADO_MAPA_RADIANT.md` §7): **compilar el mapa con NavMesh**, iluminar y linkear. Hace falta compilar el mapa porque hay entidades y triggers nuevos, y linkear porque han cambiado `_zm_montecalo_traps.gsc` y `_zm_montecalo_trials.gsc`. No hay assets nuevos en la zone: los modelos colocados en el `.map` los mete el Linker solo.

## Probar en partida (Jano)

Trampa:
- [ ] Antes de encender la luz, los paneles A y B dicen que falta la electricidad.
- [ ] Con luz y 1000 pts, se activa desde cualquiera de los dos paneles. El otro panel pasa a "activa" y no cobra.
- [ ] Los zombis y perros que entran en el pasillo mueren al momento durante 25 s, y fuera del pasillo no.
- [ ] Las bajas de la trampa no suman puntos.
- [ ] Al cruzar el pasillo con la trampa activa, el jugador recibe calambrazos pero no cae (probar también sin Juggernog).
- [ ] Los arcos solo se ven mientras está activa, y parpadean.
- [ ] Enfriamiento de 45 s y luego se puede volver a comprar.

Desafíos:
- [ ] El terminal de la Recta cobra 500 y empieza un reto. El contador sale en pantalla.
- [ ] "Control de curva" dice "bajas desde la curva de la Juggernog" y solo cuenta si el jugador está dentro del círculo verde del dibujo.
- [ ] Al superarlo, se recoge la recompensa en el terminal una sola vez (puntos para todos + power-up).
- [ ] Al fallarlo, sale el mensaje y hay 30 s de recarga.
- [ ] Ningún error de script en la consola de principio a fin.

## Pendiente de decidir

- **Sitio del terminal:** ahora en la Recta (ver arriba). Si preferís el Paddock o el spawn, se cambia `terminal_zone` y `terminal_target` en el config.
- **Calambrazo a jugadores:** ahora está activado (sin tumbar). Si molesta, `TRAP_PLAYER_DAMAGE 0`.
- **Sonido propio de la trampa:** ahora solo suena la caja registradora al comprar. Hace falta elegir un alias de sonido eléctrico que exista en las Mod Tools.
