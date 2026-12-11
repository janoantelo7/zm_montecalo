---
description: Reglas y restricciones técnicas para el desarrollo del mapa zm_moontecalo en Call of Duty Black Ops III Mod Tools.
---

# Reglas del Proyecto `zm_moontecalo` (BO3 Mod Tools)

## Compilador GSC / CSC (Treyarch T7)
- **Prohibido el operador ternario (`? :`)** en archivos `.gsc` y `.csc`: el compilador de BO3 no lo soporta y falla con `syntax error, unexpected TOKEN_CONDITIONAL`. Usar siempre bloques `if / else` estándar.
- Antes de dar por terminado un cambio en `.gsc` o `.csc`, comprobar que no exista ningún `? :` en `scripts/zm/`.

## Integración de Scripts y Radiant
- Todo nuevo módulo `.gsc` o `.csc` añadido en `scripts/zm/` debe registrarse con `scriptparsetree,scripts/zm/<archivo>` en `zone_source/zm_moontecalo.zone`.
- Las inicializaciones en `scripts/zm/zm_moontecalo.gsc` deben respetar el orden de carga de Treyarch respecto a `zm_usermap::main()` y `zm_zonemgr::manage_zones()`.
- Cuando se añada o modifique algún `targetname`, `script_flag` o tipo de entidad requerido en Radiant, actualizar `RADIANT_CHECKLIST.md`.

## Git y Artefactos de Compilación
- Nunca hacer `git add` ni subir artefactos generados por el Linker o compilador (`zone/`, `zone_source/all/`, `zone_source/loc/`, `zone_source/english/`, `english/`, `*.ff`, `*.xpak`, `*.ipak`, `*.sabl`, `*.sabs`, `*.d3dbsp`, `share/`) ni assets pesados sin procesar (`*.blend*`, `*.fbx`, `*.psd`, `*.wav`, etc.).
- Los commits en este repositorio se firman mediante SSH (`ssh-agent`).
