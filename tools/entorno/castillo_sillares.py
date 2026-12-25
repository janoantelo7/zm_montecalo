"""castillo_sillares.py - viste de piedra, teja y losa los volumenes simples de gen_castillo.py. Dentro de Blender.

Cada sillar es una pieza con bisel, junta hundida y celda propia del atlas (castillo_texturas.py). El plano del muro no se mueve:
las piedras sobresalen 1,5 cm como mucho (4 cm el mampuesto), asi que medidas y colision siguen valiendo.
Con SIMPLE = True sale el volumen liso de antes, que sirve de modelo lejano (LOD).
"""
import math

import bmesh
import numpy as np
from mathutils import Vector, noise

import castillo_texturas as CT

SIMPLE = False
R = np.random.default_rng(1129)
CEL = CT.celdas()
ASP = np.array([(c[2] - c[0]) / (c[3] - c[1]) for c in CEL])
PIEDRA = ('sillar', 'mampuesto')
MODO = {                                                                   # alto de hilada, proporcion, junta, bisel, relieve, temblor
    'sillar': ((.30, .50), (1.1, 2.6), .005, .022, .013, .006),
    'grande': ((.46, .72), (1.2, 2.2), .006, .030, .016, .010),
    'losa': ((.55, .90), (.9, 1.9), .012, .018, .006, .020),
    'remate': ((9., 9.), (1.2, 2.2), .008, .025, .012, .010),
}
ARCO = {}                                                                  # (x, y) de la contramuralla: metros a lo largo de ella
LISO = []                                                                  # (punto, medio ancho, alto): trozos de muro sin relieve
VOL, HUECOS = [], []                                                       # prismas (poligono, z0, z1) y huecos de todo el castillo


SUELO = None                                                               # cota de la tierra dentro del foso (la pone gen_castillo.py)


def dentro(p):
    """Hay algun prisma macizo en p?"""
    x, y, z = p
    for q in VOL:
        if not (q[1] < z < (SUELO(x, y) if q[1] == -11 else q[2]) and q[3] < x < q[4] and q[5] < y < q[6]):
            continue
        r, a = False, q[0][-1]
        for b in q[0]:
            if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
                r = not r
            a = b
        if r:
            return True
    return False


def volumen(poly, z0, z1):
    x, y = [p[0] for p in poly], [p[1] for p in poly]
    VOL.append((poly, z0, z1, min(x), max(x), min(y), max(y)))


class Malla:
    def __init__(self):
        self.v, self.f, self.m, self.uv, self.n, self.mats = [], [], [], [], [], []

    def cara(self, idx, mat, uv, n):
        if mat not in self.mats:
            self.mats.append(mat)
        self.f.append(tuple(idx))
        self.m.append(self.mats.index(mat))
        self.uv += [tuple(q) for q in uv]
        self.n += [tuple(q) for q in n]

    def plana(self, pts, mat, tam, eje=None):
        """Cara suelta con UV en metros; eje = direccion de la veta."""
        pts = [Vector(p) for p in pts]
        n = Vector((0, 0, 0))
        for a, b in zip(pts, pts[1:] + pts[:1]):
            n += a.cross(b)
        if n.length < 1e-9:
            return
        n.normalize()
        if eje is not None:
            u = eje - n * eje.dot(n)
            u = u.normalized() if u.length > 1e-4 else n.orthogonal().normalized()
            v = n.cross(u)
        elif abs(n.z) > .97:
            u, v = Vector((1, 0, 0)), Vector((0, 1, 0))
        else:
            u = Vector((-n.y, n.x, 0)).normalized()
            v = n.cross(u)
        b = len(self.v)
        self.v += pts
        self.cara(range(b, b + len(pts)), mat, [(p.dot(u) / tam, p.dot(v) / tam) for p in pts], [n] * len(pts))


def celda(w, h):
    k = np.argsort(np.abs(np.log(ASP / max(w / h, .05))))[:9]
    u0, v0, u1, v1 = CEL[R.choice(k)]
    return (u1, v0, u0, v1) if R.random() < .5 else (u0, v0, u1, v1)


