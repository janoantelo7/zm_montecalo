# Catálogo de Assets Nativos de BO3 Radiant (`zm_montecalo`)

Referencia rápida de modelos (`misc_model`) y materiales nativos **verificados en `gdt.db`** de esta instalación de Call of Duty: Black Ops III Mod Tools para vestir el circuito de Montecalo ([Google Maps](https://maps.app.goo.gl/W8uqh5Huys8PSYg16)) sin importar props genéricos desde Assetto Corsa.

## 1. Vegetación y Entorno (`000_Global/04_Entorno_Nativo`)

| Uso en Montecalo | Modelo nativo BO3 (`Models` en Radiant) | Notas |
| :--- | :--- | :--- |
| Árboles grandes (perímetro/bosque) | `p7_foliage_tree_albizia_tall_full_sway` | Con animación de viento (*sway*) y LODs nativos |
| Árboles medianos / claros | `p7_foliage_tree_olive_small_sway` / `p7_foliage_tree_olive_small` | Ideal para variar alturas y siluetas |
| Seto de la recta (`SETO_RECTA`) | `p7_foliage_hedge_box_128_48_60_sway` | Bloques de 128 u. de largo; duplicar con `Space` |
| Seto bajo / bordes | `p7_foliage_hedge_box_128_48_36_sway` / `p7_foliage_hedge_box_48_48_36_vibrant` | Variantes con verde más vivo |
| Arbusto redondo | `p7_foliage_hedge_round_48_48_36_vibrant` | Relleno junto al Bar y parking |

## 2. Neumáticos, Barreras y Circuito

| Uso en Montecalo | Modelo nativo BO3 (`Models` en Radiant) | Notas |
| :--- | :--- | :--- |
| Neumáticos apilables | `p7_tire_rubber_worn` | El origen está en el centro y el eje va en X: con ángulos `0 0 0` sale **de pie y medio enterrado**. Tumbado: pitch `90` y `+3.2` u. sobre el suelo; apilar cada `+6.4` u. Para muros enteros no colocarlos uno a uno (5.120 triángulos cada uno): `gen_tyre_stacks.py` hace pilas ligeras con su mismo material. |
| Guardarraíl metálico | `p7_road_guard_metal` | Sustituye `1WALL15` en bordes de pista |
| Barrera de hormigón | `p7_barricade_concrete_modular_01` | Muros de seguridad del paddock/chicanes y sellos permanentes (verificado con `cod2map64`) |

## 3. Materiales Nativos para Suelo Jugable (`000_Global/01_Suelo_Jugable`)

Usar sobre *Brushes* y *Terrain Patches* calcados encima de `000_Global/00_Graybox_Ref` para que el **NavMesh** de zombis funcione correctamente:

- **Asfalto de pista:** `t7_asphalt_damaged_dark_wet_nw`, `t7_asphalt_damaged_dark_wet`, `t7_asphalt_dirty_dark_desert`
- **Paddock / zona Bar:** `t7_concrete_floor_sealed_01_warm`, `t7_concrete_floor_sealed_01_warm_drk`
- **Césped interior:** `t7_grass_lawn_medium_small_green`, `t7_grass_lawn_medium_small_green_vibrant`, `t7_grass_crab_low_sparse_green`
- **Tierra / taludes:** `t7_dirt_grassy_forest_ground`, `t7_dirt_rocky_01_blend`

## 4. Mecánicas (Fase 3.2, verificados en `gdt.db` el 2026-12-13)

| Uso en Montecalo | Modelo nativo BO3 | Notas |
| :--- | :--- | :--- |
| Panel de la trampa eléctrica | `p7_electrical_box_tall_red` | Caja eléctrica alta roja, colisión propia (*Custom*) |
| Terminal de Desafíos (Trials) | `p7_cai_sign_inteactive_kiosk` | Kiosco interactivo, colisión propia. Ojo: el nombre real lleva la errata `inteactive` |
| Alternativa al terminal | `p7_zm_der2_teleporter_control_panel` | Panel del teletransporte de Der Riese, colisión propia |
| Arcos eléctricos de la trampa | `p7_fxp_electric_arc_03` / `p7_fxp_electric_arc_04` | Modelos de FX **sin colisión** (`_01` y `_02` sí tienen colisión LOD5: no usarlos en el pasillo) |

Para comprobar si un modelo existe y tiene colisión: buscar `<carpeta>\<modelo>_col.XMODEL_BIN` seguido de `Custom` en `gdtdb\gdt.db` (con `strings`; `sqlite3` no lo abre).
