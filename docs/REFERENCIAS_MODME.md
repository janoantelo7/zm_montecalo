# Referencias del foro Modme para `zm_montecalo`

> Resumen del archivo del foro **Modme** (<https://forum.modme.co/>), que ya es solo lectura (archivo estático).
> Revisado el 2026-12-16: se leyeron los **3.297 hilos** de los subforos de BO3 (Radiant 19, Asset Importing 20, Scripting 21, Models & Animation 22, General Discussion 23) y de assets (3D Models 9, Texture 10, Audio 29, Releases 30).
> Aquí solo está lo que sirve para Montecalo. Muchos enlaces de descarga de los hilos (Mega, Drive, natesmithzombies.com) ya no funcionan: usa el hilo como explicación, no como fuente de archivos.
> Enlace de cada hilo: `https://forum.modme.co/wiki/threads/<id>.html`.

## Qué hemos sacado en limpio (lo más útil)

| Tema | Consejo del foro | Qué significa para Montecalo |
|---|---|---|
| NavMesh en Terrain Patches | En `bin/default_navmesh_settings.json` poner `"enableSimplification": false` ([466](https://forum.modme.co/wiki/threads/466.html)) | Nuestro suelo son 180 Terrain Patches: si los zombis no pisan zonas del talud o la carretera, probar esto antes de tocar el `.map`. |
| NavMesh que desaparece | Un suelo convertido en `script_brushmodel` no genera NavMesh ([2837](https://forum.modme.co/wiki/threads/2837.html), [3428](https://forum.modme.co/wiki/threads/3428.html)) | Los suelos y la compuerta del PaP deben ser brushes de `worldspawn`, no brushmodels. |
| Ver el NavMesh en partida | Consola: `/developer 1` y `/ai_shownavmesh 1`. Colores distintos = NavMesh no conectado (se une al abrir la puerta) ([3813](https://forum.modme.co/wiki/threads/3813.html), [2108](https://forum.modme.co/wiki/threads/2108.html)) | Prueba obligatoria tras compilar la carretera norte-oeste y Fase 3. |
| "NavVolume generation is skipped" | Si falla la autogeneración, la IA no se mueve. Recuperar de `radiant/autosave_backup` ([506](https://forum.modme.co/wiki/threads/506.html)) | Revisar este aviso en el log de `cod2map64`. |
| Perks y techo bajo | El clip de colisión de la máquina "agujerea" el NavMesh si el techo es bajo ([522](https://forum.modme.co/wiki/threads/522.html)) | Al mover perks a la pared (rama `feature/reubicar-perks`), vigilar las que quedan bajo techo (Bar). |
| Zombis entre sí | `PushActors( false )` en bucle para que no se atasquen en pasillos ([2821](https://forum.modme.co/wiki/threads/2821.html)) | Útil en la chicane y en la escalera de Puerta 3 si se atascan. |
| Imágenes custom que crashean | Texturas siempre en potencia de 2 (512, 1024, 2048) ([3218](https://forum.modme.co/wiki/threads/3218.html)) | Revisar mural del Bar, lona del Cartel Vimianzo y texturas de valla. |
| Límite de alias de sonido | Pasarse de alias no da error: simplemente dejan de sonar ([1092](https://forum.modme.co/wiki/threads/1092.html)) | Si "desaparecen" sonidos al añadir cosas, sospechar del límite. |

## Perks y electricidad
- **Perks ligadas a `power_on`** (estilo Kino, como pide `AGENTS.md`): es el comportamiento de serie de las máquinas; lo custom va aparte.
- **Luces de perks que no se encienden**: arreglo de RudySPG sin tocar estados de luz ([901](https://forum.modme.co/wiki/threads/901.html)). Los estados de luz se suelen comportar al revés de lo esperado: muchos tratan *estado 2 = sin corriente* y *estado 1 = con corriente* ([330](https://forum.modme.co/wiki/threads/330.html), [571](https://forum.modme.co/wiki/threads/571.html)). Nosotros fijamos `ssi1..4` a `zm_factory`, así que esto solo importa si un día cambiamos luz al dar la corriente.
- **Monedas bajo las máquinas** (100 puntos agachándose): `level zm_perks::spare_change();` + `trigger_multiple` delante de cada máquina ([587](https://forum.modme.co/wiki/threads/587.html)).
- **Activar perks disparando** (idea para Easter Egg o perks por zona): `trigger_damage` por máquina ([742](https://forum.modme.co/wiki/threads/742.html)).
- **Colocar perks por script** con `zm_perks::place_perk_machine( origen, ángulos, ... )`; el PaP va por otro camino ([3246](https://forum.modme.co/wiki/threads/3246.html)); límite de perks con `level.perk_purchase_limit` ([436](https://forum.modme.co/wiki/threads/436.html), [1315](https://forum.modme.co/wiki/threads/1315.html)).
- Packs de perks custom (HarryBo21, Madgaz, BO4 Perk Pack, Wardog): [2334](https://forum.modme.co/wiki/threads/2334.html), [2613](https://forum.modme.co/wiki/threads/2613.html), [2826](https://forum.modme.co/wiki/threads/2826.html). Avisos repetidos: piden muchos alias de sonido y fallan al linkear si falta algo ([2854](https://forum.modme.co/wiki/threads/2854.html), [1116](https://forum.modme.co/wiki/threads/1116.html)). **No recomendados** para nuestra Fase actual.

## Helicóptero / extracción / final de partida
Ya tenemos `_zm_montecalo_ending.gsc` (helicóptero con `MoveTo`, `heli_exfil_trigger`, `level notify( "end_game" )`). Lo que aporta el foro:
- **Final comprable** (NSZ y UGX): mismo patrón que el nuestro, con `#define` para coste, flag o notify previo y texto de "Game Over" propio (`level.custom_game_over_hud_elem`) ([567](https://forum.modme.co/wiki/threads/567.html), [3728](https://forum.modme.co/wiki/threads/3728.html)). Variante con mensajes en pantalla (`NewHudElem`) y `Map_Restart( true )` en vez de terminar ([968](https://forum.modme.co/wiki/threads/968.html)). Idea: cambiar el texto de Game Over por "Habéis escapado de Montecalo".
- **Final por contacto** sin script: `trigger_multiple` con `AI_ALLIES` y `script_flag_set_on_touching "end_game"` ([1134](https://forum.modme.co/wiki/threads/1134.html)).
- **Final construible** (recoger 3 piezas y colocarlas): ejemplo completo con `targetname` por pieza ([3347](https://forum.modme.co/wiki/threads/3347.html)). Encaja si el GDD quiere que el helicóptero requiera piezas.
- **Vehículos por ruta** (avión de MOTD, bus): `info_vehicle_node` con `START_NODE`, *Remap Class* a `vehicle_motd_plane`, enlazar nodos con W, `AttachPath` + `StartPath` ([835](https://forum.modme.co/wiki/threads/835.html), [3767](https://forum.modme.co/wiki/threads/3767.html), [1170](https://forum.modme.co/wiki/threads/1170.html)). Si el vehículo da saltos, desmarcar *physics vehicle* en APE. Alternativa a nuestro `MoveTo` si queremos una llegada curva del helicóptero por la Carretera Nacional.
- **Vehículo parado y NavMesh**: los zombis intentan cruzarlo aunque tenga collmap; no hay solución limpia ([2016](https://forum.modme.co/wiki/threads/2016.html)). Para las pilas de coches de la carretera, mejor clips de monstruo o `ai_clip`.
- **Cambio de escenario al dar la corriente** (sonido de choque + ocultar/mostrar modelos) ([819](https://forum.modme.co/wiki/threads/819.html)).

## Easter Egg (y Copas Pistón, antes Cristales de Éter)
- **Pasos por objetos a recoger** con contador `level.itemsCollected` ([436](https://forum.modme.co/wiki/threads/436.html), [1208](https://forum.modme.co/wiki/threads/1208.html)) y **disparables** con recompensa de arma flotante ([2587](https://forum.modme.co/wiki/threads/2587.html), [1130](https://forum.modme.co/wiki/threads/1130.html)).
- **Paso ligado a ronda**: bucle `level waittill( "between_round_over" )` + `level.round_number` ([1205](https://forum.modme.co/wiki/threads/1205.html)).
- **Canción del Easter Egg** con varios disparadores y sin solaparse ([860](https://forum.modme.co/wiki/threads/860.html), [1746](https://forum.modme.co/wiki/threads/1746.html)).
- **Barra de progreso** tipo construible ([1254](https://forum.modme.co/wiki/threads/1254.html), [1393](https://forum.modme.co/wiki/threads/1393.html)).
- **Construibles**: Harry Bo21 Craftables y Sphynx (incluye interruptor de corriente y PaP construibles) ([2231](https://forum.modme.co/wiki/threads/2231.html), [3031](https://forum.modme.co/wiki/threads/3031.html)). Un usuario rompió su mapa por olvidar un `#using` en el `.csc` ([3382](https://forum.modme.co/wiki/threads/3382.html)).
- Recordatorio: **los pasos finales los deciden Álvaro y Jano antes de escribir código**.

## Zonas (Zona 5 y carretera)
- Zonas sin puerta: dos `info_volume` que se tocan **no** se activan solas. Hace falta un `script_flag` (puerta, escombro o trigger por contacto) o darles el mismo `targetname` ([1014](https://forum.modme.co/wiki/threads/1014.html), [436](https://forum.modme.co/wiki/threads/436.html)). Comprobar en `carretera_heli_zone` y en la futura Zona 5.
- Las zonas van en `level.zone_manager_init_func` con `zm_zonemgr::add_adjacent_zone( "a", "b", "flag" )` **antes** de `zm_zonemgr::manage_zones()` ([436](https://forum.modme.co/wiki/threads/436.html)).
- Matar zombis de zonas vacías ([915](https://forum.modme.co/wiki/threads/915.html)), pausar el spawn ([944](https://forum.modme.co/wiki/threads/944.html)), puertas por ronda ([1242](https://forum.modme.co/wiki/threads/1242.html)) y puertas con tiempo ([911](https://forum.modme.co/wiki/threads/911.html)).
- **Texturas de colores para volúmenes de zona** en Radiant (`volume_edi`), muy útil con 5 zonas ([3640](https://forum.modme.co/wiki/threads/3640.html)).
- **Sonido al abrir puerta**: KVP `script_sound` = alias en el trigger, sin script ([3628](https://forum.modme.co/wiki/threads/3628.html)).

## Barricadas, ventanas y traversals
- Spawns fuera del mapa: el `script_string` del spawn tiene que coincidir con el de la ventana; para traversals normales, `find_flesh` ([3609](https://forum.modme.co/wiki/threads/3609.html), [3814](https://forum.modme.co/wiki/threads/3814.html)).
- Zombis que saltan la ventana y vuelven atrás: struct `player_info` mal colocado o suelo corto tras la ventana ([328](https://forum.modme.co/wiki/threads/328.html), [2108](https://forum.modme.co/wiki/threads/2108.html)).
- Usar los traversals actualizados de JBird, no los del primer vídeo ([1975](https://forum.modme.co/wiki/threads/1975.html)).
- Cambiar el modelo de los tablones en APE (`p7_anim_zm_barricade_board_*`, mismos LOD) ([1003](https://forum.modme.co/wiki/threads/1003.html)); ventanas de otros juegos ([3584](https://forum.modme.co/wiki/threads/3584.html)); puntos por reparar en `_zm_blockers.gsc` ([1408](https://forum.modme.co/wiki/threads/1408.html)).

## Sonido
- WAV **16 bits PCM, 48 000 Hz**; archivos en `sound_assets/`, alias en `share/raw/sound/aliases/user_aliases.csv` ([794](https://forum.modme.co/wiki/threads/794.html)).
- Alias que Treyarch dejó rotos para zombis (archivo `zombie_aliases.csv` de DTZxPorter) ([1710](https://forum.modme.co/wiki/threads/1710.html)).
- **Sonido ambiente por struct** (`script_label looper`) y ambiente que arranca al dar la corriente (`script_noteworthy "power"`) ([3057](https://forum.modme.co/wiki/threads/3057.html), [2060](https://forum.modme.co/wiki/threads/2060.html)). Idea: zumbido de farolas y megafonía del circuito solo con corriente.
- Música al dar la corriente ([1443](https://forum.modme.co/wiki/threads/1443.html)); sonidos de ronda propios ([794](https://forum.modme.co/wiki/threads/794.html), [2306](https://forum.modme.co/wiki/threads/2306.html)).
- Editor de CSV de alias: Mystic CSV Designer ([2455](https://forum.modme.co/wiki/threads/2455.html)).

## Texturas, carteles y decals
- Imágenes en potencia de 2 ([3218](https://forum.modme.co/wiki/threads/3218.html)). Herramienta *Fiber* para importar `.tif`/`.png` y crear el GDT ([2475](https://forum.modme.co/wiki/threads/2475.html)).
- **Decal propio** (pintadas, manchas en el asfalto): material de categoría *Decal* y tipo `lit_decal` ([1500](https://forum.modme.co/wiki/threads/1500.html)). Si no sale, revisar las *Asset Tags* en APE ([3133](https://forum.modme.co/wiki/threads/3133.html)).
- **Textura animada** (pantallas de las TVs del Bar o marcador del circuito): copiar un material `lit_emissive_scroll` como `t7_graphic_detail_ad_coalescence_logo_flip_03` ([1565](https://forum.modme.co/wiki/threads/1565.html)).
- Texturas que salen a cuadros tras una actualización de las Mod Tools: borrar y regenerar `gdtdb`, verificar archivos en Steam ([2614](https://forum.modme.co/wiki/threads/2614.html), [1861](https://forum.modme.co/wiki/threads/1861.html)).

## Iluminación, niebla y clima
- Serie de tutoriales de iluminación avanzada ([2616](https://forum.modme.co/wiki/threads/2616.html), [2642](https://forum.modme.co/wiki/threads/2642.html)).
- **Sondas de reflexión** en exteriores: no solapar, el `worldspawn` y el `volume_sun` con el mismo `ssi` ([2629](https://forum.modme.co/wiki/threads/2629.html), [337](https://forum.modme.co/wiki/threads/337.html)). "Probe out of range" con colores enormes indica luz que atraviesa brushes ([290](https://forum.modme.co/wiki/threads/290.html)).
- Luz "a bloques": ajustar `ShadowSplitDistance` del sol ([409](https://forum.modme.co/wiki/threads/409.html)).
- Niebla de borde de mapa con `world_fog` (`lit_fog` solo sirve con luces volumétricas); muro de niebla visible desde lejos con FX ([405](https://forum.modme.co/wiki/threads/405.html), [2925](https://forum.modme.co/wiki/threads/2925.html)). Útil para tapar el final de la Carretera Nacional.
- **Lluvia**: no hay asset de lluvia; se hace con FX de goteo y salpicadura + sonido de lluvia ([323](https://forum.modme.co/wiki/threads/323.html)). Encaja con el asfalto húmedo nocturno.
- Vegetación que se mueve: `volume_weather_grime` + modelos con material *fxanim vegetation* ([3292](https://forum.modme.co/wiki/threads/3292.html)). Ojo con el límite de FX: mejor pocos FX grandes que muchos pequeños ([3280](https://forum.modme.co/wiki/threads/3280.html)).
- Cambio de `ssi` en rondas de perros ([3619](https://forum.modme.co/wiki/threads/3619.html)).

## Modelos (Blender → BO3)
- El `.XMODEL_EXPORT` hay que pasarlo a `.XMODEL_BIN` (Kronos o export2bin) antes de APE; si sale un cubo a cuadros es que no se convirtió ([1491](https://forum.modme.co/wiki/threads/1491.html), [3274](https://forum.modme.co/wiki/threads/3274.html)). Nosotros ya exportamos `.XMODEL_BIN` directamente (ver `.agents/skills/blender-to-bo3/SKILL.md`).
- Modelos dinámicos (`dyn_model`) necesitan un LOD de colisión ([3659](https://forum.modme.co/wiki/threads/3659.html)).
- Agujeros en Terrain Patches: CSG no sirve, hay que partir la malla por vértices (`Ctrl+Shift+X`) ([3081](https://forum.modme.co/wiki/threads/3081.html)). Carreteras curvas con *curve patches* ([327](https://forum.modme.co/wiki/threads/327.html)).
- Prefabs de modelos ya combinados con clips y FX (velas, bidones) ([3099](https://forum.modme.co/wiki/threads/3099.html)).

## Compilación y errores frecuentes
- `ERROR: MAX_MAP_NODES`: demasiados brushes estructurales; la sugerencia del foro es pasar a *detail* todo lo que no cierre el mapa; si no, volver a una copia anterior ([3679](https://forum.modme.co/wiki/threads/3679.html), [1927](https://forum.modme.co/wiki/threads/1927.html)).
- `trigger with no brushes`: un patch convertido en trigger; buscarlo en el `.map` por número de entidad ([2125](https://forum.modme.co/wiki/threads/2125.html)).
- `Map with no brush models` / mapa corrupto: guardar a menudo, copia manual y trocear zonas grandes en prefabs ([1716](https://forum.modme.co/wiki/threads/1716.html)). Nosotros ya versionamos el `.map` en git.
- `Error linking script`: casi siempre un `#using` que falta en `.gsc` o `.csc`, o un script no registrado en el `.zone` ([3382](https://forum.modme.co/wiki/threads/3382.html), [3088](https://forum.modme.co/wiki/threads/3088.html), [1846](https://forum.modme.co/wiki/threads/1846.html)). Los "Could not find fx" de la lista suelen ser ruido.
- Radiant sin memoria: subir el archivo de paginación de Windows ([2614](https://forum.modme.co/wiki/threads/2614.html)).

## Plantillas y herramientas de referencia
- Wild's Advanced ZM Template (arreglos de perks, caja, sonidos que faltan) ([3310](https://forum.modme.co/wiki/threads/3310.html)).
- Biblioteca de FX de Harry Bo21 / Scobalula / DTZxPorter ([2403](https://forum.modme.co/wiki/threads/2403.html)); trampas de HarryBo21 y Symbo ([2389](https://forum.modme.co/wiki/threads/2389.html)); torretas ([2386](https://forum.modme.co/wiki/threads/2386.html)); escombros flotantes ([2425](https://forum.modme.co/wiki/threads/2425.html)).
- Kronos, mejoras de las Mod Tools ([2454](https://forum.modme.co/wiki/threads/2454.html)).

## Subforos de assets (9, 10, 29)
Casi todo trata de extraer modelos, texturas y sonidos de otros juegos (Wraith, Greyhound, Legion). **No aplica**: nuestra regla es usar assets nativos de BO3 o modelos propios de Blender.