def acabado(p, alto, modo, sesgo=0.0):
    """Que piedra toca segun el sitio: chorretones bajo las almenas, liquen en las torres, musgo abajo."""
    p = Vector(p)
    v = noise.noise(p * .23) + .5 * noise.noise(p * .7) + R.normal(0, .07)
    c = noise.noise(Vector((p.x * .9, p.y * .9, 3 + p.z * .12)))           # vetas verticales
    q = noise.noise(p * .27 + Vector((40, 9, 2))) + .4 * noise.noise(p * .9 + Vector((7, 0, 5))) + R.normal(0, .07)
    if v * .9 + c * .7 + .55 * math.exp(-max(alto, 0) / 1.3) > .50:
        return 'sillar_negro'
    if q + sesgo > .06:
        return 'sillar_liquen'
    if p.z < .9 and v > .02:
        return 'sillar_musgo'
    return 'sillar'


def encoge(p, d):
    """Poligono convexo antihorario (lista de (s, t)) metido d hacia dentro."""
    n, out = len(p), []
    for i in range(n):
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]
        e, f = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        le, lf = math.hypot(*e) or 1e-9, math.hypot(*f) or 1e-9
        na, nb = (-e[1] / le, e[0] / le), (-f[1] / lf, f[0] / lf)
        k = d / max(1 + na[0] * nb[0] + na[1] * nb[1], .35)
        out.append((b[0] + (na[0] + nb[0]) * k, b[1] + (na[1] + nb[1]) * k))
    return out


def piedra(M, P, N, pts, modo, mat, fondo=.03, lisa=False, doblada=False):
    """Una piedra: cara de delante y bisel hasta la junta. P(s, t) da el punto del muro."""
    _, _, junta, bis, rel, tem = MODO[modo]
    x, y = [p[0] for p in pts], [p[1] for p in pts]
    x0, y0, w, h = min(x), min(y), max(x) - min(x), max(y) - min(y)
    if min(w, h) < .05:
        return
    bis, tem = min(bis, min(w, h) * .22), min(tem, min(w, h) * .06)
    o = encoge(pts, junta)
    i = [(a + R.uniform(-tem, tem), b + R.uniform(-tem, tem)) for a, b in encoge(pts, junta + bis * R.uniform(.8, 1.3))]
    d = R.uniform(-.2, 1) * rel
    if lisa:                                                               # enrasada con el plano del muro
        d, rel, fondo = 0, 0, .006
    c = celda(w, h)
    uv = lambda q: (c[0] + (c[2] - c[0]) * (q[0] - x0) / w, c[1] + (c[3] - c[1]) * (q[1] - y0) / h)
    n, b = len(pts), len(M.v)
    M.v += [P(*q) + N * (d + R.uniform(-.2, .2) * rel) for q in i] + [P(*q) - N * fondo for q in o]
    for cara in ([(0, 1, 4, 5), (1, 2, 3, 4)] if doblada else [range(n)]):
        f = N if not doblada else (M.v[b + cara[1]] - M.v[b + cara[0]]).cross(M.v[b + cara[3]] - M.v[b + cara[0]]).normalized()
        M.cara([b + k for k in cara], mat, [uv(i[k]) for k in cara], [f] * len(cara))
    for k in range(n):
        j = (k + 1) % n
        e = P(*o[j]) - P(*o[k])
        s = (e.cross(N)).normalized() * .8 + N * .6
        M.cara((b + n + k, b + n + j, b + j, b + k), mat, [uv(o[k]), uv(o[j]), uv(i[j]), uv(i[k])],
               [s, s, (N + s * .35).normalized(), (N + s * .35).normalized()])


def antihorario(q):
    a = sum(x[0] * y[1] - y[0] * x[1] for x, y in zip(q, q[1:] + q[:1]))
    return q if a > 0 else q[::-1]


