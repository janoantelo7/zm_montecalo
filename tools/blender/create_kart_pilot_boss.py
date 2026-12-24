"""
create_kart_pilot_boss.py
=========================
Modelo propio del mini-jefe "El Piloto" (zombi en kart) de zm_montecalo.

Genera 2 modelos con huesos que comparten origen (suelo, centro del kart, +X = morro) y sus animaciones:
  * mc_prop_kart_boss    kart oxidado con motor y escape; giran las 4 ruedas, la direccion y el volante
  * mc_char_kart_pilot   piloto SENTADO con las manos en el volante y casco abierto
  * mc_xa_kart_*         marcha, curvas, golpe, embestida y muerte (ver kart_boss_anim.py)

El piloto parte del cuerpo de zombi que traen las Mod Tools (model_export/t7_characters/
zombies/zombies), posado por skinning: BO3 no tiene animaciones de ir sentado. La postura sentada es el
reposo del modelo nuevo, y las animaciones se calculan sobre ella. Sus texturas
se recolorean a mono verde oliva y se tapan las insignias del uniforme original.

Uso (PowerShell, desde la carpeta del repo):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" -b --python tools\\blender\\create_kart_pilot_boss.py -- --out <carpeta> --blend <ruta.blend>
Opciones: --quick (texturas a 1/4, para probar), --shots 123 (que vistas renderizar),
--export (escribe modelos, texturas y GDT para BO3; ver kart_boss_export.py y gen_kart_boss.py).
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BO3 = os.path.abspath(os.path.join(REPO, "..", ".."))
sys.path.insert(0, HERE)
import kart_boss_anim as A  # noqa: E402
import kart_boss_export as X  # noqa: E402
import kart_boss_mesh as K  # noqa: E402
import kart_boss_paint as T  # noqa: E402

ZOM = os.path.join(BO3, "model_export", "t7_characters", "zombies", "zombies")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


T.QUICK = "--quick" in argv
OUT = os.path.abspath(opt("--out", os.path.join(REPO, "share", "kart_boss_preview")))
TEX_DIR = os.path.join(OUT, "tex")


# ---------------------------------------------------------------------------
# Materiales
# ---------------------------------------------------------------------------
def save_img(name, a, srgb):
    os.makedirs(TEX_DIR, exist_ok=True)
    h, w = a.shape[:2]
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, -1)
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(a, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(TEX_DIR, name + ".tif")
    img.file_format = "TIFF"
    img.save()
    return img


def make_mat(name, maps, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, bs = N("ShaderNodeOutputMaterial"), N("ShaderNodeBsdfPrincipled")
    L(bs.outputs[0], out.inputs[0])
    t = []
    for s, a in zip(("_c", "_n", "_g"), maps):
        x = N("ShaderNodeTexImage")
        x.image = save_img(name.replace("mc_mat_", "mc_img_") + s, a, s == "_c")
        t.append(x)
    nn, inv = N("ShaderNodeNormalMap"), N("ShaderNodeInvert")
    L(t[0].outputs[0], bs.inputs["Base Color"])
    L(t[1].outputs[0], nn.inputs["Color"])
    L(nn.outputs[0], bs.inputs["Normal"])
    L(t[2].outputs[0], inv.inputs["Color"])
    L(inv.outputs[0], bs.inputs["Roughness"])
    bs.inputs["Metallic"].default_value = metal
    return m


def eye_mat():
    m = bpy.data.materials.new("mc_mat_kartboss_eyes")
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    x = m.node_tree.nodes.new("ShaderNodeTexImage")
    x.image = save_img("mc_img_kartboss_eyes_c", T.paint_eyes(), True)
    m.node_tree.links.new(x.outputs[0], bs.inputs["Emission Color"])
    bs.inputs["Base Color"].default_value = (.1, .02, 0, 1)
    bs.inputs["Emission Strength"].default_value = 2.0
    return m


def weight_normals(o):
    """Normales ponderadas (caras grandes mandan): chapa plana y biseles limpios."""
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    m.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=m.name)


def audit_uv(o, size):
    """Densidad de texel (px por pulgada) por cara, aprovechamiento y UV fuera de 0..1."""
    me = o.data
    me.calc_loop_triangles()
    uv = np.zeros(len(me.loops) * 2, dtype=np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    t = np.array([list(x.loops) for x in me.loop_triangles])
    a, b, c = uv[t[:, 0]], uv[t[:, 1]], uv[t[:, 2]]
    au = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) / 2
    aw = np.array([x.area for x in me.loop_triangles])
    ok = aw > 1e-4
    td = np.sqrt(au[ok] / aw[ok]) * size
    o_ = np.argsort(td)
    cw = np.cumsum(aw[ok][o_]) / aw[ok].sum()
    q = [round(float(td[o_][np.searchsorted(cw, k)]), 1) for k in (.05, .5, .95)]
    print("[UV]", o.name, "px/pulgada p5/p50/p95", q, "uso %.0f%%" % (au.sum() * 100),
          "rango", round(float(uv.min()), 3), round(float(uv.max()), 3))


def audit_mesh(o):
    """Geometria suelta, caras degeneradas, vertices duplicados y aristas no manifold."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    n0 = len(bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    loose = n0 - len(bm.verts)
    bad = [f for f in bm.faces if f.calc_area() < 1e-7]
    bmesh.ops.delete(bm, geom=bad, context="FACES")
    bm.to_mesh(o.data)
    print("[AUDIT]", o.name, "sueltos", loose, "degeneradas", len(bad),
          "aristas >2 caras", sum(len(e.link_faces) > 2 for e in bm.edges),
          "bordes abiertos", sum(len(e.link_faces) == 1 for e in bm.edges),
          "escala", tuple(round(c, 3) for c in o.scale), "materiales", len(o.data.materials))
    bm.free()


