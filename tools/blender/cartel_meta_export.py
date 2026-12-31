"""
cartel_meta_export.py - lleva a BO3 el cartel de meta (lo usa create_cartel_meta.py --export).

Escribe los XMODEL_BIN (repo y, si existe, raiz de BO3), sus bloques de source_data/zm_montecalo_assets.gdt y
tools/entorno/cartel_meta_piezas.json, donde place_cartel_meta.py lee el sitio de cada pieza.
Las texturas las hace tools/entorno/cartel_meta_texturas.py.
"""
import json
import os

import circuit_export as X

# Brillo de lo que emite luz (scaleRGB). Sin calibrar en partida: si quema, bajar; si no se lee, subir.
SCREEN_HDR = 2.5
LAMP_HDR = 0.9
FRAME = "mc_env_cartel_meta"
if not os.path.isdir(os.path.join(X.BO3, "model_export")):
    X.BO3 = X.REPO


def gdt(mats_of):
    new = {}
    base = {"glossSurfaceType": "<custom>", "materialCategory": "Geometry", "template": "material.template",
            "usage": "<not in editor>"}
    for k in ("trim", "panel"):
        i = "mc_img_meta_" + k
        for s in "cng":
            new[i + "_" + s] = X.image(i + "_" + s, s)
        new["mc_mat_meta_" + k] = X.block("mc_mat_meta_" + k, "material.gdf", dict(
            base, colorMap=i + "_c", normalMap=i + "_n", cosinePowerMap=i + "_g", materialType="lit", surfaceType="metal"))
    for i in ("mc_img_meta_panel_e", "mc_img_meta_screen_c", "mc_img_meta_screen_e"):
        new[i] = X.image(i, "c")
    for i in ("mc_img_meta_screen_c", "mc_img_meta_screen_e"):
        # Pantalla LED sin bajar resolucion ni filtrar bordes entre celdas
        new[i] = (new[i]
                  .replace('"clampU" "0"', '"clampU" "1"')
                  .replace('"clampV" "0"', '"clampV" "1"')
                  .replace('"doNotResize" "0"', '"doNotResize" "1"')
                  .replace('"noPicMip" "0"', '"noPicMip" "1"')
                  .replace('"streamable" "1"', '"streamable" "0"'))
    # lit_emissive usa waterRoughness como profundidad de paralaje layerDepth (0.1 por defecto),
    # que desplaza y recorta los LEDs y cifras al mirar de lado.
    for m, c, e, hdr, surf in (("mc_mat_meta_panel_on", "mc_img_meta_panel_c", "mc_img_meta_panel_e", LAMP_HDR, "metal"),
                               ("mc_mat_meta_screen", "mc_img_meta_screen_c", "mc_img_meta_screen_e", SCREEN_HDR, "glass")):
        new[m] = X.block(m, "material.gdf", dict(base, colorMap=c, colorMap00=e, emissiveFalloff="0",
                                                 materialType="lit_emissive", scaleRGB=str(hdr), surfaceType=surf,
                                                 waterRoughness="0"))
    for m, mats in mats_of.items():
        kv = {"BulletCollisionLOD": "None", "ShadowLOD": "Auto", "dropLOD": "Auto",
              "filename": "zm_montecalo\\\\05_entorno\\\\%s.XMODEL_BIN" % m, "highLodDist": "0", "lodPresets": "custom",
              "materials": "".join(x + "\\r\\n" for x in mats), "scale": "1", "type": "rigid",
              "noCastShadow": "0" if m.startswith(FRAME) and not m.endswith(("_foco", "_leds")) else "1"}
        if m == FRAME:
            kv.update(numLods="4", autogenMediumLod="1", autogenMediumLodPercent="50", autogenLowLod="1",
                      autogenLowLodPercent="25", autogenLowestLod="1", autogenLowestLodPercent="10")
        new[m] = X.block(m, "xmodel.gdf", kv)
    X.write_blocks(new, "mc_mat_flood_lens_off")


def export(parts, digits, at, cells):
    gdt({o.name: X.export_model(o) for o in parts + digits})
    path = os.path.join(X.REPO, "tools", "entorno", "cartel_meta_piezas.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"_nota": "Lo escribe create_cartel_meta.py --export. Posiciones en ejes del cartel (+X hacia los karts, z 0 en el asfalto).",
                   "encendidas": {k: list(v) for k, v in at.items()}, "cifras": cells}, fh, indent=1)
        fh.write("\n")
    print("[EXPORT]", path, len(cells), "cifras")