def resta(r, q):
    """Rectangulo r = (s0, t0, s1, t1) menos q."""
    a, b, c, d = r
    e, f, g, h = max(a, q[0]), max(b, q[1]), min(c, q[2]), min(d, q[3])
    if e >= g or f >= h:
        return [r]
    out = [(a, f, e, h), (g, f, c, h), (a, b, c, f), (a, h, c, d)]
    return [z for z in out if z[2] - z[0] > .04 and z[3] - z[1] > .04]


def hiladas(z0, z1, modo, semilla):
    lo, hi = MODO[modo][0]
    r = np.random.default_rng(semilla)
    if lo > 5:
        return [z0, z1]
    z, out = -6. + r.uniform(0, .3), [z0]
    while z < z1:
        if z > z0 + .15 and z < z1 - .15:
            out.append(z)
        z += r.uniform(lo, hi)
    return out + [z1]


def reviste(M, q, modo, semilla, sesgo=0.0, tope=None, mats=None):
    """Viste la cara q = (abajo-izq, abajo-der, arriba-der, arriba-izq) vista desde fuera."""
    A, B, C, D = (Vector(p) for p in q)
    W, H = ((B - A).length + (C - D).length) / 2, ((D - A).length + (C - B).length) / 2
    if W < .03 or H < .03:
        return
    N = ((B - A).cross(D - A)).normalized()
    _pano(M, lambda s, t: A.lerp(B, s / W).lerp(D.lerp(C, s / W), t / H), [(0, W, A, N)], W, H, modo, semilla, sesgo, tope, mats)


def reviste_linea(M, linea, z0, z1, modo, semilla, sesgo=0.0):
    """Muro seguido sobre una polilinea (fuera a la derecha): las hiladas pasan las esquinas suaves sin junta vertical."""
    p = [Vector(k) for k in linea]
    i = 0
    while i < len(p) - 1:
        j = i + 1
        while j < len(p) - 1 and (p[j] - p[j - 1]).angle(p[j + 1] - p[j]) < .5:
            j += 1
        tr, s = [], 0.
        for a, b in zip(p[i:j], p[i + 1:j + 1]):
            u = (b - a).normalized()
            tr.append((s, s + (b - a).length, Vector((*a, z0)), Vector((u.y, -u.x, 0))))
            s += (b - a).length

        def P(x, t, tr=tr):
            k = next((k for k in tr if x <= k[1]), tr[-1])
            return k[2] + Vector((-k[3].y, k[3].x, 0)) * (x - k[0]) + Vector((0, 0, t))
        _pano(M, P, tr, s, z1 - z0, modo, semilla, sesgo, None, None)
        i = j


