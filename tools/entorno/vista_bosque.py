"""vista_bosque.py - relleno del bosque que rodea el circuito. Solo numpy; lo usa gen_vista.py.

El LiDAR solo da la punta de los arboles altos (uno cada 6-7 m), asi que entre los troncos se veia el monte.
Aqui se rellena el mismo bosque (`bosque_5m.png`), siempre fuera de lo jugable, con:

  - `cerca`: arboles con volumen (tronco y ramas sueltas en todas direcciones), los que se ven desde la pista;
  - `lejos`: arboles en planos cruzados, con el atlas de siempre, entre los del LiDAR;
  - `mata`: sotobosque (helecho, tojo y laurel) que tapa el hueco entre los troncos.

La separacion cambia por zonas y cada pie sale al azar, para que no se vean filas. Ajustes en
`vista_config.json` -> `bosque`. Atlas propio `mc_img_vista_bosque_c` (2048 x 1024, 4 x 2 celdas).
"""
import math

import numpy as np

from vista_terreno import _fbm, _paso

ESPECIES = ('euca', 'pino', 'roble')
MAT = 1                                                                  # material del atlas propio en mc_env_vista_trees_NN
CELDAS = ('euca', 'pino', 'roble', 'corteza', 'helecho', 'tojo', 'laurel', 'zarza')