def set_mat(o, m):
    o.data.materials.clear()
    o.data.materials.append(m)


# ---------------------------------------------------------------------------
# Escena de presentacion
# ---------------------------------------------------------------------------
def studio():
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 0, 0))
    fl = bpy.context.object
    fl.name = "suelo_previa"
    fm = bpy.data.materials.new("suelo_previa")
    fm.use_nodes = True
    nt = fm.node_tree
    bs = nt.nodes["Principled BSDF"]
    nz, rp, tc = (nt.nodes.new(k) for k in ("ShaderNodeTexNoise", "ShaderNodeValToRGB", "ShaderNodeTexCoord"))
    nz.inputs["Scale"].default_value = .08
    nz.inputs["Detail"].default_value = 12
    rp.color_ramp.elements[0].color, rp.color_ramp.elements[1].color = (.03, .031, .033, 1), (.085, .085, .085, 1)
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs[0], rp.inputs[0])
    nt.links.new(rp.outputs[0], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = .75
    fl.data.materials.append(fm)
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.30, .36, .45, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .55

    def light(loc, e, size, col):
        ld = bpy.data.lights.new("luz_previa", "AREA")
        ld.energy, ld.size, ld.color = e, size, col
        lo = bpy.data.objects.new("luz_previa", ld)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 18)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)
    light((90, -110, 120), 420000, 60, (1, .95, .88))
    light((-40, 140, 90), 260000, 80, (.72, .84, 1))
    light((120, 60, 50), 90000, 60, (.9, .95, 1))
    ld = bpy.data.lights.new("fuego_previa", "POINT")
    ld.energy, ld.color, ld.shadow_soft_size = 14000, (1, .38, .08), 3
    lo = bpy.data.objects.new("fuego_previa", ld)
    lo.location = K.EXHAUST_TIP + Vector((-5, 0, 3))
    sc.collection.objects.link(lo)


def shot(name, loc, tgt, lens):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam_" + name)
    cd.lens, cd.clip_end = lens, 5000
    co = bpy.data.objects.new("cam_" + name, cd)
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.render.resolution_percentage = 60 if T.QUICK else 100
    sc.cycles.samples = 24 if T.QUICK else 128
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("[RENDER]", sc.render.filepath)