def _pano(M, P, tramos, W, H, modo, semilla, sesgo, tope, mats):
    z0 = tramos[0][2].z
    vert = abs(tramos[0][3].z) < .1
    cortes, abiertos = [], []
    if vert:
        for h in HUECOS:
            for a, b, A, N in tramos:
                U = Vector((-N.y, N.x))
                x = (h['c'] - A.xy).dot(U)
                if h['n'].dot(N.xy) > .99 and abs((h['c'] - A.xy).dot(N.xy)) < .2 and -1.2 < x < b - a + 1.2:
                    for r in h['cortes'] + [h['hueco']]:
                        r = (r[0] + a + x, r[1] - z0, r[2] + a + x, r[3] - z0)
                        if r[0] < W and r[2] > 0 and r[1] < H and r[3] > 0:
                            cortes.append(r)
                    abiertos.append(r)
                    break
    z = [k - z0 for k in hiladas(z0, z0 + H, modo, semilla)] if vert else hiladas(0, H, modo, semilla)
    pr = MODO[modo][1]
    for t0, t1 in zip(z, z[1:]):
        h = min(t1 - t0, .6)
        fila = [0.]
        s = R.uniform(.25, 1) * h * pr[1]
        while s < W - .3:
            if s - fila[-1] > .2:
                fila.append(s)
            s += min(h * R.uniform(*pr), 1.3)
            s = next((k[1] for k in tramos[:-1] if abs(k[1] - s) < .12), s)
        for s0, s1 in zip(fila, fila[1:] + [W]):
            esq = [k[1] for k in tramos[:-1] if s0 + .1 < k[1] < s1 - .1]  # esquinas que pisa la piedra: se dobla en una
            piezas = [(s0, t0, s1, t1)] if len(esq) < 2 else [(s0, t0, (esq[0] + esq[1]) / 2, t1), ((esq[0] + esq[1]) / 2, t0, s1, t1)]
            for c in cortes:
                piezas = [k for r in piezas for k in resta(r, c)]
            for a, b, c, d in piezas:
                N = (P(c, b) - P(a, b)).cross(P(a, d) - P(a, b)).normalized()
                m = [P(x, y) + N * .07 for x, y in ((a + .03, b + .03), (c - .03, b + .03), (c - .03, d - .03), (a + .03, d - .03))]
                if m[2].z < -4.6 or all(dentro(k) for k in m) and dentro((m[0] + m[2]) / 2):
                    continue
                cen = P((a + c) / 2, (b + d) / 2)
                mat = R.choice(mats) if mats else acabado(cen, (tope if tope is not None else z0 + H) - cen.z, modo, sesgo)
                lisa = any(m[0].z < k[2] and abs(cen.x - k[0].x) < k[1] + (c - a) / 2 and abs(cen.y - k[0].y) < .5 for k in LISO)
                x = next((k for k in esq if a + .08 < k < c - .08), None)
                q = [(a, b), (c, b), (c, d), (a, d)] if x is None else [(a, b), (x, b), (c, b), (c, d), (x, d), (a, d)]
                piedra(M, P, N, q, modo, str(mat), lisa=lisa, doblada=x is not None)
    for a, b, A, N in tramos:                                              # lecho de mortero, abierto en los huecos
        piezas = [(a, 0, b, H)]
        for c in abiertos:
            piezas = [k for r in piezas for k in resta(r, c)]
        Q = (lambda s, t: P(s, t)) if len(tramos) == 1 else (lambda s, t: A + Vector((-N.y, N.x, 0)) * (s - a) + Vector((0, 0, t)))
        for x0, y0, x1, y1 in piezas:
            M.plana([Q(x0, y0) - N * .024, Q(x1, y0) - N * .024, Q(x1, y1) - N * .024, Q(x0, y1) - N * .024], 'mortero', 2)


