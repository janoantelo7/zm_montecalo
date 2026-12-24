# Estado rápido — `zm_montecalo`

> Resumen vivo para arrancar hilos nuevos sin leer los 85 KB de documentación completa.
> **Actualizado:** 2026-12-24 (mejoras de *The Giant* en scripts, sonido y mapa, y clips diagonales sin muros invisibles; sin probar en partida).

## Qué está hecho
- **Pianos, meta y parrilla como decals de pintura (`01_Pianos`, `tools/entorno/place_kerbs.py`):** **278 brushes `mesh` *deferred decal*** (`t7_decal_signage_street_lines_white`, `Signage - Old`) conformados sobre `01_Suelo_Jugable`: **213 franjas azul/blanco** de los 13 pianos + **16 cuadros blancos de meta** + **parrilla real de 3 carriles** (15 cajones escalonados en `⊓`, P1–P15).
- **Cabina PaP y teletransporte estilo Kino (`12_Cabina_PaP`, `gen_pap_cabin.py` + `gen_pap_clock.py`, `_zm_montecalo_teleporter.gsc`):** Cabina encima del tejado oeste del Bar con ventanales abiertos (`clip_player`), **Pack-a-Punch**, **reloj analógico 3D** con aguja roja y tictac últimos 10 s, y doble enlace tras `power_on` (carpa oeste → Bar NO → viaje 35 s → vuelta al Bar).
- **Puente peatonal oxidado (`02_Edificios`, `gen_bridge.py`):** acero oxidado fiel a la foto real con compuertas eléctricas `bridge_power_gate` (`power_on`) y clips metálicos.
- **Boxes viejos del Paddock (`gen_paddock_tents.py` + `place_box_crates.py`):** 4 carpas de lona vieja remendada + cajas viejas en el extremo oeste (`mc_env_box_crates`). **Texturas `mc_img_box_*` fuera de Git: generarlas en cada PC.**
- **Fondo real con LiDAR PNOA 2024 (`14_Fondo_Real`, `extract_lidar_extras.py` + `gen_vista.py`):** relieve con **ortocolor RGB real a 1 m** (`mc_img_vista_terrain_c.tif`, regenerado por `build_and_deploy.ps1`, iluminado para noche `zm_factory`), 4.476 árboles en planos, nacional real, 104 `albizia` y **260 arbustos nativos** en posiciones reales del LiDAR alrededor del perímetro.
- **Bar remodelado, deterioro y plaquetas rotas (`05_Interior_Bar`, `gen_bar_interior.py` + `gen_bar_textures.py` + `gen_start_zone_props.py`):** damero y mural envejecidos, falso techo 60×60 con 6 huecos rotos y tuberías en el plenum, **suciedad apocalíptica 5×5 *feathered*** (`water_stain_01/04`, manchas de suelo, tablones/basura sin colisión), **plaquetas rotas con mortero y cascotes 3D** en Bar (5 zonas) y Baño (3 recortes reales), 22 decals de sangre, barra en L, Quick Revive, Puerta 8 y neumáticos de `start_zone` pegados a barrera/esparcidos en parrilla.
- **Ambientación completa estilo *The Giant* (`14_Ambientacion` + `07_Iluminacion`, probada in-game):**
  - Base (`place_ambientacion.py`): neumáticos tumbados, 3 bidones ardiendo, hoguera SO, garrafas y botellas rotas.
  - **Gran hoguera del Paddock (`place_tyre_pyre.py`, `_zm_montecalo_tyre_pyre.csc`)** y **barrera azul saltable** al oeste de los boxes (`JUMPABLE` en `gen_fase1_clips.py`): compiladas, **falta verlas en partida** (`RADIANT_CHECKLIST.md`).
  - **Fase 1 (`place_giant_f1.py`):** 199 `mesh` decals (65 cintas curvas de goma/frenada de 2 ruedas en los 13 ápices/meta/carretera, grietas, blends de grava/barro/papeles, 8 drenajes, 6 bandas de precaución, 35 decals de zócalo/moho/escorrentías en fachadas del Bar y casetas de perks, 4 micro-historias de huellas de sangre) + **19 `misc_volume_decal`** en esquinas, pilares, fuego y barricadas.
  - **Fase 2 (`place_giant_f2.py`):** 138 props 3D sin estorbar *training* (69 micro-escombros, 14 cristales rotos, 22 madera/palés/sacos, 20 bajantes/conductos/cajas eléctricas/tablón en muros, 5 muebles de taller oxidados en boxes y 8 tramos de alambre de espino `p7_barbed_wire`).
  - **Fase 3 (`place_giant_f3.py`, `_zm_montecalo_fx.gsc`, `.zone`):** 33 FX ambientales (5 goteras con física en huecos del falso techo del Bar/Baño, polvo bajo plafones/focos, chispas en electricidad/puente/farolas, parpadeo cálido en bidones/hoguera, brasas, ceniza y humo) + 15 **FXAnim** (10 papeles al viento, 4 cadenas colgando, 1 cable chispeando).
  - **Fase 4 (`place_giant_f4.py`):** +12 `reflection_probe` locales rectangulares (`17` en total: Bar, Baño, Cabina PaP, carpas de Boxes y 7 sectores exteriores), horneadas con `-ledSilent +low +localprobes`.
  - **Fase 5 (`place_giant_f5.py`, capa `15_Mejoras_Giant`, SIN PROBAR):** reaparición por zona, secretos, 4 armas de pared, `chest_carretera`, trampa de fuego en la puerta 6, megafonía, sonido, reverberación (la niebla se quitó: tapaba la pista), y 5 farolas y las 5 perks que se encienden con la electricidad. **Se ejecuta la última.** Pruebas: `RADIANT_CHECKLIST.md` §14c.
