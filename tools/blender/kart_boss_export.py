"""
kart_boss_export.py - lleva los modelos de "El Piloto" a BO3 (lo usa create_kart_pilot_boss.py --export).

Escribe en la raiz de BO3 los tres XMODEL_BIN (model_export/zm_montecalo/06_mini_jefe/) y las
texturas .tif (texture_assets/zm_montecalo/), y pone al dia los bloques de source_data/zm_montecalo_assets.gdt.
El kart se copia tambien al repo. El piloto y su cabeza NO se suben: derivan de la malla de zombi
que traen las Mod Tools, y cada PC los genera con la suya (tools/blender/gen_kart_boss.py).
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

SUB = "06_mini_jefe"
MODELS = ("mc_prop_kart_boss", "mc_char_kart_pilot_body", "mc_char_kart_pilot_head")
IN_REPO = ("mc_prop_kart_boss",)
SURFACE = {"body": "metal", "mech": "metal", "wheel": "rubber", "suit": "cloth", "chest": "flesh",
           "head": "flesh", "helmet": "plastic"}
# Los normales del uniforme salen de las Mod Tools y ya vienen con el verde hacia abajo (DirectX, lo que
# usa BO3); los pintados aqui van con el verde hacia arriba (Blender) y hay que invertirlo.
STOCK_NORMALS = ("suit", "chest")
EYES_HDR = 7                                    # brillo de los ojos (scaleRGB), igual que los LED de las farolas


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
    verts = [tuple(v.co) for v in me.vertices]
    mats = [m.name for m in me.materials]
    rel = os.path.join("model_export", "zm_montecalo", SUB, ob.name + ".XMODEL_BIN")
    for root in (BO3, REPO) if ob.name in IN_REPO else (BO3,):
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        write_xmodel_bin(os.path.join(root, rel), verts, tris, mats, ob.name)
    print("[EXPORT]", rel, len(verts), "verts", len(tris), "tris", mats)
    return mats


def export_textures(src):
    dst = os.path.join(BO3, "texture_assets", "zm_montecalo")
    os.makedirs(dst, exist_ok=True)
    for k in SURFACE:
        for s in "cgn":
            name = "mc_img_kartboss_%s_%s.tif" % (k, s)
            if s != "n" or k in STOCK_NORMALS:
                shutil.copyfile(os.path.join(src, name), os.path.join(dst, name))
                continue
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
            bpy.data.images.remove(im)
            bpy.data.images.remove(out)
    shutil.copyfile(os.path.join(src, "mc_img_kartboss_eyes_c.tif"), os.path.join(dst, "mc_img_kartboss_eyes_c.tif"))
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
    for k, surf in SURFACE.items():
        i = "mc_img_kartboss_" + k
        for s in "cng":
            new[i + "_" + s] = image(i + "_" + s, s)
        new["mc_mat_kartboss_" + k] = block("mc_mat_kartboss_" + k, "material.gdf", dict(
            base, colorMap=i + "_c", normalMap=i + "_n", cosinePowerMap=i + "_g", materialType="lit", surfaceType=surf))
    e = "mc_img_kartboss_eyes_c"
    new[e] = image(e, "c")
    new["mc_mat_kartboss_eyes"] = block("mc_mat_kartboss_eyes", "material.gdf", dict(
        base, colorMap=e, colorMap00=e, materialType="lit_emissive", scaleRGB=str(EYES_HDR), surfaceType="glass"))
    for m, mats in mats_of.items():
        new[m] = block(m, "xmodel.gdf", {
            "BulletCollisionLOD": "None", "ShadowLOD": "Auto", "dropLOD": "Auto",
            "filename": "zm_montecalo\\\\%s\\\\%s.XMODEL_BIN" % (SUB, m), "highLodDist": "0", "lodPresets": "custom",
            "numLods": "4", "autogenMediumLod": "1", "autogenMediumLodPercent": "50", "autogenLowLod": "1",
            "autogenLowLodPercent": "25", "autogenLowestLod": "1", "autogenLowestLodPercent": "10",
            "materials": "".join(x + "\\r\\n" for x in mats), "noCastShadow": "0", "scale": "1", "type": "rigid"})
    path = os.path.join(REPO, "source_data", "zm_montecalo_assets.gdt")
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for n, b in new.items():
        rx = re.compile(r'\t"%s" \( "[^"]+" \)\n\t\{\n.*?\n\t\}' % re.escape(n), re.S)
        if rx.search(s):
            s = rx.sub(lambda _: b, s, count=1)
        else:
            i = s.rindex("}")
            s = s[:i] + b + "\n" + s[i:]
    if s.replace("\n", nl) != raw:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(s.replace("\n", nl))
        print("[EXPORT] GDT actualizado:", len(new), "assets")


def export_all(objects, tex_dir):
    """Las texturas van al final: build_and_deploy.ps1 mira si faltan para saber si hay que regenerar."""
    update_gdt({o.name: export_model(o) for o in objects})
    export_textures(tex_dir)
