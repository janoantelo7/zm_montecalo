# Fase 3.1 (Issue #15): cristales, focos y compuerta del Pack-a-Punch

Guía paso a paso para Álvaro (aplicar en Radiant y compilar) y Jano (probar en partida). Los scripts (`_zm_montecalo_crystals.gsc` y `_zm_montecalo_power.gsc`) ya estaban en `main`. Lo que faltaba era colocar las entidades en el `.map`, y eso lo hace ahora el generador `tools/fase3/gen_fase3_1.py`.

## Qué coloca el generador

Todo va en la capa nueva `000_Global/07_Fase3_Mecanicas`, así se puede ocultar o borrar de una vez.

| Qué | Dónde (propuesta) | Entidad |
| :--- | :--- | :--- |
| Cristal 1 | Curva Sur, esquina sureste (≈ -900, -1996) | `script_model`, `targetname aether_crystal`, `script_count 1` |
| Cristal 2 | Curva Sur, en las barreras del oeste (≈ -1868, -1140) | ídem, `script_count 2` |
| Cristal 3 | Recta (≈ -804, -428) | ídem, `script_count 3` |
| Torre de vigilancia | Curva Sur, oeste (≈ -1924, -1604) | 4 patas + plataforma de brushes a 256 u. y un clip alrededor |
| Foco | Encima de la torre, mirando a la pista | `script_model` `p7_zm_der_light_spot_housing`, `targetname watchtower_spotlight` |
| Compuerta del PaP | Anillo de 160 × 160 u. alrededor del Pack-a-Punch | `script_brushmodel` de clip (`DYNAMICPATH 1`) + 8 barreras de hormigón, todo `targetname pap_gate`, `script_vector 0 0 -136` |

Cómo funciona en partida:
1. Al romper los 3 cristales se activa `pap_unlocked`. El último cristal siempre suelta Max Ammo.
2. Cuando hay electricidad (`power_on`), el foco empieza a barrer 90° de arco a izquierda y derecha de donde mira.
3. Con `power_on` **y** `pap_unlocked`, la compuerta se hunde 136 u. en el suelo en 2,5 s y los zombis ya pueden pasar.

Las posiciones son una propuesta. Para moverlas, cambia `target` en `tools/fase3/fase3_1_config.json` y vuelve a ejecutar el script: busca solo el sitio libre más cercano dentro de la zona.

## Antes de empezar

1. **Espera a que Jano fusione el PR #19** (luces y sacos terreros), porque también toca el `.map`. Nadie más debe tocar el `.map` mientras uno lo edita.
2. Trae los cambios: `git pull` en `main` (o en la rama de esta fase) y copia el `.map` del repo a la carpeta de BO3, como siempre (ver `AGENTS.md`).
3. **Elige el modelo del cristal.** En Radiant: abre el *Model Browser*, busca `crystal` y elige uno púrpura o azul. Tiene que tener **colisión**: si no, las balas lo atraviesan y no se puede romper. Escribe su nombre en `tools/fase3/fase3_1_config.json`, en `"crystal_model": ""`. Sin esto el script se para y avisa.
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

1. Abre el `.map`. En la ventana de capas aparece `000_Global/07_Fase3_Mecanicas`.
2. Comprueba a ojo que los cristales no quedan enterrados ni flotando. Si hace falta, sube o baja `z_off` del cristal en el config y vuelve a ejecutar el script.
3. Comprueba que el foco queda encima de la torre y mira hacia la pista.
4. *(Opcional)* Efecto al romper cada cristal: coloca un exploder de Radiant en la posición de cada cristal, con nombre `fx_montecalo_crystal_break_1`, `_2` y `_3`. Si no lo pones, no pasa nada.

## Compilar (PC de Álvaro)

Lo de siempre (ver `docs/ESTADO_MAPA_RADIANT.md` §7): **compilar el mapa con NavMesh**, iluminar y linkear. Hace falta compilar el mapa porque hay brushes y entidades nuevas, y linkear porque han cambiado `_zm_montecalo_crystals.gsc` y `_zm_montecalo_power.gsc`.

## Probar en partida (Jano)

- [ ] Disparar y acuchillar cada cristal: se rompe con un sonido, sale el mensaje `(n/3)` y una recompensa.
- [ ] El tercer cristal suelta Max Ammo y avisa de que falta la electricidad (o de que la compuerta ya se abre).
- [ ] Antes de eso, el PaP no se alcanza a través del anillo. **Ojo**: comprobar que no se puede usar el PaP desde fuera del anillo; si se puede, subir `"half"`.
- [ ] Al encender la luz, el foco barre de lado a lado.
- [ ] Con luz y los 3 cristales rotos, la compuerta baja, y los zombis y los jugadores pasan sin quedarse atascados.
- [ ] Atajo de prueba: `/set montecalo_dev_crystals 1` activa `pap_unlocked` sin romper cristales.

## Pendiente de decidir

- **Número de cristales:** el GDD habla de 5 o 6 repartidos por el circuito, pero el script exige romperlos **todos**. La propuesta pone 3. Para poner más, añade entradas en `crystals` del config.
- **Luz real del foco:** ahora gira solo el modelo. Una luz de Radiant no gira con él. Haría falta un FX de haz de luz unido al foco, que se puede añadir más adelante por script.