def mamposteria(M, q, paso=.55, mat='t7_rock_wall_loose'):
    """Cara de mampuesto: malla con bultos (iguales en las esquinas de dos caras) y el material de las Mod Tools encima."""
    A, B, C, D = (Vector(p) for p in q)
    W, H = ((B - A).length + (C - D).length) / 2, ((D - A).length + (C - B).length) / 2
    if W < .02 or H < .02:
        return
    N = ((B - A).cross(D - A)).normalized()
    tam = CT.NATIVOS[mat]
    if abs(N.z) < .1 and A.z < -4.8:                                       # bajo el fondo del foso no se ve
        k = (-4.8 - A.z) / (D.z - A.z) if D.z > -4.8 else 1
        A, B = A.lerp(D, k), B.lerp(C, k)
        H *= 1 - k
        if H < .05:
            return
    U = Vector((-N.y, N.x, 0)).normalized() if abs(N.z) < .9 else Vector((1, 0, 0))
    V = N.cross(U)
    P = lambda s, t: A.lerp(B, s / W).lerp(D.lerp(C, s / W), t / H)
    uv = lambda s, t: (P(s, t).dot(U) / tam, P(s, t).dot(V) / tam)
    ar = [ARCO.get((round(k.x, 3), round(k.y, 3))) for k in (A, B)]
    if None not in ar and abs(N.z) < .1:
        if abs(ar[1] - ar[0]) > ARCO['total'] / 2:                         # la que cierra la vuelta
            ar[ar.index(min(ar))] += ARCO['total']
        k0 = round(ARCO['total'] / tam) / ARCO['total']
        uv = lambda s, t: ((ar[0] + (ar[1] - ar[0]) * s / W) * k0, P(s, t).z / tam)

    def mueve(p):
        d = Vector((noise.noise(p * 1.7), noise.noise(p * 1.7 + Vector((9, 0, 0))), noise.noise(p * 1.7 + Vector((0, 9, 0)))))
        return p + d * .05
    cel = [(i, j) for i in range(max(1, round(W / paso))) for j in range(max(1, round(H / paso)))]
    nx, ny = cel[-1][0] + 1, cel[-1][1] + 1
    cortes = []
    if abs(N.z) < .1:
        for h in HUECOS:
            if h['n'].dot(N.xy) > .99 and abs((h['c'] - A.xy).dot(N.xy)) < .2:
                s0, r = (h['c'] - A.xy).dot((B - A).normalized().xy), h['caja']
                cortes.append((r[0] + s0, h['z'] - A.z, r[2] + s0, r[3] - A.z))
    for i, j in cel:
        piezas = [(W * i / nx, H * j / ny, W * (i + 1) / nx, H * (j + 1) / ny)]
        for c in cortes:
            piezas = [k for r in piezas for k in resta(r, c)]
        for a, b, c, d in piezas:
            p = [P(a, b), P(c, b), P(c, d), P(a, d)]
            if all(dentro(k + N * .08) for k in p):
                continue
            m = [mueve(k) for k in p]
            n = (m[2] - m[0]).cross(m[3] - m[1]).normalized()
            s = len(M.v)
            M.v += m
            M.cara(range(s, s + 4), mat, [uv(a, b), uv(c, b), uv(c, d), uv(a, d)], [(N + n).normalized()] * 4)


def hueco(c, u, n, z, w, h, arco=0.0, fondo=.5, mat='hueco', pasa=False, marco=None, alero=None):
    """Hueco de verdad: jambas, dintel o dovelas, derrame y fondo. c = centro en planta, u = derecha mirando el muro desde fuera."""
    c, u, n = Vector(c), Vector(u).normalized(), Vector(n).normalized()
    m = marco or (.30 if w > .6 else .20)
    top = alero or (.38 if w > .6 else .28)
    zt = z + h + arco
    top = min((k for k in hiladas(-9, zt + 2, 'sillar', 11) if k > zt + .2), default=zt + top) - zt if not alero else top
    d = dict(c=c, u=u, n=n, z=z, w=w, h=h, arco=arco, fondo=fondo, mat=mat, pasa=pasa, m=m, top=top, zt=zt, jambas=[], dintel=[])
    fil = hiladas(z, z + h, 'sillar', 11)                                  # las jambas siguen las hiladas del muro
    for s in (-1, 1):
        for i, (t0, t1) in enumerate(zip(fil, fil[1:])):
            e = m + (.0 if (i + (s > 0)) % 2 else .16)
            a, b = sorted((s * w / 2, s * (w / 2 + e)))
            d['jambas'].append((a, t0, b, t1))
    if z > 1 and not pasa:
        d['jambas'].append((-w / 2 - .12, z - .2, w / 2 + .12, z))
    d['hueco'] = (-w / 2, z, w / 2, zt)
    caja = (-w / 2 - m, z + h, w / 2 + m, zt + top)
    d['cortes'] = d['jambas'] + [caja]
    d['caja'] = caja
    HUECOS.append(d)
    return d


