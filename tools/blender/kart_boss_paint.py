"""
kart_boss_paint.py - texturas del mini-jefe "El Piloto" (la usa create_kart_pilot_boss.py).

Se hornean en Cycles la posicion, la normal, la oclusion y la curvatura de cada pieza y el color,
el relieve y el brillo se pintan en numpy segun esos datos (oxido en aristas, barro abajo, sangre...).
Cada funcion paint_* devuelve (color sRGB, normal, gloss).
"""
import math
import os

import bpy
import numpy as np

import kart_boss_mesh as K
from kart_boss_mesh import fbm, smoothstep

QUICK = False


# ---------------------------------------------------------------------------
# Horneado de datos
# ---------------------------------------------------------------------------
def unwrap(ob, margin=0.003):
    """Unwrap por costuras (no Smart UV), misma densidad de texel en todas las islas y empaquetado."""
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name="uv")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=margin, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")


def setup_cycles():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "HIP"
        pr.get_devices()
        gpu = [d for d in pr.devices if d.type == "HIP"]
        for d in pr.devices:
            d.use = d.type == "HIP"
        if gpu:
            sc.cycles.device = "GPU"
        print("[CYCLES] GPU:", [d.name for d in gpu])
    except Exception as e:  # noqa: BLE001
        print("[CYCLES] CPU:", e)


