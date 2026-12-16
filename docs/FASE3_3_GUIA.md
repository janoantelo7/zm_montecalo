# Fase 3.3 (Issue #17): extracción en helicóptero

Guía paso a paso para Álvaro (aplicar en Radiant y compilar) y Jano (probar en partida). Esta fase cubre **solo la extracción**. El Easter Egg (`_zm_montecalo_eegg*.gsc`) no se toca hasta que lo decidáis vosotros dos (ver "Relación con el Easter Egg" al final).

## La idea

La radio del helicóptero estrellado en la carretera (Zona 5) aún funciona. Con la luz encendida, un jugador paga **25 000** puntos en la radio y pide el rescate:

1. **Aguante de 90 s.** Contador en pantalla, los zombis siguen saliendo y se encienden las bengalas rojas de la zona de aterrizaje.
2. **Llega el rescate.** En los últimos 10 s del aguante se oye el aviso del rotor y un helicóptero baja desde el cielo hasta la zona de aterrizaje, con el rotor girando.
3. **Embarque de 15 s.** Polvo levantado por el rotor y temblor de cámara. Se puede revivir a los caídos.
4. **Éxito** si al final hay al menos un jugador vivo (no caído) dentro de la zona de aterrizaje: el helicóptero despega y termina la partida. Los caídos o los que estén fuera se quedan atrás.
5. **Fallo** si no hay nadie: el helicóptero se va vacío y la radio se puede volver a usar a los 20 s (sin devolver los puntos).

## Por qué los helicópteros son de brushes

**Las Mod Tools no traen ningún modelo de helicóptero.** Lo he comprobado en el catálogo de tu instalación (`gdtdb\gdt.db`, 2482 xmodels): no hay ningún `heli`, `vtol` ni `rotor`. El único aparato volador es la avioneta de Der Eisendrache (`p7_zm_der_alcatraz_plane`), que no pega y no tiene colisión.

Así que, igual que el resto del mapa empezó en graybox, los dos helicópteros salen como **graybox de brushes** (unos 500 u. de largo y 520 u. de rotor, más o menos un Huey):

- **Estrellado**: chapa quemada (`metal_charred`), cola partida y palas tiradas por el suelo.
- **De rescate**: chapa oscura (`t7_metal_dark`), patines y rotor que gira. Son dos `script_brushmodel`, cuerpo y rotor, cada uno con su brush `origin` para que el script sepa dónde está su centro.

Cuando Jano haga los modelos en Blender, se cambian (ver "Modelos de Blender" abajo).

## Qué coloca el generador

Todo va en la capa nueva `000_Global/11_Fase3_Extraccion`, dentro de `carretera_heli_zone`.

| Qué | Dónde (propuesta) | Entidad |
| :--- | :--- | :--- |
| Helicóptero estrellado | Ensanche este de la carretera (≈ 2556, -564), rumbo 200° | 10 brushes en el worldspawn + luz naranja `heli_wreck_fire_light` encima |
| Radio de la extracción | Junto a la puerta del estrellado (≈ 2588, -652) | `trigger_use` `heli_exfil_trigger` + caja `p7_crate_wood_01_short` |
| Zona de aterrizaje | Carretera, a unas 720 u. del estrellado (≈ 1900, -428) | `script_struct` `heli_exfil_land` + `trigger_multiple` `heli_exfil_zone` de 384 × 384 u. + 4 sacos terreros `p7_sandbag_stack_44_end` en las esquinas |
| Helicóptero de rescate | Aparcado en el cielo, 520 u. al norte y 700 u. por encima del aterrizaje | `script_brushmodel` `heli_exfil_rescue` + `heli_exfil_rescue_rotor` |
| Marcadores de FX | Estrellado, esquinas y centro del aterrizaje | `script_struct` `montecalo_fx_marker`, con el nombre del efecto en `script_noteworthy` |

El helicóptero de rescate está aparcado en el cielo a propósito: así no hace un agujero en el NavMesh de la carretera al compilar. El script lo esconde al cargar el mapa y lo baja hasta `heli_exfil_land` en el momento justo.

Las posiciones son una propuesta. Para moverlas, cambia `target` (o `yaw`) en `tools/fase3/fase3_3_config.json` y vuelve a ejecutar el script: busca solo el sitio libre más cercano dentro de la zona.

