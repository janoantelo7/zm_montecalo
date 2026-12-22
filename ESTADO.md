# Estado rápido — `zm_montecalo`

> Resumen vivo para arrancar hilos nuevos sin leer los 85 KB de documentación completa.
> **Actualizado:** 2026-12-22 (rama `feature/modelo-piloto-kart`: modelo propio del mini-jefe "El Piloto", sobre `main` con la Cabina PaP del PR #51).

## Qué está hecho
- **Cabina PaP y teletransporte estilo Kino (`12_Cabina_PaP`, `tools/pap_cabin/gen_pap_cabin.py` + `gen_pap_clock.py`, `_zm_montecalo_teleporter.gsc`):** Cabina encima del tejado oeste del Bar (`s 4..244, t 24..348, z 374..496`) con **ventanales abiertos** (`clip_player`), **Pack-a-Punch** (`2082.71, -983.36, 374`), **reloj analógico 3D** encima del PaP (`mc_prop_pap_clock_face` + aguja roja giratoria `mc_prop_pap_clock_hand`, tictac últimos 10 s), consola, monitores y 2 plafones LED `sf=68`. Sin `pap_gate`. **Doble enlace tras `power_on` (sin límite):** carpa oeste (`mc_bldg_box_west`) → receptor Bar NO → viaje 35 s (o salida rápida `mc_tp_exit_trigger`) → vuelta al Bar (`cooldown 45 s`). Zona `pap_cabin_zone` sin spawners.
- **Puente peatonal oxidado (`02_Edificios`, `tools/entorno/gen_bridge.py`):** recreado desde cero (`mc_bldg_bridge`, 13.722 verts, 7.008 tris) fiel a la foto real (pendiente `290 → 312 u.`, `2,03°`, `85,2–107 u.` libres bajo tablero), compuertas eléctricas `bridge_power_gate` en ambos extremos (`power_on`) y clips metálicos `metal_clip_catwalk`/`metal_clip` (PR #50).
- **Carpas del Paddock y electricidad (`raise_paddock_tents.py`, `gen_fase1_clips.py`):** `mc_bldg_box_west` y `mc_bldg_box_east` elevadas **+32 u.** (~111–115 u. libres, pies en el suelo), sin clips aéreos en sus pasillos (filtro `zmin <= gz + 45`, 33/49 clips) y **`power_switch`** movido dentro de `mc_bldg_box_east` pegado a la pared interior norte (`644.12, -975.03, 167.5`, `yaw 348.5`).
- **Terreno, charcos, FX y clips (`01_Suelo_Jugable`, `01_Colisiones_Clip`, `04_Charcos_FX`):** 180 Terrain Patches 17×17 + clips paramétricos del puente inclinado y barreras (`gen_fase1_clips.py`) + 58 clips de carretera norte-oeste + 61 decals, 84 líneas blancas, 41 microdetalles, 76 mechones, 4 `reflection_probe` locales y 34 `montecalo_ambient_fx`.
- **Bar remodelado y terraza (`05_Interior_Bar`, `gen_bar_interior.py` + `gen_start_zone_props.py`):** damero + mural al derecho, barra en L abierta (`148°`), plafones LED 1:1 con sombras `sf=68`, plaqueta blanca exterior descubierta, **spawns interiores**, aseos ampliados, Quick Revive en nicho norte, Puerta 8 (750 pts) y 45 props nativos.
- **Fase 2, Fase 3 y entorno (`06–11`, `03_Barreras`, `04_Entorno_Nativo`):** 5 zonas + `pap_cabin_zone`, 7 puertas comprables (1–6 y 8), 3 barricadas sur, perks en paredes, 17 farolas cálidas + 5 focos + 2 focos de puente, carretera NO, valla de madera, karts, Cristales, torre, trampa chicane, Trials, extracción y pantalla de carga `.mkv`.

## Qué falta / siguiente paso
- **Sonido del mapa (`main` + `fix/reintento-sonido-link`):** `-Link` precompila el sonido con cultura invariante y reintenta `snd_convert` (3 veces, 180 s máx.), regenerando los WAV del kart cuando cambia `gen_kart_engine.py`. Desde el Launcher, mantener el separador decimal en `.`.
- **Cabina PaP (`feat/pap-cabina-teletransporte`, PR #51, probado in-game):** listos ventanales abiertos (`clip_player`), enlace doble sin temporizador y reloj físico 3D con aguja giratoria y tictac. Pendiente opcional: sustituir los 2 portapapeles `p7_clipboard_01_wpaper` (aviso no fatal de `physpreset`).
- **Mini-jefe "El Piloto" (`feature/modelo-piloto-kart`):** modelos propios de kart, piloto sentado y cabeza con casco abierto (`tools/blender/gen_kart_boss.py`, se generan en cada PC). Enlazan sin errores; **falta verlos in-game** (`RADIANT_CHECKLIST.md` §9 explica cómo sacarlo en la ronda 2).
- **Probar en partida completa** las mecánicas de Fase 3 y definir los pasos finales del Easter Egg.

## Reglas de ahorro de contexto para este repo
1. **Lee primero este `ESTADO.md`**; abre `docs/ESTADO_MAPA_RADIANT.md`, `RADIANT_CHECKLIST.md` o `gdd_montecalo_zombies_bo3.md` solo si la tarea toca esa parte.
2. **No leas `map_source/zm/zm_montecalo.map` entero** (pesa >6 MB): usa los generadores en `tools/` o busca por bloque/GUID.
3. **Para revisar cambios recientes**, usa `git log -n 10 --oneline` y `git diff <commit>..HEAD` en lugar de auditar el repo completo.
