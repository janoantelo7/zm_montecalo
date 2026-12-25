"""castillo_colision.py - suelo y limites invisibles del castillo (el modelo no tiene colision). Lo usa place_castillo.py.

Parte de castillo_colision_malla.npz, el volumen liso del 25-dic: remodelar piedras o tejas no mueve la colision.
Lo convierte en celdas de 8 u y recorre andando lo que se alcanza desde el patio (escalones de hasta 16 u): patio, escalera
y adarve. El arco de entrada esta cerrado (ARCO). Devuelve cajas en los ejes del castillo: suelos agrupados por cota y
muros en el borde, para que nadie caiga ni se salga.
"""
import math
import os
import sys
from collections import deque

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

M = 39.37007874
C = 8.0
X0, Y0, X1, Y1 = -560, -1320, 900, 640
Z0, DZ, NZ = -120.0, 2.0, 260
NX, NY = int((X1 - X0) / C), int((Y1 - Y0) / C)
STEP, QZ, WALL = 8, 4.0, 130.0                                             # escalon en capas de 2 u, redondeo, alto del muro
PATIO = (330, 60)                                                          # punto de partida, en unidades
ARCO = ((-2.3, -4.7), (1.5, -7.5))                                         # muro del arco de entrada, en metros
ESCALERA = (6.6, 16.0, -7.6, 1.2)                                          # unica zona con cotas entre el patio y el adarve


def voxels():
    m = np.load(os.path.join(HERE, 'castillo_colision_malla.npz'))         # volumen liso aprobado: no cambia con el aspecto
    P = m['v'].astype(float)[m['t'].astype(int)]
    sol, flo = np.zeros((NY, NX, NZ), bool), np.zeros((NY, NX, NZ), bool)
    for p in P:
        e1, e2 = p[1] - p[0], p[2] - p[0]
        n = np.cross(e1, e2)
        ar = np.linalg.norm(n)
        if ar < 1e-6:
            continue
        k = min(900, int(max(np.linalg.norm(e1), np.linalg.norm(e2), np.linalg.norm(e2 - e1)) / 2.5) + 2)
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        m = i + j <= k
        a = ((p[0] + i[m][:, None] / k * e1 + j[m][:, None] / k * e2 - [X0, Y0, Z0]) / [C, C, DZ]).astype(int)
        a = a[(a >= 0).all(1) & (a[:, 0] < NX) & (a[:, 1] < NY) & (a[:, 2] < NZ)]
        sol[a[:, 1], a[:, 0], a[:, 2]] = 1
        if abs(n[2]) / ar > .7:
            flo[a[:, 1], a[:, 0], a[:, 2]] = 1
    return sol, flo


def allowed(lx, ly, z):
    """Recorte a mano: nada mas alla del porton, y entre el patio y el adarve solo la escalera."""
    a, b = np.array(ARCO)
    d = (b - a) / np.hypot(*(b - a))
    r = np.array([lx, ly]) - a
    if -1 < r @ d < np.hypot(*(b - a)) + 1 and r @ [-d[1], d[0]] < .3:
        return False
    e = ESCALERA
    return not (40 < z < 236 and not (e[0] < lx < e[1] and e[2] < ly < e[3]))


def reach(sol, flo):
    cs = np.cumsum(np.pad(sol, ((0, 0), (0, 0), (1, 45))), 2)
    s = (int((PATIO[1] - Y0) / C), int((PATIO[0] - X0) / C))
    k = int(np.nonzero(flo[s])[0].max())
    seen, dq = {(*s, k)}, deque([(*s, k)])
    while dq:
        j, i, k = dq.popleft()
        for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = j + dj, i + di
            if not (0 <= a < NY and 0 <= b < NX):
                continue
            lo = max(0, k - STEP)
            for q in np.nonzero(flo[a, b, lo:k + STEP + 1])[0][::-1]:
                z = int(q) + lo
                if cs[a, b, min(z + 36, NZ + 40)] - cs[a, b, z + 11]:      # 22..72 u libres por encima
                    continue
                if (a, b, z) not in seen and allowed(((b + .5) * C + X0) / M, ((a + .5) * C + Y0) / M, z * DZ + Z0):
                    seen.add((a, b, z))
                    dq.append((a, b, z))
                break
    lev = {}
    for a, b, z in seen:
        lev.setdefault((a, b), []).append(z * DZ + Z0)
    return {c: merge(sorted(z)) for c, z in lev.items()}


def merge(zs):
    out = []
    for z in zs:                                                           # una cota por piso y celda (la mas alta)
        z = round(z / QZ) * QZ
        if out and z - out[-1] < 40:
            out[-1] = z
        else:
            out.append(z)
    return out


