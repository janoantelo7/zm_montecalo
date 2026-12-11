---
name: bo3-linker-troubleshooting
description: >-
  Use this skill when diagnosing or fixing Call of Duty: Black Ops III Mod Tools
  Launcher, Linker (`linker_modtools.exe`), GSC compilation, or `snd_convert.exe`
  sound alias errors (such as `unable to load file 'sound/zone//<map>.all.alias.sz'`).
---

# BO3 Mod Tools Linker & Sound Troubleshooting

Procedimiento verificado en `zm_moontecalo` para resolver errores de compilación y enlace en Windows.

## 1. Error `syntax error, unexpected TOKEN_CONDITIONAL` en `.gsc` / `.csc`
1. Buscar operadores ternarios (`? :`) en `scripts/zm/*.gsc` y `scripts/zm/*.csc`.
2. Reemplazarlos por bloques `if / else` estándar.

## 2. Error `unable to load file 'sound/zone//<map>.all.alias.sz'` (y `.english.alias.sz`)
Causa confirmada: `snd_convert.exe` falla silenciosamente durante el paso **Link** del Launcher y no genera los archivos `.sz`.

1. **Separador decimal de Windows (causa confirmada en equipos en español):**
   - Si Windows usa coma (`,`) como símbolo decimal, `snd_convert.exe` falla sin mostrar mensaje (se puede notar en logs como `0,660 sec`).
   - Solución: `Win + R` → `intl.cpl` → **Configuración adicional…** → **Números** → cambiar **Símbolo decimal** a `.` (y si miles es `.`, cambiarlo a espacio o `,`) → **Aplicar** → reiniciar el Launcher y volver a compilar con **Link**.
2. **Verificar `.zone` y `.szc`:**
   - Confirmar que `zone_source/<map>.zone` tenga `sound,<map>` (la doble barra `//` del log es formato interno normal de `linker_modtools.exe`).
   - Confirmar que `sound/zoneconfig/<map>.szc` exista y apunte a `user_aliases.csv` y `ambient_mod.csv` (no hace falta crear `sound/aliases/<map>.csv` si se usan los alias globales).
3. **Carpeta separada de Steam (`Call of Duty Black Ops III 455130`):**
   - Si el juego no arranca o no encuentra el mapa al pulsar **Run**, comprobar si Steam instaló los Mod Tools en `...\common\Call of Duty Black Ops III 455130` separado de `...\common\Call of Duty Black Ops III`. En ese caso, cerrar Steam, fusionar ambas carpetas y actualizar `"installdir"` en `steamapps/appmanifest_455130.acf`.

## 3. Limpieza de Git tras compilar
- Comprobar con `git status` que las carpetas generadas por el Linker (`zone_source/all/`, `zone_source/loc/`, `zone_source/english/`, `english/`, `sound/zone/`) estén ignoradas en `.gitignore` antes de hacer commit.