## Antes de empezar

1. **Espera a que Jano fusione el PR #19** (luces y sacos terreros), porque también toca el `.map`. Nadie más debe tocar el `.map` mientras uno lo edita. Da igual si las Fases 3.1 (cristales) y 3.2 (trampa y Trials) se aplican antes o después: cada generador borra y rehace solo lo suyo.
2. Trae los cambios: `git pull` y copia el `.map` del repo a la carpeta de BO3, como siempre (ver `AGENTS.md`).
3. Cierra Radiant y haz copia del `.map` en `Documentos\zm_montecalo_backups`.

## Aplicar al `.map`

En PowerShell, desde la carpeta del repo dentro de BO3:

```powershell
$py = "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
& $py tools\fase3\gen_fase3_3.py --dry-run
```

Mira lo que imprime: cada línea `[FASE3.3]` dice dónde va cada cosa. Si sale un **AVISO**, el helicóptero estrellado pisa la valla: cambia `wreck.yaw` o `wreck.target` en el config. Abre `tools/fase3/fase3_3_preview.png` para ver el dibujo: naranja = estrellado, amarillo = radio, recuadro azul = aterrizaje.

Si todo está bien, ejecútalo de verdad:

```powershell
& $py tools\fase3\gen_fase3_3.py
```

Se puede repetir las veces que haga falta. Lo he probado sobre el `.map` de `main`: sale sin avisos, ejecutarlo dos veces da exactamente el mismo `.map`, y las 5 zonas siguen sin fugas.

## Revisar y retocar en Radiant

1. Abre el `.map`. En la ventana de capas aparece `000_Global/11_Fase3_Extraccion`.
2. Comprueba a ojo que el helicóptero estrellado queda apoyado en el suelo (está hundido 10 u. a propósito) y que la caja de la radio no flota.
3. *(Opcional)* Pon encima de la caja la radio `p7_zm_der_radio_receiver` (Model Browser, misc_model). Si no, la caja ya marca el sitio.
4. **FX: ya no hay que hacer nada (16-dic).** `scripts/zm/_zm_montecalo_carretera.gsc` lee cada `montecalo_fx_marker` y enciende su efecto solo (el fuego y el humo siempre; las bengalas y el polvo con la extracción). No crees exploders ni FX a mano; si ya los creaste, bórralos. La tabla queda como referencia de qué efecto va en cada marcador (todos comprobados en `share\raw\fx`):

| Marcador | Qué poner en Radiant | Efecto |
| :--- | :--- | :--- |
| Encima de la cabina | FX normal (siempre encendido) | `fire/fx_fire_vehicle_sector` |
| Detrás del motor | FX normal | `smoke/fx_smk_plume_4000_slow_black` (columna de humo que se ve desde el circuito) |
| Junto a la cola | FX normal | `fire/fx_fire_ground_rubble_50x50` |
| Morro | FX normal | `smoke/fx_smk_vehicle_sector` |
| 4 esquinas del aterrizaje | Exploder `fx_montecalo_exfil_flares` | `light/fx_light_flashing_red_factory_zmb` |
| Centro del aterrizaje | Exploder `fx_montecalo_exfil_landing` | `dirt/fx_dust_swirl_debris_500` |

   El fuego de suelo junto a la cola quema (10 de daño cada 0,5 s a menos de 48 u.).
5. *(Opcional, no es de esta fase)* La radio de lore 4 (`montecalo_lore_radio`, `script_int 4`) pega junto al helicóptero estrellado.

## Compilar (PC de Álvaro)

Lo de siempre (ver `docs/ESTADO_MAPA_RADIANT.md` §7): **compilar el mapa con NavMesh**, **iluminar** (hay una luz nueva) y **linkear**. Hace falta compilar el mapa porque hay brushes y entidades nuevas, y linkear porque han cambiado `_zm_montecalo_ending.gsc`, `_zm_montecalo_fx.gsc` y `_zm_montecalo_fx.csc`. No hay que añadir nada a la zone: no hay scripts ni modelos nuevos.

## Probar en partida (Jano)

Atajos (solo con `devmap` / `developer 1`, en la consola):

