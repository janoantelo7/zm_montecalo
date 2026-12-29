"""
cartel_meta_texturas.py - texturas del portico de meta oxidado (FINISH + videomarcador). Solo necesita numpy.

  mc_img_meta_trim_c/n/g    2048x2048  acero pintado, oxido, pintura roja, crema, negro y chapa (16 px/u)
  mc_img_meta_panel_c/n/g   4096x2048  chapa del cartel (delante y detras) y cara de las letras (15 px/u)
  mc_img_meta_panel_e       4096x2048  la luz del foco central ya pintada sobre el letrero (emisiva)
  mc_img_meta_screen_c/e    2048x1024  matriz LED del videomarcador; la _e solo lleva los puntos encendidos.
                                       Tambien lleva las cifras del 0 al 9 y los modulos apagado y reventado

Los rotulos salen de cartel_meta_mascaras.npz (fuente Anton, licencia OFL), asi que no hace falta tener la fuente.
Las llama tools/build_and_deploy.ps1 cuando faltan los .tif:  python cartel_meta_texturas.py [--out CARPETA]
El modelo se hace con tools/blender/create_cartel_meta.py.
"""
import argparse
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BO3 = os.path.abspath(os.path.join(REPO, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "blender"))
import circuit_paint as P  # noqa: E402

fbm, mix, lin, ss = P.fbm, P.mix, P.lin, P.smoothstep
STRIPS = {"steel": (0, 512), "rust": (512, 512), "red": (1024, 256), "white": (1280, 256),
          "dark": (1536, 256), "plate": (1792, 256)}
PW, PH, PPU = 4096, 2048, 15.0
# zonas del atlas del cartel: x, y (desde abajo), ancho, alto en px
SIGN_W, SIGN_H, LET_H = 272.0, 46.0, 36.0
RECTS = {"front": (8, 1350, 4080, 690), "back": (8, 650, 4080, 690), "letters": (8, 60, 4080, 540)}
# matriz LED: 160x48 puntos de 12 px
LW, LH, LP = 160, 48, 12
SW, SH = 2048, 1024
SCREEN = (0, SH - LH * LP, LW * LP, LH * LP)            # zona de la imagen en marcha
DEAD = (0, 0, 32 * LP, 24 * LP)                         # modulo apagado y reventado
OFF = (392, 0, 32 * LP, 24 * LP)                        # modulo apagado (sin electricidad)


