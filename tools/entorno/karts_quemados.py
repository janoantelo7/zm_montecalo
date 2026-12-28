"""karts_quemados.py - monton de karts chocados, medio quemados y oxidados, con basura alrededor.

Parte de los dos karts propios del repo (mc_prop_kart_destroyed y mc_prop_kart_overturned), los deja caer uno encima de
otro y los viste: lo cercano al fuego, con metal quemado nativo de BO3; el resto del metal, con oxido nativo; y la
carroceria mas alejada conserva su pintura. Los asientos y capos sueltos salen de los mismos karts y las chapas se
modelan aqui: todo eso va en una sola malla. Los bidones, tablones, pales y garrafas son modelos aparte: aqui solo se
calcula como quedan apoyados, con una forma sencilla de sus mismas medidas. Lo usa place_islas_kerbs.py; el reparto esta en islas_kerbs_config.json.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'bar_interior')]
from gen_car_wrecks import components, read_native          # noqa: E402
from place_kerbs import parse_xbin_with_uv                  # noqa: E402
from place_ambientacion import rx, ry, rz                   # noqa: E402

HOOD, BODY, RUBBER, CHASSIS, ENGINE, ACCENTS = range(6)
BURNT, CHAR, RUST, SHEET = 6, 7, 8, 9
MATERIALS = ['mc_mat_kart_hood', 'mc_mat_kart_body', 'mc_mat_kart_rubber', 'mc_mat_kart_chassis', 'mc_mat_kart_engine',
             'mc_mat_kart_accents', 'core_burnt_dark', 'metal_charred', 'afr_metal_rusty_01', 't7_metal_corrugated_rust']
TEX_SIZE = 64.0                                             # unidades por repeticion de los materiales nativos
CELL = 2.0
FLIP = rz(10) @ ry(-4) @ rx(148)                            # giro con el que se exporto mc_prop_kart_overturned
# medidas (min, max) de los modelos que se colocan aparte
BARREL = ((-11.8, -11.8, 0), (11.8, 11.8, 34.6))
APART = {
    'p7_barrel_metal_55gal_blue': BARREL, 'p7_barrel_metal_55gal_green_drk': BARREL, 'p7_barrel_metal_55gal_blue_lt': BARREL,
    'p7_pallet_wood_damaged': ((-24, -20.1, 0), (24, 20.1, 5.1)), 'mc_prop_jerrycan': ((-6.75, -3.4, .3), (6.75, 3.4, 18.6)),
    'p7_wood_plank_rustic01_2x12x96': ((-52, -6.1, -1.1), (52, 6.1, 1.1)),
    'p7_zm_der_plank_wood_2x12x96_dmg': ((-48.2, -6.3, -1), (48.5, 6.3, 1)),
    'p7_plank_wood_broken_2x4x64': ((-2, -32, 0), (2, 17.8, 2))}
PARTS = {'asiento': (CHASSIS, 744), 'capo': (HOOD, 1016)}   # pieza suelta del kart: material y numero de triangulos


def proxy(name):
    """Forma sencilla (cilindro o caja) para apoyar un modelo que se coloca aparte."""
    lo, hi = np.array(APART[name], float)
    n = 20 if 'barrel' in name else 4
    a = 2 * np.pi * (np.arange(n) + (0 if n == 20 else .5)) / n
    k = 1 if n == 20 else 2 ** .5
    ring = np.c_[np.cos(a), np.sin(a)] * k * (hi - lo)[:2] / 2 + (hi + lo)[:2] / 2
    V = np.concatenate([np.c_[ring, np.full(n, z)] for z in (lo[2], hi[2])] + [[[*(hi + lo)[:2] / 2, z]] for z in (lo[2], hi[2])])
    F = [t for i in range(n) for j in [(i + 1) % n] for t in ((i, j, n + j), (i, n + j, n + i), (2 * n, j, i), (2 * n + 1, n + i, n + j))]
    return V, np.array(F)


def sheet(seed):
    """Chapa ondulada doblada y abollada, con dos caras."""
    rnd = np.random.default_rng(seed)
    nu, nv, w, d = 49, 13, 62.0, 40.0
    u, v = np.meshgrid(np.linspace(-w / 2, w / 2, nu), np.linspace(-d / 2, d / 2, nv), indexing='ij')
    ph = rnd.uniform(0, 6)
    z = .9 * np.sin(u * 2 * np.pi / 5.2) + 5 * np.sin(v * .075 + ph) + 3.5 * np.sin(u * .06 + v * .05 + ph)
    P = np.stack([u, v, z], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv - 1), indexing='ij')
    a = (i * nv + j).ravel()
    F = np.concatenate([np.c_[a, a + 1, a + nv + 1], np.c_[a, a + nv + 1, a + nv]])      # horario visto desde arriba
    gu, gv = np.gradient(z, u[:, 0], v[0])
    n = np.stack([-gu, -gv, np.ones_like(z)], -1).reshape(-1, 3)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    uv = P[:, :2] / 48
    k = len(P)
    V = np.concatenate([P, P - n * .25])
    return (V, np.concatenate([F, F[:, ::-1] + k]), np.concatenate([n[F], -n[F[:, ::-1]]]),
            np.concatenate([uv[F], uv[F[:, ::-1]]]), np.full(2 * len(F), SHEET))


def source(name):
    """(vertices, triangulos, normales por esquina, uv por esquina, material) del kart, de pie y centrado."""
    if name == 'chapa':
        return sheet(3)
    if name in PARTS:
        V, F, N, uv, mat = source('mc_prop_kart_destroyed')
        c = components(V, F)
        k = next(k for k in np.unique(c) if (c == k).sum() == PARTS[name][1] and mat[c == k][0] == PARTS[name][0])
        used, new = np.unique(F[c == k], return_inverse=True)
        V = V[used]
        return V - (V.min(0) + V.max(0)) / 2, new.reshape(-1, 3), N[c == k], uv[c == k], mat[c == k]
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

    Devuelve la malla (V, F, N, UV, material) y los modelos aparte [(modelo, giro, posicion, puntos)], en los ejes de la isla."""
    rnd = np.random.default_rng(seed)
    g = np.arange(-half, half, CELL) + CELL / 2
    gu, gv = np.meshgrid(g, g, indexing='ij')
    pile = floor(gu, gv)
    out, base, apart = [], 0, []
    for name, *pose in items:
        V, F, N, uv, mat = source(name) if name not in APART else (*proxy(name), None, None, None)
        P = cloud(V, F)
        P = P[rnd.permutation(len(P))[:14000]]
        R, lift = settle(P, pose, pile, half, rnd)
        o = np.array([pose[0], pose[1], lift - (1.2 if name.startswith('mc_prop_kart') else .5)])    # se hunde un poco
        W = V @ R.T + o
        pile = np.maximum(pile, heights(P @ R.T + o, half, False))
        if name in APART:
            apart.append((name, R, o, P @ R.T + o))
            continue
        N = N @ R.T
        cen = W[F].mean(1)
        burn = np.zeros(len(F))
        for u, v, z, r in fires:
            wob = 5 * np.sin(cen[:, 0] * .31) + 4 * np.sin(cen[:, 1] * .43 + 1) + 3 * np.sin(cen[:, 2] * .7)
            burn = np.maximum(burn, 1 - (np.linalg.norm(cen - [u, v, z], axis=1) + wob) / r)
        new = mat.copy()
        metal = np.isin(mat, (CHASSIS, ENGINE, ACCENTS, SHEET))
        new[metal & (mat != SHEET)] = RUST
        new[(burn > 0) & metal] = CHAR
        new[(burn > 0) & ~metal] = BURNT
        # proyeccion por la cara dominante para los materiales nativos
        nat = (new >= BURNT) & (new != SHEET)
        L = V[F] / TEX_SIZE
        ax = np.abs(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])).argmax(1)
        for a, (i, j) in enumerate(((1, 2), (0, 2), (0, 1))):
            k = nat & (ax == a)
            uv[k] = L[k][:, :, [i, j]]
        out.append((W, F + base, N, uv, new))
        base += len(W)
        print('[KARTS] %s: apoyado a %.0f-%.0f u., %d%% quemado, %d%% con pintura' % (
            name, W[:, 2].min(), W[:, 2].max(), 100 * (burn > 0).mean(), 100 * np.isin(new, (HOOD, BODY)).mean()))
    return [np.concatenate([o[k] for o in out]) for k in range(5)], apart
