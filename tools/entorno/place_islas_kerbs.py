"""place_islas_kerbs.py - dos islas en la explanada de los kerbs 2, 3 y 5 para estrechar las vueltas con la horda.

Que hace (datos en islas_kerbs_config.json; se puede repetir):
  1. Escribe el modelo del monton de karts quemados (karts_quemados.py), el de la isla de neumaticos (los ligeros de
     gen_tyre_stacks.py) y sus entradas del GDT.
  2. Escribe en el .map los bloques BEGIN/END_AUTO_MONTECALO_ISLAS_KERBS_*: modelos, los bidones,
     tablones, pales y garrafas de alrededor de los karts, y un clip alto por isla
     con la forma de lo que se ve, para que no se pueda saltar ni subirse.
Antes de escribir comprueba que nada tapa spawns, puertas, cajas, armas o ventanas, que las zonas siguen igual, que no
quedan rincones encerrados y que alrededor de cada isla hay un paso de `min_paso` u. Si algo falla, no escribe.
Relanzarlo si cambia 01_Suelo_Jugable o los muros de la zona.

Uso (con el .map cerrado en Radiant y Python de Blender):
  & $py tools\\entorno\\place_islas_kerbs.py [--dry-run] [--map RUTA]
"""
import argparse
import json
import math
import os
import random
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'fase2')]
import zonelib as ZL                                                        # noqa: E402
import gen_fase2 as F2                                                      # noqa: E402
import gen_fence_low as L                                                   # noqa: E402
import karts_quemados as K                                                  # noqa: E402
import gen_tyre_stacks as T                                                 # noqa: E402
from gen_road_puddles_fx import fm                                          # noqa: E402
from place_ambientacion import angles, avoid_list, rz                               # noqa: E402

CFG = json.load(open(os.path.join(HERE, 'islas_kerbs_config.json'), encoding='utf-8'))
TYRES = json.load(open(os.path.join(HERE, 'tyre_stacks_config.json'), encoding='utf-8-sig'))
LAYER = CFG['layer']
MARK = '// === %s_AUTO_MONTECALO_ISLAS_KERBS_%s ==='
KARTS_HALF = 170.0                                          # medio lado de la zona donde se apilan los karts
TYRE_R = 12.4
CLIP_TEX = 'clip 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'
_gid = [0]


def guid():
    _gid[0] += 1
    return '{A5D3%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


def prism(H, z0, z1, comment):
    """Brush clip de N caras; H en planta, antihorario. Normales hacia dentro."""
    b, t, n = [(x, y, z0) for x, y in H], [(x, y, z1) for x, y in H], len(H)
    cen = np.mean(b + t, axis=0)
    out = ['// ' + comment, '{', ' guid "%s"' % guid(), ' layer "%s"' % LAYER]
    for q in [b, t] + [[b[k], b[(k + 1) % n], t[(k + 1) % n], t[k]] for k in range(n)]:
        p = [np.array(v) for v in q[:3]]
        if np.dot(np.cross(p[1] - p[0], p[2] - p[0]), cen - p[0]) < 0:
            p.reverse()
        out.append(' %s %s' % (' '.join('( %s )' % ' '.join(fm(c) for c in v) for v in p), CLIP_TEX))
    return out + ['}']


def build_karts(isla, ground, a, c):
    """Monton de karts en coordenadas del mapa: (malla, vertices, modelos aparte)."""
    z0 = ground(*c)

    def floor(gu, gv):
        out = np.zeros(gu.shape)
        for k in np.ndindex(gu.shape):
            z = ground(*(a @ (gu[k], gv[k]) + c))
            out[k] = 0 if z is None else z - z0
        return out
    (V, F, N, uv, mat), apart = K.build(isla['karts'] + isla['basura'], isla['fuegos'], floor, KARTS_HALF, CFG['semilla'])
    R = np.eye(3)
    R[:2, :2] = a
    V, N = V @ R.T + [c[0], c[1], z0], N @ R.T
    mesh = T.F.Mesh(64)
    mesh.verts = [tuple(v) for v in V.tolist()]
    mesh.tris = [(int(m), [(int(i), tuple(n), tuple(t)) for i, n, t in zip(f, ns, ts)])
                 for m, f, ns, ts in zip(mat, F, N.tolist(), uv.tolist())]
    o = np.array([c[0], c[1], z0])
    return mesh, V, [(name, angles(R @ r), R @ p + o, P @ R.T + o) for name, r, p, P in apart]


