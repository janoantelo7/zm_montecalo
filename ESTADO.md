# Estado rápido — `zm_montecalo`

> Resumen vivo para arrancar hilos nuevos sin leer los 85 KB de documentación completa.
> **Actualizado:** 2026-12-18 (rama `feat/arte-bar-startzone` fusionada con `origin/main` PR #40: Bar remodelado + terraza + iluminación 1:1 + Quick Revive dentro + Puerta 8 + spawns interiores + charcos/FX/pantalla de carga).

## Qué está hecho
- **Terreno, charcos, FX y clips (`01_Suelo_Jugable`, `01_Colisiones_Clip`, `04_Charcos_FX`):** 180 Terrain Patches 17×17 + clips de barreras filtrando geometría subterránea (`gen_fase1_clips.py`) + 58 clips de carretera norte-oeste + 61 decals de charcos/aceite/erosión, 84 líneas blancas, 41 microdetalles, 76 mechones 3D en escapatorias, escena Z1, 4 `reflection_probe` locales y 34 `montecalo_ambient_fx` (`gen_road_puddles_fx.py`).
- **Bar remodelado y terraza (`05_Interior_Bar`, `gen_bar_interior.py` + `gen_start_zone_props.py`):** estética brote zombi; paredes interiores del salón principal en damero inclinado sin costuras (`mc_mat_bar_checker`) + mural `mc_mat_bar_mural` al derecho tras la barra en L abierta (`148°`, inglete exacto) y 2 TVs; plafones LED emisivos 1:1 (techo, mural, nicho QR y fluorescente del baño) + sombras reales `sf=68` en interior y fachada sur; suelo del Bar y toda la terraza sur descubierta en plaqueta blanca hasta barandilla oeste y valla diagonal; **spawn de jugadores dentro del Bar** (`info_player_start`, `player_respawn_point` y 8 `initial_spawn_points` en `s 110–175, t 65–215, z=223`); 3 accesos funcionales; aseos ampliados (`132 u.`) con lavabo y espejo; 45 props nativos con `Ground.z`.
- **Quick Revive, PaP y Puerta 8 (`06_Fase2_Zonas`, `09_Fase3_Mecanicas`):** **Quick Revive** en el nicho norte dentro del Bar (`2067.2, -818.7, 222.0`, `start_zone`); **Pack-a-Punch** en Paddock Central (`476, -1348`) con compuerta en anillo `pap_gate`. Nueva **Puerta 8** comprable por 750 pts (`enter_carretera_bar`, `start_zone` ↔ `carretera_heli_zone`).
- **Carretera perimetral norte-oeste (`carretera_heli_zone`, `04_Entorno_Nativo`):** asfalto húmedo, pila de 18 coches NE, pila de 87 troncos Oeste (`mc_env_log_pile_west`), 4 coches abandonados y 67 árboles/arbustos.
- **Pianos, césped, karts y valla de madera (`01_Pianos`, `01_Infield`, `03_Barreras`):** `mc_graybox_kerbs`, `mc_env_infield_grass/concrete`, 5 `mc_prop_kart_destroyed` con clips, escalera Puerta 3 y `mc_env_fence_wood_a/b/c` (con huecos 6 y 8).
- **Fase 2 y 3 (`06_Fase2_Zonas`, `07_Iluminacion`, `09–11`):** 5 zonas sin fugas, 8 puertas comprables, 3 barricadas sur, perks pegadas a paredes, 17 farolas cálidas (`mc_env_farola_on/off`), Cristales de Éter, torre, trampa chicane, Trials y extracción en helicóptero.
- **Pantalla de carga Zombies (`tools/entorno/gen_loading_screen.py` + `build_and_deploy.ps1 -LaunchMenu`):** `loadingimage.png`, `previewimage.png`, `workshop.json` y `zm_montecalo_load.mkv` (EBML `Lavf57` verificado in-game).

## Qué falta / siguiente paso
- **Tras fusionar `main`:** recompilar BSP (`-SyncMap ToBO3 -CompileMap`), re-hornear `.led` desde `BO3_ROOT\bin` (`-ledSilent +low +localprobes`, pulsar No) y enlazar (`-Link -Deploy`) para juntar las luces nuevas del Bar con las 4 `reflection_probe` y paleta cálida de PR #40.
- **Probar en partida completa** las mecánicas de Fase 3 (Cristales de Éter, trampa chicane, Desafíos y extracción en helicóptero) y definir los pasos finales del Easter Egg.

## Reglas de ahorro de contexto para este repo
1. **Lee primero este `ESTADO.md`**; abre `docs/ESTADO_MAPA_RADIANT.md`, `RADIANT_CHECKLIST.md` o `gdd_montecalo_zombies_bo3.md` solo si la tarea toca esa parte.
2. **No leas `map_source/zm/zm_montecalo.map` entero** (pesa >6 MB): usa los generadores en `tools/` o busca por bloque/GUID.
3. **Para revisar cambios recientes**, usa `git log -n 10 --oneline` y `git diff <commit>..HEAD` en lugar de auditar el repo completo.
