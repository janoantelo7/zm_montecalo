# Estado rápido — `zm_montecalo`

> Resumen vivo para arrancar hilos nuevos sin leer los 85 KB de documentación completa.
> **Actualizado:** 2026-12-18 (rama `feat/puente-oxidado`: puente peatonal recreado desde cero con deterioro/deformaciones + compuerta por electricidad sin puerta comprable, sobre `main` PR #40/#42).

## Qué está hecho
- **Puente peatonal oxidado (`02_Edificios`, `tools/entorno/gen_bridge.py`):** recreado desde cero (`mc_bldg_bridge`, 13.722 verts, 7.008 tris) fiel a la foto real (pendiente `290 → 312 u.`, `2,03°`, `85,2–107 u.` libres bajo tablero), peldaños abiertos, pilar central con marco de cartel vacío oxidado, patas auxiliares, malla fina oxidada (`lit_alphatest`) abombada y **aberturas laterales en ambos extremos con deformaciones** (barrotes curvados, tirantes partidos y malla rasgada). 4 `.tif` integrados en `build_and_deploy.ps1`.
- **Acceso al puente por electricidad (`_zm_montecalo_power.gsc`, `gen_fase2.py`):** eliminada la Puerta 7 comprable (`1500 pts`); ambos extremos (`u = -495` y `u = +488`) quedan cerrados por compuertas `mc_env_bridge_gate` (`bridge_power_gate` + `trigger_use` `bridge_power_hint`) que se hunden y activan `enter_paddock_from_bridge` al encender `power_on`.
- **Carpas del Paddock y electricidad (`raise_paddock_tents.py`, `gen_fase1_clips.py`):** `mc_bldg_box_west` y `mc_bldg_box_east` elevadas **+32 u.** (~111–115 u. libres, pies en el suelo), sin clips aéreos en sus pasillos (filtro `zmin <= gz + 45`, 33/49 clips) y **`power_switch`** movido dentro de `mc_bldg_box_east` pegado a la pared interior norte (`644.12, -975.03, 167.5`, `yaw 348.5`).
- **Terreno, charcos, FX y clips (`01_Suelo_Jugable`, `01_Colisiones_Clip`, `04_Charcos_FX`):** 180 Terrain Patches 17×17 + clips paramétricos del puente inclinado (10 brushes) y barreras (`gen_fase1_clips.py`) + 58 clips de carretera norte-oeste + 61 decals, 84 líneas blancas, 41 microdetalles, 76 mechones, 4 `reflection_probe` locales y 34 `montecalo_ambient_fx`.
- **Bar remodelado y terraza (`05_Interior_Bar`, `gen_bar_interior.py` + `gen_start_zone_props.py`):** damero + mural al derecho, barra en L abierta (`148°`), plafones LED 1:1 con sombras `sf=68`, plaqueta blanca exterior descubierta, **spawns interiores**, aseos ampliados, Quick Revive en nicho norte, PaP en Paddock (`pap_gate`), Puerta 8 (750 pts) y 45 props nativos.
- **Fase 2, Fase 3 y entorno (`06–11`, `03_Barreras`, `04_Entorno_Nativo`):** 5 zonas sin fugas, 7 puertas comprables (1–6 y 8), 3 barricadas sur, perks en paredes, 17 farolas cálidas + 5 focos + 2 focos de puente (`rail_z` ajustado a pendiente), carretera NO con coches/troncos, valla de madera, karts, Cristales, torre, trampa chicane, Trials, extracción y pantalla de carga `.mkv`.

## Qué falta / siguiente paso
- **Sonido del mapa (en `main`, probado in-game):** `snd_convert.exe` fallaba por la coma decimal (Windows `es-ES`); `-Link` precompila el sonido con cultura invariante. Desde el Launcher, poner el separador decimal en `.`. **Sin probar en Windows (`fix/reintento-sonido-link`):** `-Link` reintenta `snd_convert` (3 veces, 180 s máx.) si falla o se cuelga y regenera los WAV del kart cuando cambia `gen_kart_engine.py`.
- **Compilar y probar `feat/puente-oxidado`:** tras `build_and_deploy.ps1 -SyncMap FromBO3 -UpdateGdt -CompileMap`, re-hornear `.led` desde `BO3_ROOT\bin` (`-ledSilent +low +localprobes`, pulsar No), enlazar (`-Link -Deploy`) y verificar in-game el puente oxidado, las deformaciones en aberturas laterales, la colisión/NavMesh y el desbloqueo por `power_on` (ambos extremos).
- **Mini-jefe "El Piloto" (`feature/mini-boss-kart` + `feature/motor-kart-boss`, probado in-game):** zombi oculto con `mc_prop_kart_destroyed`, piloto con cabeza (`GetAttach*` + respaldo `c_zom_der_zombie_head1`) y brazos al frente (`ai_zombie_base_boardtear_aligned_m_1_hold`, `Z -26`), velocidad sprint `1.02` escalando `+0.005`/ronda hasta `1.10`, y sonido de motor 2T (WAV normalizados `0.88–0.95`, alias `98–100`). Listo para mergear.
- **Probar en partida completa** las mecánicas de Fase 3 y definir los pasos finales del Easter Egg.

## Reglas de ahorro de contexto para este repo
1. **Lee primero este `ESTADO.md`**; abre `docs/ESTADO_MAPA_RADIANT.md`, `RADIANT_CHECKLIST.md` o `gdd_montecalo_zombies_bo3.md` solo si la tarea toca esa parte.
2. **No leas `map_source/zm/zm_montecalo.map` entero** (pesa >6 MB): usa los generadores en `tools/` o busca por bloque/GUID.
3. **Para revisar cambios recientes**, usa `git log -n 10 --oneline` y `git diff <commit>..HEAD` en lugar de auditar el repo completo.
