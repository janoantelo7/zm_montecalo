"""
circuit_paint.py - texturas de los modelos del kartodromo (las usa create_circuit_props.py).

Trim sheet `circuit_trim` (2048, 16 px por unidad de Radiant): franjas que se repiten en U cada 128 u.
Atlas `circuit_signs` (2048, 8 px/u): lonas, carteles de zona y flechas de curva.
Cristales `flood_lens_on` / `flood_lens_off` (512).
Cada pintura devuelve (color sRGB, normal con verde hacia arriba, gloss). Fila 0 = abajo (v = 0).
"""
import math
import os

import numpy as np

QUICK = False
FONTS = r"C:\Windows\Fonts"
S = 2048
PPU = 16.0                       # px por unidad en el trim
# franja: (fila inicial, alto en px)
STRIPS = {"steel": (0, 512), "blue": (512, 256), "white": (768, 256), "wood": (1024, 512),
          "plate": (1536, 256), "dark": (1792, 256)}


# --- ruido -----------------------------------------------------------------
def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 1440662683 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1103515245) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF).astype(np.float32) / 16777215.0


def vnoise(p, seed):
    f = np.floor(p)
    i = f.astype(np.int64)
    w = (p - f).astype(np.float32)
    w = w * w * (3 - 2 * w)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                k = (w[..., 0] if dx else 1 - w[..., 0]) * (w[..., 1] if dy else 1 - w[..., 1]) \
                    * (w[..., 2] if dz else 1 - w[..., 2])
                out = out + k * _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return out


def fbm(p, freq, seed, octv=4, stretch=(1, 1, 1)):
    p = np.asarray(p, dtype=np.float64) * np.array(stretch) * freq
    s, a, t = 0, .5, 0
    for o in range(octv):
        s = s + a * vnoise(p * 2 ** o + 17.3 * o, seed + o)
        t += a
        a *= .5
    return s / t


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lin(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], dtype=np.float32)


def mix(a, b, t):
    t = np.asarray(t)[..., None] if np.ndim(t) else t
    return a * (1 - t) + b * t


def normal(h, k):
    """Relieve -> normal. U periodica, V con borde."""
    k = k * h.shape[1] / S
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5 * k
    gy = np.gradient(h, axis=0) * k
    il = 1 / np.sqrt(gx * gx + gy * gy + 1)
    return np.stack([-gx * il, -gy * il, il], -1) * .5 + .5


