---
name: bo3-linker-troubleshooting
description: >-
  Use this skill when diagnosing or fixing Call of Duty: Black Ops III Mod Tools
  Launcher, Linker (`linker_modtools.exe`), GSC compilation, or `snd_convert.exe`
  sound alias errors (such as `unable to load file 'sound/zone//<map>.all.alias.sz'`).
---

# BO3 Mod Tools Linker & Sound Troubleshooting

Procedimiento verificado en `zm_montecalo` para resolver errores de compilación y enlace en Windows.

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

## 3. Juego en español (`Could not find zone 'es_<map>'`) y botón `Run` colgado
- **Zona en español:** el Launcher enlaza solo inglés (`en_<map>`) por defecto. Si BO3 está en español, ejecutar manualmente:
  ```powershell
  & "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III 455130\bin\linker_modtools.exe" -language spanish -modsource zm_montecalo
  ```
- **Mod Tools (`455130`) separado del juego base:** si `Run` en el Launcher se queda colgado buscando `BlackOps3.exe` en `Call of Duty Black Ops III 455130\`, copiar `usermaps\zm_montecalo\zone\*` a `E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III\usermaps\zm_montecalo\zone\` y lanzar:
  ```powershell
  & "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III\BlackOps3.exe" +set fs_game zm_montecalo +devmap zm_montecalo
  ```

## 4. Cierre silencioso al cargar mapa / errores de Linker en XModels e imágenes
- **`ERROR: mismatch Image Format 'compressed'` / `there is no techset for surface`:** provoca cierre silencioso al cargar el mapa. En `image.gdf` para texturas con canal alfa (`lit_alphatest`), usar `"compressionMethod" "compressed high color"` (nunca `"compressed"`).
- **`Vertex normal is 0` / `bad static model`:** limpiar caras degeneradas (`dissolve_degenerate`, `calc_area() < 1e-4`), vértices huérfanos y ejecutar `bm.normal_update()` antes de exportar `.XMODEL_BIN`.

## 5. Limpieza de Git tras compilar
- Comprobar con `git status` que las carpetas generadas por el Linker (`zone_source/all/`, `zone_source/loc/`, `zone_source/english/`, `english/`, `sound/zone/`) estén ignoradas en `.gitignore` antes de hacer commit.

## 4. Error `Could not find zone 'es_zm_montecalo'` y arranque con carpeta `455130` separada
1. Si Black Ops III está en español, el Mod Tools Launcher solo enlaza `en_<mapa>`. Enlazar la zona española manualmente:
   ```powershell
   & "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III 455130\bin\linker_modtools.exe" -language spanish -modsource zm_montecalo
   ```
2. Si el Launcher se queda bloqueado al pulsar **Run** porque `BlackOps3.exe` está en `Call of Duty Black Ops III\` (y no en `Call of Duty Black Ops III 455130\`), copiar `zone\zm_montecalo.*`, `zone\es_zm_montecalo.*` y `zone\snd\` a `...\Call of Duty Black Ops III\usermaps\zm_montecalo\zone\` y lanzar:
   ```powershell
   & "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III\BlackOps3.exe" +set fs_game zm_montecalo +devmap zm_montecalo
   ```

## 5. Cierres silenciosos y errores de script al cargar el mapa
- **Cierre silencioso al entrar al mapa (`there is no techset for surface N` en el log del Linker):** revisar que ninguna textura con alfa use `"compressionMethod" "compressed"` en el GDT (usar `"compressed high color"`) y que ningún `.XMODEL_BIN` tenga `Vertex normal is 0`.
- **`Dev only calls must be wrapped in a devblock /#...#/`:** envolver cualquier `PrintLn(...)` en `/# ... #/`.
- **`Unresolved external ... with 5 parameters` en `.csc`:** sustituir `Earthquake( localClient, scale, dur, pos, rad )` por `GetLocalPlayer( localClient ) Earthquake( scale, dur, pos, rad )`.

## 6. Fase 2.5: Linker 3000, modelos nativos e iluminación
- **`linker_modtools.exe` código `3000`:** significa *"linked with warnings"* (no fatal; los `.ff` y `.XMODEL_BIN` se generan correctamente). `tools/build_and_deploy.ps1` ya lo trata como aviso.
- **Modelos nativos verificados en `cod2map64` + Linker:** usar `p7_barricade_concrete_modular_01`, `p7_light_metal_recessed_led` y `p7_zm_der_light_spot_base_plate`/`_frame`/`_housing`. Evitar `p7_barricade_metal_gate_01` y `p7_light_working_led_flood_01` (fallan en `cod2map64`).
- **Iluminación bajo `ssi = zm_factory` (`stops`):** en interiores con paredes claras (`core_plaster_light`), mantener `PRIMARY_SPOT` en `9.8–10.5` y `PRIMARY_OMNI` en `10.8–11.0` (valores `>= 12.4` sobreexponen la escena).
