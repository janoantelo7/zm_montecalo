---
description: Reglas y restricciones técnicas para el desarrollo del mapa zm_montecalo en Call of Duty Black Ops III Mod Tools.
---

# Reglas del Proyecto `zm_montecalo` (BO3 Mod Tools)

> **Contexto rápido:** al iniciar un hilo nuevo, lee primero `ESTADO.md` (y actualízalo al terminar cambios importantes **manteniéndolo siempre en ≤40 líneas**: sustituye lo obsoleto en vez de acumular histórico). No abras `map_source/zm/zm_montecalo.map` entero ni leas `docs/ESTADO_MAPA_RADIANT.md`, `RADIANT_CHECKLIST.md` o el GDD completos salvo que la tarea lo requiera.
> **Ahorro de tokens:** en scripts grandes (`tools/build_and_deploy.ps1`, `tools/entorno/gen_fence_wood.py`, `tools/bar_interior/gen_bar_interior.py`), usa `Select-String` + `read_file` por rango de líneas en vez de leer el archivo entero; recorta logs largos de `cod2map64.exe` (`Select-Object -Last 20`) y evita generar/leer PNGs de previsualización si basta con auditar coordenadas por texto.

## Compilador GSC / CSC (Treyarch T7)
- **Prohibido el operador ternario (`? :`)** en archivos `.gsc` y `.csc`: el compilador de BO3 no lo soporta y falla con `syntax error, unexpected TOKEN_CONDITIONAL`. Usar siempre bloques `if / else` estándar.
- **Llamadas *dev-only* siempre en `/# ... #/`:** funciones como `PrintLn(...)` en `.gsc`/`.csc` deben ir envueltas en bloques `/# ... #/`; fuera de ellos el juego aborta al cargar con `Dev only calls must be wrapped in a devblock /#...#/`.
- **`Earthquake` en cliente (`.csc`):** no existe como función global de 5 parámetros (`Unresolved external ... with 5 parameters`); invocarla siempre como método de 4 parámetros sobre el jugador local: `GetLocalPlayer( localClientNum ) Earthquake( scale, duration, origin, radius )`.
- Antes de dar por terminado un cambio en `.gsc` o `.csc`, comprobar que no exista ningún `? :` en `scripts/zm/`.

## Integración de Scripts y Radiant
- **Diseño clásico estilo Kino der Toten:** mantener las mecánicas principales (como la apertura del Pack-a-Punch o el acceso a perks) simples y ligadas directamente a la electricidad (`power_on`), reservando mecánicas multipaso (como las Copas Pistón, antes Cristales de Éter) para recompensas opcionales o pasos del Easter Egg.
- Todo nuevo módulo `.gsc` o `.csc` añadido en `scripts/zm/` debe registrarse con `scriptparsetree,scripts/zm/<archivo>` en `zone_source/zm_montecalo.zone`.
- Las inicializaciones en `scripts/zm/zm_montecalo.gsc` deben respetar el orden de carga de Treyarch respecto a `zm_usermap::main()` y `zm_zonemgr::manage_zones()`.
- Cuando se añada o modifique algún `targetname`, `script_flag` o tipo de entidad requerido en Radiant, actualizar `RADIANT_CHECKLIST.md`.
- **Assets custom vs. nativos de BO3:** Reservar las exportaciones de Blender (`MONTECALO.blend`) para el graybox del trazado y los elementos identificativos del circuito real de Montecalo (`https://maps.app.goo.gl/W8uqh5Huys8PSYg16`: Bar, carteles, puente, boxes/carpas). Para props genéricos estéticos (árboles, vegetación, neumáticos, farolas, mobiliario), usar siempre modelos y materiales nativos de BO3 Radiant.
- **Documentación oficial de Mod Tools (`docs_modtools`):** Cuando se pida o sea necesario verificar detalles técnicos de BO3 Mod Tools (iluminación, SSI, entidades de Radiant, GSC/CSC, formatos `.zone`, APE/GDT o herramientas), consultar la documentación oficial en `<BO3_ROOT>/docs_modtools` (por ejemplo `..\..\docs_modtools` respecto a la carpeta del mapa, ya que la ruta de instalación varía en cada usuario; requiere `BypassSandbox: true` al estar fuera del workspace).
- **Consistencia de nombre del mapa:** El nombre de la carpeta en `usermaps/<mapa>` debe coincidir exactamente con `zone_source/<mapa>.zone`, `scripts/zm/<mapa>.gsc/.csc`, `sound/zoneconfig/<mapa>.szc` y `map_source/zm/<mapa>.map`. No renombrar la carpeta sin planificar el renombrado de esos archivos (nota: la carpeta actual es `zm_montecalo` mientras los archivos base siguen como `zm_montecalo` hasta unificarlo).
- **Generadores de texturas en `build_and_deploy.ps1`:** Siempre que se cree un script generador de texturas `.tif` (p. ej. `tools/entorno/gen_fence_wood.py`), debe integrarse en `tools/build_and_deploy.ps1` para que compruebe si faltan los `.tif` en `texture_assets/zm_montecalo/` y los regenere automáticamente antes de enlazar. Si un generador de texturas deja de usarse, eliminar tanto el script como su llamada en `tools/build_and_deploy.ps1`.
- **Cascada tras regenerar `01_Suelo_Jugable`:** cualquier cambio en los Terrain Patches (`generate_playable_ground_and_clips.py`) obliga a re-ejecutar `gen_fase2.py`, `gen_lighting.py`, `gen_fase3_1.py`, `gen_fase3_2.py`, `gen_fase3_3.py`, `place_kerbs.py` (recalcula la altura de los pianos), `gen_vista.py` (el fondo arranca en la cota del borde), `place_islas_kerbs.py`, `place_giant_f5.py`, `place_castillo.py` y `hide_helper_layers.py` antes de sincronizar y compilar (`-CompileMap`), para reasentar escombros, zonas, luces y mecánicas sobre las nuevas cotas `Z`.

