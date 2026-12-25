"""gen_car_wrecks.py - coches quemados y destrozados para la carretera, a partir de los coches de las Mod Tools.

Lee la malla nativa de cada coche (<BO3_ROOT>/model_export/vehicles_t7), quita cristales, matriculas y neumaticos,
abre o arranca puertas, hunde el techo, abolla la chapa y lo viste con materiales nativos de oxido y quemado.
Escribe <BO3_ROOT>/model_export/zm_montecalo/07_coches_quemados/mc_veh_wreck_*.XMODEL_BIN (los LOD los saca el Linker).
La malla es de Treyarch: NO se sube a Git, la genera cada PC. Lo llama build_and_deploy.ps1 cuando falta.

Uso:  & $py tools\\entorno\\gen_car_wrecks.py            (genera los modelos)
      & $py tools\\entorno\\gen_car_wrecks.py --gdt      (ademas da de alta los xmodel en el GDT del repo)
"""
import argparse
import math
import os
import re
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'bar_interior')]
from xbin_dump import load                                  # noqa: E402
from xbin_write import material_names, write_xmodel_bin     # noqa: E402

BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
FOLDER = '07_coches_quemados'
DARK, CHAR = 'core_burnt_dark', 'metal_charred'
TEX_SIZE = 96.0                                             # unidades que ocupa una repeticion de la textura

# doors: (caja de la puerta en el modelo nativo, giro en grados; None = arrancada). gone: cajas de piezas que faltan.
WRECKS = {
    'mc_veh_wreck_sedan': {
        'src': 'civ_gt/veh_t7_civ_sedan_gt_base_LOD0.XMODEL_BIN', 'body': 'mtl_p7_duct_metal_circular_support_rust_nocull', 'seed': 11,
        'doors': [((-16, 27, 6, 42, 46, 54), 32), ((-55, -46, 6, -9, -27, 54), None)], 'gone': [],
        'roof': (34, .42, .16), 'nose': (62, .80), 'dents': 26, 'tilt': (1.5, -1.0)},
    'mc_veh_wreck_compact': {
        'src': 'civ_car_compact/veh_t7_civ_car_compact_LOD0.XMODEL_BIN', 'body': 'afr_metal_rusty_01', 'seed': 5,
        'doors': [((-24, -36, 11, 29, -24, 60), None)], 'gone': [(26, 21, -1, 56, 35, 27)],
        'roof': (41, .34, -.20), 'nose': (38, .78), 'dents': 24, 'tilt': (4.0, 3.0)},
    'mc_veh_wreck_truck': {
        'src': 'civ_truck_semi/veh_t7_civ_truck_semi_cab_lod0.XMODEL_BIN', 'body': 'core_metal_rusty', 'seed': 8,
        'doors': [], 'gone': [(114, -62, -2, 168, -40, 52)], 'keep_tyres': True,
        'roof': (100, .20, .10), 'nose': (150, .86), 'dents': 34, 'tilt': (3.0, -3.5)},
}
DROP = re.compile(r'glass|badge|license|decal|lights?_lens|rearlight|lights_orange|mirror')
INNER = re.compile(r'interior|under|lights|leather|carpet|grill|body_inner|red$')


def read_native(path):
    """(verts, tris[mat, a, b, c], normales por esquina, nombres) de un XMODEL_BIN."""
    d = load(path)
    names, V, T, N, i, n = material_names(d), [], [], [], 0, len(d)
    while i < n - 4:
        t, q = struct.unpack_from('<HH', d, i)
        if t == 0x9383 and q == 0:
            V.append(struct.unpack_from('<3f', d, i + 4))
            i += 16
        elif t == 0x562F and struct.unpack_from('<H', d, i + 4)[0] == 0x8F03:
            T.append((d[i + 3],) + tuple(struct.unpack_from('<H', d, i + 6 + 32 * k)[0] for k in range(3)))
            N.append([struct.unpack_from('<3h', d, i + 10 + 32 * k) for k in range(3)])
            i += 100
        else:
            i += 4
    T = np.array(T)
    bones = len(V) - (T[:, 1:].max() + 1)                   # los primeros desplazamientos son de los huesos
    return np.array(V[bones:], float), T, np.array(N, float) / 32767.0, names


