"""vista_terreno.py - textura del relieve de fondo (montes), con detalle de cerca. Solo numpy.

Antes todo el fondo (1 km) compartia una imagen de 2048 px: medio metro por pixel, y alrededor del castillo
un color liso porque la hoja del LiDAR no llega. Ahora el relieve se reparte en losetas cuadradas
(`mc_mat_vista_monte_NN`), pequenas junto al circuito y al castillo y grandes a lo lejos, y cada una lleva su
color y su normal:

  - color general: ortofoto real del LiDAR donde existe; fuera de ella, el tono de cada tipo de suelo;
  - tipo de suelo: prado, monte bajo, tierra de bosque y roca, segun bosque, pendiente y manchas naturales;
  - detalle: fotos reales de suelo (Poly Haven, CC0, `texturas_monte/`), cada una muestreada dos veces con giro y
    escala distintos para que no se note la repeticion.

Lo usa gen_vista.py; las losetas y sus medidas salen de la malla, siempre iguales. Ajustes en `vista_config.json`
-> `terreno_monte`.
"""
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'texturas_monte')
CLASES = ('prado', 'monte_bajo', 'tierra', 'roca')


def nombre(i):
    return 'mc_mat_vista_monte_%02d' % i, 'mc_img_vista_monte_%02d_c' % i, 'mc_img_vista_monte_%02d_n' % i


# --------------------------------------------------------------------------- losetas
def _dist_vista(cfg, rect, cast, x0, y0, s):
    """Distancia de la loseta (x0, y0, lado s) a donde puede estar el jugador: circuito o muralla."""
    rx0, rx1, ry0, ry1 = rect
    d = math.hypot(max(rx0 - x0 - s, x0 - rx1, 0), max(ry0 - y0 - s, y0 - ry1, 0))
    if cast is not None:
        q = math.hypot(cast[0] - min(max(cast[0], x0), x0 + s), cast[1] - min(max(cast[1], y0), y0 + s))
        d = min(d, max(q - cfg['radio_castillo_m'], 0))
    return d


def repartir(v, cfg, puntos):
    """Losetas (x0, y0, lado) que cubren `puntos` (N, 2); parte las que se verian borrosas."""
    lo = puntos.min(0)
    lado = float((puntos.max(0) - lo).max()) + .5
    cast = v.sitio.c if v.sitio else None
    out = []

    def partir(x0, y0, s, pts):
        if not len(pts):
            return
        d = _dist_vista(cfg, v.rect, cast, x0, y0, s)
        if s / 2 >= cfg['loseta_min_m'] and s / cfg['tamano_px'] > max(cfg['nitidez'] * d, cfg['m_px_min']):
            h = s / 2
            for i in (0, 1):
                for j in (0, 1):
                    a, b = x0 + i * h, y0 + j * h
                    partir(a, b, h, pts[(pts[:, 0] >= a) & (pts[:, 0] < a + h) & (pts[:, 1] >= b) & (pts[:, 1] < b + h)])
        else:
            out.append((x0, y0, s))

    partir(lo[0] - .25, lo[1] - .25, lado, puntos)
    return out


def asignar(v, cfg, mallas):
    """Reparte los triangulos de `mallas` ([Mesh]) en losetas y rehace materiales y UV.

    Devuelve ([(x0, y0, ancho, alto)], [lista de indices de loseta por malla]). Un triangulo va entero a la loseta
    de su centro; el recuadro de cada loseta crece hasta contenerlo, asi que no hay que cortar la malla."""
    M = 39.37
    P = [np.array(m.verts)[:, :2] / M for m in mallas]
    T = [np.array([[c[0] for c in t[1]] for t in m.tris]) for m in mallas]
    C = [p[t].mean(1) for p, t in zip(P, T)]
    los = repartir(v, cfg, np.concatenate(C))
    de = []
    for c in C:
        k = np.full(len(c), -1)
        for i, (x0, y0, s) in enumerate(los):
            k[(c[:, 0] >= x0) & (c[:, 0] < x0 + s) & (c[:, 1] >= y0) & (c[:, 1] < y0 + s)] = i
        assert (k >= 0).all()
        de.append(k)
    cajas = []
    for i in range(len(los)):
        q = np.concatenate([p[t[k == i]].reshape(-1, 2) for p, t, k in zip(P, T, de)])
        a, b = q.min(0) - .3, q.max(0) + .3
        cajas.append((float(a[0]), float(a[1]), float(b[0] - a[0]), float(b[1] - a[1])))
    usados = []
    for m, p, k in zip(mallas, P, de):
        u = sorted(set(k.tolist()))
        pos = {i: j for j, i in enumerate(u)}
        nuevos = []
        for (_, esq), i in zip(m.tris, k):
            x0, y0, w, h = cajas[i]
            nuevos.append((pos[i], [(vi, n, ((p[vi][0] - x0) / w, (y0 + h - p[vi][1]) / h)) for vi, n, _ in esq]))
        m.tris = nuevos
        usados.append(u)
    return cajas, usados


