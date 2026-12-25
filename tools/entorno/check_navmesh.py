"""check_navmesh.py - dice si el NavMesh compilado llega al castillo. Sin NavMesh alli, los zombis no andan.

Lee los vertices del .hkt que deja cod2map64 (en metros) y cuenta cuantos caen en cada parte del castillo. No escribe nada.
Uso: python tools/entorno/check_navmesh.py <BO3>/share/raw/maps/zm/zm_montecalo_navmesh.hkt
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import castillo_sitio as CS  # noqa: E402

M = 39.37007874
MIN_VERTS = 200                                                            # tramo minimo para darlo por la lista de vertices


def vertices(data):
    """La lista de vertices es el tramo mas largo de vectores de 4 floats con pinta de coordenadas del mapa."""
    best = np.zeros((0, 3))
    for off in range(16):
        a = np.frombuffer(data, '<f4', count=(len(data) - off) // 16 * 4, offset=off).reshape(-1, 4)[:, :3]
        with np.errstate(invalid='ignore'):
            big = np.abs(a)
            ok = np.isfinite(a).all(1) & (big < [500, 400, 60]).all(1) & ((big > 1).sum(1) >= 2) & ((big > 1e-4) | (a == 0)).all(1)
        edge = np.flatnonzero(np.diff(np.r_[0, ok.astype(int), 0]))
        for i, j in zip(edge[::2], edge[1::2]):
            if j - i > len(best):
                best = a[i:j].astype(float)
    return best


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    v = vertices(open(sys.argv[1], 'rb').read())
    if len(v) < MIN_VERTS:
        sys.exit('[NAVMESH] No reconozco los vertices de este archivo: comprobarlo en partida con /ai_shownavmesh 1')
    S = CS.Sitio(json.load(open(os.path.join(HERE, 'vista_config.json'), encoding='utf-8')))
    p = np.c_[(v[:, :2] - S.c) @ S.rot, v[:, 2] - S.z0] * M                # ejes y unidades del castillo
    near = (np.abs(p[:, 0]) < 1300) & (np.abs(p[:, 1]) < 1500)
    parts = {'patio': near & (np.abs(p[:, 2]) < 25) & (p[:, 1] > -340), 'entrada y puente': near & (p[:, 2] < -25), 'adarve': near & (p[:, 2] > 200)}
    print('[NAVMESH] %d vertices en total' % len(v))
    for k, q in parts.items():
        print('  %-18s %5d  %s' % (k, q.sum(), 'bien' if q.sum() > 3 else 'FALTA'))
    if all(q.sum() > 3 for q in parts.values()):
        print('[NAVMESH] El castillo tiene NavMesh en las tres partes')
    else:
        sys.exit('[NAVMESH] Falta NavMesh en el castillo: ver docs/AUTOBUS_CASTILLO.md, "NavMesh del castillo"')


if __name__ == '__main__':
    main()