def digit_rect(d, size):
    """Sitio de la cifra d en el atlas (alineado a bloques DXT de 4 px y con margen negro para evitar sangrado):
    6x8 puntos la pequena (ambar, 72x96) y 12x15 la grande (roja, 144x180)."""
    w, h = 6 * size * LP, (7 * size + 1) * LP
    if size == 2:
        return 800 + d % 5 * (w + 16), 16 + (1 - d // 5) * (h + 24), w, h
    return 1608 + d % 5 * (w + 16), 32 + (1 - d // 5) * (h + 48), w, h


def rust(p, s):
    """Oxido con costra oscura y brotes naranjas."""
    c = mix(lin("4f3021"), lin("744628"), ss(.30, .70, fbm(p, .8, s, 5)))
    c = mix(c, lin("96532a"), ss(.50, .72, fbm(p, .28, s + 11, 5)) * .6)
    c = mix(c, lin("33201a"), ss(.50, .72, fbm(p, .45, s + 5, 5)) * .7)
    return c * (.86 + .28 * fbm(p, 3.0, s + 30, 2)[..., None])


# --- trim ----------------------------------------------------------------------
def enamel(name, c1, c2, seed, thr):
    """Pintura vieja: descolorida, con cercos de oxido, chorretones y desconchones."""
    P.STRIPS = STRIPS
    _, _, p = P.coords(name)
    n1, n2, n3 = fbm(p, .11, seed, 5), fbm(p, .55, seed + 20, 5), fbm(p, 2.6, seed + 40, 3)
    streak = fbm(p, 1.0, seed + 60, 4, (.10, .10, 1.4))
    col = mix(lin(c1), lin(c2), n2)
    col = mix(col, lin("5d5342"), ss(.48, .68, streak) * .5)
    m = n1 * .5 + n2 * .32 + streak * .18
    chip = ss(thr, thr + .012, m)
    col = mix(col, lin("8a4a24"), ss(thr - .06, thr, m) * (1 - chip) * .7)
    col = mix(col, rust(p, seed + 80), chip)
    return col, P.normal(n3 * .4 - chip * 2.2 + chip * n3 * 1.8, 2.2), .36 - .24 * chip + (n3 - .5) * .08


def heavy_rust():
    P.STRIPS = STRIPS
    _, _, p = P.coords("rust")
    n1, n3 = fbm(p, .4, 900, 5), fbm(p, 2.4, 920, 4)
    pit = ss(.58, .66, fbm(p, 1.4, 940, 3))
    col = rust(p, 960) * (.75 + .5 * n1[..., None])
    col = mix(col, lin("1c110d"), pit * .6)
    return col, P.normal(n3 * 2.2 + n1 * 2 - pit * 2.5, 2.2), .13 + (n3 - .5) * .1


def trim():
    out = [np.zeros((2048, 2048, 3), np.float32), np.zeros((2048, 2048, 3), np.float32), np.zeros((2048, 2048), np.float32)]
    P.STRIPS = STRIPS
    for n, f in (("steel", lambda: enamel("steel", "3d5560", "5b7480", 100, .492)), ("rust", heavy_rust),
                 ("red", lambda: enamel("red", "7a1712", "98261c", 200, .515)),
                 ("white", lambda: enamel("white", "aba48f", "c9c2ae", 300, .50)),
                 ("dark", lambda: enamel("dark", "1d2021", "303333", 400, .515)), ("plate", P.plate)):
        a, h = STRIPS[n]
        for o, x in zip(out, f()):
            o[a:a + h] = x
    return out


# --- cartel ----------------------------------------------------------------------
def grid(k):
    _, _, w, h = RECTS[k]
    v, u = np.mgrid[0:h, 0:w].astype(np.float32) / PPU
    return u, v, np.stack([u, v, np.full_like(u, 50.0 * (1 + list(RECTS).index(k)))], -1)


def runs(u, v, src, seed):
    """Chorretones de oxido que bajan desde cada punto (u, v, largo, fuerza)."""
    rnd = np.random.RandomState(seed)
    m = np.zeros_like(u)
    for x, y, ln, k in src:
        w = .35 + rnd.rand() * .9
        d = y - v
        wob = np.sin(v * (.5 + rnd.rand()) + rnd.rand() * 6) * .18
        a = np.exp(-((u - x - wob) / (w * (1 + d.clip(0) / ln * .7))) ** 2) * (d > 0) * np.exp(-(d.clip(0) / ln) ** 1.3)
        m = np.maximum(m, a * k)
    return m


def holes(u, v, n, seed):
    """Impactos de bala: agujero, borde de metal desnudo y cerco de oxido."""
    rnd = np.random.RandomState(seed)
    hole, rim, halo = (np.zeros_like(u) for _ in range(3))
    at = []
    cx = rnd.rand(4) * u.max()
    for i in range(n):
        x = (cx[i % 4] + rnd.randn() * 14) % u.max()
        y = rnd.uniform(3, v.max() - 3)
        r = np.sqrt((u - x) ** 2 + (v - y) ** 2)
        hole = np.maximum(hole, ss(.42, .34, r))
        rim = np.maximum(rim, ss(.85, .6, r))
        halo = np.maximum(halo, ss(2.4, .7, r))
        at.append((x, y, rnd.uniform(4, 13), .8))
    return hole, rim, halo, at


def worn(k, col, seed, thr, bolts, bullets, fade):
    """Envejece una chapa pintada. Devuelve color, normal y gloss."""
    u, v, p = grid(k)
    W, H = u.max(), v.max()
    n1, n2, n3 = fbm(p, .045, seed, 5), fbm(p, .35, seed + 20, 5), fbm(p, 2.2, seed + 40, 3)
    drip = fbm(p, .7, seed + 60, 4, (1, .07, 1))
    col = mix(col, col.mean(-1, keepdims=True) * .65 + .22, fade)
    col = col * (.78 + .36 * n2[..., None])
    hole, rim, halo, at = holes(u, v, bullets, seed)
    rnd = np.random.RandomState(seed + 1)
    top = [(rnd.rand() * W, H, rnd.uniform(8, 30), rnd.uniform(.5, 1)) for _ in range(46)]
    run = runs(u, v, top + at + [(x, y, rnd.uniform(6, 20), .9) for x, y in bolts], seed + 2)
    edge = np.minimum(np.minimum(u, W - u), np.minimum(v * .8, H - v))
    m = n1 * .46 + n2 * .30 + drip * .24 + ss(5, 0, edge) * .075 + run * .035
    chip = ss(thr, thr + .010, m)
    col = mix(col, lin("4a3f30"), ss(.47, .72, drip) * .5)
    col = mix(col, lin("8b4a22"), np.clip(run * (.55 + .6 * n2) * .95, 0, .9))
    col = mix(col, lin("8f4f27"), ss(thr - .05, thr, m) * (1 - chip) * .75)
    col = mix(col, rust(p, seed + 80), np.maximum(chip, halo * .8))
    col = mix(col, lin("8d8a83"), rim * .7)
    col = mix(col, lin("050505"), hole)
    h = n3 * .35 - chip * 2.4 + chip * n3 * 2 - rim * 3 - hole * 6
    return col, P.normal(h, 2.0), .40 - .28 * np.maximum(chip, run * .6) - hole * .3 + (n3 - .5) * .07


def panel(masks):
    out = [np.zeros((PH, PW, 3), np.float32), np.zeros((PH, PW, 3), np.float32) + (.5, .5, 1), np.zeros((PH, PW), np.float32)]
    # delante: esmalte crema, cuadros negros en los extremos y la huella limpia de la letra descolgada
    u, v, _ = grid("front")
    c = np.zeros(u.shape + (3,), np.float32) + lin("cfc7b0")
    sq = SIGN_H / 6
    chk = ((np.floor(u / sq) + np.floor(v / sq)) % 2 < .5) & ((u < sq * 4) | (u > SIGN_W - sq * 4))
    c = mix(c, lin("191a1a"), chk.astype(np.float32))
    ghost = masks["ghost"].astype(np.float32) / 255
    bolts = [(x, y) for x in np.arange(4, SIGN_W, 22) for y in (2.4, SIGN_H - 2.4)]
    a = worn("front", c, 1000, .552, bolts, 26, .18)
    col = mix(a[0], lin("ded8c4") * (.9 + .15 * fbm(grid("front")[2], .8, 1500, 3)[..., None]), ghost * (a[2] > .22) * .75)
    parts = {"front": (col, a[1], a[2])}
    # detras: gris con el rotulo a plantilla
    u = grid("back")[0]
    c = np.zeros(u.shape + (3,), np.float32) + lin("56686f")
    c = mix(c, lin("cbc4ae"), masks["back"].astype(np.float32) / 255 * .85)
    parts["back"] = worn("back", c, 2000, .508, [(x, y) for x, y in bolts if int(x) % 3], 26, .12)
    u = grid("letters")[0]
    parts["letters"] = worn("letters", np.zeros(u.shape + (3,), np.float32) + lin("9c1f17"), 3000, .562, [], 14, .10)
    for k, (x, y, w, h) in RECTS.items():
        for o, q in zip(out, parts[k]):
            o[y:y + h, x:x + w] = q
    return out


# --- videomarcador -----------------------------------------------------------------
_F = {
    "A": "0E11111F111111", "B": "1E11111E11111E", "C": "0E11101010110E", "D": "1E11111111111E", "E": "1F10101E10101F",
    "F": "1F10101E101010", "G": "0E11101711110F", "H": "1111111F111111", "I": "0E04040404040E", "J": "0702020202120C", "K": "11121418141211",
    "L": "1010101010101F", "M": "111B1515111111", "N": "11191915131311", "O": "0E11111111110E", "P": "1E11111E101010",
    "R": "1E11111E141211", "S": "0F10100E01011E", "T": "1F040404040404", "U": "1111111111110E", "V": "11111111110A04",
    "Y": "11110A04040404", "0": "0E11131519110E", "1": "040C040404040E", "2": "0E11010204081F", "3": "1F02040201110E",
    "4": "02060A121F0202", "5": "1F101E0101110E", "6": "0608101E11110E", "7": "1F010204080808", "8": "0E11110E11110E",
    "9": "0E11110F01020C", ".": "00000000000C0C", ":": "000C0C000C0C00", "/": "00010204081000", "-": "0000001F000000", " ": "0" * 14}


def write(img, x, y, txt, rgb, k=1, adv=6):
    """Texto 5x7; y = fila de arriba, contando desde arriba."""
    for ch in txt:
        rows = [int(_F[ch][i:i + 2], 16) for i in range(0, 14, 2)]
        for j, r in enumerate(rows):
            for i in range(5):
                if r >> (4 - i) & 1:
                    img[y + j * k:y + j * k + k, x + i * k:x + i * k + k] = rgb
        x += adv * k


# Cifras que cambia el script (_zm_montecalo_marcador.gsc): x, y desde arriba, numero de cifras, tamano y color
AMBER, RED, GREEN, WHITE = (1, .52, .06), (1, .07, .03), (.15, .9, .2), (.9, .85, .7)
ROWS = ("TANK", "NIKO", "RICHT", "TAKEO")               # Dempsey, Nikolai, Richtofen y Takeo
COLS = {"bajas": (32, 4), "headshots": (60, 3), "caidas": (82, 2)}
ROW_Y = lambda i: 9 + 8 * i                            # noqa: E731
FIELDS = {"ronda": (111, 9, 3, 2, RED)}
for _i in range(4):
    for _k, (_x, _n) in COLS.items():
        FIELDS["%s_%d" % (_k, _i)] = (_x, ROW_Y(_i), _n, 1, AMBER)


def leds():
    """Parte fija de la pantalla, 160x48 puntos (fila 0 = arriba), y brillo de cada punto."""
    im = np.zeros((LH, LW, 3), np.float32)
    for x, t in ((32, "BAJAS"), (66, "HS"), (82, "KO")):
        write(im, x, 0, t, WHITE)
    for i, n in enumerate(ROWS):
        write(im, 1, ROW_Y(i), n, GREEN)
    write(im, 2, 41, "CARRERA DETENIDA", RED)
    write(im, 114, 1, "RONDA", WHITE)
    rnd = np.random.RandomState(935)
    k = np.ones((LH, LW), np.float32)
    live = np.zeros((LH, LW), bool)                     # aqui no hay averias: se tienen que leer las cifras
    for x, y, n, s, _ in FIELDS.values():
        live[y - 1:y + 7 * s + 1, x - 1:x + 6 * s * n] = True
    for x in (9, 41, 77, 118, 131, 149):                                               # columnas muertas
        k[rnd.randint(0, 30):, x] *= .06
    k[40:, 32:64] *= np.where(np.arange(8)[:, None] % 5 == 2, .12, .8)                 # filas quemadas
    blot = P.fbm(np.stack(np.broadcast_arrays(np.arange(LW)[None, :], np.arange(LH)[:, None], 7.0), -1), .11, 77, 3)
    k *= 1 - ss(.60, .68, blot) * .95                                                  # manchas apagadas
    k *= np.where(rnd.rand(LH, LW) < .035, .03, 1)
    k[:40, :31] = np.where(rnd.rand(40, 31) < .05, .05, 1)                             # nombres y titulos: solo puntos sueltos
    k[:8] = np.where(rnd.rand(8, LW) < .05, .05, 1)
    k[live] = 1
    k *= rnd.uniform(.78, 1, (LH, LW))
    stuck = (rnd.rand(LH, LW) < .003) & ~live
    im[stuck] = RED
    return im, k


def draw(im, dirt):
    """Pinta una matriz de puntos (fila 0 = abajo). Devuelve el color y solo lo que emite luz."""
    n, m = im.shape[:2]
    y, x = (np.mgrid[0:LP, 0:LP].astype(np.float32) + .5) / LP - .5
    r = np.sqrt(x * x + y * y)
    dot, lens = np.tile(ss(.40, .30, r), (n, m)), np.tile(ss(.16, .0, r), (n, m))
    cell = np.ones((LP, LP, 1), np.float32)
    big = np.kron(im, cell)
    pad = np.pad(im, ((1, 1), (1, 1), (0, 0)))                                         # brillo que llega de los puntos vecinos
    halo = np.kron((pad[2:, 1:-1] + pad[:-2, 1:-1] + pad[1:-1, 2:] + pad[1:-1, :-2]) / 4, cell)
    base = lin("0a0a0b") * (.7 + .5 * dot[..., None]) + lin("241a12") * dirt[..., None] * .55
    color = base + halo * .05 + big * dot[..., None] * (.80 - .55 * dirt[..., None]) + big * lens[..., None] * .2
    return color, halo * .06 + big * np.maximum(dot, lens)[..., None] * (.9 - .5 * dirt[..., None])


def screen():
    """Devuelve el atlas de la pantalla (color) y su emision."""
    c, glow = np.zeros((SH, SW, 3), np.float32), np.zeros((SH, SW, 3), np.float32)
    im, k = leds()
    h, w = LH * LP, LW * LP
    v, u = np.mgrid[0:h, 0:w].astype(np.float32) / LP * 1.25
    p = np.stack([u, v, np.zeros_like(u)], -1)
    dirt = ss(.44, .70, fbm(p, .10, 50, 5)) * .5 + ss(.48, .72, fbm(p, .8, 60, 3, (1, .1, 1))) * .4
    x0, y0, _, _ = SCREEN
    c[y0:y0 + h, x0:x0 + w], glow[y0:y0 + h, x0:x0 + w] = draw((im * k[..., None])[::-1], dirt)
    # modulo apagado, y el mismo con un impacto y grietas
    x0, y0, w, h = OFF
    q = draw(np.zeros((24, 32, 3), np.float32), dirt[:h, :w])[0]
    c[y0:y0 + h, x0:x0 + w] = q
    x0, y0, w, h = DEAD
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = xx - w * .62, yy - h * .55
    rr, an = np.sqrt(dx * dx + dy * dy) / LP, np.arctan2(dy, dx)
    wob = (fbm(np.stack([dx / LP, dy / LP, np.zeros_like(dx)], -1), .3, 70, 3) - .5) * 1.1
    cr = np.full(rr.shape, 99., np.float32)
    for t in np.linspace(-3, 3, 11)[:-1] + np.array([.1, -.2, .15, 0, .2, -.1, .1, -.15, .2, 0]):
        cr = np.minimum(cr, np.abs(np.angle(np.exp(1j * (an + wob - t)))) * rr)
    q = mix(q, lin("77736a"), ss(.16, .04, cr) * ss(15, 3, rr) * .8)
    c[y0:y0 + h, x0:x0 + w] = mix(q, lin("020202"), ss(2.6, 2.0, rr + wob * 2))
    # cifras del 0 al 9
    for size, rgb in ((1, AMBER), (2, RED)):
        for d in range(10):
            x0, y0, w, h = digit_rect(d, size)
            im = np.zeros((h // LP, w // LP, 3), np.float32)
            write(im, 0, 0, str(d), rgb, size)
            im *= np.random.RandomState(d).uniform(.8, 1, im.shape[:2])[..., None]
            c[y0:y0 + h, x0:x0 + w], glow[y0:y0 + h, x0:x0 + w] = draw(im[::-1], np.full((h, w), .12, np.float32))
    return c, glow


def lamp_glow(color, finish):
    """Luz del foco central pintada sobre el letrero (emision): mancha calida y sombra de las letras."""
    out = np.zeros((PH, PW, 3), np.float32)
    lamp = np.array([33.0 - 12.0, SIGN_W / 2, 55.0])                                   # distancia a la chapa, u, v
    warm = np.array([1.0, .74, .44], np.float32)
    fh, fw = finish.shape

    def pool(u, v, near):
        x = lamp[0] - near
        d2 = x * x + (u - lamp[1]) ** 2 + (v - lamp[2]) ** 2
        e = x / d2 ** 1.5
        return np.clip(e / (21.0 / 24.0 ** 3), 0, 1) ** .42                            # comprimido: si no, se quema arriba
    u, v, _ = grid("front")
    shade = np.zeros_like(u)
    for depth in (2.5, 4.5, 6.2):                                                      # la letra tapa el rayo hacia el foco
        t = depth / lamp[0]
        i = np.clip(((v + (lamp[2] - v) * t) * PPU / 3).astype(int), 0, fh - 1)
        j = np.clip(((u + (lamp[1] - u) * t) * PPU / 3).astype(int), 0, fw - 1)
        shade = np.maximum(shade, finish[i, j].astype(np.float32) / 255)
    x, y, w, h = RECTS["front"]
    out[y:y + h, x:x + w] = color[y:y + h, x:x + w] * (pool(u, v, 0) * (1 - .86 * shade))[..., None] * warm
    u, v, _ = grid("letters")
    x, y, w, h = RECTS["letters"]
    out[y:y + h, x:x + w] = color[y:y + h, x:x + w] * pool(u, v + 5, 6.2)[..., None] * warm
    return out


def write_tif(path, a):
    """TIFF RGB de 8 bits. `a` viene con la fila 0 abajo."""
    a = a[::-1]
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, -1)
    h, w, n = a.shape
    raw = np.clip(np.rint(a * 255), 0, 255).astype(np.uint8).tobytes()
    off = 8 + 2 + 12 * 9 + 4
    e = [(256, 4, 1, w), (257, 4, 1, h), (258, 3, 3, off), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, off + 6),
         (277, 3, 1, 3), (278, 4, 1, h), (279, 4, 1, len(raw))]
    with open(path, "wb") as fh:
        fh.write(struct.pack("<2sHI", b"II", 42, 8) + struct.pack("<H", 9) + b"".join(struct.pack("<HHII", *x) for x in e)
                 + struct.pack("<I", 0) + struct.pack("<3H", 8, 8, 8) + raw)


def make(out, solo=""):
    os.makedirs(out, exist_ok=True)
    masks = np.load(os.path.join(HERE, "cartel_meta_mascaras.npz"))
    todo = {}
    if solo in "mc_img_meta_screen":
        todo.update(zip(("mc_img_meta_screen_c", "mc_img_meta_screen_e"), screen()))
    for n, fn in (("mc_img_meta_trim", trim), ("mc_img_meta_panel", lambda: panel(masks))):
        if solo not in n:
            continue
        c, nm, g = fn()
        nm = nm.copy()
        nm[..., 1] = 1 - nm[..., 1]                      # BO3 usa DirectX: verde hacia abajo
        todo.update({n + "_c": c, n + "_n": nm, n + "_g": g})
        if n == "mc_img_meta_panel":
            todo[n + "_e"] = lamp_glow(c, masks["finish"])
    for n, a in todo.items():
        write_tif(os.path.join(out, n + ".tif"), np.clip(a, 0, 1))
        print("[TEXTURA]", n + ".tif", a.shape[1], "x", a.shape[0])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", default="", help="solo las texturas cuyo nombre contenga esto")
    ap.add_argument("--out", default=os.path.join(BO3, "texture_assets", "zm_montecalo"))
    a = ap.parse_args()
    make(a.out, a.solo)
