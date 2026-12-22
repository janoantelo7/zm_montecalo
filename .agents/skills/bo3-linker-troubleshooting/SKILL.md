---
name: bo3-linker-troubleshooting
description: >-
  Use this skill when diagnosing or fixing Call of Duty: Black Ops III Mod Tools
  Launcher, Linker (`linker_modtools.exe`), `cod2map64.exe`, `gdtdb.exe`, GSC/CSC
  compilation, `snd_convert.exe` sound alias errors, or BO3 Zombies loading screen
  (`.mkv` / `previewimage.png` / `workshop.json`) crashes and black screens.
---

# BO3 Mod Tools Linker, Sound & Loading Screen Troubleshooting

Procedimiento verificado en `zm_montecalo` para resolver errores de compilación, enlace y carga en Windows.

## 1. Error `syntax error, unexpected TOKEN_CONDITIONAL` y errores GSC/CSC
- **Prohibido el ternario (`? :`)** en `scripts/zm/*.gsc` y `scripts/zm/*.csc`: sustituir siempre por `if / else`.
- **`Dev only calls must be wrapped in a devblock /#...#/`:** envolver cualquier `PrintLn(...)` en `/# ... #/`.
- **`Unresolved external ... with 5 parameters` en `.csc`:** sustituir `Earthquake( localClient, scale, dur, pos, rad )` por `GetLocalPlayer( localClient ) Earthquake( scale, dur, pos, rad )`.

## 2. Error `unable to load file 'sound/zone//<map>.all.alias.sz'` (y `.english.alias.sz`)
Causa confirmada en el PC de Álvaro (20-dic-2026, cultura `es-ES`): el Linker lanza `<BO3_ROOT>\sound\snd_convert.exe pc usermaps\<map> usermaps\<map> zone_source usermaps\<map> all <map>` (y otra vez con el idioma). Es una herramienta .NET que, con **coma decimal**, sale con código 1 sin escribir nada ni avisar. El Linker termina con código `2000000` (múltiplo de 1000, por eso antes se tomaba por "aviso") y el error solo aparece en `zone_source\all\assetinfo\<map>.errorlog`. El `.szc` **no** es la causa (se probó con un JSON corregido y falla igual).