def remata(M, d):
    """Piedras y derrame de un hueco ya registrado."""
    N = Vector((*d['n'], 0))
    P = lambda s, t: Vector((*(d['c'] + d['u'] * s), t))
    w, z, h, r, F = d['w'], d['z'], d['h'], d['arco'], d['fondo']
    x0, y0, x1, y1 = d['caja']
    ver = lambda q: not all(dentro(P(*k) + N * .07) for k in q)

    def pon(q):
        if ver(q):
            cen = P(sum(k[0] for k in q) / len(q), sum(k[1] for k in q) / len(q))
            piedra(M, P, N, q, 'grande', acabado(cen, 3, 'sillar', .05))
            M.plana([P(*k) - N * .024 for k in q], 'mortero', 2)

    for a, b, c, e in d['jambas']:
        pon([(a, b), (c, b), (c, e), (a, e)])
    if r:
        k = max(5, int(round((w / 2 + r) * 1.5 / .42)) | 1)
        g = [math.pi * (1 - i / k) for i in range(k + 1)]
        ins = [(w / 2 * math.cos(q), z + h + r * math.sin(q)) for q in g]

        def sale(q):
            """Del centro del arco hasta el borde de la caja, en la direccion q."""
            cx, sy = math.cos(q) * w / 2, max(math.sin(q), 0) * r
            f = min(x1 / abs(cx) if abs(cx) > 1e-6 else 1e9, (y1 - z - h) / sy if sy > 1e-6 else 1e9)
            return cx * f, z + h + sy * f
        for i in range(k):
            a, b = sale(g[i]), sale(g[i + 1])
            q = [ins[i + 1], ins[i], a]
            if abs(a[0] - b[0]) > 1e-3 and abs(a[1] - b[1]) > 1e-3:       # la dovela de la esquina
                q.append((math.copysign(x1, a[0] + b[0]), y1))
            pon(antihorario(q + [b]))
        perfil = [(-w / 2, z)] + ins + [(w / 2, z)]
    else:
        n = 1 if w < 1.6 else 3
        for i in range(n):
            pon([(x0 + (x1 - x0) * i / n, y0), (x0 + (x1 - x0) * (i + 1) / n, y0), (x0 + (x1 - x0) * (i + 1) / n, y1), (x0 + (x1 - x0) * i / n, y1)])
        perfil = [(-w / 2, z), (-w / 2, z + h), (w / 2, z + h), (w / 2, z)]
    for a, b in zip(perfil, perfil[1:] + ([] if d['pasa'] else perfil[:1])):
        n = max(1, round(math.dist(a, b) / .5))
        for i in range(n):
            p, q = ((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in (i, i + 1))
            v = [P(*p) + N * -.005, P(*q) + N * -.005, P(*q) - N * F, P(*p) - N * F]
            nn = (v[1] - v[0]).cross(v[3] - v[0])
            if nn.length < 1e-6:
                continue
            nn.normalize()
            c = celda(F, math.dist(p, q))
            s = len(M.v)
            M.v += v
            M.cara(range(s, s + 4), acabado(v[0], 3, 'sillar'), [(c[0], c[1]), (c[0], c[3]), (c[2], c[3]), (c[2], c[1])], [nn] * 4)
    if not d['pasa']:
        M.plana([P(-w / 2, z) - N * F, P(w / 2, z) - N * F, P(w / 2, z + h + r) - N * F, P(-w / 2, z + h + r) - N * F], d['mat'], 1)


def bloque(M, bm, mat=None, bisel=.024, tiembla=.006):
    """Pieza suelta (almena, peldano, banco): bisel, temblor y normales suavizadas."""
    d = [e.calc_length() for e in bm.edges]
    if bisel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bisel, min(d) * .28), segments=1, affect='EDGES', profile=.5)
    for v in bm.verts:
        v.co += Vector(R.uniform(-tiembla, tiembla, 3))
    bm.normal_update()
    vn = {}
    for v in bm.verts:
        s = Vector((0, 0, 0))
        for f in v.link_faces:
            s += f.normal * f.calc_area() ** 1.5
        vn[v] = s.normalized()
    f0 = max((f for f in bm.faces if abs(f.normal.z) < .3), key=lambda f: f.calc_area())
    a = Vector((-f0.normal.y, f0.normal.x, 0)).normalized()
    ejes = [Vector((-a.y, a.x, 0)), a, Vector((0, 0, 1))]
    co = [v.co for v in bm.verts]
    lim = [(min(c.dot(e) for c in co), max(c.dot(e) for c in co)) for e in ejes]
    cen = sum(co, Vector()) / len(co)
    mat = mat or acabado(cen, 1.2, 'sillar', .12)
    cels = {}
    b = len(M.v)
    bm.verts.index_update()
    M.v += [Vector(c) for c in co]
    for f in bm.faces:
        k = max(range(3), key=lambda i: abs(f.normal.dot(ejes[i])))
        i, j = ((1, 2), (0, 2), (1, 0))[k]
        wi, wj = lim[i][1] - lim[i][0], lim[j][1] - lim[j][0]
        c = cels.setdefault((k, f.normal.dot(ejes[k]) > 0), celda(wi, wj))
        M.cara([b + v.index for v in f.verts], mat, [(c[0] + (c[2] - c[0]) * (v.co.dot(ejes[i]) - lim[i][0]) / wi,
               c[1] + (c[3] - c[1]) * (v.co.dot(ejes[j]) - lim[j][0]) / wj) for v in f.verts], [vn[v] for v in f.verts])
    bm.free()