## Git y Artefactos de Compilación
- Nunca hacer `git add` ni subir artefactos generados por el Linker o compilador (`zone/`, `zone_source/all/`, `zone_source/loc/`, `zone_source/english/`, `english/`, `*.ff`, `*.xpak`, `*.ipak`, `*.sabl`, `*.sabs`, `*.d3dbsp`, `share/`) ni assets pesados sin procesar (`*.blend*`, `*.fbx`, `*.psd`, `*.wav`, etc.).
- Los commits en este repositorio se firman mediante SSH (`ssh-agent`).
- Desarrollar cambios de pipeline o herramientas nuevas en ramas `feat/*` antes de fusionar a `main`.
- Si se renombra o mueve la carpeta raíz del proyecto en disco, abrir la nueva ruta como workspace en Antigravity para que la terminal (`run_command`) no apunte a la ruta antigua.

## Archivos fuera del repo (Radiant / GDT / modelos)
- Copia de trabajo (la que usan Radiant y el Linker), en la raíz de BO3: `map_source/zm/zm_montecalo.map` y `model_export/zm_montecalo/`.
- **GDT único en el repo:** `source_data/zm_montecalo_assets.gdt` debe existir **solo** en `usermaps/zm_montecalo/source_data/` (nunca duplicarlo en `BO3_ROOT/source_data/`; `gdtdb.exe` escanea ambas rutas y falla con `Duplicate asset`); tras añadir imágenes, materiales o modelos al GDT, ejecutar `build_and_deploy.ps1 -UpdateGdt`.
- **Parsers de `.map` y GUIDs hexadecimales:** en generadores que busquen bloques o el cierre de `worldspawn`, contar solo llaves en línea propia (`line.strip() in ('{', '}')`) y nunca `{`/`}` dentro de cadenas como `guid "{...}"`; todo `guid "{...}"` generado por script debe contener solo dígitos hex (`[0-9a-fA-F]`), ya que letras fuera de hex (`G`, `H`, `I`...) provocan crash de `Radiant_modtools.exe` (`entity.cpp:2748` / `CLSIDFromString`) con cascada `SharedPtrBlockAllocator.h:64` y `Device.cpp:395`.
- **Despliegue obligatorio a la carpeta real del juego (`-Deploy`):** BO3 Mod Tools (`Call of Duty Black Ops III 455130`) y el juego real (`Call of Duty Black Ops III`) son carpetas distintas. Al probar cambios in-game, ejecutar siempre `tools/build_and_deploy.ps1` con `-Deploy` (p. ej. `-Link -Deploy`); tras ejecutar `-ledSilent`, verificar tanto `LastWriteTime` de `share\raw\maps\zm\zm_montecalo.led` como del `zm_montecalo.ff` desplegado.
- La copia versionada de `.map` y `model_export/` está en el repo con las mismas rutas relativas. Antes de commitear, copiar de la raíz de BO3 al repo; tras un pull, copiar del repo a la raíz de BO3.
- Tras modificar `.XMODEL_BIN` (por ejemplo con `cut_barriers.py`), sincronizar `model_export/zm_montecalo/` hacia `BO3_ROOT` y restaurar desde `HEAD` los modelos sin cambios reales para no ensuciar el diff.
- **Prefabs propios:** van en `map_source/_prefabs/zm_montecalo/` del repo y `-SyncMap ToBO3` los copia a la raíz de BO3; sin esa copia, las ventanas de zombis desaparecen al compilar.
- Nunca borrar ni mover los originales de la raíz de BO3.
- Nadie más toca el .map mientras uno lo edita (sus conflictos no se pueden resolver).
- **Cada cambio de diseño del mapa actualiza la documentación** en el mismo commit: `docs/ESTADO_MAPA_RADIANT.md` (estado real del `.map`) y, si aplica, el GDD y `RADIANT_CHECKLIST.md`.
- `cod2map64.exe` debe lanzarse con la carpeta `bin` como directorio de trabajo; si no, el NavMesh no carga sus ajustes y sale casi vacío.
- No ejecutar `radiant_modtools.exe -ledSilent` de forma desatendida (muestra un diálogo modal *"Save?"* al terminar); entregar el comando al usuario ejecutándolo **desde `BO3_ROOT\bin` con ruta absoluta al `.map`**, indicando pulsar **No** al guardar y verificar que `LastWriteTime` de `share\raw\maps\zm\zm_montecalo.led` se ha actualizado antes de enlazar (en BO3 todas las entidades `light` salen del `.led`, no del `.d3dbsp`).