1. **Solución automática (recomendada):** `tools/build_and_deploy.ps1 -Link` ejecuta antes `Invoke-SoundPrebuild`, que carga `snd_convert.exe` en un `powershell.exe` aparte con `InvariantCulture` y genera `usermaps\<map>\sound\zone\*.sz`. El Linker reutiliza esos `.sz` aunque su propia llamada vuelva a fallar. Después de cada idioma, `Test-LinkerErrorLogs` lee los `.errorlog` y corta el build si hay errores de alias.
   - **`snd_convert` colgado o con `NullReferenceException` (fallo transitorio de la herramienta):** `-Link` lo corta a los 180 s y lo reintenta hasta 3 veces (`-SndConvertTimeoutSec`, `-SndConvertRetries`). Durante el Linker también cierra el `snd_convert.exe` interno si se cuelga (los `.sz` ya están precompilados) y, si aun así fallan los alias, repite sonido + Linker una vez.
   - **WAV procedurales:** se regeneran si faltan o si cambia el script generador (huella `<generador>.stamp` en `<BO3_ROOT>\sound_assets\<map>\`).
2. **Solución manual (si se enlaza desde el Launcher):** `Win + R` → `intl.cpl` → **Configuración adicional…** → **Números** → **Símbolo decimal** a `.` → **Aplicar** → relinkear.
3. **Verificar `.zone` y `.szc`:** `zone_source/<map>.zone` debe contener `sound,<map>` y `sound/zoneconfig/<map>.szc` apuntar a `user_aliases.csv` y `ambient_mod.csv` (rutas relativas a `<BO3_ROOT>\share\raw\sound\aliases\` y `...\ambients\`). `sound/zone/` está en `.gitignore`.

## 3. Juego en español (`Could not find zone 'es_<map>'`) y carpeta `455130` separada
- **Zona en español:** el Launcher solo enlaza `en_<map>`. Usar `tools/build_and_deploy.ps1 -Link -Deploy -Launch` o manualmente:
  ```powershell
  & "E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III 455130\bin\linker_modtools.exe" -language spanish -modsource zm_montecalo
  ```
- **Mod Tools (`455130`) separado del juego base:** si **Run** se queda colgado buscando `BlackOps3.exe` en `Call of Duty Black Ops III 455130\`, copiar `zone\*` a `E:\SteamLibrary\steamapps\common\Call of Duty Black Ops III\usermaps\zm_montecalo\zone\` y lanzar `BlackOps3.exe` desde ahí (`build_and_deploy.ps1 -Deploy -Launch`).

## 4. Cierre silencioso al cargar mapa por GDT, imágenes o XModels
- **`ERROR: mismatch Image Format 'compressed'` / `there is no techset for surface`:** en `image.gdf` para texturas con alfa (`lit_alphatest`), usar `"compressionMethod" "compressed high color"` (nunca `"compressed"`).
- **`Vertex normal is 0` / `bad static model`:** limpiar caras degeneradas (`dissolve_degenerate`, `calc_area() < 1e-4`), vértices huérfanos y ejecutar `bm.normal_update()` antes de exportar `.XMODEL_BIN`.
- **`gdtdb.exe` `Duplicate asset`:** borrar cualquier copia de `zm_montecalo_assets.gdt` en `BO3_ROOT\source_data\` (dejar solo la del repo `usermaps/zm_montecalo/source_data/`).

## 5. Pantalla de carga Zombies (`_load.mkv`, `previewimage.png`, `workshop.json`) y crash `0xC0000005`
- **Reparto real en BO3 Zombies (`zm_*`):**
  - `zone/previewimage.png` (`600×340` 24-bit RGB) + `zone/workshop.json` → tarjeta en **Zombies → Cambiar mapa** (usar `.\tools\build_and_deploy.ps1 -LaunchMenu` para probarla; `+devmap` se salta el menú).
  - `zone/video/<mapa>_load.mkv` → vídeo de carga al entrar en partida (se reproduce tanto desde el menú como con `+devmap`; `loadingimage.png` solo la usa Multijugador).
- **Causa del cierre inmediato (`0xC0000005` en `H264 → NV12`):** `ffmpeg` moderno (`Lavf63`) y versiones nuevas de HandBrake escriben elementos Matroska v4 (`CRC32 0xBF` en `Info`/`Tracks`/`Cluster`, `Colour 0x55B0`, `FlagInterlaced=2`, `MaxBlockAdditionID 0x55EE`, `TrackUID` de 8 bytes y sin `DisplayWidth/Height`) que rompen el demuxer 2015 de BO3.
- **Regeneración validada:** ejecutar `python tools/entorno/gen_loading_screen.py <imagen_origen>` (genera PNGs 24-bit RGB sin alfa, codifica `H.264 Main@4.0` `1920×1080` `30 fps` `yuv420p` `bt709` sin audio ni VBV/`-maxrate`, y remuxa a estructura EBML `Lavf57` limpia sin `CRC32` ni `Colour`, con `FlagInterlaced=0`, `DisplayW/H` explícitos y `TrackUID=1`), y desplegar con `.\tools\build_and_deploy.ps1 -Deploy`.

## 6. Avisos `code 1000` / `3000` del Linker, xmodels nativos y limpieza de Git
- **`linker_modtools.exe` código `1000` / `3000`:** avisos no fatales (los `.ff`/`.xpak` se generan correctamente; `build_and_deploy.ps1` ya los trata como aviso). Si aparece `Found N bad bulletmeshes`, revisar `zone_source/all/assetinfo/<mapa>_bulletreport.csv` (esperable en props custom de alta densidad como `mc_prop_kart_*`).
- **XModels nativos a evitar (fallan en `cod2map64` o en el Linker):**
  - `p7_cai_hazard_cone_worn`: falla en el Linker con `ERROR: 'safety_cone' is not a valid physpreset asset` → usar `p7_tire_rubber_worn` o `p7_cinder_block`.
  - `p7_barricade_metal_gate_01`, `p7_light_working_led_flood_01`, `p7_barrel_crash_01`, `p7_debris_wood_plank_old_splintered_64/96`, `p7_light_fluorescent_subway_01_glass_broken_01` y `p7_foliage_leaves_dead_*` → usar `p7_foliage_leaves_ivy_dead_128x64`/`_32x16`, `p7_barricade_concrete_modular_01`, `p7_debris_wood_plank_old_64/96`, `p7_light_fluorescent_subway_01` o luminarias emisivas `mc_env_foco_led_on`.
- **Calibración de iluminación (`zm_factory`):** consultar la skill dedicada `bo3-radiant-lighting`.
- **Limpieza de Git:** comprobar con `git status` que `zone/`, `zone_source/all/`, `zone_source/loc/`, `zone_source/english/`, `zone_source/spanish/`, `english/`, `spanish/` y `sound/zone/` sigan ignoradas en `.gitignore`.
