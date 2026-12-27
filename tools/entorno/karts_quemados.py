"""karts_quemados.py - monton de karts chocados, medio quemados y oxidados, como una sola malla.

Parte de los dos karts propios del repo (mc_prop_kart_destroyed y mc_prop_kart_overturned), los deja caer uno encima de
otro y los viste: lo cercano al fuego, con metal quemado nativo de BO3; el resto del metal, con oxido nativo; y la
carroceria mas alejada conserva su pintura. Lo usa place_islas_kerbs.py; el reparto esta en islas_kerbs_config.json.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'bar_interior')]
from gen_car_wrecks import read_native                      # noqa: E402
from place_kerbs import parse_xbin_with_uv                  # noqa: E402
from place_ambientacion import rx, ry, rz                   # noqa: E402

HOOD, BODY, RUBBER, CHASSIS, ENGINE, ACCENTS = range(6)
BURNT, CHAR, RUST = 6, 7, 8
MATERIALS = ['mc_mat_kart_hood', 'mc_mat_kart_body', 'mc_mat_kart_rubber', 'mc_mat_kart_chassis', 'mc_mat_kart_engine',
             'mc_mat_kart_accents', 'core_burnt_dark', 'metal_charred', 'afr_metal_rusty_01']
TEX_SIZE = 64.0                                             # unidades por repeticion de los materiales nativos
CELL = 2.0
FLIP = rz(10) @ ry(-4) @ rx(148)                            # giro con el que se exporto mc_prop_kart_overturned


def source(name):
    """(vertices, triangulos, normales por esquina, uv por esquina, material) del kart, de pie y centrado."""
    path = os.path.join(REPO, 'model_export', 'zm_montecalo', '04_props', name + '.XMODEL_BIN')
    V, T, N, _ = read_native(path)
    uv = np.array([t[1] for t in parse_xbin_with_uv(path)[1]], float)
    if name.endswith('overturned'):
        V, N = V @ FLIP, N @ FLIP
    V = V - [(V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, V[:, 2].min()]
    return V, T[:, 1:], N, uv, T[:, 0]


def heights(P, half, low):
    """Mapa de alturas de una nube de puntos: la mas baja o la mas alta por celda."""
    n = int(2 * half / CELL)
    H = np.full((n, n), np.inf if low else -np.inf)
    ij = np.floor((P[:, :2] + half) / CELL).astype(int)
    ok = ((ij >= 0) & (ij < n)).all(1)
    (np.minimum if low else np.maximum).at(H, (ij[ok, 0], ij[ok, 1]), P[ok, 2])
    return H


def cloud(V, F):
    """Vertices mas puntos repartidos por los triangulos grandes, para que nada se cuele entre celdas."""
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    big = np.linalg.norm(np.cross(B - A, C - A), axis=1) > 2 * CELL
    A, B, C = A[big], B[big], C[big]
    out = [V]
    for i in range(5):
        for j in range(5 - i):
            out.append(A + (B - A) * i / 4 + (C - A) * j / 4)
    return np.concatenate(out)


def settle(P, pose, pile, half, rnd):
    """Deja caer el kart sobre el monton: prueba giros a menos de `margen` grados y se queda con el de menor altura media."""
    u, v, yaw, pitch, roll, slack = pose
    best = None
    for k in range(220):
        s = 0 if k == 0 else slack if k < 120 else slack / 3
        p, r = (pitch, roll) if k < 120 else best[1:3]
        p, r = p + rnd.uniform(-s, s), r + rnd.uniform(-s, s)
        R = rz(yaw) @ ry(p) @ rx(r)
        Q = P @ R.T + [u, v, 0]
        gap = pile - heights(Q, half, True)
        lift = gap[np.isfinite(gap)].max()
        e = Q[:, 2].mean() + lift
        if best is None or e < best[0]:
            best = (e, p, r, R, lift)
    return best[3], best[4]


def build(items, fires, floor, half, seed):
    """items: [modelo, u, v, giro, cabeceo, alabeo, margen]; fires: [u, v, z, radio]; floor(P) -> altura del suelo.

    Devuelve (V, F, N, UV, material) en los ejes de la isla."""
    rnd = np.random.default_rng(seed)
    g = np.arange(-half, half, CELL) + CELL / 2
    gu, gv = np.meshgrid(g, g, indexing='ij')
    pile = floor(gu, gv)
    out, base = [], 0
    for name, *pose in items:
        V, F, N, uv, mat = source(name)
        P = cloud(V, F)
        R, lift = settle(P[rnd.permutation(len(P))[:14000]], pose, pile, half, rnd)
        o = np.array([pose[0], pose[1], lift - 1.2])       # se hunde un poco: el metal cede
        W = V @ R.T + o
        pile = np.maximum(pile, heights(P @ R.T + o, half, False))
        N = N @ R.T
        cen = W[F].mean(1)
        burn = np.zeros(len(F))
        for u, v, z, r in fires:
            wob = 5 * np.sin(cen[:, 0] * .31) + 4 * np.sin(cen[:, 1] * .43 + 1) + 3 * np.sin(cen[:, 2] * .7)
            burn = np.maximum(burn, 1 - (np.linalg.norm(cen - [u, v, z], axis=1) + wob) / r)
        new = mat.copy()
        metal = np.isin(mat, (CHASSIS, ENGINE, ACCENTS))
        new[metal] = RUST
        new[(burn > 0) & metal] = CHAR
        new[(burn > 0) & ~metal] = BURNT
        # proyeccion por la cara dominante para los materiales nativos
        nat = new >= BURNT
        L = V[F] / TEX_SIZE
        ax = np.abs(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])).argmax(1)
        for a, (i, j) in enumerate(((1, 2), (0, 2), (0, 1))):
            k = nat & (ax == a)
            uv[k] = L[k][:, :, [i, j]]
        out.append((W, F + base, N, uv, new))
        base += len(W)
        print('[KARTS] %s: apoyado a %.0f-%.0f u., %d%% quemado, %d%% con pintura' % (
            name, W[:, 2].min(), W[:, 2].max(), 100 * (burn > 0).mean(), 100 * np.isin(new, (HOOD, BODY)).mean()))
    return [np.concatenate([o[k] for o in out]) for k in range(5)]
