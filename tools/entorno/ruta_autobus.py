"""ruta_autobus.py - recorrido del autobus: circuito -> castillo -> circuito. Lo usa place_autobus.py.

Une la nacional (eje de gen_vista.py) con las dos paradas mediante arcos y rectas (Dubins), suaviza el trazado, calcula la
velocidad con limites de aceleracion y de fuerza lateral, y muestrea posicion y angulos cada `paso_s`.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_vista as G  # noqa: E402

CFG = json.load(open(os.path.join(HERE, 'autobus_config.json'), encoding='utf-8'))
R = CFG['ruta']
DS = .1                                                                    # resolucion del trazado (m)


def dubins(p, a, q, b, r):
    """Camino mas corto de (p, rumbo a) a (q, rumbo b) con giros de radio r: puntos cada DS."""
    best = None
    for s0 in (1, -1):
        for s1 in (1, -1):
            c0 = p + r * s0 * np.array([-math.sin(a), math.cos(a)])
            c1 = q + r * s1 * np.array([-math.sin(b), math.cos(b)])
            d = c1 - c0
            D, th = math.hypot(*d), math.atan2(d[1], d[0])
            if s0 == s1:
                h, ln = th, D
            else:
                if D < 2 * r:
                    continue
                h, ln = th + s0 * math.asin(2 * r / D), math.sqrt(D * D - 4 * r * r)
            t0, t1 = (s0 * (h - a)) % (2 * math.pi), (s1 * (b - h)) % (2 * math.pi)
            t0, t1 = (0 if 2 * math.pi - t < 1e-6 else t for t in (t0, t1))
            if best is None or r * (t0 + t1) + ln < best[0]:
                best = (r * (t0 + t1) + ln, s0, t0, c0, ln, h, s1, t1, c1)
    _, s0, t0, c0, ln, h, s1, t1, c1 = best
    arc = lambda c, s, x: c + r * s * np.array([math.sin(x), -math.cos(x)])
    pts = [arc(c0, s0, a + s0 * t) for t in np.arange(0, t0, DS / r)]
    e = arc(c0, s0, a + s0 * t0)
    pts += [e + np.array([math.cos(h), math.sin(h)]) * t for t in np.arange(0, ln, DS)]
    pts += [arc(c1, s1, h + s1 * t) for t in np.arange(0, t1, DS / r)] + [q]
    return np.array(pts)


class Ruta:
    def __init__(self, v):
        self.v, self.P = v, v.road
        T = np.gradient(self.P, axis=0)
        self.T = T / np.linalg.norm(T, axis=1)[:, None]
        self.N = np.stack([-self.T[:, 1], self.T[:, 0]], 1)
        self.s = np.arange(len(self.P)) * 2.0
        z = v.road_z()
        near = v.edge(self.P[:, 0], self.P[:, 1])[0] < 6
        z[near] = np.maximum(z[near], v.z(self.P[near, 0], self.P[near, 1]))    # misma regla que gen_nacional.pt
        self.z = z + .12
        Q, p = v.sitio, CFG['porton']
        A = np.array(p['eje'], float)
        A /= np.hypot(*A)
        c = np.array(p['centro']) / G.M
        s = np.arange(440, 540, .05)
        self.sa = float(s[np.argmin([abs((self.at(k) - c) @ A - CFG['parada']['bus_a'] / G.M) for k in s])])
        self.oa = 4.65
        self.A = (self.at(self.sa, self.oa), self.head(self.sa) + math.pi)
        self.B = (Q.gate + Q.u * (Q.acera + 1.65), math.atan2(-Q.t[1], -Q.t[0]))
        r = R['giro_m']
        # ida: por el carril del circuito hasta la explanada
        s = np.arange(self.sa, 6, -DS)
        lane = lambda d: R['carril_m'] + (self.oa - R['carril_m']) * (1 - G_smooth(d / 28))
        a = np.array([self.at(k, lane(self.sa - k)) for k in s])
        self.ida = np.r_[a, dubins(a[-1], self.head(6) + math.pi, *self.B, r)[1:]]
        # vuelta: gira en la explanada, sube por el otro carril y da la vuelta en la raqueta
        sr, rr = CFG['raqueta']['s'] + 1, R['giro_raqueta_m']
        s1 = sr - 21
        s = np.arange(14, s1, DS)
        b = np.array([self.at(k, -R['carril_m']) for k in s])
        w, h = self.at(sr, self.oa - 2 * rr), self.head(sr)
        c = np.r_[dubins(b[-1], self.head(s1), w, h, rr), dubins(w, h, self.at(sr, self.oa), h + math.pi, rr)[1:]]
        e = np.array([self.at(k, self.oa) for k in np.arange(sr - DS, self.sa, -DS)] + [self.A[0]])
        self.vuelta = np.r_[dubins(self.B[0], self.B[1], b[0], self.head(14), r), b[1:], c[1:], e]

    def at(self, s, o=0.0):
        f = lambda k, a: np.array([np.interp(k, self.s, a[:, 0]), np.interp(k, self.s, a[:, 1])])
        return f(s, self.P) + f(s, self.N) * o

    def head(self, s):
        return math.atan2(np.interp(s, self.s, self.T[:, 1]), np.interp(s, self.s, self.T[:, 0]))

    def samples(self, pts, a0, a1):
        """Lista de (x, y, z, cabeceo, rumbo) en unidades y grados; rumbo continuo. a0 y a1: rumbo de salida y de llegada."""
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
        x = np.arange(0, L[-1], DS)
        p = np.stack([np.interp(x, L, pts[:, k]) for k in (0, 1)], 1)
        w = int(4 / DS)                                                    # suaviza el trazado sin mover los extremos
        k = np.exp(-.5 * (np.arange(-w, w + 1) * DS / 1.3) ** 2)
        k /= k.sum()
        d0, d1 = np.array([math.cos(a0), math.sin(a0)]), np.array([math.cos(a1), math.sin(a1)])
        n = np.arange(w, 0, -1)[:, None] * DS
        pad = np.r_[p[0] - d0 * n, p, p[-1] + d1 * n[::-1]]
        p = np.stack([np.convolve(pad[:, j], k, 'valid') for j in (0, 1)], 1)
        p += (pts[0] - p[0]) * np.clip(1 - x / 6, 0, 1)[:, None] + (pts[-1] - p[-1]) * np.clip(1 - (x[-1] - x) / 6, 0, 1)[:, None]
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        m = int(2.6 / DS)                                                  # cuerda entre ejes: el morro no se adelanta al giro
        g = np.r_[p[0] - d0 * np.arange(m, 0, -1)[:, None] * DS, p, p[-1] + d1 * np.arange(1, m + 1)[:, None] * DS]
        ch = g[2 * m:] - g[:-2 * m]
        yaw = np.unwrap(np.arctan2(ch[:, 1], ch[:, 0]))
        fin = lambda d: np.angle(np.exp(1j * d))                           # rumbo exacto en las dos paradas
        yaw += fin(a0 - yaw[0]) * np.clip(1 - L / 8, 0, 1) + fin(a1 - yaw[-1]) * np.clip(1 - (L[-1] - L) / 8, 0, 1)
        cur = np.abs(np.convolve(np.gradient(yaw, L), np.ones(9) / 9, 'same'))
        i = np.array([int(((self.P - q) ** 2).sum(1).argmin()) for q in p])
        s = 2.0 * i + ((p - self.P[i]) * self.T[i]).sum(1)
        z = np.interp(s, self.s, self.z)
        z = np.convolve(np.pad(z, 25, 'edge'), np.ones(51) / 51, 'valid')
        zz = np.pad(z, m, 'edge')
        pit = -np.arctan2(zz[2 * m:] - zz[:-2 * m], 2 * m * DS)
        vm = np.minimum(R['vel_max_ms'], np.sqrt(R['lateral_ms2'] / np.maximum(cur, 1e-4)))
        vm[0] = vm[-1] = .15
        a = R['acel_ms2']
        for j in range(1, len(vm)):
            vm[j] = min(vm[j], math.sqrt(vm[j - 1] ** 2 + 2 * a * (L[j] - L[j - 1])))
        for j in range(len(vm) - 2, -1, -1):
            vm[j] = min(vm[j], math.sqrt(vm[j + 1] ** 2 + 2 * a * (L[j + 1] - L[j])))
        t = np.r_[0, np.cumsum(np.diff(L) * 2 / (vm[1:] + vm[:-1]))]
        dt = R['paso_s']
        n = int(math.ceil(t[-1] / dt))
        tt = np.linspace(0, t[-1], n + 1)
        f = lambda q: np.interp(tt, t, q)
        yaw = np.degrees(f(yaw))
        return np.stack([f(p[:, 0]) * G.M, f(p[:, 1]) * G.M, f(z) * G.M, np.degrees(f(pit)), yaw], 1)


def G_smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def make(v):
    r = Ruta(v)
    a = r.samples(r.ida, r.A[1], r.B[1])
    b = r.samples(r.vuelta, r.B[1], r.A[1])
    return r, a, b


if __name__ == '__main__':
    v = G.Vista(open(G.MAP_REPO, encoding='utf-8').read())
    r, a, b = make(v)
    for n, q in (('ida', a), ('vuelta', b)):
        d = np.diff(q, axis=0)
        sp = np.hypot(d[:, 0], d[:, 1]) / R['paso_s'] / G.M
        print(n, 'muestras', len(q), 'segundos', (len(q) - 1) * R['paso_s'], 'vel max %.1f m/s' % sp.max(), 'giro max %.1f gr/s' % (abs(d[:, 4]).max() / R['paso_s']),
              'salto de velocidad max %.2f' % abs(np.diff(sp)).max(), 'cabeceo', q[:, 3].min().round(1), q[:, 3].max().round(1), 'salto z', abs(d[:, 2]).max().round(1))
    print('A', a[0].round(1), b[-1].round(1), 'B', a[-1].round(1), b[0].round(1))
    # huella del autobus dentro de la calzada, la explanada o la raqueta
    c = r.at(CFG['raqueta']['s'], -CFG['raqueta']['centro_o_m'])
    worst = {}
    for q in np.r_[a, b]:
        y = math.radians(q[4])
        for l, w in ((5.2, 1.25), (5.2, -1.25), (-5.2, 1.25), (-5.2, -1.25)):
            p = q[:2] / G.M + l * np.array([math.cos(y), math.sin(y)]) + w * np.array([-math.sin(y), math.cos(y)])
            i = int(((r.P - p) ** 2).sum(1).argmin())
            o = abs((p - r.P[i]) @ r.N[i])
            out = min(max(o - 6.0, 0) if i > 0 else 99, max(math.hypot(*(p - c)) - CFG['raqueta']['radio_m'], 0), max(math.hypot(*(p - v.sitio.pc)) - v.sitio.r, 0))
            k = 'castillo' if i < 40 else 'circuito'
            worst[k] = max(worst.get(k, 0), out)
    print('sale como mucho (m)', {k: round(x, 2) for k, x in worst.items()})