def _en(poly, p, d=0.0):
    """p dentro del poligono convexo (cualquier sentido), con margen d."""
    s = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for a, b in zip(poly, poly[1:] + poly[:1])]
    l = [math.dist(a, b) or 1 for a, b in zip(poly, poly[1:] + poly[:1])]
    s = [k / q for k, q in zip(s, l)]
    return min(s) > d or max(s) < -d


TEJA_U, TEJA_V = .0, .0                                                   # fase de la celda en la textura


def teja_curva(M, a, b, r0, r1, up, tapa=False):
    """Media cana de a a b, con radio r0 abajo y r1 arriba."""
    d = (b - a).normalized()
    s = d.cross(up).normalized()
    up = s.cross(d)
    k = len(M.v)
    ang = [math.radians(g) for g in (4, 62, 118, 176)]
    n = [s * math.cos(g) + up * math.sin(g) for g in ang]
    M.v += [a + q * r0 for q in n] + [b + q * r1 for q in n]
    u, v = R.integers(16), R.integers(8)
    uv = lambda i, j: ((u + TEJA_U + i / 3 * .94) / 16, (v + TEJA_V + .06 + j * .88) / 8)
    for i in range(3):
        M.cara((k + i, k + i + 1, k + i + 5, k + i + 4), 't7_ceramic_roof_tiles', [uv(i, 0), uv(i + 1, 0), uv(i + 1, 1), uv(i, 1)],
               [n[i], n[i + 1], n[i + 1], n[i]])
    if tapa:
        M.cara((k + 3, k + 2, k + 1, k), 't7_ceramic_roof_tiles', [uv(3, 0), uv(2, .3), uv(1, .3), uv(0, 0)], [-d] * 4)


