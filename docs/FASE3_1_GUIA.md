# Fase 3.1 (Issue #15): cristales, focos y compuerta del Pack-a-Punch

Guía paso a paso para Álvaro (aplicar en Radiant y compilar) y Jano (probar en partida). Los scripts (`_zm_montecalo_crystals.gsc` y `_zm_montecalo_power.gsc`) ya estaban en `main`. Lo que faltaba era colocar las entidades en el `.map`, y eso lo hace ahora el generador `tools/fase3/gen_fase3_1.py`.

## Qué coloca el generador

Todo va en la capa nueva `000_Global/09_Fase3_Mecanicas`, así se puede ocultar o borrar de una vez.

| Qué | Dónde (propuesta) | Entidad |
| :--- | :--- | :--- |
| Cristal 1 | Curva Sur, esquina sureste (≈ -900, -1996) | `script_model`, `targetname aether_crystal`, `script_count 1` |
| Cristal 2 | Curva Sur, en las barreras del oeste (≈ -1868, -1140) | ídem, `script_count 2` |
| Cristal 3 | Recta (≈ -804, -428) | ídem, `script_count 3` |
| Torre de vigilancia *(modelo propio desde el 22-dic)* | Curva Sur, oeste (≈ -1932, -1604) | `misc_model` `mc_mech_watchtower` (plataforma a 254 u.) y un clip alrededor |
| Foco | En la peana de la torre, mirando a la pista | `script_model` `mc_mech_watchtower_lamp`, `targetname watchtower_spotlight` (con `power_on` pasa a `mc_mech_watchtower_lamp_on`) |
| Compuerta del PaP | Anillo de 160 × 160 u. alrededor del Pack-a-Punch | `script_brushmodel` de clip (`DYNAMICPATH 1`) + 8 barreras de hormigón, todo `targetname pap_gate`, `script_vector 0 0 -136` |

**Número de cristales: 3** (decidido por Álvaro el 13-dic).

Cómo funciona en partida:
1. Al romper los 3 cristales se activa `crystals_destroyed` (Paso 1 del Easter Egg). El último cristal siempre suelta Max Ammo.
2. Cuando hay electricidad (`power_on`), el foco empieza a barrer 90° de arco a izquierda y derecha de donde mira.
3. Con `power_on`, la compuerta del Pack-a-Punch se hunde 136 u. en el suelo en 2,5 s y los zombis ya pueden pasar (no requiere romper los cristales).

Las posiciones son una propuesta. Para moverlas, cambia `target` en `tools/fase3/fase3_1_config.json` y vuelve a ejecutar el script: busca solo el sitio libre más cercano dentro de la zona.

## Antes de empezar

1. **Espera a que Jano fusione el PR #19** (luces y sacos terreros), porque también toca el `.map`. Nadie más debe tocar el `.map` mientras uno lo edita.
2. Trae los cambios: `git pull` en `main` (o en la rama de esta fase) y copia el `.map` del repo a la carpeta de BO3, como siempre (ver `AGENTS.md`).
3. **Modelo del cristal (provisional):** el config ya trae `p7_sin_rock_park_01_cluster_a`, una roca nativa con colisión propia. He comprobado en las Mod Tools de Álvaro que existe y que tiene colisión. Las Mod Tools **no traen ningún modelo de cristal**: solo la textura del cristal del meteorito de Der Eisendrache (`mtl_p7_zm_ctl_meteor_crystal_c`), sin modelo. El definitivo se elegirá más adelante; una opción es modelarlo en Blender con esa textura. Si la roca se ve demasiado grande, se puede bajar con `modelscale` en Radiant.
4. Cierra Radiant y haz copia del `.map` en `Documentos\zm_montecalo_backups`.

## Aplicar al `.map`

En PowerShell, desde la carpeta del repo dentro de BO3:

```powershell
$py = "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
& $py tools\fase3\gen_fase3_1.py --dry-run
```

Mira lo que imprime: cada línea `[FASE3.1]` dice dónde va cada cosa. Si sale un **AVISO** sobre el anillo del PaP, es que pisa una carpa o una barrera: baja `"half"` en la sección `pap_gate` del config. Abre `tools/fase3/fase3_1_preview.png` para ver el dibujo: morado = cristales, blanco = torre, amarillo = PaP.

Si todo está bien, ejecútalo de verdad:

```powershell
& $py tools\fase3\gen_fase3_1.py
```

Se puede repetir las veces que haga falta: borra lo que puso la vez anterior y lo vuelve a crear.

## Revisar en Radiant

1. Abre el `.map`. En la ventana de capas aparece `000_Global/09_Fase3_Mecanicas`.
2. Comprueba a ojo que los cristales no quedan enterrados ni flotando. Si hace falta, sube o baja `z_off` del cristal en el config y vuelve a ejecutar el script.
3. Comprueba que el foco queda encima de la torre y mira hacia la pista.
4. *(Opcional)* Efecto al romper cada cristal: coloca un exploder de Radiant en la posición de cada cristal, con nombre `fx_montecalo_crystal_break_1`, `_2` y `_3`. Si no lo pones, no pasa nada.

## Compilar (PC de Álvaro)

Lo de siempre (ver `docs/ESTADO_MAPA_RADIANT.md` §7): **compilar el mapa con NavMesh**, iluminar y linkear. Hace falta compilar el mapa porque hay brushes y entidades nuevas, y linkear porque han cambiado `_zm_montecalo_crystals.gsc` y `_zm_montecalo_power.gsc`.

## Probar en partida (Jano)

- [ ] Disparar y acuchillar cada cristal: se rompe con un sonido, sale el mensaje `(n/3)` y una recompensa.
- [ ] El tercer cristal suelta Max Ammo y avisa de que falta la electricidad (o de que la compuerta ya se abre).
- [ ] Antes de activar la electricidad, el PaP no se alcanza a través del anillo. **Ojo**: comprobar que no se puede usar el PaP desde fuera del anillo; si se puede, subir `"half"`.
- [ ] Al encender la luz, el foco barre de lado a lado y la compuerta del PaP baja (los zombis y los jugadores pasan sin quedarse atascados).
- [ ] Atajo de prueba: `/set montecalo_dev_crystals 1` activa `crystals_destroyed` sin romper cristales.

## Pendiente de decidir

- **Modelo definitivo del cristal:** ahora es una roca provisional (ver arriba).
- **Luz real del foco:** ahora gira solo el modelo. Una luz de Radiant no gira con él. Haría falta un FX de haz de luz unido al foco, que se puede añadir más adelante por script.