def build(isla, grid, rnd):
    """Devuelve ([(modelo, malla, materiales)], entidades, brush, planta del clip)."""
    ground = grid.ground.z
    a, c = rz(isla['giro'])[:2, :2], np.array(isla['centro'], float)
    meshes, pts, top, ents = [], [], -1e9, []

    def misc(name, o=(0, 0, 0), ang=(0, 0, 0)):
        ents.extend(['{', 'guid "%s"' % guid(), 'layer "%s"' % LAYER, '"classname" "misc_model"', '"model" "%s"' % name])
        ents.extend('"lightingstate%d" "1"' % k for k in (1, 2, 3, 4))
        ents.extend(['"origin" "%s"' % ' '.join(fm(v) for v in o), '"angles" "%s"' % ' '.join(fm(v % 360) for v in ang),
                     '"modelscale" "1"', '"static" "1"', '}'])

    if 'pilas' in isla:
        stacks = [[*(a @ (u, v) + c), n] for u, v, n in isla['pilas']]
        pts += [(x + TYRE_R * math.cos(k * math.pi / 4), y + TYRE_R * math.sin(k * math.pi / 4)) for x, y, _ in stacks for k in range(8)]
        top = max(ground(x, y) + n * TYRES['tyre']['height_u'] for x, y, n in stacks)
        meshes.append((isla['model'], T.build_wall({'model': isla['model'], 'stacks': stacks}, TYRES['tyre']['segments'], TYRES, rnd, ground),
                       [TYRES['material']]))
        misc(isla['model'])
    if 'karts' in isla:
        mesh, V, apart = build_karts(isla, ground, a, c)
        meshes.append((isla['model_karts'], mesh, K.MATERIALS))
        misc(isla['model_karts'])
        for name, ang, o, P in apart:
            misc(name, o, ang)
            if 'plank' not in name:                         # los tablones asoman del clip: se pisan
                V = np.concatenate([V, P])
        pts += [tuple(p) for p in V[:, :2]]
        top = max(top, V[:, 2].max())
    H = ZL.hull2(np.unique(np.round(np.array(pts) / 4) * 4, axis=0))
    if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(H, H[1:] + H[:1])) < 0:
        H = H[::-1]
    z0 = min(ground(x, y) for x, y in H) - 16
    return meshes, ents, prism(H, round(z0), round(top + CFG['clip_extra']), 'isla kerbs clip ' + isla['nombre']), H


def seg_dist(p, a, b):
    a, b, p = (np.array(v, float) for v in (a, b, p))
    t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return float(np.linalg.norm(a + t * (b - a) - p))


