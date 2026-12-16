# Estado rápido — `zm_montecalo`

> Resumen vivo para arrancar hilos nuevos sin leer los 85 KB de documentación completa.
> **Actualizado:** 2026-12-16 (fusionadas `feature/zona-5-carretera` y `feature/reubicar-perks` en `main`).

## Qué está hecho
- **Terreno y clips (`01_Suelo_Jugable`, `01_Colisiones_Clip`):** 180 Terrain Patches 17×17 suavizados (`X -2672..2944`, `Y -2432..448`, talud arbolado norte-oeste) + skybox/volúmenes/`reflection_probe` ampliados + 3895 clips de barreras + 58 clips de carretera y bloqueos.
- **Carretera perimetral norte-oeste (`carretera_heli_zone`, `04_Entorno_Nativo`):** `tools/entorno/gen_north_road.py` + `north_road_geom.py`: calzada de asfalto húmedo (`mc_env_north_road`), arcenes (`mc_env_north_shoulder`), **pila altísima de 18 coches en 4 niveles (~6,2 m)** cerrando el extremo NE junto al Bar, **pila altísima de 87 troncos (~6,2 m, `mc_env_log_pile_west`, texturas `.tif` en `build_and_deploy.ps1`)** cerrando el extremo Oeste/SO, 4 coches abandonados junto a la valla y 67 árboles/arbustos en el talud exterior.
- **Bar (`05_Interior_Bar`):** rediseño real (PR #29: barra en L, mural `mc_mat_bar_mural` con logo oficial, 2 TVs, mesas) + 3 LEDs de techo calibrados, foco `mc_env_foco_led_on` en muro norte y farol `p7_zm_der2_light_hurricane_lamp` en la repisa de bebidas.
- **Pianos (`01_Pianos`) y Cartel Vimianzo:** `mc_graybox_kerbs` visible (`place_kerbs.py`, `+3.5 u.`) y lona repuesta en `mc_bldg_cartel_cordon` (PR #29). Documentados en GDD §3 y `RADIANT_CHECKLIST.md` §10b.
- **Césped, hormigón interior, karts y escalera Puerta 3 (`01_Infield`, `04_Entorno_Nativo`, PR #30):** `place_infield_surfaces.py` (césped + hormigón + 5 `mc_prop_kart_destroyed` con FX en `_zm_montecalo_fx.gsc`) y escalera metálica en Puerta 3 (`place_door3_stairs.py`, `debris_3` al pie).
- **Barreras y valla de madera (`03_Barreras`):** `mc_env_fence_wood_a/b/c` con texturas autogeneradas en `build_and_deploy.ps1`.
- **Fase 2 (`06_Fase2_Zonas`, `07_Iluminacion`):** 5 zonas sin fugas (`carretera_heli_zone` ampliada con 8 risers/3 perros), 7 escombros, 3 barricadas sur, perks **pegadas a paredes** (`move_perks.py`), PaP (estilo Kino `34d62d1`). **Iluminación exterior (`gen_farolas.py` + `gen_lighting.py`):** 17 farolas reales (`mc_env_farola_on/off`: 11 activas incl. 4 en carretera + 6 apagadas), 5 focos montados y 2 postes en puente, 0 luces flotantes.
- **Zona 5 por script (`_zm_montecalo_carretera.gsc`, sin linkear):** FX del estrellado/bengalas/polvo desde los `montecalo_fx_marker` (no hay que crear exploders), fuego de suelo que quema y aviso al abrir la puerta 6. Ver `RADIANT_CHECKLIST.md` §5b.
- **Fase 3 aplicada al `.map` (`09`, `10`, `11`):** Cristales de Éter + torre + compuerta PaP (`gen_fase3_1.py`), trampa chicane + terminal Trials (`gen_fase3_2.py`), extracción en helicóptero (`gen_fase3_3.py`, `yaw 170°`, 0 solapes).

## Qué falta / siguiente paso
- **Perks reubicadas:** sincronizar el `.map`, compilar (`-CompileMap`, NavMesh), iluminar y probar que se compran y que los zombis no se atascan.
- **Iluminar (`-ledSilent +low +localprobes`, pulsar No al guardar), linkear y probar en partida** la carretera norte-oeste, los dos bloqueos y Fase 3.
- **Definir en papel** antes de picar código: pasos finales del Easter Egg (Cristales de Éter).

## Reglas de ahorro de contexto para este repo
1. **Lee primero este `ESTADO.md`**; abre `docs/ESTADO_MAPA_RADIANT.md`, `RADIANT_CHECKLIST.md` o `gdd_montecalo_zombies_bo3.md` solo si la tarea toca esa parte.
2. **No leas `map_source/zm/zm_montecalo.map` entero** (pesa 5.1 MB): usa los generadores en `tools/` o busca por bloque/GUID.
3. **Para revisar cambios recientes**, usa `git log -n 10 --oneline` y `git diff <commit>..HEAD` en lugar de auditar el repo completo.
