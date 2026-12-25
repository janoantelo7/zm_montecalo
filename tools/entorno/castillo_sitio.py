"""castillo_sitio.py - Sitio del castillo en el mapa: tramo de la nacional hasta el puente, explanada del autobus y
movimiento de tierras. Solo numpy: lo usan gen_vista.py, gen_nacional.py y gen_castillo_export.py.

Metros del mapa. Ajustes en `vista_config.json` -> `castillo`. El tramo nuevo se antepone a `nacional.eje_m`
(abscisa 0 = explanada), asi que las lineas, los arboles y el terreno lo siguen como al resto de la nacional.
"""
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MOAT = [(-6.5, 20.5), (-15, 15.9), (-20.8, 10), (-22.9, 4), (-22, -3.4), (-15, -10), (-7, -14.2), (-1, -17.2), (6.5, -16.9),
        (13.6, -14.2), (17.8, -10.8), (21.8, -6.6), (28.4, 2.5), (28.9, 9), (25, 15.6), (17.5, 19.4), (6.7, 21.2), (0, 22)]
P0, P1 = np.array([13.2, -12.7]), np.array([18.0, -25.0])                  # eje del puente en gen_castillo.py
L = float(np.hypot(*(P1 - P0)))
U = (P1 - P0) / L
DECK = -.95                                                                # cota del tablero sobre el patio


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def poly_dist(poly, x, y):
    """Distancia con signo a un poligono (negativa dentro)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d, ins = np.full(x.shape, 1e9), np.zeros(x.shape, bool)
    for a, b in zip(poly, np.roll(poly, -1, 0)):
        e = b - a
        t = np.clip(((x - a[0]) * e[0] + (y - a[1]) * e[1]) / (e @ e), 0, 1)
        d = np.minimum(d, np.hypot(x - a[0] - t * e[0], y - a[1] - t * e[1]))
        c = (a[1] > y) != (b[1] > y)
        if a[1] != b[1]:
            ins ^= c & (x < e[0] * (y - a[1]) / e[1] + a[0])
    return np.where(ins, -d, d)


class Sitio:
    def __init__(self, cfg):
        k = cfg['castillo']
        self.c, self.z0 = np.array(k['centro_m'], float), float(k['cota_patio_m'])
        a = math.radians(k['giro_grados'])
        self.rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        self.giro = k['giro_grados']
        self.gate = self.c + self.rot @ P1                                 # final del puente, junto a la verja
        self.u = self.rot @ U                                              # del castillo hacia fuera
        self.t = np.array([-self.u[1], self.u[0]])                         # a lo largo de la parada
        self.r, self.acera = float(k['radio_explanada_m']), float(k['acera_m'])
        self.pc = self.gate + self.u * (self.acera + self.r)
        self.pz = self.z0 + DECK - .12                                     # asfalto = tablero del puente (el asfalto va a +0,12)
        ring = [self.pc + self.r * np.array([math.cos(q), math.sin(q)]) for q in np.linspace(0, 2 * math.pi, 65)[:-1]]
        half = float(k['parada_m']) / 2                                    # frente recto de la parada, delante de la verja
        ring += [self.gate + self.u * (self.acera + e) + self.t * s * half for e in (0, 3.2) for s in (-1, 1)]
        self.plaza = self.hull(ring)
        # tramo nuevo: Bezier desde la explanada hasta el arranque de la nacional existente
        old = np.array(cfg['nacional']['eje_m'], float)
        d0 = (old[0] - old[1]) / np.hypot(*(old[0] - old[1]))
        end = self.pc + np.array([0.04, 1.0]) * math.sqrt(self.r ** 2 - (cfg['nacional']['ancho_m'] / 2) ** 2)
        b = [end, end + (1.0, 48.0), old[0] + d0 * 68, old[0]]
        q = np.linspace(0, 1, 60)[:-1, None]
        new = (1 - q) ** 3 * b[0] + 3 * (1 - q) ** 2 * q * b[1] + 3 * (1 - q) * q * q * b[2] + q ** 3 * b[3]
        self.axis = np.r_[new, old]
        self.len_new = float(np.hypot(*np.diff(np.r_[new, old[:1]], axis=0).T).sum())
        self.ramp = self.len_new + float(k['rampa_extra_m'])
        self.moat = np.array(MOAT)
        h = np.loadtxt(os.path.join(HERE, 'lidar', 'castillo_relieve_2m.csv'), delimiter=',')
        self.rel = self.carve(h)

    @staticmethod
    def hull(pts):
        p = sorted(map(tuple, pts))

        def half(seq):
            o = []
            for q in seq:
                while len(o) > 1 and (o[-1][0] - o[-2][0]) * (q[1] - o[-2][1]) - (o[-1][1] - o[-2][1]) * (q[0] - o[-2][0]) <= 1e-9:
                    o.pop()
                o.append(q)
            return o[:-1]
        return np.array(half(p) + half(p[::-1]))

    def carve(self, h):
        """Mismo hueco que gen_castillo.py: bajo el castillo y el puente el suelo queda a la cota del foso."""
        g = np.arange(-110, 111, 2.0)
        x, y = np.meshgrid(g, g)
        n = np.array([-U[1], U[0]])
        hole = poly_dist(self.moat, x, y) < 2.6
        a = (x - P0[0]) * U[0] + (y - P0[1]) * U[1]
        b = np.abs((x - P0[0]) * n[0] + (y - P0[1]) * n[1])
        m1, m2 = (a > 1) & (a < 9.9) & (b < 9), (a >= 9.9) & (a < L + 4) & (b < 5)
        h = h.copy()
        h[m1], h[m2] = -3.75, DECK - .08
        hole &= ~(m1 | m2)
        h[hole] = -4.5
        for _ in range(600):
            p = np.pad(h, 1, 'edge')
            h[hole] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[hole]
        return h

    def local(self, x, y):
        dx, dy = x - self.c[0], y - self.c[1]
        return self.rot[0, 0] * dx + self.rot[1, 0] * dy, self.rot[0, 1] * dx + self.rot[1, 1] * dy

    def ring_dist(self, x, y):
        return poly_dist(self.moat, *self.local(np.asarray(x, float), np.asarray(y, float)))

    def plaza_dist(self, x, y):
        return poly_dist(self.plaza, x, y)

    def road_profile(self, z):
        """Rasante: rampa suave desde la explanada hasta enlazar con la cota que ya tenia la nacional."""
        s = np.arange(len(z)) * 2.0
        n = int(self.ramp / 2)
        w = np.clip(s / self.ramp, 0, 1)
        w = .55 * w + .45 * smoothstep(w)                                  # llega casi llana a los dos extremos
        return np.where(s < self.ramp, self.pz + (z[n] - self.pz) * w, z)

    def ground(self, v, x, y):
        """Terreno terminado: relieve del castillo, desmontes y terraplenes. `v` es la Vista de gen_vista.py."""
        base = v.z(x, y)
        lx, ly = self.local(x, y)
        fx, fy = np.clip((lx + 110) / 2, 0, 109.999), np.clip((ly + 110) / 2, 0, 109.999)
        i, j = fy.astype(int), fx.astype(int)
        a, b = fx - j, fy - i
        h = ((self.rel[i, j] * (1 - a) + self.rel[i, j + 1] * a) * (1 - b)
             + (self.rel[i + 1, j] * (1 - a) + self.rel[i + 1, j + 1] * a) * b) + self.z0
        rd = poly_dist(self.moat, lx, ly)
        z = base + (h - base) * (1 - smoothstep((rd - 13) / 26))
        al = (lx - P0[0]) * U[0] + (ly - P0[1]) * U[1]
        free = (al > L - 2.2) | (rd > 16)                                  # nunca rellena el foso
        road, rz = v.road[:int(self.ramp / 2) + 12], v.road_z()[:int(self.ramp / 2) + 12]
        d2 = np.hypot(np.asarray(x)[..., None] - road[:, 0], np.asarray(y)[..., None] - road[:, 1])
        k = d2.argmin(-1)
        d = np.maximum(d2.min(-1) - 7.4, 0) * .5
        t = rz[k] - .3
        z = np.where(free, np.clip(z, t - d, t + d), z)
        d = np.maximum(self.plaza_dist(x, y) - 1.2, 0) * .5
        t = self.pz - .05
        return np.where(free, np.clip(z, t - d, t + d), z)

    def patch(self, v, step=2.0, margin=26.0):
        """Malla de terreno fina que tapa todo lo movido: (x, y, z, celdas)."""
        lo = np.minimum(self.c - 75, self.axis[:70].min(0) - 45)
        hi = np.maximum(self.c + 75, self.axis[:70].max(0) + 30)
        gx, gy = np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step)
        x, y = np.meshgrid(gx, gy)
        z = self.ground(v, x, y)
        moved = np.abs(z - v.z(x, y)) > .05
        n = int(math.ceil(margin / step))
        near = moved.copy()
        for ax in (0, 1):
            acc = near.copy()
            for q in range(1, n + 1):
                acc |= np.roll(near, q, ax) | np.roll(near, -q, ax)
            near = acc
        z = z + .06 * ~moved
        cells = near[:-1, :-1] & near[1:, :-1] & near[:-1, 1:] & near[1:, 1:]
        return x, y, z, cells, moved
