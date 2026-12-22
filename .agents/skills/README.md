# Skills de Blender (terceros) para modelar assets propios

Cuatro skills copiadas **sin modificar** de [arjun988/blender-skills](https://github.com/arjun988/blender-skills)
(commit `7b6c2b1`, licencia MIT, ver [`LICENSE-blender-skills`](LICENSE-blender-skills)). Claude Code las carga
solo cuando la tarea es de modelado (p. ej. el modelo propio del mini-jefe: piloto + kart oxidado).

| Skill | Para qué la usamos |
|-------|--------------------|
| `hard-surface/` | Kart, chasis, escape, barras: bloqueo, booleanas, biseles, normales ponderadas. |
| `uv-workflow/` | Costuras ocultas, densidad de téxel y empaquetado antes de texturizar. |
| `materials/` | Rangos PBR (metal oxidado, goma, tela del mono) y número máximo de materiales por asset. |
| `asset-optimization/` | Auditoría de tris, geometría suelta, transformaciones aplicadas y LODs antes de exportar. |

`references/` son las guías compartidas que esas skills enlazan (`../references/...`): pipeline, presupuestos de
polígonos, nombres, checklist de validación y cómo calcar una imagen de referencia.

## Blender MCP es opcional
Las skills dicen "via MCP": con [Blender MCP](https://github.com/ahujasid/blender-mcp) instalado en el PC de Álvaro,
Claude podría ejecutar los pasos dentro de Blender. **No hace falta**: sin MCP sirven como guía para escribir los
scripts `bpy` que generan los modelos (lo que ya hacemos en `tools/`). No se ha añadido ningún `.mcp.json` al repo.

## Lo que manda en BO3 (prioridad sobre estas skills)
- **Exportación, escala y GDT:** seguir `.agents/skills/blender-to-bo3/SKILL.md` y `BLENDER_TO_BO3.md`
  (1 u. Radiant = 1 pulgada, `pv_blender_cod`, `Scale = 0.0254` para no escalar dos veces). No se copió la skill
  `export-pipeline` del repo original porque está pensada para Unity/Unreal/Godot.
- **Materiales:** en BO3 los materiales se crean en APE/GDT (`source_data/zm_montecalo_assets.gdt`); de Blender solo
  salen la malla, las UV y las texturas `.tif`. Los valores PBR de `materials/` sirven para pintar esas texturas.
- **Nombres:** se mantienen los prefijos del proyecto (`mc_prop_*`, `mc_mat_*`, `mc_img_*`), no los `SM_`/`MAT_` de las skills.
- **Props genéricos:** siguen siendo assets nativos de BO3 (regla de `AGENTS.md`); estas skills son para assets propios.