def components(V, F):
    """Numero de pieza (malla suelta) de cada triangulo, soldando vertices coincidentes."""
    _, w = np.unique(np.round(V, 2), axis=0, return_inverse=True)
    w = w.ravel()
    par = list(range(w.max() + 1))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b, c in w[F]:
        ra = find(a)
        par[find(b)] = ra
        par[find(c)] = ra
    return np.array([find(a) for a in w[F[:, 0]]])


def deform(cfg, V):
    """Devuelve la funcion que abolla puntos (N, 3); es suave, asi que las normales salen de su jacobiano."""
    rnd = np.random.default_rng(cfg['seed'])
    lo, hi = V.min(0), V.max(0)
    mid = (lo + hi) / 2
    z0, crush, lean = cfg['roof']
    xn, squash = cfg['nose']
    P0 = V[rnd.integers(0, len(V), 4000)]
    outer = np.abs(P0[:, 1] - mid[1]) > .72 * (hi[1] - mid[1])
    P0 = np.concatenate([P0[outer], P0[P0[:, 2] > lo[2] + .72 * (hi[2] - lo[2])]])
    C = P0[rnd.integers(0, len(P0), cfg['dents'])]
    R, A = rnd.uniform(7, 15, len(C)), rnd.uniform(1.6, 4.2, len(C))
    D = mid - C
    D[:, 0] *= .15
    D /= np.linalg.norm(D, axis=1, keepdims=True)
    ph = rnd.uniform(0, 6.28, 4)

    def f(P):
        Q = P.copy()
        for c, r, a, dv in zip(C, R, A, D):
            Q += np.exp(-((P - c) ** 2).sum(1) / r ** 2)[:, None] * a * dv
        up = np.maximum(Q[:, 2] - z0, 0)
        wave = .5 + .5 * np.sin(P[:, 0] * .075 + ph[0]) * np.cos(P[:, 1] * .09 + ph[1])
        Q[:, 2] -= up * crush * (.55 + .75 * wave)
        Q[:, 1] += up * lean
        nose = np.maximum(Q[:, 0] - xn, 0)
        Q[:, 0] -= nose * (1 - squash) * (1 + .35 * np.sin(P[:, 1] * .11 + ph[2]))
        Q[:, 2] += 2.4 * np.sin(nose * .19 + P[:, 1] * .05) * np.minimum(nose / 12, 1)
        return Q
    return f


