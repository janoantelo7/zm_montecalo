---
description: Reglas y restricciones técnicas para el desarrollo del mapa zm_montecalo en Call of Duty Black Ops III Mod Tools.
---

# Reglas del Proyecto `zm_montecalo` (BO3 Mod Tools)

## Compilador GSC / CSC (Treyarch T7)
- **Prohibido el operador ternario (`? :`)** en archivos `.gsc` y `.csc`: el compilador de BO3 no lo soporta y falla con `syntax error, unexpected TOKEN_CONDITIONAL`. Usar siempre bloques `if / else` estándar.
- **Llamadas *dev-only* siempre en `/# ... #/`:** funciones como `PrintLn(...)` en `.gsc`/`.csc` deben ir envueltas en bloques `/# ... #/`; fuera de ellos el juego aborta al cargar con `Dev only calls must be wrapped in a devblock /#...#/`.
- **`Earthquake` en cliente (`.csc`):** no existe como función global de 5 parámetros (`Unresolved external ... with 5 parameters`); invocarla siempre como método de 4 parámetros sobre el jugador local: `GetLocalPlayer( localClientNum ) Earthquake( scale, duration, origin, radius )`.
- Antes de dar por terminado un cambio en `.gsc` o `.csc`, comprobar que no exista ningún `? :` en `scripts/zm/`.

## Integración de Scripts y Radiant
- Todo nuevo módulo `.gsc` o `.csc` añadido en `scripts/zm/` debe registrarse con `scriptparsetree,scripts/zm/<archivo>` en `zone_source/zm_montecalo.zone`.
- Las inicializaciones en `scripts/zm/zm_montecalo.gsc` deben respetar el orden de carga de Treyarch respecto a `zm_usermap::main()` y `zm_zonemgr::manage_zones()`.
- Cuando se añada o modifique algún `targetname`, `script_flag` o tipo de entidad requerido en Radiant, actualizar `RADIANT_CHECKLIST.md`.
- **Assets custom vs. nativos de BO3:** Reservar las exportaciones de Blender (`MONTECALO.blend`) para el graybox del trazado y los elementos identificativos del circuito real de Montecalo (`https://maps.app.goo.gl/W8uqh5Huys8PSYg16`: Bar, carteles, puente, boxes/carpas). Para props genéricos estéticos (árboles, vegetación, neumáticos, farolas, mobiliario), usar siempre modelos y materiales nativos de BO3 Radiant.
- **Consistencia de nombre del mapa:** El nombre de la carpeta en `usermaps/<mapa>` debe coincidir exactamente con `zone_source/<mapa>.zone`, `scripts/zm/<mapa>.gsc/.csc`, `sound/zoneconfig/<mapa>.szc` y `map_source/zm/<mapa>.map`. No renombrar la carpeta sin planificar el renombrado de esos archivos (nota: la carpeta actual es `zm_montecalo` mientras los archivos base siguen como `zm_montecalo` hasta unificarlo).

## Git y Artefactos de Compilación
- Nunca hacer `git add` ni subir artefactos generados por el Linker o compilador (`zone/`, `zone_source/all/`, `zone_source/loc/`, `zone_source/english/`, `english/`, `*.ff`, `*.xpak`, `*.ipak`, `*.sabl`, `*.sabs`, `*.d3dbsp`, `share/`) ni assets pesados sin procesar (`*.blend*`, `*.fbx`, `*.psd`, `*.wav`, etc.).
- Los commits en este repositorio se firman mediante SSH (`ssh-agent`).
- Desarrollar cambios de pipeline o herramientas nuevas en ramas `feat/*` antes de fusionar a `main`.
- Si se renombra o mueve la carpeta raíz del proyecto en disco, abrir la nueva ruta como workspace en Antigravity para que la terminal (`run_command`) no apunte a la ruta antigua.

## Archivos fuera del repo (Radiant / GDT / modelos)
- Copia de trabajo (la que usan Radiant y el Linker), en la raíz de BO3: `map_source/zm/zm_montecalo.map`, `source_data/zm_montecalo_assets.gdt`, `model_export/zm_montecalo/`.
- La copia versionada está en el repo con las mismas rutas relativas. Antes de commitear, copiar de la raíz de BO3 al repo; tras un pull, copiar del repo a la raíz de BO3.
- Tras modificar `.XMODEL_BIN` (por ejemplo con `cut_barriers.py`), sincronizar `model_export/zm_montecalo/` hacia `BO3_ROOT` y restaurar desde `HEAD` los modelos sin cambios reales para no ensuciar el diff.
- Nunca borrar ni mover los originales de la raíz de BO3.
- Nadie más toca el .map mientras uno lo edita (sus conflictos no se pueden resolver).
- **Cada cambio de diseño del mapa actualiza la documentación** en el mismo commit: `docs/ESTADO_MAPA_RADIANT.md` (estado real del `.map`) y, si aplica, el GDD y `RADIANT_CHECKLIST.md`.
- `cod2map64.exe` debe lanzarse con la carpeta `bin` como directorio de trabajo; si no, el NavMesh no carga sus ajustes y sale casi vacío.
- No ejecutar `radiant_modtools.exe -ledSilent` de forma desatendida (muestra un diálogo modal *"Save?"* al terminar); entregar el comando al usuario indicando que pulse **No** al guardar.

## Flujo de ramas
- Antes de abrir un PR a `main`, hacer `git fetch` y fusionar `origin/main` en la rama; ante conflictos de scripts, conservar la versión más completa de `main` y aplicar encima el renombrado.
- Los comandos git que escriben en `.git` (checkout, merge, commit, push, fetch) requieren bypass del sandbox.
- Comprobar `git branch --show-current` antes de trabajar: la rama puede haber cambiado.