# --- trim sheet ------------------------------------------------------------
def coords(name):
    q = 4 if QUICK else 1
    _, hpx = STRIPS[name]
    v, u = np.mgrid[0:hpx // q, 0:S // q].astype(np.float32) * q
    a = u / S * 2 * math.pi
    r = S / PPU / (2 * math.pi)
    # cilindro: el ruido casa en los bordes de U
    return u / PPU, v / PPU, np.stack([r * np.cos(a), r * np.sin(a), v / PPU], -1)


RUST = ("5f3a24", "7d5232", "2f1c14")


def rust_col(p, seed):
    c = mix(lin(RUST[0]), lin(RUST[1]), fbm(p, 1.1, seed, 4))
    return mix(c, lin(RUST[2]), smoothstep(.48, .66, fbm(p, .7, seed + 5, 4)))


def steel():
    u, v, p = coords("steel")
    n1, n2, n3 = fbm(p, .10, 1, 5), fbm(p, .45, 20, 4), fbm(p, 2.6, 40, 3)
    spang = fbm(p, 1.3, 50, 2)
    col = mix(lin("6f7473"), lin("8f9390"), spang)
    col = col * (.82 + .3 * n2[..., None])
    streak = fbm(p, 1.0, 60, 4, (.10, .10, 1.5))
    m = n1 * .55 + n2 * .20 + streak * .25
    r = smoothstep(.485, .56, m)
    col = mix(col, lin("8b7a60"), smoothstep(.44, .52, m) * .5)
    col = mix(col, rust_col(p, 70), r)
    h = n3 * .6 + r * (.8 + n3 * 1.4)
    return col, normal(h, 2.2), .46 - .32 * r + (n3 - .5) * .10


def paint(name, c1, c2, seed, thr):
    u, v, p = coords(name)
    n1, n2, n3 = fbm(p, .12, seed, 5), fbm(p, .6, seed + 20, 5), fbm(p, 2.8, seed + 40, 3)
    streak = fbm(p, 1.1, seed + 60, 4, (.10, .10, 1.4))
    col = mix(lin(c1), lin(c2), n2)
    col = mix(col, lin("6b6352"), smoothstep(.50, .70, streak) * .45)
    m = n1 * .45 + n2 * .35 + streak * .20
    chip = smoothstep(thr, thr + .015, m)
    halo = smoothstep(thr - .05, thr, m) * (1 - chip)
    col = mix(col, lin("7d4a2a"), halo * .55)
    col = mix(col, rust_col(p, seed + 80), chip)
    h = n3 * .35 - chip * 1.8 + chip * n3 * 1.2
    return col, normal(h, 2.0), .40 - .26 * chip + (n3 - .5) * .08


def wood():
    u, v, p = coords("wood")
    k = np.floor(v / 8)                                     # 4 tablas de 8 u.
    t = v / 8 - k
    q = p + np.stack([k * 37.1, k * 11.7, k * 5.3], -1)
    grain = fbm(q, 1.0, 200, 5, (.07, .07, 3.2))
    fine = fbm(q, 3.2, 220, 3, (.06, .06, 3.0))
    big = fbm(q, .14, 240, 4)
    tone = np.array([.86, 1.06, .95, 1.14], dtype=np.float32)[np.clip(k, 0, 3).astype(int)]
    col = mix(lin("4f4336"), lin("9a8a74"), smoothstep(.28, .72, grain * .65 + fine * .35))
    col = mix(col, lin("77766e"), smoothstep(.45, .65, big) * .5)
    col = col * tone[..., None]
    crack = (1 - smoothstep(.0, .022, np.abs(grain - .5))) * smoothstep(.50, .60, fine)
    col = mix(col, lin("17110c"), crack * .85)
    edge = np.minimum(t, 1 - t)
    col = col * (.45 + .55 * smoothstep(0, .07, edge))[..., None]
    col = mix(col, lin("2f2a22"), smoothstep(.55, .72, fbm(q, .3, 260, 4)) * .55)
    h = grain * 2.6 + fine * 1.2 - crack * 3
    return col, normal(h, 2.4), .17 + (fine - .5) * .12


def plate():
    """Chapa lagrimada."""
    u, v, p = coords("plate")
    n1, n2, n3 = fbm(p, .16, 300, 5), fbm(p, .8, 320, 4), fbm(p, 2.8, 340, 3)
    a, b = u % 2 - 1, v % 2 - 1
    odd = ((np.floor(u / 2) + np.floor(v / 2)) % 2) > .5
    x, y = np.where(odd, a + b, a - b) * .707, np.where(odd, a - b, a + b) * .707
    tear = smoothstep(1, .55, np.sqrt((x / .80) ** 2 + (y / .24) ** 2))
    r = smoothstep(.47, .58, n1 * .6 + n2 * .4 - tear * .05)
    col = mix(mix(lin("55585a"), lin("747674"), n2), rust_col(p, 360), r)
    col = mix(col, lin("a5a39c"), tear * (1 - r) * .55)
    h = tear * 5 + n3 * .7 + r * n3
    return col, normal(h, 1.5), .42 - .28 * r + tear * .08


def trim():
    q = 4 if QUICK else 1
    out = [np.zeros((S // q, S // q, 3), np.float32), np.zeros((S // q, S // q, 3), np.float32),
           np.zeros((S // q, S // q), np.float32)]
    for n, f in (("steel", steel), ("blue", lambda: paint("blue", "1d4a86", "2d62a4", 400, .545)),
                 ("white", lambda: paint("white", "b9b4a4", "d2cdbd", 500, .55)), ("wood", wood), ("plate", plate),
                 ("dark", lambda: paint("dark", "26292a", "3a3d3c", 600, .56))):
        a, h = STRIPS[n]
        for o, x in zip(out, f()):
            o[a // q:(a + h) // q] = x
    return [np.clip(x, 0, 1) for x in out]


# --- cristal de los focos ----------------------------------------------------
def lens(on):
    n = 512
    y, x = (np.mgrid[0:n, 0:n].astype(np.float32) + .5) / n * 2 - 1
    r = np.sqrt(x * x + y * y)
    p = np.stack([x * 12, y * 12, np.zeros_like(x)], -1)
    d1, d2 = fbm(p, .25, 700, 4), fbm(p, 1.6, 720, 3)
    ring = .5 + .5 * np.cos(r * 46)
    fac = .5 + .5 * np.cos(np.arctan2(y, x) * 24)
    if on:
        col = mix(lin("ffe9bd"), lin("fffaf0"), smoothstep(.75, .1, r))
        col = col * (.72 + .14 * ring + .14 * fac)[..., None]
        col = mix(col, lin("b98f55"), smoothstep(.46, .66, d1) * .35 + smoothstep(.86, 1, r) * .5)
        return col
    col = mix(lin("343a3e"), lin("7e8788"), ring * .4 + fac * .35 + d1 * .25)
    col = col * (.55 + .5 * smoothstep(1, .2, r))[..., None]
    bulb = smoothstep(.17, .13, r)
    col = mix(col, lin("b9b7a6"), bulb * .7)
    col = mix(col, lin("6a5a42"), smoothstep(.46, .66, d1) * .6)
    a = np.arctan2(y - .25, x + .2) + (fbm(p, .5, 740, 3) - .5) * .5   # grietas desde un impacto
    rr = np.sqrt((y - .25) ** 2 + (x + .2) ** 2)
    cr = np.full(r.shape, 9., np.float32)
    for k in (-2.6, -1.7, -.9, .1, .8, 1.7, 2.5):
        cr = np.minimum(cr, np.abs(np.angle(np.exp(1j * (a - k)))) * rr)
    col = mix(col, lin("d9dedc"), smoothstep(.012, .003, cr) * .8)
    return mix(col, lin("0b0c0d"), smoothstep(.13, .09, rr + (d2 - .5) * .06))


# --- rotulacion --------------------------------------------------------------
def text_mask(w, h, items, ss=2):
    """Mascara (h, w) de textos. items: (texto, fuente, x centro 0..1, y centro 0..1, alto max, ancho max, inclinacion)."""
    import blf
    import imbuf
    out = np.zeros((h, w), np.float32)
    for txt, font, cx, cy, mh, mw, shear in items:
        fid = blf.load(os.path.join(FONTS, font))
        blf.size(fid, 100)
        tw, _ = blf.dimensions(fid, txt)
        _, th = blf.dimensions(fid, "H")
        sz = 100 * min(mw * w / tw, mh * h / th) * ss
        blf.size(fid, sz)
        tw, _ = blf.dimensions(fid, txt)
        _, th = blf.dimensions(fid, "H")
        W, H = w * ss, h * ss
        ib = imbuf.new((W, H))
        with blf.bind_imbuf(fid, ib):
            blf.position(fid, cx * W - tw / 2, cy * H - th / 2, 0)
            blf.color(fid, 1, 1, 1, 1)
            blf.draw_buffer(fid, txt)
        with ib.with_buffer() as mv:
            a = np.array(mv).reshape(H, W, -1).astype(np.float32)
        a = a[..., 0] / max(a[..., 0].max(), 1e-6)
        if shear:
            a = np.stack([np.roll(a[i], int((i - cy * H) * shear)) for i in range(H)])
        a = a.reshape(h, ss, w, ss).mean((1, 3))
        out = np.maximum(out, a)
    return out


def checker(w, h, c, x0, x1, y0, y1):
    y, x = np.mgrid[0:h, 0:w]
    m = ((x // c + y // c) % 2 == 0)
    return (m & (x >= x0 * w) & (x < x1 * w) & (y >= y0 * h) & (y < y1 * h)).astype(np.float32)


IMP, ARB, ARN, GEO = "impact.ttf", "arialbd.ttf", "bahnschrift.ttf", "georgiab.ttf"


def ad(i, w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x / w, y / h
    c = np.zeros((h, w, 3), np.float32)

    def put(items, color):
        nonlocal c
        c = mix(c, lin(color), text_mask(w, h, items))
    if i == 0:                                              # Bar Montecalo
        c[:] = lin("8e1f1a")
        c = mix(c, lin("e9dcc0"), ((y < .30)).astype(np.float32))
        put([("BAR MONTECALO", GEO, .5, .64, .36, .88, 0)], "f1e3c2")
        put([("BOCADILLOS  ·  CAFÉ  ·  CAÑAS", ARB, .5, .15, .13, .86, 0)], "5c1512")
    elif i == 1:                                            # Neumaticos
        c[:] = lin("e2b01c")
        c = mix(c, lin("161616"), (x + y * .16 < .24).astype(np.float32))
        r = np.sqrt(((x - .11) * w) ** 2 + ((y - .5) * h) ** 2) / h
        c = mix(c, lin("e2b01c"), ((r < .36) & (r > .19)).astype(np.float32))
        c = mix(c, lin("161616"), ((r < .33) & (r > .22)).astype(np.float32))
        put([("COSTA DA MORTE", IMP, .61, .62, .42, .68, .18)], "161616")
        put([("NEUMÁTICOS  -  AGARRE ETERNO", ARB, .60, .20, .13, .66, 0)], "161616")
    elif i == 2:                                            # Grupo 935
        c[:] = lin("cfd0c6")
        c = mix(c, lin("20282b"), (x < .31).astype(np.float32))
        put([("935", IMP, .155, .5, .52, .25, 0)], "d9d6c4")
        put([("GRUPO 935", IMP, .65, .64, .34, .58, 0)], "20282b")
        put([("ENERGÍA PARA EL MAÑANA", ARN, .65, .24, .15, .60, 0)], "7d1f19")
    elif i == 3:                                            # Karting Montecalo
        c[:] = lin("1b4f94")
        c = mix(c, lin("e8e6de"), checker(w, h, h // 8, 0, 1, .875, 1) + checker(w, h, h // 8, 0, 1, 0, .125))
        put([("KARTING MONTECALO", IMP, .5, .60, .33, .86, .14)], "f2efe6")
        put([("VIMIANZO  ·  A CORUÑA", ARB, .5, .25, .12, .7, 0)], "a9d0f4")
    elif i == 4:                                            # Taller El Piloto
        c[:] = lin("17191a")
        c = mix(c, lin("c8401c"), ((y > .86) | (y < .14)).astype(np.float32))
        put([("TALLER EL PILOTO", IMP, .5, .60, .34, .88, .12)], "ece4d2")
        put([("MOTORES 2T  -  NO SE ACEPTAN DEVOLUCIONES", ARN, .5, .27, .12, .84, 0)], "d9793f")
    else:                                                   # Eter Cola
        c[:] = mix(lin("2b7d46"), lin("134a2a"), np.clip(y, 0, 1))
        wave = .30 + .07 * np.sin(x * 7 + .6)
        c = mix(c, lin("efe9d6"), ((y < wave) & (y > wave - .05)).astype(np.float32))
        put([("Éter Cola", "georgiaz.ttf", .35, .66, .36, .56, 0)], "f4eedb")
        put([("CORRE MÁS.", IMP, .84, .72, .16, .26, .15), ("MUCHO MÁS.", IMP, .84, .48, .16, .26, .15)], "f0c73a")
        put([("REFRESCO CON GAS", ARB, .5, .12, .09, .5, 0)], "d8e6cf")
    return c


def arrow_mask(w, h, x0, x1, cy, th):
    """Flecha hacia la izquierda."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x / w, (y / h - cy)
    head = (x1 - x0) * .42
    m = (x > x0 + head * .8) & (x < x1) & (np.abs(y) < th * .28)
    return (m | ((x >= x0) & (x < x0 + head) & (np.abs(y) < (x - x0) / head * th))).astype(np.float32)


ZONES = ("BOXES", "META", "PADDOCK", "CARRETERA")
# hacia donde apunta la flecha de cada cartel (va en el modelo; depende de donde lo pone circuit_props_config.json)
ARROW_RIGHT = (False, False, True, True)


def zone(i, w, h):
    c = np.zeros((h, w, 3), np.float32)
    c[:] = lin("e6e3d8")
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    b = h * .055
    edge = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    c = mix(c, lin("1b4f94"), (edge > b).astype(np.float32))
    c = mix(c, lin("e6e3d8"), checker(w, h, max(1, h // 16), .03, .97, .06, .185))
    return mix(c, lin("f4f1e6"), text_mask(w, h, [(ZONES[i], IMP, .5, .60, .42, .84, .10)]))


def chevron(i, w, h):
    bg, fg = (("14150f", "e8b91d"), ("e4e0d6", "b3231c"))[i]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x / w, np.abs(y / h - .5)
    c = np.zeros((h, w, 3), np.float32) + lin(bg)
    f = (x + y * 1.0)                                       # punta hacia la izquierda: >> hacia u=0
    f = (x - y * .9) * 2.0 + .45
    return mix(c, lin(fg), ((f % 1) < .5).astype(np.float32))


# zonas del atlas en px: x, y (desde abajo), ancho, alto
SIGN_RECTS = {}
for _i in range(6):
    SIGN_RECTS["ad%d" % _i] = ((_i % 2) * 1024, S - 320 * (_i // 2 + 1), 1024, 320)
for _i in range(4):
    SIGN_RECTS["zone%d" % _i] = ((_i % 2) * 768, S - 960 - 384 * (_i // 2 + 1), 768, 384)
for _i in range(2):
    SIGN_RECTS["chev%d" % _i] = (1536, S - 960 - 384 * (_i + 1), 512, 384)
SIGN_RECTS["arrow"] = (0, S - 960 - 768 - 160, 768, 160)
SIGN_RECTS["cloth"] = (768, S - 960 - 768 - 320, 1024, 320)  # reverso de las lonas
SIGN_RECTS["back"] = (0, 0, 768, 160)                        # reverso de las chapas


def signs():
    q = 4 if QUICK else 1
    n = S // q
    col, mt, rim = np.zeros((n, n, 3), np.float32), np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    for k, r in SIGN_RECTS.items():
        x, y, w, h = (a // q for a in r)
        i = int(k[-1]) if k[-1].isdigit() else 0
        if k.startswith("ad"):
            a = ad(i, w, h)
        elif k.startswith("zone"):
            a = zone(i, w, h)
        elif k.startswith("chev"):
            a = chevron(i, w, h)
        elif k == "arrow":
            a = mix(np.zeros((h, w, 3), np.float32) + lin("1b4f94"), lin("f4f1e6"), arrow_mask(w, h, .22, .78, .5, .40))
        else:
            a = np.zeros((h, w, 3), np.float32) + lin("bdb8a8" if k == "cloth" else "7d817f")
        col[y:y + h, x:x + w] = a
        yy, xx = np.mgrid[0:h, 0:w]
        rim[y:y + h, x:x + w] = smoothstep(40 / q, 0, np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)))
        mt[y:y + h, x:x + w] = 0 if k[:2] in ("ad", "cl") else 1       # 0 lona, 1 chapa
    v, u = np.mgrid[0:n, 0:n].astype(np.float32) * q / 8                # en unidades
    p = np.stack([u, v, np.zeros_like(u)], -1)
    n1, n2, n3 = fbm(p, .07, 800, 5), fbm(p, .45, 820, 5), fbm(p, 2.2, 840, 3)
    drip = fbm(p, .55, 860, 4, (1, .10, 1))
    col = mix(col, col.mean(-1, keepdims=True) * .7 + .25, .16)         # descolorido por el sol
    col = col * (.80 + .32 * n2[..., None])
    col = mix(col, lin("4e4433"), np.clip(smoothstep(.50, .74, drip) * .45 + smoothstep(.52, .70, n1) * .28, 0, .7))
    m = n1 * .4 + n2 * .35 + drip * .25 - .062 + rim * .085       # el oxido entra por los bordes
    chip = smoothstep(.565, .58, m) * mt
    col = mix(col, lin("7d4a2a"), smoothstep(.52, .565, m) * (1 - chip) * mt * .6)
    col = mix(col, rust_col(p, 880), chip)
    crease = (1 - smoothstep(0, .02, np.abs(fbm(p, .16, 890, 3) - .5))) * (1 - mt)
    col = mix(col, lin("d8d2c0"), crease * .12)
    g = np.where(mt > .5, .44, .30) - chip * .28 - smoothstep(.46, .68, drip) * .10 + (n3 - .5) * .08
    h = np.where(mt > .5, n3 * .3 - chip * 1.6, n2 * 1.5 + crease * .35)
    return [np.clip(a, 0, 1) for a in (col, normal(h, 1.8), g)]