- **Terreno, charcos, vallas y Fase 2–3 (`01–11`, `03_Barreras`, `04_Charcos_FX`):** 180 Terrain Patches 17×17, carretera NO, valla de madera a 112 u. + 3 barricadas sur integradas, `mc_env_fence_low` con **barrera azul corrugada paralela** en ambos tramos y en el lado interior de la valla sur (`valla_sur_interior`), 5 zonas + `pap_cabin_zone`, 7 puertas, perks en casetas, 19 farolas + 7 focos, karts, **3 Copas Pistón** (oro, plata y bronce; sustituyen a los Cristales, `create_piston_cup.py`, **sin probar en partida**), trampa eléctrica en la chicane (la torreta automática y el Taller de Boxes se retiraron el 24-dic), Trials, extracción y `.mkv`.

- **Easter Egg "Gran Premio" (issue #39, `15_Easter_Egg`, `gen_eegg_gran_premio.py`):** 3 semáforos, Desafíos, trampa eléctrica de la chicane, El Piloto reforzado y Thundergun en los aseos. Compila y enlaza junto a las mejoras de *The Giant*; **sin probar en partida**. Guía: `docs/EASTER_EGG.md`.

- **Diálogos de los personajes (24-dic, sin probar en partida):** 1.259 frases de Der Eisendrache en castellano para Dempsey, Nikolai, Richtofen y Takeo. `-Link` las saca del juego instalado (`tools/sonido/extract_player_vox.py`, necesita `ffmpeg`); los audios no van a Git (`RADIANT_CHECKLIST.md` §14d).

## Qué falta / siguiente paso
- **Compilar, iluminar, enlazar y probar las mejoras de *The Giant*** (§14c). Aplazado: más ventanas, prefabs y FPS.
- **Mini-jefe "El Piloto" (issue #61, PR #62, `feature/modelo-piloto-kart`):** modelos propios de kart y piloto con huesos y 11 animaciones, generados en cada PC (`tools/blender/gen_kart_boss.py`) y reproducidas en el cliente (`_zm_montecalo_kart_boss.csc`). **Probado in-game el 24-dic. El PR #62 lleva también todo lo demás del 24-dic; falta probarlo y fusionarlo** (`RADIANT_CHECKLIST.md` §9).
- **Probar en partida completa** las mecánicas de Fase 3 y el Easter Egg, y opcionalmente sustituir `p7_clipboard_01_wpaper` (aviso no fatal de `physpreset`).

## Reglas de ahorro de contexto para este repo
0. **Si alguien habla de «la curva 5»**, la numeración y sus coordenadas están en `docs/CURVAS.md`.
1. **Lee primero este `ESTADO.md`**; abre `docs/ESTADO_MAPA_RADIANT.md`, `RADIANT_CHECKLIST.md` o `gdd_montecalo_zombies_bo3.md` solo si la tarea toca esa parte.
2. **No leas `map_source/zm/zm_montecalo.map` entero** (pesa >6 MB): usa los generadores en `tools/` o busca por bloque/GUID.
3. **Para revisar cambios recientes**, usa `git log -n 10 --oneline` y `git diff <commit>..HEAD` en lugar de auditar el repo completo.
