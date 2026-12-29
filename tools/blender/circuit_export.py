"""
circuit_export.py - lleva a BO3 los modelos del kartodromo (lo usa create_circuit_props.py --export).

Escribe los XMODEL_BIN en la raiz de BO3 y en el repo (model_export/zm_montecalo/), las texturas .tif en
texture_assets/zm_montecalo/ (no van al repo) y pone al dia sus bloques de source_data/zm_montecalo_assets.gdt.
"""
import os
import re
import shutil
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BO3 = os.path.abspath(os.path.join(REPO, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "entorno"))
from xbin_write import write_xmodel_bin  # noqa: E402

MECH = ("mc_mech_watchtower", "mc_mech_watchtower_lamp", "mc_mech_watchtower_lamp_on")
LIT = ("circuit_trim", "circuit_signs")         # color + normal + gloss
LENS_HDR = 7                                    # scaleRGB, igual que los LED de las farolas
ANCHOR = "mc_env_farola_on"                     # los bloques nuevos van detras de este (menos conflictos que al final)


def folder(name):
    return "06_mecanicas" if name in MECH else "05_entorno"


def export_model(ob):
    me = ob.data
    me.calc_loop_triangles()
    nor = np.zeros(len(me.loops) * 3, dtype=np.float32)
    me.corner_normals.foreach_get("vector", nor)
    nor = nor.reshape(-1, 3).tolist()
    uv = me.uv_layers[0].data
    tris = []
    for t in me.loop_triangles:
        f = []
        for li in (t.loops[0], t.loops[2], t.loops[1]):         # BO3 enrolla las caras en sentido horario
            u, v = uv[li].uv
            f.append((me.loops[li].vertex_index, nor[li], (u, 1 - v)))
        tris.append((t.material_index, f))
    mats = [m.name for m in me.materials]
    rel = os.path.join("model_export", "zm_montecalo", folder(ob.name), ob.name + ".XMODEL_BIN")
    for root in (BO3, REPO):
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        write_xmodel_bin(os.path.join(root, rel), [tuple(v.co) for v in me.vertices], tris, mats, ob.name)
    print("[EXPORT]", rel, len(me.vertices), "verts", len(tris), "tris", mats)
    return mats


def export_textures(src):
    dst = os.path.join(BO3, "texture_assets", "zm_montecalo")
    os.makedirs(dst, exist_ok=True)
    for name in ["mc_img_%s_%s.tif" % (k, s) for k in LIT for s in "cgn"] + ["mc_img_flood_lens_%s_c.tif" % s for s in ("on", "off")]:
        if not name.endswith("_n.tif"):
            shutil.copyfile(os.path.join(src, name), os.path.join(dst, name))
            continue
        # pintados con el verde hacia arriba (Blender); BO3 usa DirectX (verde hacia abajo)
        im = bpy.data.images.load(os.path.join(src, name), check_existing=False)
        im.colorspace_settings.name = "Non-Color"
        px = np.zeros(im.size[0] * im.size[1] * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        px[1::4] = 1 - px[1::4]
        out = bpy.data.images.new("dx", im.size[0], im.size[1], alpha=False)
        out.colorspace_settings.name = "Non-Color"
        out.pixels.foreach_set(px)
        out.filepath_raw = os.path.join(dst, name)
        out.file_format = "TIFF"
        out.save()
    print("[EXPORT] texturas ->", dst)


def block(name, gdf, kv):
    return '\t"%s" ( "%s" )\n\t{\n%s\t}' % (name, gdf, "".join('\t\t"%s" "%s"\n' % x for x in sorted(kv.items())))


def image(name, kind):
    comp, core, sem = {"c": ("compressed no alpha", "sRGB3chAlpha", "diffuseMap"),
                       "n": ("compressed", "Normal", "normalMap"),
                       "g": ("compressed", "Linear1ch", "glossMap")}[kind]
    kv = {k: "0" for k in ("arabicUnsafe clampU clampV colorSRGB doNotResize forceStreaming fromAlpha germanUnsafe "
                           "himipStreaming japaneseUnsafe legallyApproved matureContent mipNorm noMipMaps noPicMip "
                           "premulAlpha").split()}
    kv.update(baseImage="texture_assets\\\\zm_montecalo\\\\%s.tif" % name, compressionMethod=comp, coreSemantic=core,
              glossVarianceScale="1", imageType="Texture", mipBase="1/1", mipMask="", mipMode="Average", semantic=sem,
              streamable="1", textureAtlasColumnCount="1", textureAtlasRowCount="1", type="image")
    return block(name, "image.gdf", kv)


def update_gdt(mats_of):
    new = {}
    base = {"glossSurfaceType": "<custom>", "materialCategory": "Geometry", "template": "material.template",
            "usage": "<not in editor>"}
    for k in LIT:
        i = "mc_img_" + k
        for s in "cng":
            new[i + "_" + s] = image(i + "_" + s, s)
        new["mc_mat_" + k] = block("mc_mat_" + k, "material.gdf", dict(
            base, colorMap=i + "_c", normalMap=i + "_n", cosinePowerMap=i + "_g", materialType="lit", surfaceType="metal"))
    for s in ("on", "off"):
        i, m = "mc_img_flood_lens_%s_c" % s, "mc_mat_flood_lens_" + s
        new[i] = image(i, "c")
        kv = dict(base, colorMap=i, materialType="lit", surfaceType="glass")
        if s == "on":
            kv.update(colorMap00=i, materialType="lit_emissive", scaleRGB=str(LENS_HDR))
        new[m] = block(m, "material.gdf", kv)
    for m, mats in mats_of.items():
        new[m] = block(m, "xmodel.gdf", {
            "BulletCollisionLOD": "None", "ShadowLOD": "Auto", "dropLOD": "Auto",
            "filename": "zm_montecalo\\\\%s\\\\%s.XMODEL_BIN" % (folder(m), m), "highLodDist": "0", "lodPresets": "custom",
            "numLods": "4", "autogenMediumLod": "1", "autogenMediumLodPercent": "50", "autogenLowLod": "1",
            "autogenLowLodPercent": "25", "autogenLowestLod": "1", "autogenLowestLodPercent": "10",
            "materials": "".join(x + "\\r\\n" for x in mats), "noCastShadow": "0", "scale": "1", "type": "rigid"})
    write_blocks(new)


def write_blocks(new, anchor=ANCHOR):
    """Crea o sustituye bloques {nombre: texto} del GDT; los nuevos van detras de `anchor`."""
    path = os.path.join(REPO, "source_data", "zm_montecalo_assets.gdt")
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")

    def find(n):
        return re.search(r'\t"%s" \( "[^"]+" \)\n\t\{\n.*?\n\t\}\n' % re.escape(n), s, re.S)
    pos = find(anchor).end()
    for n, b in new.items():
        m = find(n)
        if m:
            s = s[:m.start()] + b + "\n" + s[m.end():]
            pos = m.start() + len(b) + 1
        else:
            s = s[:pos] + b + "\n" + s[pos:]
            pos += len(b) + 1
    if s.replace("\n", nl) != raw:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(s.replace("\n", nl))
        print("[EXPORT] GDT actualizado:", len(new), "assets")


def export_all(objects, tex_dir):
    """Las texturas van al final: build_and_deploy.ps1 mira si faltan para saber si hay que regenerar."""
    update_gdt({o.name: export_model(o) for o in objects})
    export_textures(tex_dir)