def medida_px(cfg, m, dist):
    """Potencia de 2 que da la nitidez pedida para `m` metros vistos a `dist`."""
    quiere = m / max(cfg['nitidez'] * dist, cfg['m_px_min'])
    tope = cfg.get('max_px', cfg['tamano_px'])
    return int(min(max(2 ** math.ceil(math.log2(quiere) - .35), 256), tope))


# --------------------------------------------------------------------------- pintura
def _ruido(x, y, paso, semilla):
    """Ruido suave en metros del mapa (0..1), igual en todas las losetas."""
    n = 256
    t = np.random.default_rng(semilla).random((n, n)).astype(np.float32)
    fx, fy = x / paso, y / paso
    ix, iy = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
    a, b = (fx - ix).astype(np.float32), (fy - iy).astype(np.float32)
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    i0, i1, j0, j1 = iy % n, (iy + 1) % n, ix % n, (ix + 1) % n
    return (t[i0, j0] * (1 - a) + t[i0, j1] * a) * (1 - b) + (t[i1, j0] * (1 - a) + t[i1, j1] * a) * b


def _fbm(x, y, paso, semilla, oct=4):
    s, k, tot = 0, 1.0, 0
    c, d = math.cos(.6), math.sin(.6)
    for i in range(oct):
        s = s + k * _ruido(x, y, paso / 2 ** i, semilla + i)
        tot += k
        k *= .55
        x, y = c * x - d * y, d * x + c * y
    return s / tot