## Iluminación en Radiant (BO3 / SSI `zm_factory`)
- **`culling_cutoff` / `culling_falloff`:** en BO3 son el **tamaño mínimo proyectado en pantalla (píxeles)**, no distancia en pulgadas. Valores altos (p. ej. `3000/3500`) apagan las luces lejanas y las encienden solo al acercarse, creando el efecto de «luz siguiendo al jugador». En luces exteriores y principales, **omitir ambas claves** (como en `zm_giant_light.map`).
- **Calibración nocturna `zm_factory`:** usar siempre `falloffdistance "12"` y `bulbRadius "0.01"` (valores mayores aplanan la atenuación y queman reflejos en asfalto húmedo). Mantener `stops` en rango nocturno (`8.5` rellenos altos, `8.8–9.6` focos/interior, `10.5` farolas altas) y evitar solapar múltiples `PRIMARY_OMNI` sin sombras en un mismo punto.
- **Bitmask oficial `spawnflags` y `PRIMARY_SPOT`:** `66` = OMNI+FALLOFF con sombras, `82` = OMNI+FALLOFF sin sombras, `68` = SPOT+FALLOFF con sombras, `84` = SPOT+FALLOFF sin sombras. En `PRIMARY_SPOT`, **omitir `"angles"`** apunta recto hacia abajo (`-Z`); `"angles" "90 0 0"` apunta en horizontal.
- **Sincronización de `worldspawn` y `volume_sun`:** `zm_usermap.gsc` llama a `util::set_lighting_state( 1 )` (estado 2 → `ssi2`), así que `volume_sun` debe fijar `ssi` y `ssi1`..`ssi4` a `"zm_factory"`. En `worldspawn`, no dejar `"wsi" "default_day"` y mantener acotada la autoexposición nocturna (`evauto 1`, `evmin 2.5`, `evmax 3.5`, `evcmp 2.5`).
- **Sombras interiores, conos suaves y luminarias emisivas:** en `PRIMARY_SPOT` interiores y de fachada pegadas a muros usar siempre sombras reales (`spawnflags 68`, `PRIMARY_NOSHADOWMAP "0"`), `superellipse "0.2 1 0.2 1"`, `far_edge "0.45"`, `fov_outer <= 115` y emparejar cada luz 1:1 con una luminaria emisiva visible (`mc_env_foco_led_on` o plafón con `mc_mat_farola_led_on`).
- **Orden obligatorio antes de linkear:** `tools/build_and_deploy.ps1` **no** ejecuta `radiant_modtools.exe -ledSilent`. Tras cualquier cambio de luces, cielo o exposición, ejecutar primero `-ledSilent +low +localprobes` desde `BO3_ROOT\bin` con ruta absoluta (pulsando **No** al guardar) para regenerar `.led` y la `reflection_probe`, comprobar la fecha del `.led` y después ejecutar `-Link`. Lo mismo tras añadir o quitar volúmenes de niebla o exposición (`volume_worldfog`, `volume_litfog`, `volume_exposure`): también salen del `.led`.

## Flujo de ramas
- Antes de abrir un PR a `main`, hacer `git fetch` y fusionar `origin/main` en la rama; ante conflictos de scripts, conservar la versión más completa de `main` y aplicar encima el renombrado.
- Los comandos git que escriben en `.git` (`checkout`, `merge`, `commit`, `push`, `fetch`), `gh` CLI, `blender.exe` y los scripts que escriben en `BO3_ROOT` requieren `BypassSandbox: true`.
- Comprobar `git branch --show-current` antes de trabajar: la rama puede haber cambiado.