def poly_dist(p, H):
    """Distancia de un punto a un poligono convexo antihorario (0 si esta dentro)."""
    edges = list(zip(H, list(H[1:]) + [H[0]]))
    if all((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0 for a, b in edges):
        return 0.0
    return min(seg_dist(p, a, b) for a, b in edges)


def solid_to_bullets(names):
    """Los karts paran las balas, como los demas karts del mapa; las pilas no, como los demas muros de neumaticos."""
    with open(T.F.GDT, encoding='utf-8', newline='') as fh:
        text = fh.read()
    for name in names:
        text, n = re.subn(r'("%s" \( "xmodel\.gdf" \)\s*\{\s*"BulletCollisionLOD" )"None"' % name, r'\1"High"', text)
        if n != 1:
            sys.exit('[ISLAS] No encuentro %s en el GDT' % name)
    with open(T.F.GDT, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=ZL.MAP_PATH)
    a = ap.parse_args()
    raw = open(a.map, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    for k in ('WORLD', 'ENTS'):
        text = re.sub(re.escape(MARK % ('BEGIN', k)) + r'.*?' + re.escape(MARK % ('END', k)) + r'\n?', '', text, flags=re.S)
    grid = ZL.Grid(text)
    rnd = random.Random(CFG['semilla'])
    world, ents, meshes, hulls, bad = [MARK % ('BEGIN', 'WORLD')], [MARK % ('BEGIN', 'ENTS')], [], [], []
    for isla in CFG['islas']:
        ms, e, w, H = build(isla, grid, rnd)
        meshes += ms
        ents += e
        world += w
        hulls.append((isla['nombre'], H))
        for x, y, dist, what in avoid_list(text):
            if poly_dist((x, y), H) < dist:
                bad.append('%s: demasiado cerca de %s (%.0f, %.0f)' % (isla['nombre'], what, x, y))
        for c in ZL.CFG['cuts']:
            if c['kind'] == 'door' and min(seg_dist(p, c['a'], c['b']) for p in H) < 150:
                bad.append('%s: tapa la puerta %s' % (isla['nombre'], c['label']))
    js, is_ = np.nonzero(grid.blk)
    near = [(float(ZL.XS[i]), float(ZL.YS[j])) for j, i in zip(js, is_)
            if min(math.dist((ZL.XS[i], ZL.YS[j]), isla['centro']) for isla in CFG['islas']) < 700]
    for k, (name, H) in enumerate(hulls):
        gap = min(poly_dist(p, H) for p in near) + ZL.MARGIN        # la rejilla ya engorda los muros MARGIN u.
        print('[ISLAS] %s: %d caras, paso mas estrecho hasta un muro %.0f u.' % (name, len(H), gap))
        if gap < CFG['min_paso']:
            bad.append('%s: paso de solo %.0f u.' % (name, gap))
        for name2, H2 in hulls[:k]:
            gap = min([poly_dist(p, H) for p in H2] + [poly_dist(p, H2) for p in H])
            print('[ISLAS] paso entre %s y %s: %.0f u.' % (name2, name, gap))
            if gap < CFG['min_paso']:
                bad.append('%s y %s: paso de solo %.0f u.' % (name2, name, gap))
    if bad:
        sys.exit('\n'.join(bad) + '\n[ISLAS] No escribo nada.')
    world.append(MARK % ('END', 'WORLD'))
    ents.append(MARK % ('END', 'ENTS'))

    doc = F2.MapDoc(text)
    end = doc.find(F2.G_WORLD)[1]
    doc.lines[end:end] = world
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += ents + ['']
    new = doc.text()

    after = ZL.Grid(new)
    zb, (rep, za, _, ok) = ZL.analyse(grid)[1], ZL.analyse(after)
    print('[ISLAS] ' + rep[0])
    if not ok:
        sys.exit('\n'.join(rep) + '\n[ISLAS] No escribo nada.')
    for z in zb:
        lost = (zb[z] & ~za[z] & ~after.blk).sum()
        if lost > 6:
            sys.exit('[ISLAS] %s: quedan %d celdas encerradas. No escribo nada.' % (z, lost))
    if a.dry_run:
        return
    for name, mesh, mats in meshes:
        for root in {T.F.BO3, T.F.REPO}:
            out = os.path.join(root, 'model_export', 'zm_montecalo', T.F.FOLDER)
            if root == T.F.REPO or os.path.isdir(out):
                T.F.write_xmodel_bin(os.path.join(out, name + '.XMODEL_BIN'), mesh.verts, mesh.tris, mats, name,
                                     'Generated by tools/entorno/place_islas_kerbs.py (zm_montecalo)')
        L.update_gdt(name, mats, autolod=True)
    solid_to_bullets([isla['model_karts'] for isla in CFG['islas'] if 'karts' in isla])
    with open(a.map, 'w', encoding='utf-8', newline='') as fh:
        fh.write(new.replace('\n', nl))
    print('[MAP] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()