def bake_data(ob, size, use_rest=False, bevel=0.22, ao_dist=7.0):
    """Devuelve dict de arrays float (h, w, 3) en el espacio UV del objeto."""
    if QUICK:
        size //= 4
    sc = bpy.context.scene
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    old = [s.material for s in ob.material_slots]
    m = bpy.data.materials.new("_bake")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, em, tex = N("ShaderNodeOutputMaterial"), N("ShaderNodeEmission"), N("ShaderNodeTexImage")
    geo, att, rest = N("ShaderNodeNewGeometry"), N("ShaderNodeAttribute"), N("ShaderNodeAttribute")
    ao, cmb = N("ShaderNodeAmbientOcclusion"), N("ShaderNodeCombineXYZ")
    rest.attribute_name, att.attribute_name = "rest", "pid"
    ao.inputs["Distance"].default_value = ao_dist
    ao.samples = 16
    L(ao.outputs["AO"], cmb.inputs[0])
    L(geo.outputs["Pointiness"], cmb.inputs[1])
    L(att.outputs["Fac"], cmb.inputs[2])
    bs, bv = N("ShaderNodeBsdfDiffuse"), N("ShaderNodeBevel")
    bv.inputs["Radius"].default_value = bevel
    L(bv.outputs[0], bs.inputs["Normal"])
    if old:
        for s in ob.material_slots:
            s.material = m
    else:
        ob.data.materials.append(m)
    res = {}
    for key, sock, smp in (("pos", rest.outputs["Vector"] if use_rest else geo.outputs["Position"], 1),
                           ("nrm", geo.outputs["Normal"], 1), ("mix", cmb.outputs[0], 24), ("tn", None, 8)):
        img = bpy.data.images.new("_b", size, size, float_buffer=True, alpha=True)
        img.colorspace_settings.name = "Non-Color"
        tex.image = img
        nt.nodes.active = tex
        sc.cycles.samples = smp
        sc.cycles.use_denoising = False
        if sock is None:
            L(bs.outputs[0], out.inputs[0])
            bpy.ops.object.bake(type="NORMAL", margin=4 if QUICK else 12)
        else:
            L(sock, em.inputs["Color"])
            L(em.outputs[0], out.inputs[0])
            bpy.ops.object.bake(type="EMIT", margin=4 if QUICK else 12)
        a = np.zeros(size * size * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        res[key] = a.reshape(size, size, 4)[..., :3].copy()
        bpy.data.images.remove(img)
    if old:
        for s, o in zip(ob.material_slots, old):
            s.material = o
    else:
        ob.data.materials.clear()
    bpy.data.materials.remove(m)
    print("[BAKE]", ob.name, size, "ao medio", round(float(res["mix"][..., 0].mean()), 2))
    return res


# ---------------------------------------------------------------------------
# Utilidades de pintura
# ---------------------------------------------------------------------------
def lin(hexs):
    """Color sRGB en hexadecimal -> array 0..1 (se pinta directamente en sRGB)."""
    return np.array([int(hexs[i:i + 2], 16) / 255 for i in (0, 2, 4)], dtype=np.float32)


def mix(a, b, t):
    t = np.asarray(t)[..., None] if np.ndim(t) else t
    return a * (1 - t) + b * t


def normal_from(h, tn, strength):
    """Suma el relieve de `h` al normal horneado `tn`."""
    k = strength * h.shape[0] / 2048
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5 * k
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5 * k
    n = tn * 2 - 1
    x, y, z = n[..., 0] - gx, n[..., 1] - gy, np.maximum(n[..., 2], .2)
    il = 1 / np.sqrt(x * x + y * y + z * z)
    return np.stack([x * il, y * il, z * il], -1) * .5 + .5


def blood(p, seed, amount, freq=.35):
    """Mascara de salpicaduras + chorreones verticales."""
    big = fbm(p, freq, seed, 4)
    drip = fbm(p, freq * 2.4, seed + 9, 3, stretch=(1, 1, .16))
    dots = fbm(p, freq * 6.5, seed + 20, 2)
    th = .72 - amount * .22
    return np.clip(np.maximum(smoothstep(th, th + .05, big * .62 + drip * .38),
                              smoothstep(.80, .84, dots) * smoothstep(th - .16, th, big)), 0, 1)


BLOOD_D, BLOOD_L = lin("32090a"), lin("6d1411")


def split(b):
    return b["pos"], b["mix"][..., 0], b["mix"][..., 1], np.round(b["mix"][..., 2]).astype(int)


# ---------------------------------------------------------------------------
# Pinturas
# ---------------------------------------------------------------------------
def seams(p, pid, w=.13):
    """Lineas donde se unirian las chapas: morro en 3 paneles, pontones en 3, dorsal con marco."""
    x, y, z = p[..., 0], np.abs(p[..., 1]), p[..., 2]
    nose, pan = x > 27.2, (y < 10) & (x > 11) & (x <= 27.2)
    pod = (y > 13) & (x < 16)
    d = np.full(x.shape, 9., dtype=np.float32)
    d = np.where(nose, np.minimum(np.abs(y - 9.5), np.abs(y - 19.5)), d)
    d = np.where(pan, np.minimum(np.abs(z - 20.6), np.minimum(np.abs(z - 9.6), np.where((z > 9.6) & (z < 20.6), np.abs(y - 5.1), 9))), d)
    d = np.where(pod, np.minimum(np.minimum(np.abs(x + 6.5), np.abs(x - 4.5)), np.where(z > 8, np.abs(y - 15.0), np.abs(z - 6.2))), d)
    return smoothstep(w, w * .45, d) * (pid == K.PAINT)


def paint_kart_body(b):
    p, ao, cur, pid = split(b)
    n1, n2, n3 = fbm(p, .09, 1, 5), fbm(p, .30, 40, 5), fbm(p, 1.5, 60, 4)
    scr = fbm(p, 1.1, 80, 3, stretch=(.12, 1, 2.2))
    # chapa gris azulada con restos de pintura crema, y oxido por encima
    base = mix(lin("555e63"), lin("74797a"), n3)
    base = mix(base, lin("8a8068") * (.80 + .3 * n3[..., None]), smoothstep(.50, .56, n1))
    base = mix(base, lin("3c4852") * (.8 + .4 * n3[..., None]), smoothstep(.56, .60, fbm(p, .13, 120, 4)) * .85)
    edge = smoothstep(.515, .56, cur)
    rm = n2 * .62 + n1 * .20 + n3 * .18 + edge * .13 + (1 - ao) * .16
    r1, r2 = smoothstep(.50, .57, rm), smoothstep(.56, .66, rm)
    col = mix(base, mix(lin("6b3d22"), lin("8a5530"), n3), r1)
    col = mix(col, mix(lin("3a1f14"), lin("5b2f1a"), fbm(p, 2.6, 70, 3)), r2)
    s = smoothstep(.66, .70, scr) * (1 - r2)
    col = mix(col, lin("b0b0aa"), s * .55)
    bare = edge * smoothstep(.45, .6, n3) * (1 - r2 * .7)
    col = mix(col, lin("a8a49a"), bare * .6)
    col = mix(col, lin("4a2816"), smoothstep(.52, .70, fbm(p, .8, 95, 3, stretch=(1, 1, .10))) * .40)
    bl = blood(p, 200, .30, .16)
    col = mix(col, mix(BLOOD_D, BLOOD_L, n3), bl * .92)
    mud = smoothstep(7.0, 1.5, p[..., 2] + (n2 - .5) * 6)
    col = mix(col, lin("2f2a24"), mud * .62)
    soot = smoothstep(16, 5, np.linalg.norm(p - np.array(K.EXHAUST_TIP), axis=-1)) * .5
    col = mix(col, lin("14110f"), soot)
    col = col * (.42 + .58 * np.clip(ao * 1.15, 0, 1))[..., None]
    ln = seams(p, pid)                                      # juntas de chapa y pliegues
    col = mix(col, lin("120d0a"), ln * .85)
    col = mix(col, lin("4a2816"), np.clip(seams(p, pid, .55) - ln, 0, 1) * .55)
    h = -r1 * .5 - r2 * .5 + n3 * .6 * r1 - s * .25 + bl * .3 - ln * 2.2
    g = .42 - .24 * r1 - .08 * r2 + bare * .15 + bl * .22 - mud * .2 + (n3 - .5) * .12
    return col, normal_from(h, b["tn"], 5.0), np.where(pid == K.BOLT, .3, g)


def paint_kart_mech(b):
    p, ao, cur, pid = split(b)
    n1, n2, n3 = fbm(p, .22, 301, 4), fbm(p, .7, 320, 4), fbm(p, 2.4, 340, 3)
    edge = smoothstep(.515, .57, cur)
    tone = {K.TUBE: ("3b3936", .50, .34), K.SEAT: ("2b2a28", .24, .30), K.ENGINE: ("4d4b47", .36, .40),
            K.EXHAUST: ("5c5148", .62, .34), K.STEER: ("171615", .08, .35), K.BOLT: ("6b675f", .5, .4),
            K.FLOOR: ("5a5c5b", .50, .33), K.TANK: ("7d2a1c", .42, .42), K.FILTER: ("5f5c55", .46, .42)}
    col = np.zeros(p.shape, dtype=np.float32) + lin("444444")
    ra = np.full(ao.shape, .4, dtype=np.float32)
    g = np.full(ao.shape, .35, dtype=np.float32)
    for k, (c, r, gl) in tone.items():
        m = pid == k
        col[m], ra[m], g[m] = lin(c), r, gl
    col = col * (.75 + .5 * n2[..., None])
    rm = n2 * .5 + n1 * .3 + n3 * .2 + edge * .06 + (1 - ao) * .10
    r1 = smoothstep(.74 - ra * .42, .80 - ra * .42, rm)
    rust = mix(mix(lin("44220f"), lin("7d4120"), n3), lin("2a1810"), smoothstep(.55, .7, n1))
    col = mix(col, rust, r1 * .92)
    met = edge * (1 - r1) * np.isin(pid, (K.TUBE, K.ENGINE, K.FLOOR, K.FILTER, K.TANK))
    col = mix(col, lin("a7a39a"), met * .55)
    oil = smoothstep(.52, .66, fbm(p, .5, 380, 4)) * np.isin(pid, (K.ENGINE, K.TUBE, K.FLOOR))
    col = mix(col, lin("15120f"), oil * .75)
    # escape requemado hacia la boca
    d = np.linalg.norm(p - np.array(K.EXHAUST_TIP), axis=-1)
    col = np.where(((pid == K.EXHAUST) & (d < 8))[..., None], mix(col, lin("100d0c"), smoothstep(8, 1.5, d) * .9), col)
    # forro del asiento desgarrado
    pad = smoothstep(.60, .64, fbm(p, .30, 400, 4)) * (pid == K.SEAT)
    col = mix(col, lin("8a7a58") * (.7 + .5 * n3[..., None]), pad * .85)
    bl = blood(p, 430, .5, .22) * np.isin(pid, (K.SEAT, K.STEER, K.FLOOR, K.TANK, K.ENGINE))
    col = mix(col, mix(BLOOD_D, BLOOD_L, n3), bl * .9)
    col = col * (.35 + .65 * np.clip(ao * 1.15, 0, 1))[..., None]
    g = g - r1 * .17 + oil * .30 + bl * .2 + met * .12 + (n3 - .5) * .1
    h = -r1 * .5 + n3 * (.5 + r1) + pad * .6
    return col, normal_from(h, b["tn"], 2.2), g


def paint_wheel(b):
    p, ao, cur, pid = split(b)
    n1, n2, n3 = fbm(p, .4, 501, 4), fbm(p, 1.3, 520, 4), fbm(p, 4.0, 540, 3)
    rub = pid == K.RUBBER
    dust = smoothstep(.48, .64, n1)
    col = mix(mix(lin("1d1c1b"), lin("34312d"), n2), lin("5a4d3e"), dust * .55)
    ring = .5 + .5 * np.sin(np.sqrt(p[..., 0] ** 2 + p[..., 2] ** 2) * 9.0)
    rust = smoothstep(.44, .58, n2 * .7 + n1 * .3)
    col = np.where(rub[..., None], col, mix(lin("8b8a84"), mix(lin("6d3a1d"), lin("3a1f13"), n3), rust * .9))
    bl = blood(p, 560, .32, .35)
    col = mix(col, BLOOD_D, bl * .8)
    col = col * (.4 + .6 * np.clip(ao * 1.2, 0, 1))[..., None]
    g = np.where(rub, .16 - dust * .05 + (n3 - .5) * .1, .42 - rust * .25)
    side = smoothstep(.55, .75, np.abs(b["nrm"][..., 1]))
    h = np.where(rub, n3 * 1.2 + n2 * .6 + ring * .5 * side, rust * -.5 + n3 * .5)
    return col, normal_from(h, b["tn"], 4.0), g


def paint_head(b, eyes):
    """Calavera podrida: hueso y tendon amarillento, cuencas y nariz negras, sangre en la boca."""
    p, ao, cur, pid = split(b)
    n1, n2, n3 = fbm(p, .55, 601, 5), fbm(p, 1.7, 620, 4), fbm(p, 5.0, 640, 3)
    skin = mix(lin("8a7857"), lin("b8a57c"), n2)
    skin = mix(skin, lin("6c6a48"), smoothstep(.50, .62, n1) * .7)                    # verdoso podrido
    skin = mix(skin, lin("6a2f23"), smoothstep(.56, .66, fbm(p, .9, 650, 4)) * .7)    # carne viva
    bone = smoothstep(.505, .55, cur) * smoothstep(.40, .55, n2)
    skin = mix(skin, lin("d3c49c"), bone * .9)
    vein = (1 - smoothstep(.0, .045, np.abs(fbm(p, .8, 670, 3) - .5))) * smoothstep(.45, .62, fbm(p, 1.1, 675, 3))
    skin = mix(skin, lin("4b2a2a"), vein * .5)
    cav = smoothstep(.42, .10, ao)
    skin = mix(skin, lin("170b08"), cav * .92)
    for c in eyes:                                           # cuencas hundidas
        d = np.linalg.norm((p - np.array(c)) * np.array([.75, 1, 1.15]), axis=-1)
        skin = mix(skin, lin("140806"), smoothstep(1.55, .75, d) * .93)
    mouth = np.exp(-((p[..., 2] - 63.0) / 1.5) ** 2) * smoothstep(1.0, 3.5, p[..., 0])
    bl = np.clip(blood(p, 690, .55, .5) + mouth * smoothstep(.42, .60, n2 * .5 + n1 * .5), 0, 1)
    skin = mix(skin, mix(BLOOD_D, BLOOD_L, n3), bl * .85)
    skin = mix(skin, lin("3a2a22"), smoothstep(62.5, 60, p[..., 2]) * .45)
    col = np.clip(skin * 1.22, 0, 1) * (.38 + .62 * np.clip(ao * 1.1, 0, 1))[..., None]
    g = .30 + bl * .35 + bone * .12 - cav * .15 + (n3 - .5) * .12
    h = n3 * .8 + n2 * 1.6 + vein * .6 + n1 * 1.5 + bl * .3
    return col, normal_from(h, b["tn"], 6.0), g


def paint_helmet(b):
    p, ao, cur, pid = split(b)
    n1, n2, n3 = fbm(p, .35, 701, 5), fbm(p, 1.2, 720, 4), fbm(p, 4.5, 740, 3)
    inside = np.sum((p - np.array(K.HELMET_C)) * b["nrm_rest"], -1) < 0
    col = mix(lin("a9a088"), lin("c4bca3"), n2)
    chip = smoothstep(.60, .64, fbm(p, 1.0, 760, 5) * .8 + n3 * .2 + smoothstep(.51, .56, cur) * .06)
    col = mix(col, lin("4a4238"), chip * .85)
    grime = smoothstep(.45, .68, n1)
    col = mix(col, lin("6d5b3e"), grime * .60)
    crack = (1 - smoothstep(0, .009, np.abs(fbm(p, .42, 770, 5) - .47))) * smoothstep(.50, .60, fbm(p, .5, 778, 3))
    col = mix(col, lin("1e1814"), crack * .85)
    col = mix(col, lin("8a8372"), smoothstep(.70, .74, fbm(p, 2.0, 775, 3, stretch=(.25, 1, 2))) * .5)
    bl = blood(p, 781, .56, .30)
    col = mix(col, mix(BLOOD_D, BLOOD_L, n2), bl * .93)
    col = np.where(((pid == 1) & inside)[..., None], lin("1d1814") * (.7 + .6 * n2[..., None]), col)
    for k, c in ((2, "1f1c19"), (3, "77716a"), (4, "2b211a")):
        col = np.where((pid == k)[..., None], lin(c) * (.7 + .6 * n2[..., None]), col)
    col = col * (.45 + .55 * np.clip(ao * 1.1, 0, 1))[..., None]
    g = np.where((pid == 1) & ~inside, .46 - chip * .25 - grime * .18 + bl * .15, .2)
    h = -chip * .8 - crack * 1.2 + bl * .3 + n3 * .25
    return col, normal_from(h, b["tn"], 5.0), g


def load_np(folder, name):
    img = bpy.data.images.load(os.path.join(folder, "textures", name))
    w, h = img.size
    a = np.zeros(w * h * 4, dtype=np.float32)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[..., :3].copy()
    bpy.data.images.remove(img)
    return a


def blur(a, r):
    """Desenfoque de caja separable, dos pasadas."""
    for _ in range(2):
        for ax in (0, 1):
            n = a.shape[ax]
            pad = [(0, 0)] * a.ndim
            pad[ax] = (r + 1, r)
            c = np.cumsum(np.pad(a, pad, mode="edge"), axis=ax, dtype=np.float64)
            a = ((c.take(range(2 * r + 1, 2 * r + 1 + n), ax) - c.take(range(0, n), ax)) / (2 * r + 1)).astype(np.float32)
    return a


def paint_suit(folder):
    """Recolorea la textura del zombi de las Mod Tools: camuflaje y pantalon blanco -> mono verde oliva."""
    W = np.array([.3, .59, .11], dtype=np.float32)
    c, ao, nm, gl = (load_np(folder, "c_zom_der_zombie_body1_%s.tif" % k) for k in ("c", "ao", "n", "g"))
    S = c.shape[0]
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
    vy = 1 - yy                                             # 0 = arriba de la imagen
    R, G, B = c[..., 0], c[..., 1], c[..., 2]
    lum = c @ W
    skin_l = (vy > .36) & (vy - .36 > xx * .30 + .02)       # piel de las piernas, bajo el pantalon
    trousers = (xx < .499) & (vy < .50) & ~(skin_l & (R > G * 1.12) & (R - B > .1))
    strip = (xx > .499) & (xx < .60) & (vy > .18) & (vy < .50)
    jacket = (vy > .498) & (xx > .30) & ~((xx < .335) & (vy > .66)) \
        & ~((xx < .47) & (vy > .825) & (vy < .92) & (R > G * 1.05))
    strap = (xx > .955) & (vy > .14) & (vy < .31)
    cloth = trousers | strip | jacket | strap
    red = smoothstep(1.55, 2.0, R / (G + .02)) * smoothstep(.42, .30, G) * smoothstep(1.25, 1.0, B / (R * .75 + .01))
    red = np.where(trousers, np.maximum(red, smoothstep(1.22, 1.5, R / (G + .02)) * smoothstep(.62, .45, lum)), red)
    P = np.stack([xx * 60, vy * 60, np.zeros_like(xx)], -1)
    n1, n2, n3 = fbm(P, .12, 801, 5), fbm(P, .6, 820, 4), fbm(P, 3.0, 840, 3)
    ol = mix(lin("47452e"), lin("5b593c"), n2)
    ol = mix(ol, lin("33321f"), smoothstep(.46, .64, n1) * .75)
    ol = mix(ol, lin("4a3a25"), smoothstep(.50, .66, fbm(P, .25, 860, 4)) * .6)       # barro
    hp = np.clip(lum - blur(lum, 10), -.25, .25)
    weave = (.96 + .08 * n3)[..., None]
    ol = ol * (1 + hp * np.where(trousers, .8, .45))[..., None] * weave
    ol = mix(ol, mix(BLOOD_D, BLOOD_L, n2), np.clip(red, 0, 1) * .85)
    # insignias del uniforme original: tapadas con tela lisa (color y relieve)
    flat = np.zeros_like(xx, dtype=bool)
    for x0, y0, x1, y1 in ((.655, .745, .715, .800), (.335, .565, .380, .610), (.440, .565, .485, .610)):
        flat |= (xx > x0) & (xx < x1) & (vy > y0) & (vy < y1)
    f = blur(flat.astype(np.float32), 6)
    ol = mix(ol, mix(lin("47452e"), lin("5b593c"), n2) * weave, f)
    nm = mix(nm, np.array([.5, .5, 1], dtype=np.float32), f)
    ao0 = np.where(flat, .9, ao[..., 0])
    # parche rojo descolorido, como en la imagen de referencia
    pt = (xx > .668) & (xx < .706) & (vy > .762) & (vy < .782)
    ol = np.where(pt[..., None], mix(lin("5e1f18"), lin("743126"), n3), ol)
    # piel: menos rosa, mas muerta
    dead = lum[..., None] * lin("a8a07c") / .60
    sk = mix(mix(c, dead, .62) * .82, c * .62, smoothstep(1.9, 2.6, R / (G + .02)))
    boots = (xx > .57) & (xx < .75) & (vy < .50)
    sk = np.where(boots[..., None], c * np.array([.72, .58, .46], dtype=np.float32), sk)
    col = np.where(cloth[..., None], ol, sk) * (.45 + .55 * ao0)[..., None]
    g = np.where(cloth, .16 + red * .25, gl[..., 0] * .8)
    ch = load_np(folder, "c_zom_der_zombie_body1_chest_c.tif")
    ch = mix(ch, (ch @ W)[..., None] * lin("a8a07c") / .6, .45) * .72
    cao = load_np(folder, "c_zom_der_zombie_body1_chest_ao.tif")[..., :1]
    return (col, nm, g), (ch * (.45 + .55 * cao), load_np(folder, "c_zom_der_zombie_body1_chest_n.tif"),
                          load_np(folder, "c_zom_der_zombie_body1_chest_g.tif")[..., 0] * .8)


def paint_eyes(s=64):
    yy = np.mgrid[0:s, 0:s][0].astype(np.float32) / s           # v = 1: centro de la pupila
    return mix(lin("a82000"), lin("ff8a00"), smoothstep(.40, .95, yy))