def rot(deg, axis):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array({'x': [[1, 0, 0], [0, c, -s], [0, s, c]], 'y': [[c, 0, s], [0, 1, 0], [-s, 0, c]],
                     'z': [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis])


def box_uv(P, G):
    """UV por proyeccion en caja segun la normal geometrica del triangulo. P: (n, 3, 3)."""
    ax = np.abs(G).argmax(1)
    pick = np.array([[1, 2], [0, 2], [0, 1]])[ax]
    return np.take_along_axis(P, np.repeat(pick[:, None, :], 3, 1), 2) / TEX_SIZE


def build(name, cfg, native):
    V, T, N, names = read_native(os.path.join(native, *cfg['src'].split('/')))
    low = [n.lower() for n in names]
    comp = components(V, T[:, 1:])
    P = V[T[:, 1:]]                                         # (n, 3, 3)
    keep = np.ones(len(T), bool)
    slot = np.zeros(len(T), int)                            # 0 chapa, 1 quemado, 2 llantas
    for i, n in enumerate(low):
        m = T[:, 0] == i
        tyre = 'tire' in n
        if DROP.search(n) or (tyre and not cfg.get('keep_tyres')):
            keep &= ~m
        elif tyre or INNER.search(n):
            slot[m] = 1
        elif re.search(r'rim|wheel|metal$|chrome|bolts|disc', n):
            slot[m] = 2
    uc, inv = np.unique(comp, return_inverse=True)
    lo = np.full((len(uc), 3), 1e9)
    hi = -lo
    np.minimum.at(lo, inv, P.min(1))
    np.maximum.at(hi, inv, P.max(1))
    inside = lambda b: ((lo >= np.array(b[:3])) & (hi <= np.array(b[3:]))).all(1)[inv]
    for b in cfg['gone']:
        keep &= ~inside(b)
    for b, ang in cfg['doors']:
        m = inside(b)
        print('   puerta: %d triangulos' % (m & keep).sum())
        if ang is None:
            keep &= ~m
            continue
        side = 1 if b[1] + b[4] > 0 else -1
        hinge = np.array([P[m][..., 0].max(), side * np.abs(P[m][..., 1]).max(), 0])
        Rz = rot(-side * ang, 'z')
        P[m] = (P[m] - hinge) @ Rz.T + hinge
        N[m] = N[m] @ Rz.T
    P, N, slot = P[keep], N[keep], slot[keep]
    f, q = deform(cfg, V), P.reshape(-1, 3)
    h, base = .25, f(q)
    J = np.stack([(f(q + h * e) - base) / h for e in np.eye(3)], 2)
    n = np.linalg.solve(np.swapaxes(J, 1, 2) + 1e-6 * np.eye(3), N.reshape(-1, 3)[..., None])[..., 0]
    Rt = rot(cfg['tilt'][0], 'x') @ rot(cfg['tilt'][1], 'y')
    q, n = base @ Rt.T, n @ Rt.T
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    q[:, 2] -= np.percentile(q[:, 2], .4)                   # los bajos se hunden un pelo en el asfalto
    return q.reshape(-1, 3, 3), n.reshape(-1, 3, 3), slot


def weld(P, N, slot):
    """Triangulos sueltos -> (verts, tris) para xbin_write."""
    q = P.reshape(-1, 3)
    _, first, idx = np.unique(np.round(q, 3), axis=0, return_index=True, return_inverse=True)
    V, F = q[first], idx.reshape(-1, 3)
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    G = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    side = np.linalg.norm(V[F] - V[np.roll(F, 1, 1)], axis=2).max(1)
    ok &= np.linalg.norm(G, axis=1) > .005 * side           # el Linker descarta los triangulos sin altura
    F, n, slot, G = F[ok], N[ok], slot[ok], G[ok]
    uv = box_uv(V[F], G)
    tris = [(int(s), [(int(a), tuple(b), tuple(c)) for a, b, c in zip(ff, nn, uu)]) for s, ff, nn, uu in zip(slot, F, n, uv)]
    return [tuple(v) for v in V], tris


def gdt_block(name, mats):
    kv = [('BulletCollisionLOD', 'None'), ('ShadowLOD', 'Auto'), ('autogenLowLod', '1'), ('autogenLowLodPercent', '25'),
          ('autogenLowestLod', '1'), ('autogenLowestLodPercent', '10'), ('autogenMediumLod', '1'), ('autogenMediumLodPercent', '50'),
          ('dropLOD', 'Auto'), ('filename', 'zm_montecalo\\\\%s\\\\%s.XMODEL_BIN' % (FOLDER, name)), ('highLodDist', '0'),
          ('lodPresets', 'custom'), ('materials', '\\r\\n'.join(mats) + '\\r\\n'), ('noCastShadow', '0'), ('numLods', '4'),
          ('scale', '1'), ('type', 'rigid')]
    return '\t"%s" ( "xmodel.gdf" )\n\t{\n%s\n\t}' % (name, '\n'.join('\t\t"%s" "%s"' % x for x in kv))


def update_gdt(path):
    raw = open(path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    for name, cfg in WRECKS.items():
        text = re.sub(r'\t"%s" \( "xmodel\.gdf" \)\n\t\{.*?\n\t\}\n' % name, '', text, flags=re.S)
        k = text.rindex('}')
        text = text[:k] + gdt_block(name, [cfg['body'], DARK, CHAR]) + '\n' + text[k:]
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print('[GDT] %d xmodel en %s' % (len(WRECKS), path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--native', default=os.path.join(BO3, 'model_export', 'vehicles_t7'), help='carpeta vehicles_t7 de las Mod Tools')
    ap.add_argument('--out', default=os.path.join(BO3, 'model_export', 'zm_montecalo', FOLDER))
    ap.add_argument('--only', default='')
    ap.add_argument('--gdt', action='store_true')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name, cfg in WRECKS.items():
        if a.only and a.only not in name:
            continue
        P, N, slot = build(name, cfg, a.native)
        v, t = weld(P, N, slot)
        write_xmodel_bin(os.path.join(a.out, name + '.XMODEL_BIN'), v, t, [cfg['body'], DARK, CHAR], object_name=name)
        print('[COCHES] %s: %d verts, %d tris, caja %s %s' % (name, len(v), len(t), np.round(np.min(v, 0)), np.round(np.max(v, 0))))
    if a.gdt:
        update_gdt(os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt'))


if __name__ == '__main__':
    main()