def tejado(M, faldones):
    """Tejas curvas sobre los faldones (listas de vertices 3D) y caballetes en las aristas comunes."""
    aristas = {}
    for f in faldones:
        n = (f[1] - f[0]).cross(f[2] - f[0]).normalized()
        n = n if n.z > 0 else -n
        up = (Vector((0, 0, 1)) - n * n.z).normalized()                    # pendiente arriba
        x = up.cross(n).normalized()
        M.plana([p for p in (f if (f[1] - f[0]).cross(f[2] - f[0]).z > 0 else f[::-1])], 't7_ceramic_roof_tiles', 3.4)
        q = [((p - f[0]).dot(x), (p - f[0]).dot(up)) for p in f]
        x0, x1, y0, y1 = min(p[0] for p in q), max(p[0] for p in q), min(p[1] for p in q), max(p[1] for p in q)
        nx = max(1, round((x1 - x0) / .215))
        dx, L = (x1 - x0) / nx, .40
        for i in range(nx):
            cx = x0 + dx * (i + .5)
            ys = [y for y in np.arange(y0, y1, .05) if _en(q, (cx, y + .01))]
            if not ys:
                continue
            y, fin = ys[0] - .06, ys[-1] + .05
            j = 0
            while y < fin - .08:
                e = min(y + L + .06, fin)
                g = Vector((R.uniform(-.008, .008), R.uniform(-.008, .008), 0))
                a, b = f[0] + x * cx + up * y + n * .032 + g, f[0] + x * cx + up * e + n * .006 - g
                teja_curva(M, a, b, .098, .082, n, j == 0)
                y += L
                j += 1
        for a, b in zip(f, f[1:] + f[:1]):
            k = tuple(sorted((tuple(round(c, 3) for c in a), tuple(round(c, 3) for c in b))))
            aristas.setdefault(k, []).append(n)
    for (a, b), ns in aristas.items():
        if len(ns) < 2:
            continue
        a, b = sorted((Vector(a), Vector(b)), key=lambda p: p.z)
        n, l = (ns[0] + ns[1]).normalized(), (b - a).length
        k = max(1, round(l / .40))
        for i in range(k):
            p, q = a.lerp(b, i / k), a.lerp(b, min(1, (i + 1.12) / k))
            teja_curva(M, p + n * .055, q + n * .03, .135, .115, n, True)


def losas_sueltas(M, a, b, w, z, paso=.62, mats=('sillar', 'sillar_liquen', 'sillar_musgo')):
    """Camino de losas irregulares (Voronoi) entre a y b."""
    a, b = Vector(a), Vector(b)
    u = (b - a).normalized()
    v = Vector((-u.y, u.x))
    L = (b - a).length
    nx, ny = max(1, round(L / paso)), max(1, round(w / paso))
    P = lambda s, t: Vector((*(a + u * s + v * t), z))
    pts = [((i + .5 + R.uniform(-.33, .33)) * L / nx, (j + .5 + R.uniform(-.3, .3)) * w / ny - w / 2) for i in range(nx) for j in range(ny)]
    for p in pts:
        c = [(p[0] - .5, p[1] - .42), (p[0] + .5, p[1] - .42), (p[0] + .5, p[1] + .42), (p[0] - .5, p[1] + .42)]
        for q in pts:
            if q == p or math.dist(p, q) > 1.6:
                continue
            m, d = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), (q[0] - p[0], q[1] - p[1])
            f = [(k[0] - m[0]) * d[0] + (k[1] - m[1]) * d[1] for k in c]
            o = []
            for i in range(len(c)):
                j = (i + 1) % len(c)
                if f[i] <= 0:
                    o.append(c[i])
                if (f[i] <= 0) != (f[j] <= 0):
                    t = f[i] / (f[i] - f[j])
                    o.append((c[i][0] + (c[j][0] - c[i][0]) * t, c[i][1] + (c[j][1] - c[i][1]) * t))
            c = o
        c = [k for i, k in enumerate(c) if math.dist(k, c[i - 1]) > .05]
        if len(c) > 2:
            piedra(M, P, Vector((0, 0, 1)), c, 'losa', str(R.choice(mats)), fondo=z + .01)


def matas(M, sitios, alto=.16):
    """Hierbajos: cinco briznas por mata, a dos caras."""
    for x, y, z in sitios:
        for _ in range(5):
            g, l, h = R.uniform(0, 6.283), R.uniform(.03, .14), alto * R.uniform(.5, 1.4)
            p = Vector((x + R.normal(0, .05), y + R.normal(0, .05), z - .02))
            s, d = Vector((-math.sin(g), math.cos(g), 0)) * .012, Vector((math.cos(g), math.sin(g), 0)) * l
            b = len(M.v)
            M.v += [p - s, p + s, p + d + Vector((0, 0, h))]
            u, v = R.random(2)
            M.cara((b, b + 1, b + 2), 'palma', [(u, v), (u + .02, v), (u + .01, v + .1)], [Vector((0, 0, 1))] * 3)