def _paso(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _mips(a):
    """Niveles reducidos a la mitad, para muestrear sin grano a lo lejos."""
    out = [a]
    while a.shape[0] > 8:
        a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
        out.append(a)
    return out


class Pintor:
    def __init__(self, v, cfg, read_gray, read_rgb):
        self.v, self.cfg = v, cfg
        self.src = {}
        for c in CLASES + ('hierba',):
            rgb = read_rgb(os.path.join(SRC, c + '_c.png')).astype(np.float32)
            h = read_gray(os.path.join(SRC, c + '_h.png')).astype(np.float32) / 255
            ratio = rgb / rgb.mean((0, 1))                              # solo el dibujo: el tono lo pone el mapa
            gris = ratio.mean(-1, keepdims=True)
            ratio = gris + (ratio - gris) * cfg['color_foto'][c]
            self.src[c] = _mips(np.concatenate([ratio, h[..., None]], -1))
        # la ortofoto trae sombras azules y pixeles sueltos; aqui solo interesa el tono general
        r = v.real
        if r.rgb1 is not None:
            a = r.rgb1
            for _ in range(2):
                p = np.pad(a, ((1, 1), (1, 1), (0, 0)), 'edge')
                a = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 2 * a) / 6
            self.orto = a
        else:
            self.orto = None

    def muestra(self, clase, x, y, px, giro, escala, dx):
        """Foto `clase` en metros del mapa; `escala` multiplica su tamano real."""
        m = self.src[clase]
        lado = self.cfg['fotos_m'][clase] * escala
        n = min(max(int(math.log2(max(px / (lado / m[0].shape[0]), 1)) + .5), 0), len(m) - 1)
        t = m[n]
        N = t.shape[0]
        c, s = math.cos(giro), math.sin(giro)
        fx = ((c * x - s * y) / lado * N + dx * N) % N
        fy = ((s * x + c * y) / lado * N + dx * 1.7 * N) % N
        i, j = fy.astype(np.int32), fx.astype(np.int32)
        a, b = (fx - j)[..., None], (fy - i)[..., None]
        i, j = i % N, j % N
        i1, j1 = (i + 1) % N, (j + 1) % N
        return (t[i, j] * (1 - a) + t[i, j1] * a) * (1 - b) + (t[i1, j] * (1 - a) + t[i1, j1] * a) * b

    def general(self, x, y):
        """Datos suaves: color general y peso de cada tipo de suelo (se calculan a baja resolucion)."""
        v, cfg = self.v, self.cfg
        sx, sy, f = v.source(x, y)
        g = v.sitio.ground if v.sitio else None
        z = g(v, x, y) if g else v.z(x, y)
        e = 1.5
        zx = (g(v, x + e, y) if g else v.z(x + e, y)) - z
        zy = (g(v, x, y + e) if g else v.z(x, y + e)) - z
        pend = np.hypot(zx, zy) / e
        # bosque: borde irregular, no la rejilla de 5 m
        q = _fbm(x, y, 9, 40) - .5
        bosque = np.clip(v.real.is_forest(sx + q * 14, sy + q * 14).astype(np.float32), 0, 1)
        lejos = _paso(1.05, 1.4, f)                                     # alli el mapa comprime la distancia: el bosque real
        manto = .7 * _paso(.57, .66, _fbm(x, y, 38, 70) * .75 + (q + .5) * .25)   # saldria en rayas, asi que va por manchas
        bosque = bosque * (1 - lejos) + manto * lejos
        en, no = v.real.to_real(sx, sy)
        fx, fy = en - 496000.0, no - 4774000.0
        wo = _paso(0, 60, np.minimum(np.minimum(fx, 1000 - fx), np.minimum(fy, 1000 - fy)))
        wo = wo * _paso(1.6, 1.05, f)                                   # la ortofoto vale donde el mapa va a escala real
        if self.orto is None:
            wo = wo * 0
        n1, n2, n3 = _fbm(x, y, 42, 10), _fbm(x, y, 17, 20), _fbm(x, y, 7, 30)
        roca = _paso(.50, .95, pend * (1 - .45 * lejos) + (n2 - .5) * .9) * _paso(.40, .62, n3 + .2 * pend)
        roca = np.maximum(roca, _paso(.66, .76, n2 * .6 + n1 * .4) * .9)    # afloramientos en llano
        tierra = np.clip(bosque * .75 + _paso(.62, .74, n3 * .5 + n1 * .5) * .7, 0, 1)
        monte = _paso(.44, .62, n1 * .7 + n3 * .3 + .25 * np.minimum(pend, 1))
        if v.sitio:                                                     # el castillo tiene cesped cuidado y bordes pisados
            foso = v.sitio.ring_dist(x, y)
            cuidado = 1 - _paso(6, 24, foso)
            roca, monte = roca * (1 - cuidado), monte * (1 - .8 * cuidado)
            bordes = np.minimum(v.sitio.plaza_dist(x, y), np.maximum(v.road_dist(x, y) - 6.2, 0))
            pisado = 1 - _paso(.4, 3.2, np.maximum(bordes, 0) + (n3 - .5) * 3)
            tierra, roca = np.maximum(tierra * (1 - cuidado), pisado * .9), roca * (1 - pisado)
        w = np.zeros(x.shape + (4,), np.float32)
        w[..., 3] = roca
        w[..., 2] = tierra * (1 - roca)
        w[..., 1] = monte * (1 - w[..., 3] - w[..., 2])
        w[..., 0] = np.clip(1 - w[..., 1:].sum(-1), 0, 1)
        tono = np.array([cfg['tonos'][c] for c in CLASES], np.float32)
        base = w @ tono
        if self.orto is not None:
            gx, gy = np.clip(fx - .5, 0, 998.9), np.clip(fy - .5, 0, 998.9)
            i, j = gy.astype(int), gx.astype(int)
            a, b = (gx - j)[..., None], (gy - i)[..., None]
            o = self.orto
            real = (o[i, j] * (1 - a) + o[i, j + 1] * a) * (1 - b) + (o[i + 1, j] * (1 - a) + o[i + 1, j + 1] * a) * b
            lum = real @ np.array([.299, .587, .114], np.float32)
            azul = np.clip((real[..., 2] - np.maximum(real[..., 0], real[..., 1] * .92)) / 25, 0, 1)[..., None]
            real = real * (1 - azul) + (lum[..., None] * np.array([.86, 1.0, .74], np.float32)) * azul   # sin charcos azules
            k = cfg['orto_ajuste']
            lum, lb = lum[..., None], (base @ np.array([.299, .587, .114], np.float32))[..., None]
            real = real * (1 - k['tono']) + base / lb * lum * k['tono']   # la foto aerea tira a cian: acerca su tono al del suelo
            real = np.clip((real - 92) * k['contraste'] + 92 * k['brillo'], 26, 150)
            peso = (wo * (1 - .55 * roca))[..., None]
            base = base * (1 - peso) + real * peso
        base = base * (.86 + .28 * _fbm(x, y, 70, 50))[..., None]       # manchas grandes, claras y oscuras
        return np.concatenate([base, w], -1).astype(np.float32)

    def bloque(self, g, x, y, px):
        """Color y altura por tipo de suelo de un trozo de loseta; `g` es general() ya ampliado."""
        cfg = self.cfg
        mez = _paso(.42, .58, _ruido(x, y, 6.5, 60) * .7 + _ruido(x, y, 1.9, 61) * .3)[..., None]
        fina = self.muestra('hierba', x, y, px, 1.1, 1.0, .5)           # briznas y ramitas de cerca
        capas = []
        for k, c in enumerate(CLASES):
            if g[..., 3 + k].max() < .01:
                capas.append(np.concatenate([np.ones_like(g[..., :3]), np.full_like(mez, .5)], -1))
                continue
            t = (self.muestra(c, x, y, px, .4 + k, 1.0, .13 * k) * (1 - mez)
                 + self.muestra(c, x, y, px, 2.3 + k * 1.7, 1.37, .37 + .21 * k) * mez)
            if k < 2:
                t = np.concatenate([t[..., :3] * (1 + (fina[..., :3] - 1) * .75), t[..., 3:] * .7 + fina[..., 3:] * .3], -1)
            capas.append(t)
        # mezcla por altura: la piedra asoma entre la hierba en vez de fundirse con ella
        h = np.stack([c[..., 3] for c in capas], -1)
        w = (np.maximum(g[..., 3:], 1e-4) * np.exp((h - .5) * cfg['mezcla_altura'])) ** 1.6
        w /= w.sum(-1, keepdims=True)
        det = sum(c[..., :3] * w[..., k:k + 1] for k, c in enumerate(capas))
        col = g[..., :3] * np.maximum(1 + (det - 1) * cfg['fuerza_color'], .12) * cfg['brillo']
        col = np.where(col > 150, 150 + (col - 150) * .4, col)
        return np.clip(col + .5, 6, 200).astype(np.uint8), h * w

    def pinta(self, caja, W, H):
        """(color H x W x 3, normal H x W x 3) de una loseta. Fila 0 = +Y."""
        x0, y0, an, al = caja
        cfg = self.cfg
        px = max(an / W, al / H)
        R = 8                                                           # lo suave, 8 veces mas basto
        gx = np.linspace(x0, x0 + an, W // R + 1)
        gy = np.linspace(y0 + al, y0, H // R + 1)
        gen = self.general(*np.meshgrid(gx, gy))
        color = np.empty((H, W, 3), np.uint8)
        alto = np.empty((H, W), np.float32)
        rel = np.array([cfg['relieve_m'][c] for c in CLASES], np.float32)
        B = 512                                                         # por bloques: cabe en cache y se saltan capas
        for r0 in range(0, H, B):
            for c0 in range(0, W, B):
                fil, col = np.arange(r0, min(r0 + B, H)), np.arange(c0, min(c0 + B, W))
                fv, fu = (fil + .5) / R, (col + .5) / R
                iv, ju = fv.astype(int), fu.astype(int)
                av = (fv - iv).astype(np.float32)[:, None, None]
                au = (fu - ju).astype(np.float32)[None, :, None]
                g = gen[iv[0]:iv[-1] + 2, ju[0]:ju[-1] + 2]
                iv, ju = iv - iv[0], ju - ju[0]
                g = g[iv] * (1 - av) + g[iv + 1] * av
                g = g[:, ju] * (1 - au) + g[:, ju + 1] * au
                x, y = np.meshgrid((x0 + (col + .5) * an / W).astype(np.float32),
                                   (y0 + al - (fil + .5) * al / H).astype(np.float32))
                c, h = self.bloque(g, x, y, px)
                alto[r0:r0 + B, c0:c0 + B] = h @ rel
                color[r0:r0 + B, c0:c0 + B] = c
        gy_, gx_ = np.gradient(alto, al / H, an / W)
        n = np.stack([-gx_, -gy_, np.ones_like(alto)], -1)              # verde hacia abajo (DirectX), como las demas
        n[..., :2] *= cfg['fuerza_normal']
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        return color, np.clip(n * 127.5 + 128, 0, 255).astype(np.uint8)