def rects(cells):
    """Agrupa celdas (fila, columna) en rectangulos."""
    left, out = set(cells), []
    for c in sorted(cells):
        if c not in left:
            continue
        a, b = c
        w = 1
        while (a, b + w) in left:
            w += 1
        h = 1
        while all((a + h, b + i) in left for i in range(w)):
            h += 1
        left -= {(a + j, b + i) for j in range(h) for i in range(w)}
        out.append((b, a, b + w, a + h))
    return out


def build():
    """Lista de (tipo, x0, y0, x1, y1, z0, z1) en unidades y ejes del castillo."""
    lev = reach(*voxels())
    # quita celdas sueltas de un solo hueco: rellena agujeros rodeados de suelo a la misma altura
    for _ in range(2):
        add = {}
        for (a, b) in {(a + i, b + j) for a, b in lev for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))} - set(lev):
            z = [q for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)) for q in lev.get((a + i, b + j), [])]
            if len(z) >= 4 and max(z) - min(z) <= 8:
                add[(a, b)] = [max(z)]
        lev.update(add)
    floor, wall = {}, {}
    for (a, b), zs in lev.items():
        for z in zs:
            floor.setdefault(z, []).append((a, b))
            for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if not any(abs(q - z) <= 18 for q in lev.get((a + i, b + j), [])):
                    near = [q for q in lev.get((a + i, b + j), []) if q > z]
                    zk = math.floor(z / 16) * 16
                    hi = min(near) - 24 if near else zk + WALL             # bajo un suelo mas alto: solo hasta el
                    if hi > z:
                        wall.setdefault((zk, hi), set()).add((a + i, b + j))
    out = []
    for z, cells in sorted(floor.items()):
        for x0, y0, x1, y1 in rects(cells):
            out.append(('suelo', x0 * C + X0, y0 * C + Y0, x1 * C + X0, y1 * C + Y0, z - 24, z))
    for (z, hi), cells in sorted(wall.items()):
        for x0, y0, x1, y1 in rects(cells):
            out.append(('muro', x0 * C + X0, y0 * C + Y0, x1 * C + X0, y1 * C + Y0, z - 8, hi))
    return out, lev


def check(boxes, start):
    """Recorre las cajas ya hechas con un jugador (escalon 18 u, 70 u de alto): devuelve las celdas a las que llega."""
    top, full = {}, {}
    for k, x0, y0, x1, y1, z0, z1 in boxes:
        for a in range(int((y0 - Y0) / C), int((y1 - Y0) / C)):
            for b in range(int((x0 - X0) / C), int((x1 - X0) / C)):
                top.setdefault((a, b), []).append(z1)
                full.setdefault((a, b), []).append((z0, z1))
    seen, dq, falls = set(), deque([start]), 0
    seen.add(start)
    while dq:
        a, b, z = dq.popleft()
        for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            c = (a + i, b + j)
            opts = [q for q in top.get(c, []) if q <= z + 18]
            hit = [f for f in full.get(c, []) if f[1] > z + 18 and f[0] < z + 60]
            if hit:
                continue
            if not opts or max(opts) < z - 60:
                falls += 1
                continue
            q = (*c, max(opts))
            if q not in seen:
                seen.add(q)
                dq.append(q)
    return seen, falls


if __name__ == '__main__':
    bx, lev = build()
    c = (int((PATIO[1] - Y0) / C), int((PATIO[0] - X0) / C))
    seen, falls = check(bx, (*c, lev[c][0]))
    z = np.array([q[2] for q in seen])
    print('cajas', {k: sum(b[0] == k for b in bx) for k in ('suelo', 'muro')}, 'celdas', sum(map(len, lev.values())), 'alcanzadas', len(seen),
          'caidas', falls, 'patio', int((abs(z) < 12).sum()), 'adarve', int((z > 240).sum()))
    if len(sys.argv) > 1:
        import struct
        import zlib
        img = np.zeros((NY, NX, 3), np.uint8)
        for k, x0, y0, x1, y1, z0, z1 in bx:
            s = np.s_[int((y0 - Y0) / C):int((y1 - Y0) / C), int((x0 - X0) / C):int((x1 - X0) / C)]
            img[s] = (120, 120, 120) if k == 'muro' else img[s]
        for a, b, q in seen:
            img[a, b] = (255 * min(1, max(0, (q + 60) / 320)), 190, 255 - 255 * min(1, max(0, (q + 60) / 320)))
        im = img[::-1].repeat(4, 0).repeat(4, 1)
        ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
        open(sys.argv[1], 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', im.shape[1], im.shape[0], 8, 2, 0, 0, 0))
                                      + ch(b'IDAT', zlib.compress(b''.join(b'\0' + r.tobytes() for r in im))) + ch(b'IEND', b''))