# --------------------------------------------------------------------------- donde va cada pie
def _sembrar(rng, x, y, sep, ocupados, dist_ocup):
    """Indices de los candidatos que caben: a `dist_ocup` de los `ocupados` y a la media de sus `sep` entre si."""
    c = 8.0                                                              # celda mayor que cualquier separacion
    rej = {}

    def vecinos(a, b):
        gx, gy = int(a // c), int(b // c)
        return (q for u in (-1, 0, 1) for w in (-1, 0, 1) for q in rej.get((gx + u, gy + w), ()))

    for px, py in ocupados:
        rej.setdefault((int(px // c), int(py // c)), []).append((px, py, None))
    out = []
    for i in rng.permutation(len(x)):
        a, b, s = float(x[i]), float(y[i]), float(sep[i])
        if all((a - p) ** 2 + (b - q) ** 2 >= (dist_ocup if r is None else (r + s) / 2) ** 2 for p, q, r in vecinos(a, b)):
            rej.setdefault((int(a // c), int(b // c)), []).append((a, b, s))
            out.append(i)
    return np.array(sorted(out), int)


def plantar(v, cfg, native, cards, dist_carretera, heli):
    """{'cerca': (n, 5), 'lejos': (n, 4), 'mata': (n, 5)}: x, y, z, altura (m) y tipo."""
    rng = np.random.default_rng(20261227)
    R = v.r0 - 5
    n = int(4 * R * R * 1.1)                                             # algo mas de un candidato por m2
    x, y = v.cx + (rng.random(n) * 2 - 1) * R, v.cy + (rng.random(n) * 2 - 1) * R
    d = v.edge(x, y)[0]
    ok = (np.hypot(x - v.cx, y - v.cy) < R) & (d > cfg['desde_m'])
    x, y, d = x[ok], y[ok], d[ok]
    q, q2 = _fbm(x, y, 11, 80) - .5, _fbm(x, y, 11, 90) - .5             # borde del bosque irregular
    ok = v.real.is_forest(x + q * 16, y + q2 * 16) & (v.road_dist(x, y) > v.half_road + 4)
    ok &= np.hypot(x - heli[0], y - heli[1]) > heli[2]
    x, y, d = x[ok], y[ok], d[ok]
    ok = dist_carretera(x, y) > cfg['margen_carretera_m']
    if v.sitio:                                                          # no tapar el castillo desde la pasarela
        a, c = np.array(cfg['pasarela_m'], float), v.sitio.c
        u = (c - a) / np.hypot(*(c - a))
        s, t = (x - a[0]) * u[0] + (y - a[1]) * u[1], (y - a[1]) * u[0] - (x - a[0]) * u[1]
        ok &= ~((s > 0) & (np.abs(t) < 4 + 45 * s / np.hypot(*(c - a))))
    x, y, d = x[ok], y[ok], d[ok]
    corro = _fbm(x, y, 24, 100)                                          # corros espesos y claros
    vecinos = np.r_[native[:, :2], cards[:, :2]].tolist()
    lim = cfg['cerca_hasta_m']

    i = np.nonzero(rng.random(len(x)) < .55)[0]
    sep = np.interp(d[i], [0, lim, 120, 300], cfg['separacion_m']) * (.72 + .56 * corro[i])
    i = i[_sembrar(rng, x[i], y[i], sep, vecinos, cfg['separa_reales_m'])]
    # alturas de bosque mezclado: muchos pies jovenes bajo los grandes
    h = np.where(rng.random(len(i)) < .45, rng.uniform(5, 10, len(i)), rng.uniform(10, 19, len(i)))
    z = v.z(x[i], y[i])
    vis = v.visible(x[i], y[i], z + h)
    i, h, z = i[vis], h[vis], z[vis]
    mezcla = _fbm(x[i], y[i], 45, 110) + rng.normal(0, .12, len(i))
    tipo = np.where(mezcla < .47, 0, np.where(mezcla < .60, 1, 2))
    near = d[i] < lim
    arb = np.stack([x[i], y[i], z, h, tipo], 1)

    k = np.nonzero(d < cfg['mata_hasta_m'])[0]
    sep = np.interp(d[k], [0, 40, cfg['mata_hasta_m']], cfg['separacion_mata_m']) * (.7 + .6 * corro[k])
    k = k[_sembrar(rng, x[k], y[k], sep, [], None)]
    hm = rng.uniform(1.3, 3.0, len(k)) * np.interp(d[k], [0, 15, 60], [.8, 1.1, 1.35])
    zm = v.z(x[k], y[k])
    vis = v.visible(x[k], y[k], zm + hm)
    k, hm, zm = k[vis], hm[vis], zm[vis]
    m = _fbm(x[k], y[k], 14, 120) + rng.normal(0, .1, len(k))
    mata = np.stack([x[k], y[k], zm, hm, np.digitize(m, [.42, .5, .58])], 1)
    return {'cerca': arb[near], 'lejos': arb[~near][:, :4], 'mata': mata}


# --------------------------------------------------------------------------- mallas
def _uv(celda, u, w):
    i = CELDAS.index(celda)
    m = .006
    return (i % 4 + m + u * (1 - 2 * m)) / 4, (i // 4 + m + w * (1 - 2 * m)) / 2


def arbol(mesh, rng, x, y, z, h, especie):
    """Tronco de 5 caras y ramas sueltas repartidas en volumen: cambia de forma al moverse, no es un plano."""
    base, ancho, n, talla = {'euca': (.28, .16, 23, .165), 'pino': (.14, .18, 26, .16), 'roble': (.15, .25, 25, .185)}[especie]
    lean = rng.normal(0, .025, 2) * h
    r = h * .011 + .05
    eje = lambda t: np.array([x + lean[0] * t * t, y + lean[1] * t * t, z - .4 + (h * .93 + .4) * t])  # noqa: E731
    pts, nor, uvs, caras = [], [], [], []
    for j, t in enumerate((0, .5, 1)):
        for k in range(6):
            a = k / 5 * 2 * math.pi
            c, s = math.cos(a), math.sin(a)
            pts.append(eje(t) + np.array([c, s, 0]) * r * (1.25, .75, .2)[j])
            nor.append((c, s, 0))
            uvs.append(_uv('corteza', k / 5, 1 - t))
    for j in (0, 6):
        for k in range(5):
            a, b = j + k, j + k + 1
            caras += [(a, b, b + 6), (a, b + 6, a + 6)]
    mesh.add(pts, caras, MAT, nor, uvs)
    giro = rng.random() * 6.28
    for k in range(n):
        t = (k + rng.random() * .8) / n
        alto = base + (1.0 - base) * t
        perfil = {'euca': math.sin(math.pi * (.2 + .75 * t)), 'pino': (1 - t) ** .8 + .12,
                  'roble': math.sin(math.pi * (.16 + .76 * t))}[especie]
        a = giro + k * 2.39996 + rng.normal(0, .35)                      # angulo aureo: sin huecos ni repeticion
        rad = h * ancho * perfil * (.35 + .5 * rng.random())
        s = h * talla * (.75 + .5 * rng.random()) * (.55 + .5 * perfil)
        c = eje(min(alto, .98)) + np.array([math.cos(a) * rad, math.sin(a) * rad, 0])
        f = a + rng.normal(0, .7)                                        # hacia fuera, cabeceado
        inc = rng.uniform(-.15, .75)
        n_ = np.array([math.cos(f) * math.cos(inc), math.sin(f) * math.cos(inc), math.sin(inc)])
        u = np.array([-math.sin(f), math.cos(f), 0])
        w = np.cross(n_, u)
        g = rng.normal(0, .3)
        u, w = u * math.cos(g) + w * math.sin(g), w * math.cos(g) - u * math.sin(g)
        q = [c - u * s - w * s * .8, c + u * s - w * s * .8, c + u * s + w * s * .8, c - u * s + w * s * .8]
        cen = eje(max(alto - .12, 0))
        nn = [(p - cen) / np.linalg.norm(p - cen) * .75 + np.array([0, 0, .5]) for p in q]
        nn = [m / np.linalg.norm(m) for m in nn]
        i, j = (0, 1) if rng.random() < .5 else (1, 0)
        mesh.add(q, [(0, 1, 2), (0, 2, 3)], MAT, nn, [_uv(especie, i, 1), _uv(especie, j, 1), _uv(especie, j, 0), _uv(especie, i, 0)])


def mata(mesh, rng, x, y, z, h, tipo):
    celda = CELDAS[4 + int(tipo)]
    w = h * rng.uniform(.62, .95)
    a0 = rng.random() * math.pi
    for j in range(3):
        a = a0 + j * math.pi / 3 + rng.normal(0, .15)
        c, s = math.cos(a), math.sin(a)
        ox, oy = rng.normal(0, .12 * h, 2)
        q = [(x + ox - c * w, y + oy - s * w, z - .3), (x + ox + c * w, y + oy + s * w, z - .3),
             (x + ox + c * w, y + oy + s * w, z + h), (x + ox - c * w, y + oy - s * w, z + h)]
        nn = [(-c * .5, -s * .5, .707), (c * .5, s * .5, .707), (c * .35, s * .35, .869), (-c * .35, -s * .35, .869)]
        i, k = (0, 1) if rng.random() < .5 else (1, 0)
        mesh.add(q, [(0, 1, 2), (0, 2, 3)], MAT, nn, [_uv(celda, i, 1), _uv(celda, k, 1), _uv(celda, k, 0), _uv(celda, i, 0)])


def mallas(v, bosque, Mesh, sector_of, sectores):
    rng = np.random.default_rng(31)
    out = [Mesh() for _ in range(sectores)]
    for lista, f in ((bosque['cerca'], None), (bosque['mata'], mata)):
        for (x, y, z, h, t), k in zip(lista, sector_of(v, lista[:, 0], lista[:, 1])):
            if f:
                f(out[k], rng, x, y, z, h, t)
            else:
                arbol(out[k], rng, x, y, z, h, ESPECIES[int(t)])
    return out


# --------------------------------------------------------------------------- atlas
def textura():
    """Atlas 2048 x 1024 RGBA: ramas de eucalipto, pino y roble, corteza y cuatro matas."""
    S = 512
    atlas = np.zeros((2 * S, 4 * S, 4), np.float32)
    atlas[..., :3] = (40, 50, 32)                                        # color bajo el alfa: evita halos claros

    def tri(im, p, col):
        p = np.asarray(p, float)
        x0, y0 = np.maximum(np.floor(p.min(0)).astype(int), 5)
        x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int) + 1, (S - 5, S))
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1] + .5
        e = [(b[0] - a[0]) * (yy - a[1]) - (b[1] - a[1]) * (xx - a[0]) for a, b in zip(p, np.roll(p, -1, 0))]
        m = (np.min(e, 0) >= 0) | (np.max(e, 0) <= 0)
        im[y0:y1, x0:x1][m] = (*[min(255, max(0, c)) for c in col], 255)

    def hoja(im, x, y, a, l, w, col):
        c, s = math.cos(a), math.sin(a)
        m = (x + c * l * .45, y + s * l * .45)
        p, q = (m[0] - s * w, m[1] + c * w), (m[0] + s * w, m[1] - c * w)
        f = (x + c * l, y + s * l)
        tri(im, [(x, y), p, f], [k * 1.08 for k in col])
        tri(im, [(x, y), f, q], [k * .9 for k in col])

    def palo(im, a, b, w, col):
        d = np.subtract(b, a)
        n = np.array([-d[1], d[0]]) / max(np.hypot(*d), 1e-6) * w / 2
        tri(im, [a + n, a - n, b - n * .5], col)
        tri(im, [a + n, b - n * .5, b + n * .5], col)

    for i, nombre in enumerate(CELDAS):
        im = atlas[i // 4 * S:(i // 4 + 1) * S, i % 4 * S:(i % 4 + 1) * S]
        r = np.random.default_rng(200 + i)
        if nombre == 'corteza':
            yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
            g = _fbm(xx, yy * .12, 14, 130) * .7 + _fbm(xx, yy, 60, 135) * .3
            im[..., :3] = np.array([92, 82, 68], np.float32) * (.45 + 1.1 * g)[..., None]
            im[..., 3] = 255
            continue
        if i < 4:                                                        # rama suelta: hojas del fondo oscuras, delante claras
            col = {'euca': (74, 94, 66), 'pino': (52, 72, 42), 'roble': (62, 77, 40)}[nombre]
            for capa in range(3):
                for _ in range({'euca': 26, 'pino': 30, 'roble': 26}[nombre]):
                    a, q = r.random() * 6.283, 205 * math.sqrt(r.random())
                    bx, by = 256 + q * math.cos(a), 256 + q * .82 * math.sin(a)
                    if capa == 0:
                        palo(im, np.array([256 + r.normal() * 60, 300.]), np.array([bx, by]), 3, (50, 43, 35))
                    luz = (.55, .8, 1.05)[capa] * (1.05 - .3 * (by - 256) / 200)
                    for _ in range(24):
                        px, py = bx + r.normal() * 24, by + r.normal() * 20
                        k = luz * r.uniform(.78, 1.22)
                        if nombre == 'euca':
                            hoja(im, px, py, r.normal(1.57, .55), r.uniform(26, 44), 4.2, [c * k for c in col])
                        elif nombre == 'pino':
                            hoja(im, px, py, r.random() * 6.283, r.uniform(20, 36), 2.4, [c * k for c in col])
                        else:
                            hoja(im, px, py, r.random() * 6.283, r.uniform(16, 26), 7.5, [c * k for c in col])
            continue
        col = {'helecho': (84, 96, 40), 'tojo': (56, 70, 36), 'laurel': (50, 72, 38), 'zarza': (66, 74, 40)}[nombre]
        for capa in range(3):
            luz = (.5, .75, 1.0)[capa]
            if nombre == 'helecho':                                      # frondes en arco desde el pie
                for _ in range(16):
                    a = -1.57 + r.normal(0, .42)
                    largo, cur = r.uniform(230, 440), r.uniform(.3, 1.0) * (1 if a > -1.57 else -1)
                    p = np.array([256 + r.normal() * 60, 512.])
                    for t in np.linspace(0, 1, 30):
                        d = a + cur * t * t
                        p2 = p + np.array([math.cos(d), math.sin(d)]) * largo / 30
                        palo(im, p, p2, 4, (70, 66, 34))
                        l = 62 * math.sin(math.pi * (.12 + .86 * t)) + 5
                        k = luz * r.uniform(.8, 1.15) * (.65 + .45 * t)
                        for s in (-1, 1):
                            hoja(im, *p2, d + s * 1.15, l, 6, [c * k for c in col])
                        p = p2
            else:
                for _ in range(46):                                      # mata cerrada hasta el suelo
                    t = r.random() ** .8
                    ancho = 215 * math.sqrt(max(1 - (t * .97) ** 2.2, 0)) + 8
                    bx, by = 256 + (r.random() * 2 - 1) * ancho, 505 - t * 440
                    if capa == 0:
                        palo(im, np.array([256 + (bx - 256) * .5, 512.]), np.array([bx, by]), 3, (46, 40, 30))
                    for _ in range(30):
                        k = luz * r.uniform(.75, 1.2) * (.6 + .5 * t)
                        px, py = bx + r.normal() * 26, by + r.normal() * 24
                        if nombre == 'tojo':
                            c = (150, 126, 34) if r.random() < .05 else col
                            hoja(im, px, py, r.normal(-1.57, .8), r.uniform(18, 34), 2.6, [q * k for q in c])
                        else:
                            hoja(im, px, py, r.random() * 6.283, r.uniform(18, 32) if nombre == 'laurel' else r.uniform(14, 22),
                                 6.5, [q * k for q in col])
    return engordar(atlas)


def engordar(a):
    """Sube el alfa del borde: con alphaTest los niveles reducidos perdian hojas y de lejos se clareaba el bosque."""
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), 'edge')
    s = sum(p[1 + i:p.shape[0] - 1 + i, 1 + j:p.shape[1] - 1 + j] * (p[1 + i:p.shape[0] - 1 + i, 1 + j:p.shape[1] - 1 + j, 3:] / 255)
            for i in (-1, 0, 1) for j in (-1, 0, 1))
    w = s[..., 3:] / 255
    out = a.copy()
    hueco = (a[..., 3] < 128) & (w[..., 0] > 0)
    out[hueco, :3] = (s[..., :3] / np.maximum(w, 1e-6))[hueco]
    out[..., 3] = np.where(a[..., 3] >= 128, 255, np.clip(w[..., 0] / 9 * 255 * 1.6, 0, 255))
    return out
