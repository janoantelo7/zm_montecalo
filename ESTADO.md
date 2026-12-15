# Estado rápido — `zm_montecalo`

> Resumen vivo para arrancar hilos nuevos sin leer los 85 KB de documentación completa.
> **Actualizado:** 2026-12-15 (`main` tras PR #30 + iluminación nocturna y farolas reales).

## Qué está hecho y en `main`
- **Terreno y clips (`01_Suelo_Jugable`, `01_Colisiones_Clip`):** 128 Terrain Patches 17×17 suavizados (Issue #27) + 3840 clips de precisión.
- **Bar (`05_Interior_Bar`):** rediseño real (PR #29: barra en L, mural `mc_mat_bar_mural` con logo oficial, 2 TVs, mesas) + 3 LEDs de techo calibrados, foco `mc_env_foco_led_on` en muro norte y farol `p7_zm_der2_light_hurricane_lamp` en la repisa de bebidas.
- **Pianos (`01_Pianos`) y Cartel Vimianzo:** `mc_graybox_kerbs` visible (`place_kerbs.py`, `+3.5 u.`) y lona repuesta en `mc_bldg_cartel_cordon` (PR #29).
- **Césped, hormigón interior, karts y escalera Puerta 3 (`01_Infield`, `04_Entorno_Nativo`, PR #30):** `place_infield_surfaces.py` (césped + hormigón + 5 `mc_prop_kart_destroyed` con FX en `_zm_montecalo_fx.gsc`) y escalera metálica en Puerta 3 (`place_door3_stairs.py`, `debris_3` al pie).
- **Barreras y valla de madera (`03_Barreras`):** `mc_env_fence_wood_a/b/c` con texturas autogeneradas en `build_and_deploy.ps1`.
- **Fase 2 (`06_Fase2_Zonas`, `07_Iluminacion`):** 5 zonas, 7 escombros, 3 barricadas sur, perks, PaP (desbloqueado solo con electricidad, estilo Kino `34d62d1`). **Iluminación exterior 15-dic (`gen_farolas.py` + `gen_lighting.py`):** 14 farolas reales custom `mc_env_farola_on/off` (8 activas LED emisivo `9.9 stops` + 6 apagadas), 5 focos montados `mc_env_foco_led_on` (Bar/carpas), 2 postes `mc_env_foco_puente_on` (puente), 0 luces flotantes.
- **Fase 3 aplicada al `.map` (`09`, `10`, `11`):** Cristales de Éter + torre + compuerta PaP (`gen_fase3_1.py`), trampa chicane + terminal Trials (`gen_fase3_2.py`), extracción en helicóptero (`gen_fase3_3.py`).

## Qué falta / siguiente paso
- **Probar en partida** Fase 3.1, 3.2 y 3.3 (compilar/iluminar/linkear tras los últimos cambios de terreno y spawns).
- **Definir en papel** antes de picar código: diseño final de Zona 5 y pasos del Easter Egg (Cristales de Éter).

## Reglas de ahorro de contexto para este repo
1. **Lee primero este `ESTADO.md`**; abre `docs/ESTADO_MAPA_RADIANT.md`, `RADIANT_CHECKLIST.md` o `gdd_montecalo_zombies_bo3.md` solo si la tarea toca esa parte.
2. **No leas `map_source/zm/zm_montecalo.map` entero** (pesa 5.1 MB): usa los generadores en `tools/` o busca por bloque/GUID.
3. **Para revisar cambios recientes**, usa `git log -n 10 --oneline` y `git diff <commit>..HEAD` en lugar de auditar el repo completo.