SHOTS = {
    "1_tres_cuartos": ((95, -92, 52), (0, -1, 17), 50),
    "2_lado": ((0, -150, 26), (0, 0, 18), 50),
    "3_cara": ((46, -30, 44), (-9, 0, 34), 60),
    "4_frente": ((140, 0, 40), (0, 0, 17), 50),
    "5_detras": ((-100, -95, 55), (-3, 0, 17), 50),
    "6_arriba": ((25, -40, 80), (0, 0, 18), 40),
    "7_brazos": ((62, 62, 44), (-5, 0, 25), 55),
    "8_mano": ((26, 24, 33), (2, 3, 24.5), 70),
    "9_mano_dentro": ((9, -16, 35), (3, 5, 23.5), 70),
}


# ---------------------------------------------------------------------------
def audit_fit(helm, inv, others):
    """Holgura del casco: triangulos que se cruzan con cada pieza y distancia minima y media a la cabeza."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    th = BVHTree.FromObject(helm, dg)
    for n, o in others.items():
        hit = {i for i, _ in th.overlap(BVHTree.FromObject(o, dg))}
        if n != "cuerpo" and hit:
            q = np.array([inv @ helm.data.polygons[i].center for i in hit])
            print("[CASCO]   zona", q.min(0).round(1), q.max(0).round(1))
        ds = sorted(th.find_nearest(v.co)[3] for v in o.data.vertices)
        print("[CASCO]", n, "cruces", len(th.overlap(BVHTree.FromObject(o, dg))), "dist min %.2f mediana %.2f" % (ds[0], ds[len(ds) // 2]))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    T.setup_cycles()

    print("== piloto")
    body, pose = K.import_mesh(os.path.join(ZOM, "c_zom_der_zombie_body1_lod0.xmodel_bin"), "body",
                               None, lambda t, d, r: "mp40pouch" not in d["objs"][t[0]],
                               ["mc_mat_kartboss_suit", "mc_mat_kartboss_chest"], A.SKIN_FROM_ZOMBIE)
    if "--anims-only" in argv:
        X.export_anims({"mc_prop_kart_boss": A.kart_skeleton(), "mc_char_kart_pilot": A.pilot_skeleton(pose)})
        return
    hp = os.path.join(ZOM, "c_zom_der_head_1_lod0.xmodel_bin")
    # cabeza y cuello van por separado para la comprobacion del casco; luego se unen al cuerpo
    head, _ = K.import_mesh(hp, "head", pose, lambda t, d, r: max(r[q[0]].z for q in t[2]) > 60.6,
                            ["mc_mat_kartboss_head"], A.SKIN_FROM_ZOMBIE)
    neck, _ = K.import_mesh(hp, "neck", pose, lambda t, d, r: min(r[q[0]].z for q in t[2]) < 61.6,
                            ["mc_mat_kartboss_head"], A.SKIN_FROM_ZOMBIE)
    full, _ = K.import_mesh(hp, "full", pose, lambda t, d, r: True, ["mc_mat_kartboss_head"], A.SKIN_FROM_ZOMBIE)    # solo para hornear
    head_m = pose.mat("J_Head")
    eyes = [Vector((3.62, s * 1.12, 66.23)) for s in (1, -1)]
    helm = K.build_helmet(head_m)
    audit_fit(helm, head_m.inverted(), {"cabeza": head, "cuerpo": body, "cuello": neck})

    print("== kart")
    K.build_kart()
    for o in K.PARTS["body"] + K.PARTS["mech"]:
        K.skin(o, "j_chassis")
    kbody, kmech = K.join(K.PARTS["body"], "kbody"), K.join(K.PARTS["mech"], "kmech")
    protos = [K.WHEELS[0][0], K.WHEELS[2][0]]

    print("== UV y horneado")
    for o in [kbody, kmech, helm] + protos:
        weight_normals(o)
        T.unwrap(o)
        audit_uv(o, 1024 if o in protos or o is helm else 2048)
    solo = [body, head, neck, full, helm, kbody, kmech] + protos

    def only(*obs):                                         # la oclusion solo cuenta lo visible
        for o in solo:
            o.hide_render = o not in obs
    only(kbody, kmech)
    mb = make_mat("mc_mat_kartboss_body", T.paint_kart_body(T.bake_data(kbody, 2048)))
    mm = make_mat("mc_mat_kartboss_mech", T.paint_kart_mech(T.bake_data(kmech, 2048)))
    only(protos[0])                                         # las 2 medidas de rueda comparten textura
    mw = make_mat("mc_mat_kartboss_wheel", T.paint_wheel(T.bake_data(protos[0], 1024)))
    a, b = protos[0].data, protos[1].data
    assert len(a.loops) == len(b.loops)
    uvs = np.zeros(len(a.loops) * 2, dtype=np.float32)
    a.uv_layers[0].data.foreach_get("uv", uvs)
    b.uv_layers[0].data.foreach_set("uv", uvs)
    only(full)
    mh = make_mat("mc_mat_kartboss_head", T.paint_head(T.bake_data(full, 2048, True, .05, 2.2), eyes))
    solo.remove(full)
    bpy.data.objects.remove(full)
    only(helm)
    d = T.bake_data(helm, 1024, False, .1, 3.0)
    inv = np.array(head_m.inverted())
    d["pos"] = d["pos"] @ inv[:3, :3].T + inv[:3, 3]
    d["nrm_rest"] = d["nrm"] @ inv[:3, :3].T
    mc = make_mat("mc_mat_kartboss_helmet", T.paint_helmet(d))
    suit, chest = T.paint_suit(ZOM)
    make_mat("mc_mat_kartboss_suit", suit)
    make_mat("mc_mat_kartboss_chest", chest)
    me = eye_mat()
    for o, m in ((kbody, mb), (kmech, mm), (helm, mc), (head, mh), (neck, mh)):
        set_mat(o, m)

    for o in (body, neck, head):                            # el XMODEL_BIN original enrolla las caras al reves que Blender
        o.data.flip_normals()

    wheels = []
    for ob, loc, sd, bone in K.WHEELS:
        o = ob.copy()
        o.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(o)
        rot = Matrix.Rotation(math.pi, 4, "Z") if sd < 0 else Matrix()
        o.data.transform(Matrix.Translation(loc) @ rot @ Matrix.Rotation(loc.x * .7 + sd, 4, "Y"))
        K.skin(o, bone)
        set_mat(o, mw)
        wheels.append(o)
    for o in protos:
        bpy.data.objects.remove(o)

    balls = []
    for e in eyes:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=8, radius=.67)
        uv = bm.loops.layers.uv.new("uv")
        for f in bm.faces:
            f.smooth = True
            for q in f.loops:
                q[uv].uv = (.5 + q.vert.co.y / 1.5, max(.01, min(.99, q.vert.co.x / .67)))
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -.05], context="VERTS")   # la mitad de atras no se ve
        bmesh.ops.transform(bm, matrix=head_m @ Matrix.Translation(e), verts=bm.verts)
        x = bpy.data.meshes.new("eye")
        bm.to_mesh(x)
        bm.free()
        x.materials.append(me)
        o = bpy.data.objects.new("eye", x)
        bpy.context.scene.collection.objects.link(o)
        balls.append(o)
    for o in [helm] + balls:
        K.skin(o, "j_head")

    kart = K.join([kbody, kmech] + wheels, "mc_prop_kart_boss")
    pil = K.join([body, neck, head, helm] + balls, "mc_char_kart_pilot")
    for o in (kart, pil):
        o.hide_render = False
        audit_mesh(o)
        o.data.calc_loop_triangles()
        print("[MALLA]", o.name, len(o.data.vertices), "v", len(o.data.loop_triangles), "t",
              [m.name for m in o.data.materials], [g.name for g in o.vertex_groups])
    print("[ESCAPE]", tuple(round(c, 1) for c in K.EXHAUST_TIP))
    if "--export" in argv:
        X.export_all({kart: A.kart_skeleton(), pil: A.pilot_skeleton(pose)}, TEX_DIR)
    want = opt("--shots", "" if "--export" in argv else "1234567")
    if not want and not opt("--blend"):
        return
    studio()
    for k, v in SHOTS.items():
        if k[0] in want:
            shot(k, *v)
    if opt("--blend"):
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opt("--blend")))


main()