- `/set montecalo_dev_points 50000` dos veces → puntos para pagar.
- `/set montecalo_dev_power 1` → luz encendida para los módulos de Montecalo.
- `/set montecalo_dev_exfil_fast 1` → **nuevo**: el aguante dura 20 s en vez de 90.

Lista:

- [ ] Al empezar la partida no se ve ningún helicóptero en el cielo.
- [ ] Sin luz, la radio dice que hace falta electricidad. Con luz: "Pulsa F para Extracción en Helicóptero [Coste: 25000]".
- [ ] Sin puntos suficientes suena el "sin dinero" y no pasa nada.
- [ ] Al pagar: mensaje, contador arriba y bengalas rojas (si pusiste el exploder).
- [ ] A falta de 10 s aparece el helicóptero por el norte y baja hasta el centro de los sacos terreros con el rotor girando. Que **no atraviese el suelo** ni se quede flotando. Si queda alto o bajo, mueve el `heli_exfil_land` en Radiant (es el punto donde apoyan los patines).
- [ ] Embarque de 15 s: polvo y temblor de cámara. Al caer y que te revivan dentro, cuentas como a bordo.
- [ ] **Éxito**: con alguien vivo dentro de los sacos al acabar, el helicóptero despega y termina la partida con "Extracción completada".
- [ ] **Fallo**: si todos estáis fuera del recuadro al acabar, el helicóptero se va vacío, desaparece y la radio vuelve a funcionar a los 20 s. Repetirla otra vez debe funcionar igual.
- [ ] Los zombis siguen atacando durante todo el proceso y no se quedan atascados en el helicóptero estrellado.

Si algo falla, la consola sin errores de script es lo primero que hay que mirar.

## Modelos de Blender (cuando toque)

El estrellado ya está en la lista de modelos de Blender del kartódromo (`docs/MODELOS_BLENDER_KARTODROMO.md`, rama de esa lista) como `mc_mech_heli_crashed`, asignado a Jano. Respuesta a la nota de esa lista: **no hay ningún `veh_t7_*` nativo que sirva**, así que hay que modelarlo. Ojo: esa lista proponía ponerlo en (600, 250), pero ahí no hay suelo jugable (el suelo acaba en y = -128); el sitio bueno es el de esta guía. Haría falta añadir a la lista el de rescate:

| Modelo | Medidas aprox. (u. de Radiant) | Notas |
| :--- | :--- | :--- |
| `mc_mech_heli_crashed` | ~600 × 140 × 160, rotor ~480 (como dice la lista) | Colisión None + clips a mano. Origen en el centro de la cabina, a ras de suelo. |
| `mc_mech_heli_rescue` *(nuevo)* | Igual, intacto, con patines | Sin colisión. Origen en el centro de los patines, a ras de suelo. El rotor, modelo aparte (`mc_mech_heli_rescue_rotor`), con el origen en el eje del mástil, para que gire. |

Con el estrellado basta con poner su nombre en `wreck.model` del config y repetir el generador. Para el de rescate habrá que cambiar los `script_brushmodel` por `script_model`, que es un cambio pequeño en el generador cuando exista el modelo.

## Relación con el Easter Egg

- **La extracción no depende del Easter Egg.** Se puede hacer en cualquier partida, con o sin Easter Egg.
- El paso 4 del Easter Egg que ya está en `main` ("aguantar una ronda junto al helicóptero") usa la misma zona: llama a `has_exfil_area()` y `is_player_in_exfil_area()` de `_zm_montecalo_ending.gsc`. Esas dos funciones no han cambiado. Con esta fase, "junto al helicóptero" pasa a ser **dentro de los sacos terreros de la zona de aterrizaje** (`heli_exfil_zone`), no junto al estrellado. Si preferís que el paso 4 sea junto al estrellado, se decide cuando se hable del Easter Egg.
- El punto de recompensa del Easter Egg (`eegg_reward_drop`) no lo coloca este generador.

## Pendiente de decidir

- Modelos de Blender de los dos helicópteros (arriba).
- Sonido del rotor: ahora solo hay mensaje en pantalla. Hace falta un alias de sonido, y el del mapa aún falla en el Linker.
- Qué pasa con los que se quedan atrás en una extracción con éxito. Ahora termina la partida para todos, como en *Cold War*.
